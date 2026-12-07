"""Reine Logik ohne Home Assistant (testbar mit ``python -m pytest tests``).

Prüfen und Bereinigen der Auswertung, die die geplante Claude-Aufgabe zurückschreibt, Datei- und Ordnernamen für
Synology Drive, Aufgaben (zu tun), Notiz für Paperless, Erkennen von Duplikaten in Paperless und die Hilfen für den
Sofort-Start der Aufgabe (Token, Adresse, Einmalschlüssel).
"""

from __future__ import annotations

import base64
from datetime import date, datetime, timedelta
import os
import re
import secrets
from typing import Any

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
    roh: Any, *, heute: date, endung_datei: str, einsortieren: str, import_rel: str = ""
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

    sicherheit = str(roh.get("sicherheit") or "").strip().lower()
    aus = {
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
        "sicherheit": sicherheit if sicherheit in SICHERHEIT else "mittel",
        "hinweis": maskieren(txt(roh.get("hinweis"), 500)),
    }
    return aus, fehler, hinweise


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
