"""Termine im Kalender für Rückfragen (ab 1.60.0) – reine Logik ohne Home Assistant.

Fragt der Nutzer in einer Rückfrage nach einem Termin („Prüf im Kalender …“, „Verschieb den Termin …“), sucht die
Claude-Aufgabe mit ``offene_auftraege {"termine": {…}}`` in seinen Google-Kalendern und gibt Änderungen mit
``auftrag_speichern`` im Feld ``termine`` zurück. Eintragen tut die Integration (``termine.py``) – geprüft, ohne
Benachrichtigung an andere und mit „Rückgängig“ in der Karte. Hier: den Wunsch in der Frage erkennen, Suche und
Änderungen prüfen, Zeiten rechnen und Termine für Claude und die Karte aufbereiten.
"""

from __future__ import annotations

from datetime import date, datetime, timedelta, tzinfo
import re
from typing import Any

from .logik import datum_sauber, maskieren, txt

TERMINE_JE_SUCHE = 40  # höchstens so viele Termine in einer Antwort an Claude
AENDERUNGEN_JE_ANTWORT = 3
SUCHE_VOR_TAGE = 7  # ohne „von“: ab heute − 7 Tage
SUCHE_NACH_TAGE = 365  # ohne „bis“: bis in einem Jahr
SUCHE_HOECHSTENS_TAGE = 800
ZIEL_FRUEHESTENS_TAGE = 30  # neuer Beginn frühestens heute − 30 Tage …
ZIEL_SPAETESTENS_TAGE = 1100  # … und spätestens in drei Jahren
DAUER_HOECHSTENS = timedelta(days=14)
BESCHREIBUNG_ZEICHEN = 240
WOCHENTAGE = ("Mo", "Di", "Mi", "Do", "Fr", "Sa", "So")
ZUGRIFF_SCHREIBEN = ("owner", "writer")

TERMINE_ANLEITUNG = (
    "Termine im Kalender – nur, wenn die Rückfrage nach einem Termin fragt oder ihn ändern lassen will: "
    "1. Suchen: pebs_assistent.offene_auftraege {\"termine\": {\"text\": \"Zahnarzt\", \"von\": \"2027-02-01\", "
    "\"bis\": \"2027-02-28\"}} → termine[] mit kalender, termin, titel, zeit, start, ende, ganztags, ort, "
    "beschreibung, aendern, grund – aus den Kalendern in termine_kalender (holt keine Rückfragen ab). text: Wörter "
    "aus Titel, Ort oder Beschreibung (leer = alle Termine im Zeitraum); ohne von/bis: heute − 7 Tage bis in einem "
    "Jahr. Am besten erst die Tage aus dem Dokument absuchen (alter und neuer Termin, ohne text), dann mit Namen; "
    "höchstens etwa 6 Suchen je Rückfrage. "
    "2. Ändern nur, wenn die Frage es ausdrücklich verlangt (z. B. „verschieb den Termin“) und der Termin eindeutig "
    "ist: auftrag_speichern zusätzlich mit \"termine\": [{\"kalender\": \"calendar.…\", \"termin\": \"<termin>\", "
    "\"start\": \"2027-02-23T16:30\", \"ende\": \"2027-02-23T17:30\", \"aufgabe\": \"<id>\"}] – höchstens 3. "
    "kalender und termin genau aus der Suche; ende weglassen = Dauer bleibt; ganztägig: start und ende als "
    "JJJJ-MM-TT (ende = letzter Tag). aufgabe (optional): Kennung aus dokument.aufgaben, die damit erledigt ist – "
    "die Integration hakt sie ab. Steht der Termin schon richtig, ihn trotzdem mit seinen Zeiten senden: dann ändert "
    "sich nichts, und die Aufgabe wird abgehakt. Nur Termine mit aendern = true; sonst in der antwort sagen, warum "
    "nicht (grund) und was selbst zu tun ist. Keine Termine anlegen oder löschen, niemanden einladen, nichts anderes "
    "am Termin ändern. "
    "3. Die Integration prüft und trägt ein (ohne Nachricht an andere). Antwortet sie mit ok=false, die genannten "
    "Fehler beheben und einmal neu senden. In der antwort nennen, was geändert wurde (Titel, Kalender, vorher → "
    "nachher) – rückgängig machen geht in der Karte. Findest du keinen passenden Termin, nichts ändern und sagen, "
    "wonach du gesucht hast."
)

# Wunsch in der Frage: ein Verb zum Ändern und ein Wort für den Termin („verschieb den Termin“, „Kalender ändern“)
_TUN = re.compile(
    r"\b(?:verschieb(?:e|en|st)?|verleg(?:e|en)?|umleg(?:en)?|umtrag(?:en)?|änder(?:e|n)|aender(?:e|n)|"
    r"korrigier(?:e|en)?|anpass(?:en)?|trag\w*\b[^.!?]{0,40}\bum|leg\w*\b[^.!?]{0,40}\bum|"
    r"stell\w*\b[^.!?]{0,40}\bum|pass\w*\b[^.!?]{0,40}\ban)\b",
    re.IGNORECASE,
)
_WAS = re.compile(r"\b(?:termin|kalender|eintrag|datum|uhrzeit)", re.IGNORECASE)
_KALENDER_ENTITAET = re.compile(r"calendar\.[a-z0-9_]+")
_TERMIN_KENNUNG = re.compile(r"[A-Za-z0-9_@.\-]{1,1024}")
_HTML = re.compile(r"<[^>]+>")
_LINK = re.compile(r"(?:https?://|www\.)\S+", re.IGNORECASE)
_CODE = re.compile(r"\b(zugriffs?code|zugangscode|kenncode|meeting-?id|passwort|kennwort|pin|tan|code)\s*[:=]\s*\S+",
                   re.IGNORECASE)


def wunsch_erkannt(frage: Any) -> bool:
    """Bittet die Frage darum, einen Termin zu ändern? Nur dann trägt die Integration Änderungen ein."""
    s = str(frage or "")
    return bool(_TUN.search(s) and _WAS.search(s))


# ---------------------------------------------------------------- Zeiten

def zeit_lesen(wert: Any) -> tuple[date | datetime | None, str]:
    """„JJJJ-MM-TT“ → date (ganztägig); „JJJJ-MM-TTTHH:MM“ (auch mit Leerzeichen, Sekunden oder Zeitzone) → datetime
    (ohne Zeitzone = Ortszeit). Zweiter Wert: Fehlertext."""
    s = str(wert or "").strip()
    if not s:
        return None, "fehlt"
    if re.fullmatch(r"\d{4}-\d{2}-\d{2}", s):
        try:
            return date.fromisoformat(s), ""
        except ValueError:
            return None, f"„{s}“ ist kein Datum"
    if re.fullmatch(r"\d{4}-\d{2}-\d{2}[T ]\d{1,2}:\d{2}(?::\d{2}(?:\.\d+)?)?(?:Z|[+-]\d{2}:?\d{2})?", s):
        try:
            return datetime.fromisoformat(s.replace(" ", "T", 1).replace("Z", "+00:00")), ""
        except ValueError:
            pass
    return None, f"„{s}“ – JJJJ-MM-TTTHH:MM oder (ganztägig) JJJJ-MM-TT"


def ortszeit(wert: datetime, tz: tzinfo) -> datetime:
    """Zeitpunkt in der Zeitzone von Home Assistant; ohne Zeitzone gilt er als Ortszeit."""
    return wert.astimezone(tz) if wert.tzinfo else wert.replace(tzinfo=tz)


def _tag(wert: date | datetime, tz: tzinfo) -> date:
    return ortszeit(wert, tz).date() if isinstance(wert, datetime) else wert


def zeiten_text(start: date | datetime, ende: date | datetime, tz: tzinfo) -> str:
    """„Di 23.02.2027, 16:30–17:30“, über Mitternacht „Di 23.02.2027, 22:00 – Mi 24.02.2027, 01:00“; ganztägig
    (Ende ausschließlich, wie bei Google) „Di 23.02.2027 (ganztägig)“ bzw. „Di 23.02.–Do 25.02.2027 (ganztägig)“."""
    if isinstance(start, datetime) and isinstance(ende, datetime):
        s, e = ortszeit(start, tz), ortszeit(ende, tz)
        tag = f"{WOCHENTAGE[s.weekday()]} {s:%d.%m.%Y}"
        if s.date() == e.date():
            return f"{tag}, {s:%H:%M}–{e:%H:%M}"
        return f"{tag}, {s:%H:%M} – {WOCHENTAGE[e.weekday()]} {e:%d.%m.%Y}, {e:%H:%M}"
    s_tag = _tag(start, tz)
    letzter = _tag(ende, tz) - timedelta(days=1)
    if letzter <= s_tag:
        return f"{WOCHENTAGE[s_tag.weekday()]} {s_tag:%d.%m.%Y} (ganztägig)"
    anfang = f"{s_tag:%d.%m.}" if s_tag.year == letzter.year else f"{s_tag:%d.%m.%Y}"
    return f"{WOCHENTAGE[s_tag.weekday()]} {anfang}–{WOCHENTAGE[letzter.weekday()]} {letzter:%d.%m.%Y} (ganztägig)"


def zeiten_iso(start: date | datetime, ende: date | datetime, tz: tzinfo) -> dict[str, Any]:
    """Zum Speichern (Rückgängig): Zeitpunkte mit Zeitzone bzw. Tage (Ende ausschließlich)."""
    if isinstance(start, datetime) and isinstance(ende, datetime):
        return {"start": ortszeit(start, tz).isoformat(), "ende": ortszeit(ende, tz).isoformat(), "ganztags": False}
    return {"start": _tag(start, tz).isoformat(), "ende": _tag(ende, tz).isoformat(), "ganztags": True}


def zeiten_aus_iso(z: Any) -> tuple[date | datetime | None, date | datetime | None]:
    """Gegenstück zu zeiten_iso."""
    z = z if isinstance(z, dict) else {}
    try:
        if z.get("ganztags"):
            return date.fromisoformat(str(z.get("start"))[:10]), date.fromisoformat(str(z.get("ende"))[:10])
        return datetime.fromisoformat(str(z.get("start"))), datetime.fromisoformat(str(z.get("ende")))
    except ValueError:
        return None, None


def gleiche_zeiten(a_start: Any, a_ende: Any, b_start: Any, b_ende: Any) -> bool:
    """Gleich, wenn Beginn und Ende auf denselben Zeitpunkt bzw. Tag fallen (Zeitzonen egal)."""
    paare = ((a_start, b_start), (a_ende, b_ende))
    for x, y in paare:
        if isinstance(x, datetime) != isinstance(y, datetime) or x is None or y is None:
            return False
        if isinstance(x, datetime):
            if x.tzinfo is None or y.tzinfo is None or x != y:
                return False
        elif x != y:
            return False
    return True


def google_zeit(wert: date | datetime, tz: tzinfo, zeitzone: str) -> dict[str, str]:
    """Für die Google Calendar API: {"date": …} bzw. {"dateTime": …, "timeZone": …}."""
    if isinstance(wert, datetime):
        return {"dateTime": ortszeit(wert, tz).isoformat(), "timeZone": zeitzone}
    return {"date": wert.isoformat()}


# ---------------------------------------------------------------- Termine aus Google

def beschreibung_kurz(text: Any) -> str:
    """Beschreibung für Claude: ohne HTML, Links und Zugangscodes, Nummern unkenntlich, gekürzt."""
    s = _HTML.sub(" ", str(text or "")).replace("&nbsp;", " ").replace("&amp;", "&")
    s = _LINK.sub("[Link]", s)
    s = _CODE.sub(lambda m: f"{m.group(1)}: [entfernt]", s)
    return txt(maskieren(s), BESCHREIBUNG_ZEICHEN)


def aus_google(ev: Any) -> dict[str, Any] | None:
    """Termin aus der Google Calendar API (events) – Beginn und Ende als datetime mit Zeitzone bzw. date (Ende
    ausschließlich); None, wenn Zeiten fehlen."""
    if not isinstance(ev, dict) or not ev.get("id"):
        return None
    s, e = ev.get("start") or {}, ev.get("end") or {}
    try:
        if s.get("date"):
            start: date | datetime = date.fromisoformat(str(s["date"])[:10])
            ende: date | datetime = date.fromisoformat(str(e.get("date") or s["date"])[:10])
            if ende <= start:
                ende = start + timedelta(days=1)
        elif s.get("dateTime"):
            start = datetime.fromisoformat(str(s["dateTime"]).replace("Z", "+00:00"))
            ende = datetime.fromisoformat(str(e.get("dateTime") or s["dateTime"]).replace("Z", "+00:00"))
            if start.tzinfo is None or ende.tzinfo is None:
                return None
        else:
            return None
    except ValueError:
        return None
    org = ev.get("organizer") if isinstance(ev.get("organizer"), dict) else {}
    gaeste = sum(1 for x in ev.get("attendees") or [] if isinstance(x, dict) and not x.get("self")
                 and not x.get("resource"))
    return {
        "id": str(ev["id"]), "titel": txt(ev.get("summary"), 160) or "(ohne Titel)",
        "start": start, "ende": ende, "ganztags": not isinstance(start, datetime),
        "ort": txt(ev.get("location"), 160), "beschreibung": beschreibung_kurz(ev.get("description")),
        "wiederkehrend": bool(ev.get("recurringEventId") or ev.get("recurrence")),
        "organisator_selbst": bool(org.get("self")) if org else True, "gaeste": gaeste,
        "status": str(ev.get("status") or "confirmed"), "art": str(ev.get("eventType") or "default"),
        "link": str(ev.get("htmlLink") or "") if str(ev.get("htmlLink") or "").startswith("https://") else "",
    }


def aendern_grund(t: dict[str, Any], zugriff: str) -> str:
    """Leer, wenn die Integration den Termin verschieben darf; sonst der Grund in Worten."""
    if zugriff and zugriff not in ZUGRIFF_SCHREIBEN:
        return "der Kalender ist nur zum Lesen freigegeben"
    if t.get("status") == "cancelled":
        return "der Termin ist abgesagt"
    if t.get("art") not in ("default", ""):
        return "besondere Termine (Geburtstag, Abwesenheit, aus Gmail …) lassen sich nur in Google Kalender ändern"
    if t.get("wiederkehrend"):
        return "Serientermin – nur in Google Kalender selbst änderbar"
    if not t.get("organisator_selbst"):
        return "Einladung von jemand anderem – verschieben kann nur, wer eingeladen hat"
    if t.get("gaeste"):
        return "Termin mit Gästen – bitte selbst verschieben, damit sie Bescheid bekommen"
    if not zugriff:
        return "Zugriff auf den Kalender unbekannt"
    return ""


def fuer_claude(t: dict[str, Any], kal: dict[str, Any], tz: tzinfo, grund: str) -> dict[str, Any]:
    """Ein Termin in der Antwort an Claude: ganztägig mit start/ende als Tag (ende = letzter Tag)."""
    if t["ganztags"]:
        start, ende = t["start"].isoformat(), (t["ende"] - timedelta(days=1)).isoformat()
    else:
        start, ende = f"{ortszeit(t['start'], tz):%Y-%m-%dT%H:%M}", f"{ortszeit(t['ende'], tz):%Y-%m-%dT%H:%M}"
    return {
        "kalender": kal["entity_id"], "kalender_name": kal["name"], "termin": t["id"], "titel": t["titel"],
        "zeit": zeiten_text(t["start"], t["ende"], tz), "start": start, "ende": ende, "ganztags": t["ganztags"],
        **({"ort": t["ort"]} if t["ort"] else {}), **({"beschreibung": t["beschreibung"]} if t["beschreibung"] else {}),
        "aendern": not grund, **({"grund": grund} if grund else {}),
    }


def sortier_schluessel(t: dict[str, Any], tz: tzinfo) -> datetime:
    s = t["start"]
    return ortszeit(s, tz) if isinstance(s, datetime) else datetime(s.year, s.month, s.day, tzinfo=tz)


# ---------------------------------------------------------------- Suche und Änderungen prüfen

def suche_pruefen(roh: Any, heute: date) -> tuple[dict[str, Any], list[str]]:
    """Suche aus offene_auftraege {"termine": {text, von, bis, kalender, max}} – Zeitraum mit beiden Tagen."""
    roh = roh if isinstance(roh, dict) else {}
    fehler: list[str] = []
    text = txt(roh.get("text") or roh.get("suche"), 100)
    von_s, bis_s = datum_sauber(roh.get("von"), heute), datum_sauber(roh.get("bis"), heute)
    if roh.get("von") and not von_s:
        fehler.append("termine.von: als JJJJ-MM-TT angeben.")
    if roh.get("bis") and not bis_s:
        fehler.append("termine.bis: als JJJJ-MM-TT angeben.")
    von = date.fromisoformat(von_s) if von_s else heute - timedelta(days=SUCHE_VOR_TAGE)
    bis = date.fromisoformat(bis_s) if bis_s else max(heute, von) + timedelta(days=SUCHE_NACH_TAGE)
    hinweis = ""
    if bis < von:
        fehler.append("termine.bis liegt vor termine.von.")
    elif (bis - von).days > SUCHE_HOECHSTENS_TAGE:
        bis = von + timedelta(days=SUCHE_HOECHSTENS_TAGE)
        hinweis = f"Zeitraum auf {SUCHE_HOECHSTENS_TAGE} Tage gekürzt (bis {bis:%d.%m.%Y})."
    kalender = roh.get("kalender")
    kalender = [kalender] if isinstance(kalender, str) else kalender if isinstance(kalender, list) else []
    kalender = [str(k).strip() for k in kalender if _KALENDER_ENTITAET.fullmatch(str(k).strip())]
    try:
        maximal = max(1, min(TERMINE_JE_SUCHE, int(roh.get("max") or TERMINE_JE_SUCHE)))
    except (TypeError, ValueError):
        maximal = TERMINE_JE_SUCHE
    return {"text": text, "von": von, "bis": bis, "kalender": kalender, "max": maximal, "hinweis": hinweis}, fehler


def aenderungen_pruefen(roh: Any) -> tuple[list[dict[str, Any]], list[str]]:
    """Feld termine aus auftrag_speichern: [{kalender, termin, start, ende?, aufgabe?}], höchstens drei."""
    liste = roh if isinstance(roh, list) else [roh] if isinstance(roh, dict) else []
    fehler: list[str] = []
    if not liste:
        return [], ["termine: Liste mit kalender, termin und start erwartet."]
    if len(liste) > AENDERUNGEN_JE_ANTWORT:
        fehler.append(f"termine: höchstens {AENDERUNGEN_JE_ANTWORT} Änderungen je Antwort.")
    aus: list[dict[str, Any]] = []
    for nr, x in enumerate(liste[:AENDERUNGEN_JE_ANTWORT], 1):
        if not isinstance(x, dict):
            fehler.append(f"termine[{nr}]: Objekt mit kalender, termin und start erwartet.")
            continue
        kalender, termin = str(x.get("kalender") or "").strip(), str(x.get("termin") or "").strip()
        teil: list[str] = []
        if not _KALENDER_ENTITAET.fullmatch(kalender):
            teil.append("kalender: die Entität aus der Suche (calendar.…)")
        if not _TERMIN_KENNUNG.fullmatch(termin):
            teil.append("termin: die Kennung aus der Suche")
        start, f_start = zeit_lesen(x.get("start"))
        if start is None:
            teil.append(f"start: {f_start}")
        ende = None
        if x.get("ende") not in (None, ""):
            ende, f_ende = zeit_lesen(x.get("ende"))
            if ende is None:
                teil.append(f"ende: {f_ende}")
            elif start is not None and isinstance(ende, datetime) != isinstance(start, datetime):
                teil.append("start und ende beide mit Uhrzeit oder beide als Tag (ganztägig)")
        if teil:
            fehler.append(f"termine[{nr}]: " + "; ".join(teil) + ".")
            continue
        aus.append({"kalender": kalender, "termin": termin, "start": start, "ende": ende,
                    "aufgabe": txt(x.get("aufgabe"), 40)})
    return aus, fehler


def neue_zeiten(t: dict[str, Any], start: date | datetime, ende: date | datetime | None, tz: tzinfo,
                heute: date) -> tuple[date | datetime | None, date | datetime | None, str]:
    """Neuer Beginn und neues Ende (bei ganztägigen Terminen ausschließlich, wie bei Google). Ohne ende bleibt die
    Dauer. Dritter Wert: Fehlertext."""
    if t["ganztags"]:
        if isinstance(start, datetime):
            return None, None, "ganztägiger Termin – start (und ende) als JJJJ-MM-TT ohne Uhrzeit"
        tage = max(1, (t["ende"] - t["start"]).days)
        neu_s: date | datetime = start
        neu_e: date | datetime = (ende + timedelta(days=1)) if isinstance(ende, date) else start + timedelta(days=tage)
        if neu_e <= neu_s:
            return None, None, "ende liegt vor start"
        if neu_e - neu_s > DAUER_HOECHSTENS:
            return None, None, f"länger als {DAUER_HOECHSTENS.days} Tage"
        beginn = neu_s
    else:
        if not isinstance(start, datetime):
            return None, None, "Termin mit Uhrzeit – start als JJJJ-MM-TTTHH:MM"
        neu_s = ortszeit(start, tz)
        neu_e = ortszeit(ende, tz) if isinstance(ende, datetime) else neu_s + (t["ende"] - t["start"])
        if neu_e <= neu_s:
            return None, None, "ende liegt nicht nach start"
        if neu_e - neu_s > DAUER_HOECHSTENS:
            return None, None, f"länger als {DAUER_HOECHSTENS.days} Tage"
        beginn = neu_s.date()
    if beginn < heute - timedelta(days=ZIEL_FRUEHESTENS_TAGE) or beginn > heute + timedelta(days=ZIEL_SPAETESTENS_TAGE):
        return None, None, f"neuer Beginn {beginn:%d.%m.%Y} liegt zu weit in der Vergangenheit oder Zukunft"
    return neu_s, neu_e, ""


def ergebnisse_merken(alt: list[dict[str, Any]], neu: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Ergebnisse einer Antwort zu den bisherigen dieser Rückfrage legen (je Termin ein Eintrag). Wurde ein Termin
    schon verschoben, bleibt die erste Änderung die Grundlage für „Rückgängig“ (vorher); neu ist nur das Ziel."""
    liste = [dict(x) for x in alt if isinstance(x, dict)]
    for e in neu:
        da = next((x for x in liste if x.get("kalender") == e["kalender"] and x.get("termin") == e["termin"]
                   and not x.get("zurueck")), None)
        if da is None:
            liste.append(dict(e))
        elif da.get("status") == "verschoben" and e["status"] in ("verschoben", "schon_so"):
            da.update(nachher=e["nachher"], nachher_text=e["nachher_text"], zeit=e["zeit"],
                      aufgabe=e.get("aufgabe") or da.get("aufgabe") or "")
        else:
            da.update(e)
    return liste[-10:]
