"""E-Rezepte – reine Logik ohne Home Assistant (testbar mit ``python -m pytest tests``).

Die Rezeptliste des Assistenten (``daten["rezepte"]``, je Rezept eine Kennung r…) füllt sich aus drei Quellen:

- Auswertung: Claude liest ein Rezept (Screenshot der E-Rezept-App oder einer Kassen-App, Rezeptausdruck mit
  Rezeptcode, Privatrezept) und schickt mit ``auswertung_speichern`` die Liste ``rezepte`` – die Regeln dafür stehen in
  REZEPT_ANLEITUNG und kommen mit ``offene_dokumente`` (kein neues Einfügen der Anweisung nötig).
- Teilen: In der Home-Assistant-App „Teilen“ → Home Assistant; die App meldet das Ereignis ``mobile_app.share`` mit
  Text bzw. Link (Dateien und Bilder schickt sie nicht mit).
- Von Hand in der Karte (Dienst ``rezept``).

Einlösbar bis: Steht es im Dokument, gilt das. Sonst rechnet der Assistent – Kassenrezept 28 Tage nach der
Ausstellung (danach meist noch bis drei Monate als Privatrezept, selbst bezahlt), Privatrezept drei Monate.

Zugangscodes (64 Zeichen – wer sie hat, kann das Rezept einlösen) werden nie gespeichert und gehen nicht an Claude: Sie
werden aus allem Geteilten entfernt, bevor davon irgendetwas gemerkt wird.
"""

from __future__ import annotations

from calendar import monthrange
from datetime import date, timedelta
import json
import re
from typing import Any
from urllib.parse import unquote

from .logik import datum_de, datum_sauber, maskieren, mehrzeilig, neue_id, txt

ARTEN = ("kasse", "privat", "sonstige")
ART_TEXT = {"kasse": "Kassenrezept", "privat": "Privatrezept", "sonstige": "Rezept"}
QUELLEN = ("auswertung", "geteilt", "hand")
KASSE_TAGE = 28  # Kassenrezept: so lange nach der Ausstellung in der Apotheke einlösen
PRIVAT_MONATE = 3  # Privatrezept (und ein abgelaufenes Kassenrezept als Privatrezept): so lange gültig
BALD_TAGE = 7  # so lange vor dem Ablauf heißt ein offenes Rezept „bald“
MAX_JE_DOKUMENT = 10
TEILEN_TEXT_MAX = 600  # so viel vom Geteilten bleibt zum Nachsehen (ohne Zugangscode)
# Felder eines Rezepts, die Auswertung, Karte und Teilen setzen dürfen
FELDER = ("medikament", "menge", "dosierung", "praxis", "fuer", "art", "ausgestellt", "einloesbar_bis", "rezept_id",
          "notiz")
NOTIZ_AUTOMATISCH = "Automatisch: in der Rezeptliste als eingelöst markiert"

# Rezept-ID (Kennung des Rezepts, z. B. 160.000.000.000.000.01) – berechtigt allein zu nichts
REZEPT_ID = re.compile(r"(?<![\d.])(\d{3}(?:\.\d{3}){4}\.\d{2})(?![\d.])")
ENTFERNT = "[Zugangscode entfernt]"
_ZUGANG_AC = re.compile(r"((?:\?|&|&amp;|\b)ac=)[^&\s\"'#<>]+", re.IGNORECASE)
_ZUGANG_JSON = re.compile(r"(\"?access_?code\"?\s*[:=]\s*\"?)[^\"&\s,}\]]+", re.IGNORECASE)
_ZUGANG_HEX = re.compile(r"(?<![0-9A-Fa-f])[0-9A-Fa-f]{64}(?![0-9A-Fa-f])")

_ART = (  # Reihenfolge zählt: „Privatrezept“ vor „Rezept“, „Entlassrezept“ ist kein Kassenrezept mit 28 Tagen
    ("sonstige", ("sonstig", "gruen", "grün", "btm", "betaeub", "betäub", "t-rezept", "entlass", "hilfsmittel",
                  "heilmittel", "diga")),
    ("privat", ("privat", "pkv", "blau")),
    ("kasse", ("kasse", "gkv", "gesetzlich", "rosa")),
)
_EINGELOEST = ("eingel", "abgegeben", "erledigt", "dispens", "beliefert")
_REZEPT_WORT = re.compile(r"rezept", re.IGNORECASE)
_EINLOESEN_WORT = re.compile(r"einl(?:ö|oe)s|abhol|apotheke", re.IGNORECASE)


# ---------------------------------------------------------------- Grundbausteine

def zugangscodes_entfernen(text: Any) -> str:
    """Zugangscodes aus Text und Links entfernen (ac=…, accessCode, 64 Zeichen 0–9/a–f) – vor allem anderen."""
    s = str(text or "")
    s = _ZUGANG_AC.sub(lambda m: m.group(1) + ENTFERNT, s)
    s = _ZUGANG_JSON.sub(lambda m: m.group(1) + ENTFERNT, s)
    return _ZUGANG_HEX.sub(ENTFERNT, s)


def _sauber(wert: Any, laenge: int) -> str:
    return maskieren(zugangscodes_entfernen(txt(wert, laenge)))


def _norm(s: Any) -> str:
    return re.sub(r"[^a-z0-9äöüß]+", " ", str(s or "").lower()).strip()


def _datum(iso: Any) -> date | None:
    try:
        return date.fromisoformat(str(iso or "")[:10])
    except ValueError:
        return None


def _plus_monate(tag: date, monate: int) -> date:
    m = tag.month - 1 + monate
    jahr, monat = tag.year + m // 12, m % 12 + 1
    return date(jahr, monat, min(tag.day, monthrange(jahr, monat)[1]))


def art_sauber(wert: Any) -> str:
    """kasse | privat | sonstige – ohne Angabe ein Kassenrezept (die meisten E-Rezepte)."""
    s = str(wert or "").strip().lower()
    for art, woerter in _ART:
        if any(w in s for w in woerter):
            return art
    return "kasse"


def status_sauber(wert: Any) -> str:
    s = str(wert or "").strip().lower().replace("ö", "oe")
    return "eingeloest" if s.startswith(_EINGELOEST) else "offen"


def rezept_id_sauber(wert: Any) -> str:
    m = REZEPT_ID.search(str(wert or ""))
    return m.group(1) if m else ""


def ablauf_berechnen(ausgestellt: Any, art: Any) -> str:
    """Einlösbar bis (JJJJ-MM-TT): Kassenrezept 28 Tage nach der Ausstellung, Privatrezept drei Monate – sonst ""."""
    tag = _datum(ausgestellt)
    if tag is None:
        return ""
    art = art if art in ARTEN else "kasse"
    if art == "kasse":
        return (tag + timedelta(days=KASSE_TAGE)).isoformat()
    if art == "privat":
        return _plus_monate(tag, PRIVAT_MONATE).isoformat()
    return ""


def privat_bis(ausgestellt: Any) -> str:
    """Bis wann ein abgelaufenes Kassenrezept meist noch als Privatrezept geht (selbst bezahlt)."""
    tag = _datum(ausgestellt)
    return _plus_monate(tag, PRIVAT_MONATE).isoformat() if tag else ""


def ablauf_setzen(r: dict[str, Any]) -> None:
    """Einlösbar bis berechnen, solange es nicht aus dem Dokument oder von Hand kommt (bis_berechnet)."""
    if r.get("einloesbar_bis") and not r.get("bis_berechnet"):
        return
    bis = ablauf_berechnen(r.get("ausgestellt"), r.get("art"))
    r["einloesbar_bis"] = bis
    r["bis_berechnet"] = bool(bis)


# ---------------------------------------------------------------- Ein Rezept prüfen

def rezept_pruefen(roh: Any, heute: date) -> tuple[dict[str, Any] | None, list[str]]:
    """Ein Rezept aus der Auswertung, der Karte oder dem Teilen bereinigen. None, wenn weder ein Medikament noch eine
    Rezept-ID da ist. Hinweise sagen, was weggelassen wurde."""
    if not isinstance(roh, dict):
        return None, []
    hinweise: list[str] = []
    medikament = _sauber(roh.get("medikament") or roh.get("name"), 120)
    rezept_id = rezept_id_sauber(roh.get("rezept_id"))
    if not medikament and not rezept_id:
        return None, []
    ausgestellt = datum_sauber(roh.get("ausgestellt"), heute)
    if roh.get("ausgestellt") and not ausgestellt:
        hinweise.append(f"Ausstellungsdatum „{txt(roh.get('ausgestellt'), 30)}“ nicht lesbar – weggelassen.")
    elif ausgestellt and ausgestellt > heute.isoformat():
        hinweise.append("Ausstellungsdatum liegt in der Zukunft – weggelassen.")
        ausgestellt = ""
    bis_roh = roh.get("einloesbar_bis") or roh.get("bis")
    bis = datum_sauber(bis_roh, heute)
    if bis_roh and not bis:
        hinweise.append(f"„einlösbar bis“ „{txt(bis_roh, 30)}“ nicht lesbar – wird aus der Ausstellung berechnet.")
    elif bis and ausgestellt and bis < ausgestellt:
        hinweise.append("„einlösbar bis“ liegt vor der Ausstellung – wird aus der Ausstellung berechnet.")
        bis = ""
    return {
        "medikament": medikament,
        "menge": _sauber(roh.get("menge"), 60),
        "dosierung": _sauber(roh.get("dosierung"), 120),
        "praxis": _sauber(roh.get("praxis") or roh.get("arzt"), 100),
        "fuer": _sauber(roh.get("fuer"), 60),
        "art": art_sauber(roh.get("art")),
        "ausgestellt": ausgestellt,
        "einloesbar_bis": bis,
        "rezept_id": rezept_id,
        "notiz": maskieren(zugangscodes_entfernen(mehrzeilig(roh.get("notiz"), 300))),
        "status": status_sauber(roh.get("status")),
    }, hinweise


def rezepte_pruefen(roh: Any, heute: date) -> tuple[list[dict[str, Any]], list[str]]:
    """Liste „rezepte“ aus der Auswertung eines Dokuments (höchstens 10)."""
    if roh in (None, "", [], {}):
        return [], []
    if isinstance(roh, dict):
        roh = [roh]
    if not isinstance(roh, list):
        return [], ["„rezepte“ muss eine Liste sein – weggelassen."]
    aus: list[dict[str, Any]] = []
    hinweise: list[str] = []
    for r in roh[:MAX_JE_DOKUMENT]:
        eintrag, h = rezept_pruefen(r, heute)
        hinweise += h
        if eintrag is None:
            hinweise.append("Ein Rezept ohne Medikament und ohne Rezept-ID weggelassen.")
        elif not any(rezept_gleich(eintrag, x) and eintrag["medikament"] == x["medikament"] for x in aus):
            aus.append(eintrag)
    if len(roh) > MAX_JE_DOKUMENT:
        hinweise.append(f"{len(roh) - MAX_JE_DOKUMENT} Rezepte über der Höchstzahl {MAX_JE_DOKUMENT} weggelassen.")
    return aus, hinweise


# ---------------------------------------------------------------- Rezeptliste

def _stamm(name: Any) -> str:
    """Erstes Wort des Medikaments (mindestens 4 Zeichen) – „Ibuprofen“ aus „Ibuprofen 600 mg Filmtabletten“."""
    erstes = (_norm(name).split() or [""])[0]
    return erstes if len(erstes) >= 4 else ""


def _name_passt(a: Any, b: Any) -> bool:
    na, nb = _norm(a), _norm(b)
    if not na or not nb:
        return False
    if na == nb:
        return True
    kurz, lang = sorted((na, nb), key=len)
    return len(kurz) >= 5 and lang.startswith(kurz + " ")


def rezept_gleich(a: dict[str, Any], b: dict[str, Any]) -> bool:
    """Ist a (neu) dasselbe Rezept wie b (aus der Liste)? Rezept-ID, sonst Medikament und Ausstellung (oder dasselbe
    Dokument). Fehlt ein Datum, nur, wenn b noch offen ist – Folgerezepte desselben Medikaments gibt es oft jeden
    Monat."""
    if a.get("rezept_id") and b.get("rezept_id"):
        return a["rezept_id"] == b["rezept_id"]
    if not _name_passt(a.get("medikament"), b.get("medikament")):
        return False
    if a.get("dokument") and a.get("dokument") == b.get("dokument"):
        return True
    if a.get("ausgestellt") and b.get("ausgestellt"):
        return a["ausgestellt"] == b["ausgestellt"]
    return b.get("status", "offen") == "offen"


def neues_rezept(r: dict[str, Any], *, quelle: str, jetzt: str, dokument: str = "") -> dict[str, Any]:
    eintrag: dict[str, Any] = {"id": neue_id("r"), **{f: r.get(f) or "" for f in FELDER}}
    eintrag["art"] = eintrag["art"] if eintrag["art"] in ARTEN else "kasse"
    eintrag.update(status="offen", eingeloest=None, quelle=quelle if quelle in QUELLEN else "hand", dokument=dokument,
                   hand=quelle == "hand", bis_berechnet=False, angelegt=jetzt, geaendert=jetzt)
    if r.get("status") == "eingeloest":
        eintrag.update(status="eingeloest", eingeloest=jetzt)
    ablauf_setzen(eintrag)
    return eintrag


def rezepte_uebernehmen(bestand: dict[str, dict[str, Any]], neu: list[dict[str, Any]], *, quelle: str, jetzt: str,
                        dokument: str = "") -> dict[str, Any]:
    """Neue Rezepte in die Liste übernehmen (bestand wird geändert).

    Gleiche Rezepte (rezept_gleich) werden ergänzt: Geteiltes und von Hand Geändertes bekommt nur Leeres dazu, eine
    Auswertung darf aktualisieren. „eingelöst“ wird übernommen, nie zurückgenommen. Rezepte desselben Dokuments, die
    eine neue Auswertung nicht mehr nennt, fallen weg – wenn sie noch offen und nicht von Hand geändert sind.
    Antwort: neu, ergaenzt, eingeloest, entfernt (Zahlen) und ids (die Rezepte dieser Übernahme)."""
    erg: dict[str, Any] = {"neu": 0, "ergaenzt": 0, "eingeloest": 0, "entfernt": 0, "ids": []}
    gesehen: set[str] = set()
    for r in neu:
        kandidat = {**r, "dokument": dokument}
        # zuerst Rezepte desselben Dokuments, dann die übrigen – ältere zuerst
        reihe = sorted(bestand.values(), key=lambda x: (x.get("dokument") != dokument or not dokument,
                                                         str(x.get("angelegt") or "")))
        treffer = next((x for x in reihe if x["id"] not in gesehen and rezept_gleich(kandidat, x)), None)
        if treffer is None:
            eintrag = neues_rezept(r, quelle=quelle, jetzt=jetzt, dokument=dokument)
            bestand[eintrag["id"]] = eintrag
            gesehen.add(eintrag["id"])
            erg["neu"] += 1
            erg["ids"].append(eintrag["id"])
            continue
        geaendert = False
        nur_leeres = quelle != "auswertung" or treffer.get("hand")
        for feld in FELDER:
            wert = r.get(feld) or ""
            if not wert or treffer.get(feld) == wert or (nur_leeres and treffer.get(feld)):
                continue
            treffer[feld] = wert
            if feld == "einloesbar_bis":
                treffer["bis_berechnet"] = False
            geaendert = True
        if dokument and not treffer.get("dokument"):
            treffer["dokument"] = dokument
            geaendert = True
        if r.get("status") == "eingeloest" and treffer.get("status") != "eingeloest":
            treffer.update(status="eingeloest", eingeloest=jetzt)
            erg["eingeloest"] += 1
            geaendert = True
        if geaendert:
            ablauf_setzen(treffer)
            treffer["geaendert"] = jetzt
            erg["ergaenzt"] += 1
        gesehen.add(treffer["id"])
        erg["ids"].append(treffer["id"])
    if dokument and quelle == "auswertung":
        for x in list(bestand.values()):
            if x.get("dokument") == dokument and x["id"] not in gesehen and x.get("quelle") == "auswertung" and \
                    not x.get("hand") and x.get("status") == "offen":
                bestand.pop(x["id"], None)
                erg["entfernt"] += 1
    return erg


def rezept_aendern(r: dict[str, Any], felder: dict[str, Any], *, heute: date, jetzt: str
                   ) -> tuple[bool, str, list[str]]:
    """Rezept von Hand ändern (Karte). Leeres „einlösbar bis“ heißt: aus Ausstellung und Art berechnen.
    Antwort (ok, fehler, hinweise)."""
    neu = {f: r.get(f) for f in FELDER}
    neu.update({f: felder[f] for f in FELDER if f in felder})
    sauber, hinweise = rezept_pruefen({**neu, "status": r.get("status")}, heute)
    if sauber is None:
        return False, "Bitte das Medikament eintragen.", hinweise
    for feld in FELDER:
        if feld in felder:
            r[feld] = sauber[feld]
    if "einloesbar_bis" in felder:
        r["bis_berechnet"] = not sauber["einloesbar_bis"]
    ablauf_setzen(r)
    r.update(hand=True, geaendert=jetzt)
    return True, "", hinweise


def rezept_status(r: dict[str, Any], eingeloest: bool, *, jetzt: str, am: Any = None, heute: date | None = None
                  ) -> bool:
    """Als eingelöst markieren (am: Tag, sonst jetzt) oder wieder öffnen. True, wenn sich etwas geändert hat."""
    if eingeloest:
        tag = datum_sauber(am, heute) if am else ""
        if r.get("status") == "eingeloest" and not tag:
            return False
        r.update(status="eingeloest", eingeloest=tag or r.get("eingeloest") or jetzt, geaendert=jetzt)
        return True
    if r.get("status") != "eingeloest":
        return False
    r.update(status="offen", eingeloest=None, geaendert=jetzt)
    r.pop("mit_aufgabe", None)
    return True


def rezept_anzeige(r: dict[str, Any], heute: date) -> dict[str, Any]:
    """Für Karte und Sensor: Tage bis zum Ablauf, Stand (offen, bald, abgelaufen, unbekannt, eingeloest) und ein
    kurzer Text; bei einem abgelaufenen Kassenrezept, bis wann es meist noch als Privatrezept geht."""
    aus = {k: v for k, v in r.items() if k != "mit_aufgabe"}
    bis = _datum(r.get("einloesbar_bis"))
    tage = (bis - heute).days if bis else None
    if r.get("status") == "eingeloest":
        stand = "eingeloest"
        wann = str(r.get("eingeloest") or "")[:10]
        text = f"eingelöst am {datum_de(wann)}" if wann else "eingelöst"
    elif tage is None:
        stand, text = "unbekannt", "Ablauf unbekannt"
    elif tage < 0:
        stand, text = "abgelaufen", f"abgelaufen seit {datum_de(bis.isoformat())}"
        if r.get("art") == "kasse" and (pb := privat_bis(r.get("ausgestellt"))) and pb >= heute.isoformat():
            aus["privat_bis"] = pb
    elif tage == 0:
        stand, text = "bald", "heute letzter Tag"
    else:
        stand = "bald" if tage <= BALD_TAGE else "offen"
        text = "noch bis morgen" if tage == 1 else f"noch {tage} Tage – bis {datum_de(bis.isoformat())}"
    aus.update(tage=tage, stand=stand, text=text, art_text=ART_TEXT.get(r.get("art") or "", "Rezept"),
               titel=r.get("medikament") or (f"E-Rezept {r['rezept_id']}" if r.get("rezept_id") else "E-Rezept"))
    return aus


def sortiert(rezepte: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Offene nach Ablauf (unbekannt zuletzt), dann eingelöste – zuletzt eingelöste zuerst."""
    offen = sorted((r for r in rezepte if r.get("status") != "eingeloest"),
                   key=lambda r: (r.get("einloesbar_bis") or "9999-99-99", r.get("medikament") or ""))
    fertig = sorted((r for r in rezepte if r.get("status") == "eingeloest"),
                    key=lambda r: str(r.get("eingeloest") or ""), reverse=True)
    return offen + fertig


def aufraeumen(bestand: dict[str, dict[str, Any]], heute: date, tage: int, maximal: int) -> int:
    """Eingelöste Rezepte nach `tage` Tagen aus der Liste, abgelaufene (beim Kassenrezept auch als Privatrezept) nach
    `tage` Tagen; offene ohne Datum bleiben. Mehr als `maximal`: die ältesten eingelösten zuerst. Antwort: Anzahl."""
    grenze = (heute - timedelta(days=tage)).isoformat()
    weg = 0
    for r in list(bestand.values()):
        if r.get("status") == "eingeloest":
            ende = str(r.get("eingeloest") or r.get("geaendert") or "")[:10]
        else:
            ende = max(r.get("einloesbar_bis") or "", privat_bis(r.get("ausgestellt")) if r.get("art") == "kasse"
                       else "")
        if ende and ende < grenze:
            bestand.pop(r["id"], None)
            weg += 1
    if len(bestand) > maximal:
        alt = sorted(bestand.values(), key=lambda r: (r.get("status") != "eingeloest", str(r.get("geaendert") or "")))
        for r in alt[: len(bestand) - maximal]:
            bestand.pop(r["id"], None)
            weg += 1
    return weg


# ---------------------------------------------------------------- Aufgaben „Rezept einlösen“

def rezept_aufgabe(text: Any) -> bool:
    """Geht es in der Aufgabe ums Einlösen eines Rezepts („Rezept einlösen“, „… in der Apotheke abholen“)?"""
    s = str(text or "")
    return bool(_REZEPT_WORT.search(s) and _EINLOESEN_WORT.search(s))


def aufgabe_betrifft(text: Any, rezepte: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Welche Rezepte eines Dokuments eine Aufgabe „Rezept einlösen“ meint: die, deren Medikament (erstes Wort) im Text
    steht – sonst alle."""
    t = f" {_norm(text)} "
    treffer = [r for r in rezepte if (w := _stamm(r.get("medikament"))) and f" {w} " in t]
    return treffer or list(rezepte)


# ---------------------------------------------------------------- Teilen aus der Home-Assistant-App

_APP_EREZEPT = re.compile(r"gematik|e-?rezept", re.IGNORECASE)
_TEXT_EREZEPT = re.compile(r"e-?rezept|rezeptcode|das-e-rezept-fuer-deutschland|/task/\d{3}\.|\$accept",
                           re.IGNORECASE)
_ALLGEMEIN = re.compile(r"rezept|teilen|share|link|code|https?:|www\.|app\b", re.IGNORECASE)
_BIS_IM_TEXT = re.compile(r"(?:einl(?:ö|oe)sbar|g(?:ü|ue)ltig)\s+bis\s+(?:zum\s+)?(\d{1,2}\.\d{1,2}\.\d{4}|"
                          r"\d{4}-\d{2}-\d{2})", re.IGNORECASE)
_SCHLUESSEL_ID = ("id", "taskid", "task_id", "prescriptionid", "prescription_id", "rezept_id", "rezeptid")
_SCHLUESSEL_NAME = ("name", "medikament", "medication", "medicationname", "medication_name", "bezeichnung", "title",
                    "titel")
_SCHLUESSEL_AUSGESTELLT = ("authoredon", "authored_on", "ausgestellt", "issued", "created")
_SCHLUESSEL_BIS = ("acceptdate", "accept_date", "einloesbar_bis", "expireson")
_SCHLUESSEL_ZUGANG = ("accesscode", "access_code", "ac")


def _json_teile(text: str, maximal: int = 30) -> list[Any]:
    """JSON-Objekte und -Listen im Text – z. B. im Fragment eines Teilen-Links („…#[{…}]“)."""
    dec = json.JSONDecoder()
    aus: list[Any] = []
    i = versuche = 0
    while i < len(text) and versuche < maximal:
        stellen = [p for p in (text.find("{", i), text.find("[", i)) if p >= 0]
        if not stellen:
            break
        j = min(stellen)
        versuche += 1
        try:
            wert, ende = dec.raw_decode(text, j)
        except ValueError:
            i = j + 1
            continue
        if isinstance(wert, dict | list):
            aus.append(wert)
        i = max(ende, j + 1)
    return aus


def _objekte(wert: Any, tiefe: int = 0) -> list[dict[str, Any]]:
    if tiefe > 6:
        return []
    if isinstance(wert, dict):
        aus = [wert]
        for v in list(wert.values())[:50]:
            aus += _objekte(v, tiefe + 1)
        return aus
    if isinstance(wert, list):
        return [o for v in wert[:50] for o in _objekte(v, tiefe + 1)]
    return []


def _aus_objekt(o: dict[str, Any]) -> dict[str, Any] | None:
    """Rezept aus einem JSON-Objekt des Geteilten: mit Rezept-ID – oder mit Namen neben einem Zugangscode."""
    k = {str(s).lower(): v for s, v in o.items()}
    rid = next((rezept_id_sauber(k[s]) for s in _SCHLUESSEL_ID if s in k and rezept_id_sauber(k[s])), "")
    name = next((str(k[s]) for s in _SCHLUESSEL_NAME if isinstance(k.get(s), str) and k[s].strip()
                 and not re.match(r"https?:", k[s].strip())), "")
    if not rid and not (name and any(s in k for s in _SCHLUESSEL_ZUGANG)):
        return None
    return {
        "rezept_id": rid, "medikament": name,
        "ausgestellt": next((str(k[s])[:10] for s in _SCHLUESSEL_AUSGESTELLT if k.get(s)), ""),
        "einloesbar_bis": next((str(k[s])[:10] for s in _SCHLUESSEL_BIS if k.get(s)), ""),
    }


def teilen_lesen(daten: Any, heute: date) -> dict[str, Any] | None:
    """Ereignis mobile_app.share der Home-Assistant-App lesen (Android: caller, subject, url, text; iOS: entered …).

    None, wenn es nichts mit einem E-Rezept zu tun hat (andere Freigaben bleiben unberührt). Sonst: app, text (das
    Geteilte zum Nachsehen – ohne Zugangscode, IBAN und lange Nummern) und rezepte (bereinigt wie aus der Auswertung,
    höchstens 10). Zugangscodes werden nirgends übernommen."""
    if not isinstance(daten, dict):
        return None
    app = str(daten.get("caller") or "").strip().removeprefix("android-app://")[:80]
    teile = [str(daten.get(s) or "").strip() for s in ("subject", "text", "url", "entered")]
    roh = "\n".join(t for t in dict.fromkeys(teile) if t)[:20000]
    lesbar = unquote(roh)
    gesamt = roh if lesbar == roh else f"{roh}\n{lesbar}"
    von_app = bool(app and _APP_EREZEPT.search(app))
    ids = list(dict.fromkeys(REZEPT_ID.findall(gesamt)))
    if not (von_app or ids or _TEXT_EREZEPT.search(gesamt)):
        return None
    gefunden: list[dict[str, Any]] = []
    for teil in _json_teile(lesbar):
        for o in _objekte(teil):
            r = _aus_objekt(o)
            if r and not any(r["rezept_id"] and r["rezept_id"] == x["rezept_id"] for x in gefunden):
                gefunden.append(r)
    for rid in ids:  # Rezept-IDs im Text oder Link, die kein JSON-Objekt nennt
        if not any(x["rezept_id"] == rid for x in gefunden):
            gefunden.append({"rezept_id": rid, "medikament": "", "ausgestellt": "", "einloesbar_bis": ""})
    zeilen = [z.strip() for z in zugangscodes_entfernen(lesbar).splitlines() if z.strip()]
    name = next((z for z in zeilen if len(z) <= 80 and not _ALLGEMEIN.search(z) and not REZEPT_ID.search(z)
                 and not z.startswith(("{", "[")) and ENTFERNT not in z), "")
    bis = _BIS_IM_TEXT.search(lesbar)
    # Ein Rezept: Name und Ablauf dürfen auch im Text stehen – aber nur, wenn es sicher aus einer Rezept-App kommt
    # oder eine Rezept-ID trägt (sonst würde aus jedem geteilten Text über E-Rezepte ein Eintrag).
    if len(gefunden) <= 1 and (von_app or gefunden):
        einzel = gefunden[0] if gefunden else {"rezept_id": "", "medikament": "", "ausgestellt": "",
                                               "einloesbar_bis": ""}
        einzel["medikament"] = einzel["medikament"] or name
        einzel["einloesbar_bis"] = einzel["einloesbar_bis"] or (bis.group(1) if bis else "")
        gefunden = [einzel] if einzel["medikament"] or einzel["rezept_id"] else []
    rezepte = []
    for r in gefunden[:MAX_JE_DOKUMENT]:
        sauber, _h = rezept_pruefen({**r, "art": "kasse"}, heute)
        if sauber is not None:
            rezepte.append(sauber)
    text = maskieren(mehrzeilig(zugangscodes_entfernen(lesbar), TEILEN_TEXT_MAX))
    return {"app": app, "text": text, "rezepte": rezepte}


# ---------------------------------------------------------------- Regeln für Claude (kommen mit offene_dokumente)

REZEPT_ANLEITUNG = (
    "rezepte – nur bei einem Rezept: Screenshot der E-Rezept-App oder einer Kassen-App, Rezeptausdruck mit "
    "Rezeptcode, Privatrezept, Entlassrezept. Je verordnetem Arzneimittel ein Eintrag mit medikament (Name mit Stärke "
    "und Form, z. B. „Ibuprofen 600 mg Filmtabletten“), menge (Packung, z. B. „N2, 50 Stück“), dosierung (wenn "
    "angegeben), praxis (Arzt oder Praxis), fuer (Name aus haushalt, sonst leer), ausgestellt (JJJJ-MM-TT), "
    "einloesbar_bis (JJJJ-MM-TT – nur, wenn es dasteht, etwa „einlösbar bis …“ oder „noch 12 Tage einlösbar“ zusammen "
    "mit dem Datum des Screenshots; sonst weglassen, die Integration rechnet: Kassenrezept 28 Tage, Privatrezept drei "
    "Monate), art („kasse“, „privat“ oder „sonstige“ für Entlass-, BtM- und T-Rezept und das grüne Rezept – bei "
    "„sonstige“ einloesbar_bis setzen, wenn eine Frist dasteht), rezept_id (Form 160.000.000.000.000.00, wenn lesbar) "
    "und status („eingeloest“, wenn das Dokument eine Abgabe, Quittung oder „eingelöst“ zeigt, sonst „offen“). "
    "Nie den Rezeptcode oder den 64 Zeichen langen Zugangscode abschreiben – auch nicht in zusammenfassung, eckdaten "
    "oder hinweis. Aufgaben: je Dokument eine „Rezept einlösen: <Medikamente>“ mit bis = einlösbar bis (wenn bekannt) "
    "und stufe „sollte“; bei status „eingeloest“ keine. Eine Medikationsliste, ein Medikationsplan, eine "
    "Patientenquittung oder Leistungsauskunft ist kein Rezept – dann rezepte weglassen."
)
