"""Reine Logik ohne Home Assistant (testbar mit ``python -m pytest tests``).

Prüfen und Bereinigen der Auswertung, die die geplante Claude-Aufgabe zurückschreibt, Datei- und Ordnernamen für
Synology Drive, Aufgaben (zu tun), Notiz für Paperless, Erkennen von Duplikaten in Paperless, die Hilfen für den
Sofort-Start der Aufgabe (Token, Adresse, Einmalschlüssel) und für den Posteingang (Import-Ordner beobachten,
Finanzguru-Export erkennen, Weitergabe an andere peBs-Integrationen).
"""

from __future__ import annotations

import base64
from datetime import date, datetime, timedelta, timezone
from email.utils import parsedate_to_datetime
import io
import math
import os
import re
import secrets
from typing import Any
import zipfile

STUFEN = ("muss", "sollte", "nein")
SICHERHEIT = ("hoch", "mittel", "niedrig")
BILD_ENDUNGEN = (".jpg", ".jpeg", ".png", ".webp", ".gif", ".tif", ".tiff", ".bmp", ".heic", ".heif")
ERLAUBTE_ENDUNGEN = (".pdf", *BILD_ENDUNGEN, ".txt", ".eml", ".docx", ".xlsx", ".odt", ".ods", ".doc", ".xls")
MIME = {
    ".pdf": "application/pdf", ".jpg": "image/jpeg", ".jpeg": "image/jpeg", ".png": "image/png",
    ".webp": "image/webp", ".gif": "image/gif", ".tif": "image/tiff", ".tiff": "image/tiff", ".bmp": "image/bmp",
    ".heic": "image/heic", ".heif": "image/heif", ".txt": "text/plain", ".eml": "message/rfc822",
    ".docx": "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
    ".xlsx": "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
    ".odt": "application/vnd.oasis.opendocument.text", ".ods": "application/vnd.oasis.opendocument.spreadsheet",
    ".doc": "application/msword", ".xls": "application/vnd.ms-excel",
}
ID_MUSTER = re.compile(r"^d[a-z0-9]{8,24}$")
STATUS_TEXT = {
    "neu": "Wird übertragen",
    "drive": "Wird in Drive abgelegt",
    "paperless": "Paperless liest den Text",
    "wartet": "Wartet auf Auswertung",
    "ausgewertet": "Ausgewertet",
    "abgelegt": "Ausgewertet und abgelegt",
    "weitergegeben": "Weitergegeben",
    "fehler": "Fehler",
}
_LEER = re.compile(r"\s+")
_VERBOTEN_DATEI = re.compile(r'[\\/:*?"<>|\x00-\x1f\x7f]+')
_GEHEIM_NAME = re.compile(
    r"iban|\bbic\b|konto ?(?:nummer|nr)|kontonr|steuer-?id|steuerliche id|identifikationsnummer|"
    r"sozialversicherungs|rentenversicherungsnummer|versichertennummer|\bpin\b|\btan\b|passwort|kennwort|"
    r"kreditkarte|kartennummer|personalausweis|reisepass|ausweisnummer|zugangsdaten",
    re.IGNORECASE,
)
_IBAN = re.compile(r"\b[A-Z]{2}\d{2}(?:[ ]?[A-Z0-9]{4}){3,7}(?:[ ]?[A-Z0-9]{1,3})?\b")
_LANGE_ZIFFERN = re.compile(r"(?:\d[ -]?){15,}")


# ---------------------------------------------------------------- Grundbausteine

def txt(wert: Any, laenge: int = 200) -> str:
    """Einzeiliger, gekürzter Text ohne Steuerzeichen."""
    if wert is None:
        return ""
    s = _LEER.sub(" ", str(wert)).strip()
    return s[:laenge].rstrip()


def mehrzeilig(wert: Any, laenge: int = 1500) -> str:
    """Text mit Absätzen (höchstens zwei Zeilenumbrüche hintereinander), gekürzt."""
    if wert is None:
        return ""
    s = str(wert).replace("\r\n", "\n").replace("\r", "\n")
    s = re.sub(r"[^\S\n]+", " ", s)
    s = re.sub(r"\n{3,}", "\n\n", s).strip()
    return s[:laenge].rstrip()


def wahr(wert: Any) -> bool:
    if isinstance(wert, bool):
        return wert
    return str(wert).strip().lower() in ("true", "1", "ja", "yes", "on")


def neue_id(praefix: str = "d") -> str:
    return praefix + secrets.token_hex(5)


def ids_sauber(wert: Any, maximal: int = 20) -> list[str] | None:
    """Dokument-Kennungen (d…) aus Liste oder Text; None, wenn gar nichts übergeben wurde (= kein Filter)."""
    if wert is None or wert == "" or wert == []:
        return None
    teile = wert if isinstance(wert, list) else re.split(r"[\s,;]+", str(wert))
    aus: list[str] = []
    for t in teile:
        t = str(t or "").strip().lower()
        if ID_MUSTER.match(t) and t not in aus:
            aus.append(t)
    return aus[:maximal]


def datum_sauber(wert: Any, heute: date | None = None) -> str:
    """JJJJ-MM-TT aus JJJJ-MM-TT, TT.MM.JJJJ oder einem ISO-Zeitpunkt; "" bei Unsinn oder unplausiblem Jahr."""
    s = str(wert or "").strip()
    if not s:
        return ""
    tag: date | None = None
    if m := re.match(r"^(\d{4})-(\d{1,2})-(\d{1,2})", s):
        j, mo, t = int(m.group(1)), int(m.group(2)), int(m.group(3))
    elif m := re.match(r"^(\d{1,2})\.(\d{1,2})\.(\d{4})$", s):
        t, mo, j = int(m.group(1)), int(m.group(2)), int(m.group(3))
    else:
        return ""
    try:
        tag = date(j, mo, t)
    except ValueError:
        return ""
    heute = heute or date.today()
    if tag.year < 1950 or tag.year > heute.year + 15:
        return ""
    return tag.isoformat()


def datum_de(iso: str) -> str:
    s = str(iso or "")[:10]
    return f"{s[8:10]}.{s[5:7]}.{s[:4]}" if len(s) == 10 else s


def endung(name: str) -> str:
    return os.path.splitext(str(name or ""))[1].lower()


def ist_bild(name: str) -> bool:
    return endung(name) in BILD_ENDUNGEN


def mime_von(name: str) -> str:
    return MIME.get(endung(name), "application/octet-stream")


# ---------------------------------------------------------------- Datei- und Ordnernamen (Synology Drive)

def dateiname_sauber(name: Any, endung_vorgabe: str = "", laenge: int = 140) -> str:
    """Dateiname ohne verbotene Zeichen, ohne Punkte/Leerzeichen am Rand, mit der vorgegebenen Endung."""
    roh = os.path.basename(str(name or "").replace("\\", "/")).strip()
    stamm, end = os.path.splitext(roh)
    if end.lower() not in ERLAUBTE_ENDUNGEN:  # „Rechnung 2026.12“ hat keine echte Endung
        stamm, end = roh, ""
    end_neu = (endung_vorgabe or end).lower()
    if end_neu and not end_neu.startswith("."):
        end_neu = "." + end_neu
    stamm = _VERBOTEN_DATEI.sub(" ", stamm)
    stamm = _LEER.sub(" ", stamm).strip(" .-_")
    if not stamm:
        stamm = "Dokument"
    stamm = stamm[: max(1, laenge - len(end_neu))].rstrip(" .-_")
    return stamm + end_neu


def ordner_name_sauber(name: Any) -> str:
    s = _VERBOTEN_DATEI.sub(" ", str(name or ""))
    s = _LEER.sub(" ", s).strip(" .")
    return s[:100].rstrip(" .")


def rel_pfad_sauber(pfad: Any) -> str | None:
    """Relativer Ordnerpfad („Versicherungen/Auto“) – None, wenn er „..“, versteckte oder Systemordner enthält."""
    teile = [t for t in str(pfad or "").replace("\\", "/").split("/") if t.strip()]
    aus = []
    for t in teile:
        t = ordner_name_sauber(t)
        if not t or t in (".", "..") or t.startswith(("#", "@", ".")):
            return None
        aus.append(t)
    if len(aus) > 8:
        return None
    return "/".join(aus)


def abs_pfad(wurzel: str, rel: str = "") -> str:
    """Absoluter Pfad auf dem WebDAV-Server aus Wurzel („/home/Drive“) und relativem Pfad."""
    w = "/" + str(wurzel or "").strip().strip("/")
    w = "" if w == "/" else w
    r = str(rel or "").strip().strip("/")
    return f"{w}/{r}" if r else (w or "/")


def wurzel_sauber(pfad: Any) -> str | None:
    """Absoluter Ordner auf dem WebDAV-Server (Einstellungen) – None bei „..“ oder leeren Teilen."""
    s = str(pfad or "").strip().replace("\\", "/")
    if not s:
        return None
    teile = [t.strip() for t in s.split("/") if t.strip()]
    if any(t in (".", "..") for t in teile):
        return None
    return "/" + "/".join(teile)


def ist_unter(pfad: str, ordner: str) -> bool:
    p, o = str(pfad or "").rstrip("/"), str(ordner or "").rstrip("/")
    return bool(o) and (p == o or p.startswith(o + "/"))


def frei_name(name: str, vorhandene: set[str]) -> str:
    """„Name.pdf“ oder „Name (2).pdf“ … – ohne Groß-/Kleinschreibung zu unterscheiden."""
    klein = {v.lower() for v in vorhandene}
    if name.lower() not in klein:
        return name
    stamm, end = os.path.splitext(name)
    for nr in range(2, 1000):
        neu = f"{stamm} ({nr}){end}"
        if neu.lower() not in klein:
            return neu
    return f"{stamm} ({secrets.token_hex(3)}){end}"


def ordner_filtern(pfade: list[str], wurzel: str, ausnahmen: list[str]) -> list[str]:
    """Relative Ordnerpfade unter der Wurzel, ohne Import-Ordner und System-/Papierkorbordner, sortiert."""
    w = abs_pfad(wurzel).rstrip("/")
    aus = set()
    for p in pfade:
        p = "/" + str(p or "").strip("/")
        if any(ist_unter(p, a) for a in ausnahmen if a):
            continue
        if not ist_unter(p, w) or p.rstrip("/") == w:
            continue
        rel = p[len(w):].strip("/")
        if not rel or any(t.startswith(("#", "@", ".")) for t in rel.split("/")):
            continue
        aus.add(rel)
    return sorted(aus, key=lambda x: x.lower())


# ---------------------------------------------------------------- Auswertung prüfen

def ist_geheim(name: str, wert: str) -> bool:
    """Kontonummern, Steuer-ID, Versichertennummern, PIN/TAN, Passwörter … – gehören nicht in Home Assistant."""
    if _GEHEIM_NAME.search(name or ""):
        return True
    return bool(_IBAN.search(wert or "") or _LANGE_ZIFFERN.search(wert or ""))


def maskieren(text: str) -> str:
    """IBAN und lange Ziffernfolgen in freiem Text unkenntlich machen."""
    text = _IBAN.sub("[IBAN]", text or "")
    return _LANGE_ZIFFERN.sub("[Nummer]", text)


def _stufe(wert: Any, standard: str = "") -> str:
    s = str(wert or "").strip().lower()
    return s if s in STUFEN else standard


def stufe_max(stufen: list[str]) -> str:
    if "muss" in stufen:
        return "muss"
    if "sollte" in stufen:
        return "sollte"
    return "nein"


def auswertung_pruefen(
    roh: Any, *, heute: date, endung_datei: str, einsortieren: str, import_rel: str = "",
    ziele_erlaubt: tuple[str, ...] | list[str] = (),
) -> tuple[dict[str, Any], list[str], list[str]]:
    """Auswertung der Claude-Aufgabe prüfen und bereinigen.

    Rückgabe (bereinigt, fehler, hinweise). Bei Fehlern wird nichts gespeichert – die Aufgabe bekommt sie zurück und
    korrigiert. Hinweise beschreiben, was weggelassen oder angepasst wurde.
    """
    fehler: list[str] = []
    hinweise: list[str] = []
    if not isinstance(roh, dict):
        return {}, ["„auswertung“ muss ein Objekt sein."], []

    pl_roh = roh.get("paperless") if isinstance(roh.get("paperless"), dict) else {}
    titel = txt(roh.get("titel"), 120) or txt(pl_roh.get("titel"), 120)
    zusammenfassung = maskieren(mehrzeilig(roh.get("zusammenfassung"), 1500))
    if not titel:
        fehler.append("„titel“ fehlt.")
    if not zusammenfassung:
        fehler.append("„zusammenfassung“ fehlt.")
    datum = datum_sauber(roh.get("datum"), heute)
    if roh.get("datum") and not datum:
        hinweise.append("Datum des Dokuments nicht lesbar – weggelassen.")

    # Aufgaben
    aufgaben: list[dict[str, Any]] = []
    roh_aufgaben = roh.get("aufgaben") if isinstance(roh.get("aufgaben"), list) else []
    if len(roh_aufgaben) > 10:
        hinweise.append(f"{len(roh_aufgaben) - 10} Aufgaben über der Höchstzahl 10 weggelassen.")
    for a in roh_aufgaben[:10]:
        if isinstance(a, str):
            a = {"text": a}
        if not isinstance(a, dict):
            continue
        text = maskieren(txt(a.get("text"), 300))
        if not text:
            continue
        bis = datum_sauber(a.get("bis"), heute)
        if a.get("bis") and not bis:
            hinweise.append(f"Frist „{txt(a.get('bis'), 30)}“ nicht lesbar – ohne Frist übernommen.")
        a_stufe = _stufe(a.get("stufe"))
        aufgaben.append({"text": text, "bis": bis or None, "stufe": a_stufe if a_stufe in ("muss", "sollte")
                         else "sollte"})

    handlung_roh = roh.get("handlung") if isinstance(roh.get("handlung"), dict) else {}
    stufe = _stufe(handlung_roh.get("stufe"))
    handlung_text = maskieren(txt(handlung_roh.get("text"), 500))
    if not stufe:
        stufe = stufe_max([a["stufe"] for a in aufgaben])
    if aufgaben and stufe == "nein":
        stufe = stufe_max([a["stufe"] for a in aufgaben])
        hinweise.append("Handlung „nein“, aber Aufgaben angegeben – Stufe aus den Aufgaben übernommen.")
    if stufe in ("muss", "sollte") and not aufgaben:
        aufgaben.append({"text": handlung_text or "Dokument prüfen", "bis": None, "stufe": stufe})
    if not handlung_text:
        handlung_text = {"muss": "Hier musst du etwas tun.", "sollte": "Hier solltest du etwas tun.",
                         "nein": "Nichts zu tun."}[stufe]

    # Eckdaten (ohne Kontonummern und andere Geheimnisse)
    eckdaten = []
    weg = 0
    roh_eck = roh.get("eckdaten") if isinstance(roh.get("eckdaten"), list) else []
    for e in roh_eck[:14]:
        if not isinstance(e, dict):
            continue
        name, wert = txt(e.get("name"), 40), txt(e.get("wert"), 120)
        if not name or not wert:
            continue
        if ist_geheim(name, wert):
            weg += 1
            continue
        eckdaten.append({"name": name, "wert": wert})
    if weg:
        hinweise.append(f"{weg} Eckdaten mit Konto-, Steuer- oder Ausweisnummern o. ä. weggelassen.")
    eckdaten = eckdaten[:10]

    # Paperless
    tags: list[str] = []
    roh_tags = pl_roh.get("tags") if isinstance(pl_roh.get("tags"), list) else []
    for t in roh_tags:
        t = txt(t, 50)
        if t and t.lower() not in [x.lower() for x in tags]:
            tags.append(t)
    paperless = {
        "titel": txt(pl_roh.get("titel"), 128) or titel,
        "korrespondent": txt(pl_roh.get("korrespondent"), 100) or txt(roh.get("absender"), 100),
        "dokumenttyp": txt(pl_roh.get("dokumenttyp"), 60),
        "tags": tags[:6],
        "datum": datum_sauber(pl_roh.get("datum"), heute) or datum,
    }

    # Ablage in Synology Drive
    ablage: dict[str, Any] = {}
    ab_roh = roh.get("ablage") if isinstance(roh.get("ablage"), dict) else {}
    if einsortieren != "aus" and ab_roh:
        ordner = rel_pfad_sauber(ab_roh.get("ordner"))
        if ab_roh.get("ordner") and ordner is None:
            fehler.append("„ablage.ordner“ ist kein gültiger relativer Ordnerpfad.")
        elif ordner and import_rel and ist_unter(ordner, import_rel):
            fehler.append("„ablage.ordner“ darf nicht der Import-Ordner sein.")
        elif ordner:
            ablage = {
                "ordner": ordner,
                "neu": wahr(ab_roh.get("neu")),
                "dateiname": dateiname_sauber(ab_roh.get("dateiname") or "", endung_datei)
                if txt(ab_roh.get("dateiname")) else "",
                "grund": txt(ab_roh.get("grund"), 300),
            }

    # Zahlung (für den Abgleich mit peBs Kontoauszüge)
    z_roh = roh.get("zahlung") if isinstance(roh.get("zahlung"), dict) else {}
    zahlung: dict[str, Any] = {}
    if betrag := betrag_zahl(z_roh.get("betrag")):
        art = str(z_roh.get("art") or "").strip().lower().replace("ü", "ue")
        referenz = txt(z_roh.get("referenz"), 60)
        zahlung = {
            "betrag": betrag, "empfaenger": txt(z_roh.get("empfaenger"), 100) or txt(roh.get("absender"), 100),
            "referenz": "" if ist_geheim("referenz", referenz) else referenz,
            "faellig": datum_sauber(z_roh.get("faellig"), heute) or None,
            "art": art if art in ("ueberweisung", "lastschrift", "gutschrift") else "ueberweisung",
        }

    # Weitergabe an andere peBs-Integrationen (None: die Auswertung sagt nichts dazu)
    ziel: list[str] | None = None
    if "ziel" in roh:
        ziel, ziel_hinweise = ziele_pruefen(roh.get("ziel"), ziele_erlaubt)
        hinweise += ziel_hinweise

    # Vergleich vorher → nachher (Beitragsanpassung, Preiserhöhung, neuer Abschlag …)
    vergleich, v_hinweise = vergleich_pruefen(roh.get("vergleich"), heute)
    hinweise += v_hinweise

    sicherheit = str(roh.get("sicherheit") or "").strip().lower()
    aus = {
        "ziel": ziel,
        "art": txt(roh.get("art"), 60),
        "titel": titel,
        "absender": txt(roh.get("absender"), 100),
        "datum": datum,
        "fuer": txt(roh.get("fuer"), 60),
        "zusammenfassung": zusammenfassung,
        "handlung": {"stufe": stufe, "text": handlung_text},
        "aufgaben": aufgaben,
        "eckdaten": eckdaten,
        "paperless": paperless,
        "ablage": ablage,
        "zahlung": zahlung,
        "vergleich": vergleich,
        "vergleich_von": "auswertung" if vergleich else "",
        "sicherheit": sicherheit if sicherheit in SICHERHEIT else "mittel",
        "hinweis": maskieren(txt(roh.get("hinweis"), 500)),
    }
    return aus, fehler, hinweise


# ---------------------------------------------------------------- Vergleich vorher → nachher (Beitrag, Preis …)

MAX_VERGLEICH = 4
VERGLEICH_VON = ("auswertung", "rueckfrage", "hand")  # woher der Vergleich stammt
_ZAHL_LESEN = re.compile(r"([-−–]?)\s?(\d{1,3}(?:\.\d{3})+(?:,\d+)?(?![\d.])|\d+(?:[.,]\d+)?)")
_ZAHL_IM_TEXT = re.compile(r"(?<!\w)[-−–+]?\d[\d.,]*")
_JE_ZEITRAUM = (  # Zeitraum einer Einheit („€/Monat“) und Faktor aufs Jahr – Reihenfolge zählt (halbjährlich ≠ jährlich)
    (re.compile(r"monat|\bmtl\b|\bmon\b|/\s*m\b|\bp\.?\s*m\b"), "Monat", 12),
    (re.compile(r"quartal|viertelj"), "Quartal", 4),
    (re.compile(r"halbj"), "Halbjahr", 2),
    (re.compile(r"woche|wöch|woech"), "Woche", 52),
    (re.compile(r"jahr|jährl|jaehrl|\bp\.?\s*a\b|/\s*a\b"), "Jahr", 1),
)
_JAHR_FAKTOR = {name: faktor for _muster, name, faktor in _JE_ZEITRAUM}
_JE_MENGE = {"kwh": "kWh", "m³": "m³", "m3": "m³", "cbm": "m³", "l": "Liter", "liter": "Liter", "kg": "kg",
             "stück": "Stück", "stk": "Stück", "tag": "Tag", "person": "Person", "qm": "m²", "m²": "m²", "m2": "m²"}


def zahl_lesen(wert: Any) -> float | None:
    """Zahl mit Vorzeichen aus 80.5, „80,50 €“, „1.234,56“, „−3,5 %“ oder „32,451 ct“; None, wenn keine da ist."""
    if wert is None or isinstance(wert, bool):
        return None
    if isinstance(wert, (int, float)):
        return round(float(wert), 4) if math.isfinite(wert) else None
    m = _ZAHL_LESEN.search(str(wert))
    if not m:
        return None
    zahl = m.group(2)
    if "," in zahl:  # deutsch: Punkt trennt Tausender
        zahl = zahl.replace(".", "").replace(",", ".")
    elif re.fullmatch(r"[1-9]\d{0,2}(?:\.\d{3})+", zahl):  # „1.234“ = Tausender (aber „0.123“ bleibt)
        zahl = zahl.replace(".", "")
    try:
        x = float(zahl)
    except ValueError:
        return None
    return round(-x if m.group(1) else x, 4)


def einheit_sauber(wert: Any) -> str:
    """Einheit eines Vergleichs aus freier Schreibweise: „€/Monat“, „€/Jahr“, „ct/kWh“, „€/m³“, „%“ …; ohne Angabe
    „€“. Zahlen darin („80,50 € mtl.“) werden übergangen; Unbekanntes (z. B. „kWh“) bleibt, wie es ist."""
    roh = _LEER.sub(" ", _ZAHL_IM_TEXT.sub(" ", str(wert or ""))).strip()
    s = roh.lower()
    if re.search(r"%|prozent", s):
        return "%"
    zeichen = "ct" if re.search(r"\bct\b|cent", s) else "€" if (not s or re.search(r"€|\beur", s)) else ""
    je = next((name for muster, name, _faktor in _JE_ZEITRAUM if muster.search(s)), "")
    if not je and (m := re.search(r"(?:/|\bje\b|\bpro\b)\s*([a-zäöüß²³0-9]+)", s)):
        je = _JE_MENGE.get(m.group(1), "")
    if not zeichen and je in _JAHR_FAKTOR and not re.search(r"kwh|m³|m3|liter|\bl\b|kg|stück|stk", s):
        zeichen = "€"  # „monatlich“ allein meint Euro (nicht „kWh pro Monat“)
    if not zeichen:
        return txt(roh, 20)
    return zeichen + (f"/{je}" if je else "")


def vergleich_pruefen(roh: Any, heute: date) -> tuple[list[dict[str, Any]], list[str]]:
    """Vergleich vorher → nachher prüfen (Beitragsanpassung, Preiserhöhung, neuer Abschlag, neue Miete …).

    Je Posten: name, alt, neu (Zahlen oder Text wie „80,50 €“), einheit („€/Monat“), ab (Datum), quelle (woher der
    alte Wert stammt, wenn nicht aus dem Dokument), hinweis, einnahme (true: mehr ist gut – Rente, Erstattung, Zinsen).
    Posten ohne lesbaren neuen Wert fallen weg. Rückgabe (posten, hinweise)."""
    if roh is None or roh in ("", [], {}):
        return [], []
    if isinstance(roh, dict):
        roh = [roh]
    if not isinstance(roh, list):
        return [], ["„vergleich“ ist keine Liste – weggelassen."]
    aus: list[dict[str, Any]] = []
    hinweise: list[str] = []
    for p in roh:
        if not isinstance(p, dict):
            continue
        name = txt(p.get("name"), 40) or "Betrag"
        neu, alt = zahl_lesen(p.get("neu")), zahl_lesen(p.get("alt"))
        if neu is None:
            hinweise.append(f"Vergleich „{name}“ ohne lesbaren neuen Wert – weggelassen.")
            continue
        if len(aus) >= MAX_VERGLEICH:
            hinweise.append(f"Mehr als {MAX_VERGLEICH} Vergleiche – die übrigen weggelassen.")
            break
        einheit = p.get("einheit") or " ".join(str(p[k]) for k in ("neu", "alt") if isinstance(p.get(k), str))
        ab = datum_sauber(p.get("ab"), heute)
        if p.get("ab") and not ab:
            hinweise.append(f"Vergleich „{name}“: Datum „{txt(p.get('ab'), 30)}“ nicht lesbar – ohne Datum übernommen.")
        aus.append({
            "name": name, "alt": alt, "neu": neu, "einheit": einheit_sauber(einheit), "ab": ab or None,
            "quelle": maskieren(txt(p.get("quelle"), 100)), "hinweis": maskieren(txt(p.get("hinweis"), 200)),
            "einnahme": wahr(p.get("einnahme")),
        })
    return aus, hinweise


def zahl_de(x: float, stellen_min: int = 2, stellen_max: int = 2, vorzeichen: bool = False) -> str:
    """Deutsch geschrieben („1.234,56“), so viele Nachkommastellen wie nötig zwischen min und max; mit vorzeichen
    „+6,50“ bzw. „−3,20“ (echtes Minuszeichen)."""
    stellen = stellen_min
    while stellen < stellen_max and round(x, stellen) != round(x, stellen_max):
        stellen += 1
    s = f"{abs(x):,.{stellen}f}".replace(",", " ").replace(".", ",").replace(" ", ".")
    if round(abs(x), stellen) == 0:
        return s
    if vorzeichen and x > 0:
        return "+" + s
    return ("−" if x < 0 else "") + s


def vergleich_anzeige(liste: Any) -> list[dict[str, Any]]:
    """Vergleich für Karte, Paperless-Notiz, To-do-Liste und Weitergeben: Werte deutsch geschrieben, Unterschied
    absolut, in Prozent und aufs Jahr gerechnet. farbe: „rot“ (teurer bzw. weniger Einnahme), „gruen“ (günstiger bzw.
    mehr Einnahme), „grau“ (unverändert) oder „offen“ (alter Wert unbekannt)."""
    aus: list[dict[str, Any]] = []
    for p in liste if isinstance(liste, list) else []:
        if not isinstance(p, dict) or (neu := zahl_lesen(p.get("neu"))) is None:
            continue
        alt = zahl_lesen(p.get("alt"))
        einheit = str(p.get("einheit") or "€")
        zeichen, _, je = einheit.partition("/")
        smin, smax = (2, 4) if zeichen in ("€", "ct") else (0, 2)
        hinter = f" {zeichen}" if zeichen else ""
        e: dict[str, Any] = {
            "name": txt(p.get("name"), 40) or "Betrag", "alt": alt, "neu": neu, "einheit": einheit, "zeichen": zeichen,
            "je": je, "ab": p.get("ab") or None, "quelle": p.get("quelle") or "", "hinweis": p.get("hinweis") or "",
            "einnahme": bool(p.get("einnahme")),
            "neu_text": zahl_de(neu, smin, smax) + hinter, "alt_text": "" if alt is None else zahl_de(alt, smin, smax) +
            hinter, "ab_text": datum_de(p["ab"]) if p.get("ab") else "",
            "diff": None, "diff_text": "", "prozent_text": "", "jahr_text": "", "kurz": "", "farbe": "offen", "wort": "",
        }
        if alt is not None:
            diff = round(neu - alt, smax)
            e["diff"] = diff
            if diff == 0:
                e.update(farbe="grau", wort="unverändert")
            else:
                mehr = diff > 0
                e["farbe"] = "gruen" if mehr == e["einnahme"] else "rot"
                e["wort"] = ("mehr" if mehr else "weniger") if e["einnahme"] else ("teurer" if mehr else "günstiger")
                if zeichen == "%":
                    e["diff_text"] = zahl_de(diff, 0, 2, vorzeichen=True) + " Prozentpunkte"
                    e["kurz"] = zahl_de(diff, 0, 2, vorzeichen=True) + " %-Punkte"
                else:
                    e["diff_text"] = zahl_de(diff, smin, smax, vorzeichen=True) + hinter
                    e["kurz"] = e["diff_text"] + (f"/{je}" if je else "")
                    if alt > 0:
                        e["prozent_text"] = zahl_de(diff / alt * 100, 1, 1, vorzeichen=True) + " %"
                    if zeichen == "€" and _JAHR_FAKTOR.get(je, 1) > 1:
                        e["jahr_text"] = zahl_de(diff * _JAHR_FAKTOR[je], 2, 2, vorzeichen=True) + " € im Jahr"
        e["zeile"] = _vergleich_zeile(e)
        aus.append(e)
    return aus


def _vergleich_zeile(e: dict[str, Any]) -> str:
    """Eine Zeile zum Kopieren, für die Notiz in Paperless und die To-do-Liste."""
    je = f" je {e['je']}" if e.get("je") else ""
    ab = f" ab {e['ab_text']}" if e.get("ab_text") else ""
    if e.get("alt_text"):
        s = f"{e['name']}: {e['alt_text']} → {e['neu_text']}{je}{ab}"
        teile = [t for t in (e.get("diff_text"), e.get("prozent_text"), e.get("jahr_text")) if t] or [e.get("wort")]
        s += f" ({', '.join(t for t in teile if t)})" if any(teile) else ""
    else:
        s = f"{e['name']}{ab}: {e['neu_text']}{je} (vorher unbekannt)"
    if e.get("quelle"):
        s += f" – vorher: {e['quelle']}"
    if e.get("hinweis"):
        s += f" – {e['hinweis']}"
    return s


# ---------------------------------------------------------------- Aufgaben

def _norm(s: str) -> str:
    return re.sub(r"[^a-z0-9äöüß]+", " ", str(s or "").lower()).strip()


def aufgaben_zusammenfuehren(alt: list[dict[str, Any]], neu: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Neue Aufgaben einer Auswertung übernehmen; erledigte/gelöschte und eigene Änderungen gleicher Aufgaben
    bleiben erhalten."""
    alte = {_norm(a.get("text_original") or a.get("text")): a for a in alt or []}
    aus = []
    for a in neu:
        vorher = alte.get(_norm(a["text"]))
        eintrag = {
            "id": (vorher or {}).get("id") or neue_id("a"),
            "text": a["text"],
            "bis": a.get("bis"),
            "stufe": a.get("stufe") or "sollte",
            "erledigt": None,
            "geloescht": False,
        }
        if vorher:
            eintrag["erledigt"] = vorher.get("erledigt")
            eintrag["geloescht"] = bool(vorher.get("geloescht"))
            for schluessel in ("status", "notiz"):  # eigene Zustände und Notizen bleiben
                if vorher.get(schluessel):
                    eintrag[schluessel] = vorher[schluessel]
            if vorher.get("text_original"):  # in der To-do-Liste umbenannt
                eintrag["text_original"] = vorher["text_original"]
                eintrag["text"] = vorher["text"]
            if vorher.get("bis_geaendert"):
                eintrag["bis"] = vorher.get("bis")
                eintrag["bis_geaendert"] = True
        aus.append(eintrag)
    return aus


def offene_aufgaben(dok: dict[str, Any]) -> list[dict[str, Any]]:
    return [a for a in dok.get("aufgaben") or [] if not a.get("erledigt") and not a.get("geloescht")]


def handlung_gesamt(dok: dict[str, Any]) -> str:
    """muss | sollte | erledigt | nein | "" (noch nicht ausgewertet)."""
    if not dok.get("auswertung"):
        return ""
    alle = [a for a in dok.get("aufgaben") or [] if not a.get("geloescht")]
    offen = [a for a in alle if not a.get("erledigt")]
    if offen:
        return stufe_max([a.get("stufe") or "sollte" for a in offen])
    return "erledigt" if alle else "nein"


def naechste_frist(dok: dict[str, Any]) -> str | None:
    fristen = sorted(a["bis"] for a in offene_aufgaben(dok) if a.get("bis"))
    return fristen[0] if fristen else None


def tage_bis(iso: str | None, heute: date) -> int | None:
    if not iso:
        return None
    try:
        return (date.fromisoformat(str(iso)[:10]) - heute).days
    except ValueError:
        return None


# ---------------------------------------------------------------- Paperless

_DUPLIKAT = re.compile(r"duplicate of.*?#(\d+)", re.IGNORECASE | re.DOTALL)


def duplikat_id(text: Any) -> int | None:
    """Kennung des vorhandenen Dokuments aus der Fehlermeldung „… It is a duplicate of Titel (#123).“"""
    m = _DUPLIKAT.search(str(text or ""))
    return int(m.group(1)) if m else None


def ist_duplikat(text: Any) -> bool:
    return "duplicate" in str(text or "").lower()


# ---------------------------------------------------------------- Verarbeitung in Paperless (/api/tasks/)

_PAPERLESS_FERTIG = ("SUCCESS",)
_PAPERLESS_FEHLER = ("FAILURE", "REVOKED")
_PAPERLESS_LIEST = ("STARTED", "RETRY", "PROGRESS")


def verarbeitung_stand(antwort: Any) -> str:
    """Stand einer Verarbeitung: fertig | fehler | liest | wartet (in der Warteschlange) | "" (keine Antwort).
    Paperless 2 meldet den Status groß („PENDING“), Paperless 3 klein („pending“); Unbekanntes gilt als wartend."""
    if not isinstance(antwort, dict):
        return ""
    status = str(antwort.get("status") or "").strip().upper()
    if status in _PAPERLESS_FERTIG:
        return "fertig"
    if status in _PAPERLESS_FEHLER:
        return "fehler"
    if status in _PAPERLESS_LIEST:
        return "liest"
    return "wartet"


def verarbeitung_dokument(antwort: Any) -> int | None:
    """Kennung des fertigen Dokuments: Paperless 2 ``related_document`` bzw. „document id 123“ in ``result``,
    Paperless 3 ``related_document_ids`` bzw. ``result_data.document_id``."""
    if not isinstance(antwort, dict):
        return None
    kandidaten: list[Any] = []
    for schluessel in ("related_document", "related_document_ids"):
        wert = antwort.get(schluessel)
        if isinstance(wert, list):
            wert = wert[0] if wert else None
        if isinstance(wert, dict):
            wert = wert.get("id")
        kandidaten.append(wert)
    daten = antwort.get("result_data")
    if isinstance(daten, dict):
        kandidaten.append(daten.get("document_id"))
    for wert in kandidaten:
        if isinstance(wert, bool):
            continue
        s = str(wert if wert is not None else "").strip()
        if s.isdigit() and int(s) > 0:
            return int(s)
    treffer = re.search(r"document id (\d+)", str(antwort.get("result") or ""), re.IGNORECASE)
    return int(treffer.group(1)) if treffer else None


def verarbeitung_meldung(antwort: Any) -> str:
    """Meldung einer Verarbeitung (z. B. der Grund eines Fehlers) – Paperless 2 ``result``, Paperless 3
    ``result_message`` bzw. ``result_data``."""
    if not isinstance(antwort, dict):
        return ""
    for schluessel in ("result", "result_message"):
        if antwort.get(schluessel):
            return str(antwort[schluessel])
    daten = antwort.get("result_data")
    if isinstance(daten, dict):
        for schluessel in ("error", "message", "detail", "result"):
            if daten.get(schluessel):
                return str(daten[schluessel])
        return ", ".join(f"{k}: {v}" for k, v in daten.items())
    return str(daten or "")


def _dauer(sekunden: float) -> str:
    if sekunden >= 7200:
        return f"{round(sekunden / 3600)} Stunden"
    if sekunden >= 3600:
        return "einer Stunde"
    return f"{round(sekunden / 60)} Minuten"


def _zeitpunkt(iso: Any, jetzt: datetime) -> datetime | None:
    try:
        t = datetime.fromisoformat(str(iso))
    except (TypeError, ValueError):
        return None
    return t if t.tzinfo else t.replace(tzinfo=jetzt.tzinfo)


def paperless_abgelaufen(schritt: dict[str, Any], jetzt: datetime, *, ohne_nachricht_s: float, lesen_s: float,
                         schlange_s: float) -> str:
    """Fehlertext, wenn es bei Paperless zu lange nicht weitergeht, sonst "".

    Paperless arbeitet die Dateien nacheinander ab – eine Datei in der Warteschlange ist also kein Fehler. Gemessen
    wird je nach Stand: in der Warteschlange ab dem Senden, beim Lesen ab Beginn der Texterkennung und ohne jede
    Nachricht von Paperless (nicht erreichbar, Verarbeitung unbekannt) ab der letzten Meldung.
    """
    gesendet = _zeitpunkt(schritt.get("gesendet"), jetzt)
    stand = schritt.get("stand")
    nochmal = " „Erneut versuchen“ fragt noch einmal nach."
    if stand == "liest":
        beginn = _zeitpunkt(schritt.get("begonnen"), jetzt) or gesendet
        if beginn and (jetzt - beginn).total_seconds() > lesen_s:
            return f"Paperless liest die Datei seit über {_dauer(lesen_s)} – hängt die Texterkennung?{nochmal}"
    elif stand == "wartet" and gesendet and (jetzt - gesendet).total_seconds() > schlange_s:
        return (f"Die Datei wartet seit über {_dauer(schlange_s)} in Paperless, ohne gelesen zu werden – läuft "
                f"Paperless?{nochmal}")
    letzte = _zeitpunkt(schritt.get("gesehen"), jetzt) or gesendet
    if letzte and (jetzt - letzte).total_seconds() > ohne_nachricht_s:
        return f"Paperless meldet seit {_dauer(ohne_nachricht_s)} nichts zu dieser Datei – läuft Paperless?{nochmal}"
    return ""


def paperless_status_text(stand: Any, davor: int) -> str:
    """Anzeige während Paperless arbeitet: in der Warteschlange (mit eigenen Dateien davor) oder beim Lesen."""
    if stand == "wartet":
        return "Wartet in Paperless" + (f" ({davor} davor)" if davor > 0 else "")
    return STATUS_TEXT["paperless"]


def text_kuerzen(text: str, kopf: int, ende: int) -> tuple[str, bool]:
    """Langen Text auf Anfang und Ende kürzen (Fristen und Unterschriften stehen oft am Ende)."""
    text = mehrzeilig(text, 10_000_000)
    if len(text) <= kopf + ende + 200:
        return text, False
    return text[:kopf].rstrip() + "\n\n[… gekürzt …]\n\n" + text[-ende:].lstrip(), True


def notiz_text(auswertung: dict[str, Any], aufgaben: list[dict[str, Any]], stand: date) -> str:
    """Notiz für Paperless: Zusammenfassung, was zu tun ist und Eckdaten."""
    zeilen = [f"peBs Assistent – Auswertung vom {datum_de(stand.isoformat())}", "",
              auswertung.get("zusammenfassung") or ""]
    if vergleich := vergleich_anzeige(auswertung.get("vergleich")):
        zeilen += ["", "Vorher → nachher:"] + [f"• {v['zeile']}" for v in vergleich]
    h = auswertung.get("handlung") or {}
    stufe = {"muss": "Muss erledigt werden", "sollte": "Sollte erledigt werden", "nein": "Nichts zu tun"}.get(
        h.get("stufe"), "")
    if stufe:
        zeilen += ["", f"Handlung: {stufe}" + (f" – {h.get('text')}" if h.get("text") else "")]
    offen = [a for a in aufgaben if not a.get("geloescht")]
    if offen:
        zeilen += ["", "Zu tun:"]
        for a in offen:
            frist = f"bis {datum_de(a['bis'])}: " if a.get("bis") else ""
            zeilen.append(f"• {frist}{a['text']} ({a.get('stufe') or 'sollte'})")
    if auswertung.get("eckdaten"):
        zeilen += ["", "Eckdaten:"] + [f"• {e['name']}: {e['wert']}" for e in auswertung["eckdaten"]]
    if auswertung.get("hinweis"):
        zeilen += ["", f"Hinweis: {auswertung['hinweis']}"]
    return "\n".join(zeilen).strip()[:4000]


def name_finden(namen: dict[str, int], gesucht: str) -> int | None:
    """Vorhandenen Namen ohne Groß-/Kleinschreibung und Leerzeichen-Unterschiede finden."""
    ziel = _norm(gesucht)
    if not ziel:
        return None
    for name, nr in namen.items():
        if _norm(name) == ziel:
            return nr
    return None


# ---------------------------------------------------------------- Sofort-Start (Routine-Schnittstelle von Claude)

_ROUTINE_IN_ADRESSE = re.compile(r"(trig_[A-Za-z0-9]{8,64})")


def token_sauber(t: Any) -> str | None:
    """Gültig aussehender Token der Routine-Schnittstelle (sk-ant-…) oder None."""
    t = str(t or "").strip()
    return t if re.match(r"^sk-ant-[A-Za-z0-9_\-]{20,400}$", t) else None


def routine_url(x: Any) -> str | None:
    """Startadresse der geplanten Aufgabe – ganze URL oder nur die trig_…-Kennung – oder None."""
    s = str(x or "").strip()
    m = re.match(r"^(?:https://api\.anthropic\.com/v1/claude_code/routines/)?(trig_[A-Za-z0-9]{8,64})(?:/fire)?/?$",
                 s)
    if not m:
        return None
    return "https://api.anthropic.com/v1/claude_code/routines/" + m.group(1) + "/fire"


def routine_eingabe(x: Any) -> str | None:
    """Adresse aus der Eingabe: Startadresse, nur ``trig_…`` oder eine kopierte claude.ai-Adresse.
    Leer → "", ungültig → None."""
    s = str(x or "").strip()
    if not s:
        return ""
    url = routine_url(s)
    if url:
        return url
    if s.startswith("https://"):
        treffer = _ROUTINE_IN_ADRESSE.search(s)
        if treffer:
            return routine_url(treffer.group(1))
    return None


def plan_liste(x: Any) -> list[str] | None:
    """Uhrzeiten der planmäßigen Läufe aus „06:33, 19:33“ – sortiert, ohne Doppelte; ungültig → None."""
    teile = x if isinstance(x, list) else re.split(r"[\s,;]+", str(x or "").strip())
    aus = []
    for teil in teile:
        s = str(teil or "").strip()
        if not s:
            continue
        m = re.match(r"^(\d{1,2})[:.](\d{2})$", s)
        if not m or int(m.group(1)) > 23 or int(m.group(2)) > 59:
            return None
        zeit = f"{int(m.group(1)):02d}:{m.group(2)}"
        if zeit not in aus:
            aus.append(zeit)
    return sorted(aus)


def starts_stunde(starts: Any, jetzt: datetime) -> list[str]:
    """Startzeitpunkte der letzten Stunde (ISO), älteste zuerst."""
    grenze = jetzt - timedelta(hours=1)
    aus = []
    for s in starts or []:
        try:
            t = datetime.fromisoformat(str(s))
        except ValueError:
            continue
        if t.tzinfo is None:
            t = t.replace(tzinfo=jetzt.tzinfo)
        if t > grenze:
            aus.append(t.isoformat())
    return sorted(aus)


def sofort_fehlertext(antwort: dict[str, Any]) -> str:
    st = int(antwort.get("status") or 0)
    msg = txt(antwort.get("meldung"), 160)
    if st == 401:
        return "Der Token wurde abgelehnt (ungültig oder inzwischen neu erzeugt) – bitte in den Einstellungen neu eintragen."
    if st == 403:
        return "Kein Zugriff auf die geplante Aufgabe (Abo oder „Claude Code im Web“ prüfen)."
    if st == 404:
        return "Die geplante Aufgabe wurde nicht gefunden – Adresse in den Einstellungen prüfen."
    if st == 429:
        return "Zu viele Starts in kurzer Zeit – die Dokumente kommen beim nächsten planmäßigen Lauf dran."
    if st == 400:
        return "Start abgelehnt" + (f" ({msg})" if msg else "") + " – ist die geplante Aufgabe pausiert?"
    if st >= 500:
        return f"Claude ist gerade nicht erreichbar (HTTP {st}) – die Dokumente kommen beim nächsten Lauf dran."
    return "Start fehlgeschlagen" + (f": {msg}" if msg else "") + " – die Dokumente kommen beim nächsten Lauf dran."


def neuer_schluessel(laenge: int) -> tuple[str, str]:
    """Kennung und Einmalschlüssel (Base64) für die Token-Eingabe in der Karte."""
    return secrets.token_hex(8), base64.b64encode(secrets.token_bytes(laenge)).decode("ascii")


def entschluesseln(wert: Any, schluessel: Any) -> str:
    """Token aus Base64(Token XOR Einmalschlüssel); "" bei allem, was nicht passt."""
    try:
        geheim = base64.b64decode(str(wert or ""), validate=True)
        block = base64.b64decode(str(schluessel or ""), validate=True)
    except (ValueError, TypeError):
        return ""
    if not geheim or len(geheim) > len(block):
        return ""
    try:
        return bytes(a ^ b for a, b in zip(geheim, block, strict=False)).decode("ascii")
    except UnicodeDecodeError:
        return ""


# ---------------------------------------------------------------- Start-Bitten anderer peBs-Integrationen

_QUELLE = re.compile(r"^pebs_[a-z0-9_]{2,40}$")
_FREMD_ID = re.compile(r"^[a-z][a-z0-9]{4,24}$")


def quelle_sauber(wert: Any) -> str | None:
    """Domain der bittenden Integration („pebs_versicherungen“) oder None."""
    s = str(wert or "").strip().lower()
    return s if _QUELLE.match(s) and s != "pebs_assistent" else None


def fremd_ids(wert: Any, maximal: int = 12) -> list[str]:
    """Kennungen der Rückfragen einer anderen Integration (nur für die Startzeile, ohne Bedeutung hier)."""
    teile = wert if isinstance(wert, list) else re.split(r"[\s,;]+", str(wert or ""))
    aus: list[str] = []
    for t in teile:
        t = str(t or "").strip().lower()
        if _FREMD_ID.match(t) and t not in aus:
            aus.append(t)
    return aus[:maximal]


def fremd_zeile(quelle: str, ids: list[str]) -> str:
    """Zeile für den Start der Aufgabe, z. B. „versicherungen-auftraege ids=v1a2b3c4d5“."""
    kurz = quelle.removeprefix("pebs_").replace("_", "-")
    return f"{kurz}-auftraege" + (" ids=" + ",".join(ids) if ids else "")


# ---------------------------------------------------------------- Aufgaben-Zustände

AUFGABE_STATUS = ("offen", "zu_pruefen", "zu_klaeren", "wartet", "erledigt")
AUFGABE_STATUS_TEXT = {"offen": "offen", "zu_pruefen": "zu prüfen", "zu_klaeren": "zu klären",
                       "wartet": "wartet auf Antwort", "erledigt": "erledigt"}
_STATUS_ALIAS = {"wartet_auf_antwort": "wartet", "warten": "wartet", "klaeren": "zu_klaeren",
                 "pruefen": "zu_pruefen", "done": "erledigt", "open": "offen"}


def status_sauber(wert: Any) -> str | None:
    """Aufgaben-Zustand aus „zu prüfen“, „zu_pruefen“, „Erledigt“ …; None bei Unbekanntem."""
    s = str(wert or "").strip().lower().replace("ü", "ue").replace("ä", "ae").replace("ö", "oe")
    s = re.sub(r"[\s\-]+", "_", s)
    s = _STATUS_ALIAS.get(s, s)
    return s if s in AUFGABE_STATUS else None


def aufgabe_status(aufgabe: dict[str, Any]) -> str:
    """Zustand einer Aufgabe; „erledigt“ ergibt sich aus dem Zeitpunkt des Abhakens."""
    if aufgabe.get("erledigt"):
        return "erledigt"
    status = status_sauber(aufgabe.get("status"))
    return status if status and status != "erledigt" else "offen"


# ---------------------------------------------------------------- Rückfragen an Claude

AUFTRAG_WANN = ("sofort", "stunden", "mittag", "abend", "morgen", "lauf")


def naechster_lauf(plan: Any, jetzt: datetime) -> datetime | None:
    """Nächster geplanter Lauf aus den Uhrzeiten („06:33, 19:33“) in der Zeitzone von jetzt."""
    zeiten = plan_liste(plan) or []
    for tage in (0, 1):
        tag = jetzt.date() + timedelta(days=tage)
        for zeit in zeiten:
            stunde, minute = (int(x) for x in zeit.split(":"))
            t = datetime(tag.year, tag.month, tag.day, stunde, minute, tzinfo=jetzt.tzinfo)
            if t > jetzt:
                return t
    return None


def auftrag_faellig(wann: Any, stunden: Any, jetzt: datetime, uhrzeiten: dict[str, str]
                    ) -> tuple[str, datetime | None, str]:
    """Zeitpunkt einer Rückfrage: (wann, fällig ab, Fehler). sofort → jetzt; stunden → in n Stunden (1–48);
    mittag/abend → heute zur eingestellten Uhrzeit (Fehler, wenn vorbei); morgen → der nächste Morgen;
    lauf → None (mit dem nächsten Lauf der Aufgabe, ohne eigenen Start)."""
    w = str(wann or "sofort").strip().lower()
    if w not in AUFTRAG_WANN:
        return w, None, f"Unbekannter Zeitpunkt „{w}“."
    if w == "sofort":
        return w, jetzt, ""
    if w == "lauf":
        return w, None, ""
    if w == "stunden":
        try:
            n = float(str(stunden).replace(",", "."))
        except (TypeError, ValueError):
            n = 0.0
        if not 0 < n <= 48:
            return w, None, "Bitte 1 bis 48 Stunden angeben."
        return w, jetzt + timedelta(hours=n), ""
    stunde, minute = (int(x) for x in uhrzeiten[w].split(":"))
    tag = jetzt.date()
    t = datetime(tag.year, tag.month, tag.day, stunde, minute, tzinfo=jetzt.tzinfo)
    if w == "morgen":
        return w, t if t > jetzt else t + timedelta(days=1), ""
    if t <= jetzt:
        return w, None, f"Heute {'Mittag' if w == 'mittag' else 'Abend'} ist schon vorbei – bitte einen anderen " \
                        "Zeitpunkt wählen."
    return w, t, ""


def auftrag_antwort_pruefen(roh: Any, aufgaben: dict[str, str]) -> tuple[dict[str, Any], list[str]]:
    """Antwort der Claude-Aufgabe auf eine Rückfrage prüfen. aufgaben: Kennung → Text der Aufgaben des Dokuments."""
    roh = roh if isinstance(roh, dict) else {}
    fehler: list[str] = []
    antwort = maskieren(mehrzeilig(roh.get("antwort"), 4000))
    if not antwort:
        fehler.append("antwort fehlt.")
    vorschlaege: list[dict[str, Any]] = []
    for v in (roh.get("vorschlaege") if isinstance(roh.get("vorschlaege"), list) else [])[:5]:
        if not isinstance(v, dict):
            continue
        aufgabe = str(v.get("aufgabe") or "").strip()
        status = status_sauber(v.get("status"))
        if aufgabe not in aufgaben:
            fehler.append(f"vorschlaege: unbekannte Aufgabe „{aufgabe}“ – nur Kennungen aus dokument.aufgaben nehmen.")
            continue
        if status is None:
            fehler.append(f"vorschlaege: unbekannter status „{v.get('status')}“ – erledigt, zu_pruefen, zu_klaeren, "
                          "wartet oder offen.")
            continue
        vorschlaege.append({"aufgabe": aufgabe, "aufgabe_text": aufgaben[aufgabe], "status": status,
                            "notiz": maskieren(txt(v.get("notiz"), 300)), "uebernommen": None})
    quellen: list[dict[str, Any]] = []
    for q in (roh.get("quellen") if isinstance(roh.get("quellen"), list) else [])[:10]:
        if not isinstance(q, dict):
            continue
        try:
            nr = int(q.get("paperless_id"))
        except (TypeError, ValueError):
            continue
        if nr > 0:
            quellen.append({"paperless_id": nr, "titel": txt(q.get("titel"), 120)})
    return {"antwort": antwort, "vorschlaege": vorschlaege, "quellen": quellen}, fehler


# ---------------------------------------------------------------- Suche in Paperless (für Rückfragen)

_SUCH_WOERTER = {"and", "or", "not", "und", "oder", "to"}
_ZUSAMMENGESETZT = re.compile(r"\w+(?:[-/.,]\w+)+")


def paperless_suchtext(text: Any) -> str:
    """Suchtext für Paperless: Wörter mit Bindestrich, Schrägstrich, Punkt oder Komma („4711-0815“, „4711/2026“,
    „123,45“) kommen in Anführungszeichen. Paperless zerlegt sie sonst in ihre Teile und findet auch Dokumente, in
    denen nur ein Teil vorkommt."""
    teile = re.findall(r'"[^"]*"?|\S+', str(text or "").strip())
    return " ".join(f'"{t}"' if not t.startswith('"') and _ZUSAMMENGESETZT.fullmatch(t) else t for t in teile)


def suchbegriffe(text: Any) -> list[str]:
    """Wörter und „Phrasen“ einer Volltextsuche ohne Operatoren und Feldnamen – für die Textauszüge."""
    s = str(text or "")
    begriffe = [p.strip() for p in re.findall(r'"([^"]+)"', s) if p.strip()]
    for wort in re.split(r"\s+", re.sub(r'"[^"]*"', " ", s)):
        wort = wort.split(":", 1)[-1].strip("()[]{}*?~^+!,;'")
        if len(wort) >= 3 and wort.lower() not in _SUCH_WOERTER and wort not in begriffe:
            begriffe.append(wort)
    return begriffe[:10]


def auszuege(inhalt: Any, begriffe: list[str], *, breite: int = 160, maximal: int = 6) -> list[str]:
    """Textstellen rund um die Suchbegriffe; IBAN und lange Nummern sind vorher unkenntlich gemacht.
    Findet sich ein Begriff nicht wörtlich, zählen seine Teile („4711-0815“ → „4711“, „0815“)."""
    text = maskieren(mehrzeilig(inhalt, 10_000_000))
    if not text:
        return []
    klein = text.lower()
    stellen: list[tuple[int, int]] = []
    for begriff in begriffe:
        teile = [t for t in re.split(r"[^0-9A-Za-zÄÖÜäöüß,.]+", begriff) if len(t) >= 3 and t != begriff]
        for kandidat in [begriff, *teile]:
            k, start, gefunden = kandidat.lower(), 0, False
            while len(stellen) < 60 and (pos := klein.find(k, start)) >= 0:
                stellen.append((max(0, pos - breite), min(len(text), pos + len(k) + breite)))
                start, gefunden = pos + len(k), True
            if gefunden:
                break
    if not stellen:
        return [text[:2 * breite].rstrip() + (" …" if len(text) > 2 * breite else "")]
    zusammen: list[list[int]] = []
    for a, b in sorted(stellen):
        if zusammen and a <= zusammen[-1][1]:
            zusammen[-1][1] = max(zusammen[-1][1], b)
        else:
            zusammen.append([a, b])
    ergebnis: list[str] = []
    for a, b in zusammen:
        stelle = ("… " if a > 0 else "") + text[a:b].strip() + (" …" if b < len(text) else "")
        if stelle not in ergebnis:  # gleiche Textstelle auf mehreren Seiten nur einmal
            ergebnis.append(stelle)
        if len(ergebnis) >= maximal:
            break
    return ergebnis


def zeit_text(t: datetime | None, jetzt: datetime) -> str:
    """„heute 19:33“, „morgen 07:00“ oder „09.12. 07:00“."""
    if t is None:
        return ""
    t = t.astimezone(jetzt.tzinfo) if t.tzinfo and jetzt.tzinfo else t
    tage = (t.date() - jetzt.date()).days
    tag = "heute" if tage == 0 else "morgen" if tage == 1 else f"{t:%d.%m.}"
    return f"{tag} {t:%H:%M}"


# ---------------------------------------------------------------- Zahlungsabgleich mit peBs Kontoauszüge

_ZAHLUNGS_AUFGABE = re.compile(r"überweis|ueberweis|bezahl|begleich|\bzahlen\b|\bzahlung\b|lastschrift", re.IGNORECASE)
_BETRAG_NAME = re.compile(r"betrag|summe|zu zahlen|forderung", re.IGNORECASE)
_REFERENZ_NAME = re.compile(r"rechnung|kunden|vertrag|versicherung|police|aktenzeichen|mandat|referenz|beleg|"
                            r"buchungszeichen|bestell|vorgang|verwendungszweck", re.IGNORECASE)
_EMPFAENGER_NAME = re.compile(r"im auftrag|empfänger|gläubiger|zahlungsempfänger", re.IGNORECASE)
_EMPFAENGER_STOPP = {"gmbh", "mbh", "co", "kg", "ag", "ev", "und", "der", "die", "das", "fuer", "für", "von",
                     "deutschland", "germany", "service", "services", "versicherung", "versicherungen", "bank",
                     "praxis", "zahnarztpraxis", "dr", "med", "gesellschaft", "stadt", "gemeinde", "zahnarzt"}
_ZAHL_MUSTER = (r"\d{1,3}(?:[.\s']\d{3})+,\d{2}(?!\d)|\d+,\d{2}(?!\d)", r"(?<![\d.,])\d+\.\d{2}(?!\d)",
                r"\d{1,3}(?:\.\d{3})+(?![\d,])|\d+")


def betrag_zahl(wert: Any) -> float | None:
    """Betrag ohne Vorzeichen aus „30,00 €“, „1.234,56 EUR“, „30.00“ oder einer Zahl; None, wenn keiner da ist."""
    if isinstance(wert, bool):
        return None
    if isinstance(wert, (int, float)):
        return round(abs(float(wert)), 2) or None
    s = str(wert or "")
    for muster in _ZAHL_MUSTER:
        if m := re.search(muster, s):
            roh = re.sub(r"[\s']", "", m.group(0))
            roh = roh.replace(".", "").replace(",", ".") if "," in roh else (
                roh if re.fullmatch(r"\d+\.\d{2}", roh) else roh.replace(".", ""))
            try:
                return round(float(roh), 2) or None
            except ValueError:
                return None
    return None


def zahlungs_aufgabe(text: Any) -> bool:
    """Geht es in der Aufgabe ums Bezahlen (überweisen, begleichen, prüfen ob bezahlt …)?"""
    return bool(_ZAHLUNGS_AUFGABE.search(str(text or "")))


def _kompakt(s: Any) -> str:
    return re.sub(r"[^0-9a-zäöüß]", "", str(s or "").lower())


def _woerter(s: Any) -> set[str]:
    return {w for w in re.split(r"[^0-9a-zäöüß]+", str(s or "").lower()) if w}


def zahlung_aus_dokument(dok: dict[str, Any]) -> dict[str, Any] | None:
    """Was zu einer offenen Zahlung gehört: Betrag, Empfänger, Referenzen (Rechnungs-, Kunden-, Vertragsnummer …),
    Datum und die Kennungen der Zahlungsaufgaben. Aus der Auswertung (zahlung), sonst aus Eckdaten und Aufgabentext;
    None, wenn es keine offene Zahlungsaufgabe oder keinen Betrag gibt."""
    aus = dok.get("auswertung") or {}
    offen = [a for a in dok.get("aufgaben") or [] if not a.get("erledigt") and not a.get("geloescht")
             and zahlungs_aufgabe(a.get("text"))]
    if not offen:
        return None
    z = aus.get("zahlung") if isinstance(aus.get("zahlung"), dict) else {}
    eckdaten = [e for e in aus.get("eckdaten") or [] if isinstance(e, dict)]
    betrag = betrag_zahl(z.get("betrag"))
    for e in eckdaten:
        if not betrag and _BETRAG_NAME.search(str(e.get("name") or "")):
            betrag = betrag_zahl(e.get("wert"))
    for a in offen:
        if not betrag and (m := re.search(r"(\d[\d.\s]*(?:,\d{2})?)\s*(?:€|EUR\b|Euro\b)", str(a.get("text") or ""))):
            betrag = betrag_zahl(m.group(1))
    if not betrag:
        return None
    referenzen: list[str] = []
    kandidaten = [z.get("referenz")] + [e.get("wert") for e in eckdaten if _REFERENZ_NAME.search(str(e.get("name")
                                                                                                          or ""))]
    kandidaten += [t for a in offen for t in re.findall(r"[A-Za-z0-9][A-Za-z0-9\-/]{3,}[0-9]", str(a.get("text")))]
    for wert in kandidaten:
        k = _kompakt(wert)
        if len(k) >= 4 and sum(c.isdigit() for c in k) >= 4 and not re.fullmatch(r"(19|20)\d\d", k) \
                and k not in referenzen:
            referenzen.append(k)
    empfaenger = [txt(x, 100) for x in [z.get("empfaenger"), aus.get("absender")] +
                  [e.get("wert") for e in eckdaten if _EMPFAENGER_NAME.search(str(e.get("name") or ""))] if txt(x)]
    return {"betrag": betrag, "empfaenger": empfaenger, "referenzen": referenzen[:8],
            "datum": aus.get("datum") or str(dok.get("hochgeladen") or "")[:10], "aufgaben": [a["id"] for a in offen]}


def buchung_bewerten(zahlung: dict[str, Any], buchung: dict[str, Any]) -> tuple[int, str]:
    """Wie gut eine Abbuchung mit passendem Betrag zur Zahlung passt: Referenz im Verwendungszweck 3 Punkte,
    Empfänger in Gegenpartei oder Verwendungszweck 2 Punkte."""
    text = f"{buchung.get('gegenpartei') or ''} {buchung.get('zweck') or ''}"
    kompakt, woerter = _kompakt(text), _woerter(text)
    punkte, gruende = 0, []
    if any(ref in kompakt for ref in zahlung.get("referenzen") or []):
        punkte += 3
        gruende.append("Nummer im Verwendungszweck")
    for name in zahlung.get("empfaenger") or []:
        teile = [w for w in _woerter(name) if len(w) >= 3 and w not in _EMPFAENGER_STOPP]
        if teile and any(t in woerter for t in teile):
            punkte += 2
            gruende.append("Empfänger passt")
            break
    return punkte, " und ".join(gruende)


def zahlung_waehlen(zahlung: dict[str, Any], buchungen: list[dict[str, Any]], vergeben: set[str]
                    ) -> tuple[dict[str, Any] | None, str, str]:
    """Die passende Abbuchung – nur wenn sie eindeutig ist: (Buchung, Grund, "") oder (None, "", keine | unsicher |
    mehrdeutig). Betrag auf den Cent, frühestens zehn Tage vor dem Datum des Dokuments, keine Umbuchung, nicht schon
    einem anderen Dokument zugeordnet; dazu Nummer oder Empfänger im Text – und keine zweite Abbuchung, die genauso
    gut passt."""
    try:
        frueheste = (date.fromisoformat(str(zahlung.get("datum"))[:10]) - timedelta(days=10)).isoformat()
    except ValueError:
        frueheste = ""
    kandidaten = []
    for b in buchungen:
        try:
            wert = float(b.get("betrag") or 0)
        except (TypeError, ValueError):
            continue
        if wert >= 0 or abs(abs(wert) - zahlung["betrag"]) > 0.005 or b.get("umbuchung"):
            continue
        if str(b.get("id")) in vergeben or (frueheste and str(b.get("datum") or "") < frueheste):
            continue
        punkte, grund = buchung_bewerten(zahlung, b)
        kandidaten.append((punkte, b, grund))
    if not kandidaten:
        return None, "", "keine"
    kandidaten.sort(key=lambda k: (-k[0], str(k[1].get("datum") or "")))
    beste = kandidaten[0]
    gleich = [k for k in kandidaten if k[0] == beste[0]]
    if len(gleich) > 1 and beste[0] > 0:
        return None, "", "mehrdeutig"
    if beste[0] >= 2:  # Nummer oder Empfänger passt – und keine andere Abbuchung passt genauso gut
        return beste[1], beste[2], ""
    return None, "", "unsicher"


# ---------------------------------------------------------------- Posteingang: Import-Ordner und Weitergabe

# Systemdateien, halbe Übertragungen und der Ordner „_Originale“ (Fotos zusammengefügter Unterordner)
_IGNORIEREN = re.compile(
    r"^[.#@~]|^_originale$|^(?:thumbs\.db|desktop\.ini)$|\.(?:tmp|temp|part|partial|crdownload|download|swp)$",
    re.IGNORECASE)


def ignorieren(name: Any) -> bool:
    """Einträge im Import-Ordner, die nie importiert werden."""
    n = str(name or "").strip()
    return not n or bool(_IGNORIEREN.search(n))


def webdav_zeit(wert: Any) -> datetime | None:
    """„Mon, 07 Dec 2026 17:05:01 GMT“ (getlastmodified) → datetime mit Zeitzone; None, wenn unlesbar."""
    try:
        t = parsedate_to_datetime(str(wert or "").strip())
    except (TypeError, ValueError, IndexError):
        return None
    if t is None:
        return None
    return t if t.tzinfo else t.replace(tzinfo=timezone.utc)


def natuerlich(name: Any) -> list[Any]:
    """Sortierschlüssel für Dateinamen: „Seite 2“ vor „Seite 10“."""
    return [int(t) if t.isdigit() else t.lower() for t in re.split(r"(\d+)", str(name or ""))]


# Wie in peBs Kontoauszüge: Name des Exports von Finanzguru PLUS („JJJJMMTT-Export-Alle_Buchungen.xlsx“)
FINANZGURU_DATEI = re.compile(r"export[-_ ]?alle[-_ ]?buchungen[^/]*\.xlsx$|finanzguru[^/]*\.xlsx$", re.IGNORECASE)
_FINANZGURU_SPALTEN = (b"analyse-hauptkategorie", b"buchungstag")


def _nur_name(name: Any) -> str:
    return str(name or "").replace("\\", "/").rsplit("/", 1)[-1]


def finanzguru_erkennen(name: Any, inhalt: bytes | None = None) -> bool:
    """Finanzguru-Export – am Dateinamen (wie peBs Kontoauszüge) oder an den Spaltenüberschriften der Excel-Datei."""
    n = _nur_name(name)
    if endung(n) != ".xlsx":
        return False
    if FINANZGURU_DATEI.search(n):
        return True
    if not inhalt:
        return False
    try:
        with zipfile.ZipFile(io.BytesIO(inhalt)) as zf:
            namen = zf.namelist()
            teile = [t for t in ("xl/sharedStrings.xml",) if t in namen]
            teile += sorted(t for t in namen if t.startswith("xl/worksheets/sheet"))[:1]
            for teil in teile:
                with zf.open(teil) as datei:
                    kopf = datei.read(512 * 1024).lower()
                if all(s in kopf for s in _FINANZGURU_SPALTEN):
                    return True
    except (zipfile.BadZipFile, OSError, KeyError, RuntimeError, ValueError, EOFError):
        return False
    return False


def finanzguru_dateiname(name: Any, heute: date) -> str:
    """Name im Ordner von peBs Kontoauszüge – so, dass die Integration die Datei als Export erkennt."""
    n = dateiname_sauber(_nur_name(name), ".xlsx")
    return n if FINANZGURU_DATEI.search(n) else f"{heute:%Y%m%d}-Export-Alle_Buchungen.xlsx"


def finanzguru_titel(name: Any) -> str:
    """„Finanzguru-Export 07.12.2026“ – das Datum stammt aus dem Dateinamen (sonst ohne Datum)."""
    m = re.match(r"(\d{4})(\d{2})(\d{2})", _nur_name(name))
    if m:
        try:
            return f"Finanzguru-Export {date(int(m[1]), int(m[2]), int(m[3])):%d.%m.%Y}"
        except ValueError:
            pass
    return "Finanzguru-Export"


_TANKBELEG_TITEL = re.compile(r"^\s*tankbeleg(?=\s|$)", re.IGNORECASE)


def paperless_titel(titel: Any) -> str:
    """Titel für Paperless. „Tankbeleg …“ wird zu „Tankquittung …“: Das Fahrtenbuch hält Titel, die mit
    „Tankbeleg “ beginnen, für seine eigenen Uploads und würde den Beleg sonst übergehen."""
    t = str(titel or "")
    return _TANKBELEG_TITEL.sub("Tankquittung", t, count=1)


_ZIEL_ALIAS = {"strom": "strom_wasser", "wasser": "strom_wasser", "strom_und_wasser": "strom_wasser",
               "kk": "krankenkasse", "krankenkassenleistungen": "krankenkasse", "versicherung": "versicherungen",
               "versicherungen_vertraege": "versicherungen", "tanken": "fahrtenbuch"}


def ziele_pruefen(roh: Any, erlaubt: tuple[str, ...] | list[str]) -> tuple[list[str], list[str]]:
    """„ziel“ einer Auswertung: bekannte Schlüssel (höchstens zwei) und Hinweise zu unbekannten Werten."""
    werte = roh if isinstance(roh, list) else ([roh] if roh else [])
    ziele: list[str] = []
    hinweise: list[str] = []
    for w in werte:
        s = re.sub(r"[^a-z0-9]+", "_", str(w or "").strip().lower().replace("ä", "ae")).strip("_")
        s = _ZIEL_ALIAS.get(s, s)
        if not s:
            continue
        if s not in erlaubt:
            hinweise.append(f"Ziel „{txt(w, 30)}“ ist unbekannt – weggelassen.")
            continue
        if s not in ziele:
            ziele.append(s)
    if len(ziele) > 2:
        hinweise.append("Höchstens zwei Ziele – die übrigen wurden weggelassen.")
        ziele = ziele[:2]
    return ziele, hinweise


_RATEN = (
    ("fahrtenbuch", re.compile(r"tank(?:beleg|quittung|rechnung|stelle)|kraftstoff", re.IGNORECASE)),
    ("krankenkasse", re.compile(r"leistungs(?:auskunft|übersicht|uebersicht)|patientenquittung|krankmeldung|"
                                r"arbeitsunfähigkeit|medikationsliste", re.IGNORECASE)),
    ("versicherungen", re.compile(r"versicherungsschein|police|nachtrag|beitrags(?:anpassung|rechnung|mitteilung)|"
                                  r"bauspar|freistellungsauftrag|depotauszug|jahressteuerbescheinigung",
                                  re.IGNORECASE)),
    ("strom_wasser", re.compile(r"strom|(?<![a-zäöüß])gas(?![a-zäöüß])|wasser|abschlag|grundsteuer|"
                                r"lieferantenwechsel|zählerstand|rundfunkbeitrag", re.IGNORECASE)),
)


def ziele_raten(art: Any, titel: Any, dokumenttyp: Any = "") -> list[str]:
    """Nur für Auswertungen ohne „ziel“ (ältere Anweisung der Aufgabe): aus Art, Titel und Dokumenttyp."""
    text = " ".join(str(x or "") for x in (art, titel, dokumenttyp))
    return [z for z, muster in _RATEN if muster.search(text)][:2]


def fahrtenbuch_aktion(aktion: Any) -> tuple[str, str]:
    """Ergebnis des Fahrtenbuchs zu einem Beleg (Dienst tankbelege_suchen) → (Zustand, Text).

    Zustand: „ok“ (übernommen), „hinweis“ (erkannt, aber nichts übernommen), „nein“ (kein Tankbeleg bzw. schon
    geprüft) oder „“ (unklar – später noch einmal fragen)."""
    a = txt(aktion, 200)
    if a.startswith("als Tankung vorgeschlagen"):
        return "ok", ("Tankbeleg erkannt – das Fahrtenbuch schlägt die Tankung vor. Eintragen (meist nur der "
                      "km-Stand) hier unter „Zu tun“ › „Zu entscheiden“.")
    if a.startswith("an die Tankung vom") and "gehängt" in a:
        return "ok", f"Tankbeleg erkannt – im Fahrtenbuch {a}."
    if a.startswith("schon im Fahrtenbuch"):
        return "ok", "Der Tankbeleg ist schon im Fahrtenbuch."
    if "hat schon einen Beleg" in a:
        return "hinweis", f"Tankbeleg erkannt – die {a}; nichts übernommen."
    if a in ("kein Tankbeleg", "schon geprüft", "selbst hochgeladen"):
        return "nein", a
    return "", a


MAX_HERKUNFT_LAENGE = 300
_PFAD = re.compile(r"/[^/\\\s<>\"'`][^\\\s<>\"'`]*")


def herkunft_pruefen(pfad: Any, text: Any) -> dict[str, str] | None:
    """Woher ein Upload kam (Seite in Home Assistant und Name dafür) – für den Link zurück. Nur Pfade dieser
    Home-Assistant-Seite („/dashboard-x/y…“), keine fremden Adressen."""
    p = str(pfad or "").strip()[:MAX_HERKUNFT_LAENGE]
    if not p or not _PFAD.fullmatch(p):
        return None
    return {"pfad": p, "text": txt(text, 120) or "vorherige Seite"}

