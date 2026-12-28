"""Claude Chat-Archiv (ab 1.100.0) – Regeln ohne Home Assistant.

Claude schreibt nach jeder Antwort den Wortlaut eines Chats hierher (Dienst ``chat_archiv``): die Nachricht des Nutzers
und die eigene Antwort, je als Eintrag {rolle: nutzer | claude | hinweis, text, zeit}. Dieselben Einträge dürfen
mehrfach ankommen (Wiederholung nach einer Zeitüberschreitung, Überlappung mit dem vorigen Aufruf) – angehängt wird
nur, was noch fehlt. Je Chat entsteht daraus eine Markdown-Datei für Synology Drive.

Alle Beispiele in den Tests sind erfunden; echte Chats liegen nur in Home Assistant und in Drive.
"""

from __future__ import annotations

from datetime import datetime
import json
import re
from typing import Any
import unicodedata

ROLLEN = ("nutzer", "claude", "hinweis")
ROLLE_ALIAS = {
    "user": "nutzer", "human": "nutzer", "mensch": "nutzer", "ich": "nutzer", "du": "nutzer", "frage": "nutzer",
    "assistant": "claude", "assistent": "claude", "ki": "claude", "ai": "claude", "antwort": "claude",
    "system": "hinweis", "notiz": "hinweis", "info": "hinweis",
}
ROLLE_NAME = {"nutzer": "Du", "claude": "Claude", "hinweis": "Hinweis"}
MAX_KENNUNG = 80
MAX_TITEL = 120
MAX_TEXT = 300_000  # Zeichen je Eintrag (sehr lange Antworten werden gekürzt, mit Vermerk)
MAX_JE_AUFRUF = 300  # Einträge je Aufruf
MAX_EINTRAEGE = 20_000  # je Chat – ältere fallen danach vorne weg
VORSCHAU = 160  # Zeichen der ersten Nachricht in der Liste
AUSSCHNITT = 70  # Zeichen vor und nach einem Suchtreffer
GEKUERZT = "\n\n… (gekürzt – der Eintrag war länger als 300.000 Zeichen)"
STANDARD_WURZEL = "/home/Drive"  # „Meine Dateien“ in Synology Drive (WebDAV)

_UMLAUTE = str.maketrans({"ä": "ae", "ö": "oe", "ü": "ue", "ß": "ss", "Ä": "ae", "Ö": "oe", "Ü": "ue"})
_DATEI_ERSATZ = str.maketrans({"–": "-", "—": "-", "/": "-", "\\": "-", ":": " -", "&": "und", "+": " und ",
                               "|": "-", "’": "", "'": "", "„": "", "“": "", '"': "", "«": "", "»": ""})


# ---------------------------------------------------------------- Felder prüfen


def kennung_sauber(wert: Any) -> str:
    """Kennung eines Chats: Kleinbuchstaben, Ziffern und Bindestriche (z. B. „2026-12-28-tarif-check“)."""
    s = str(wert or "").strip().translate(_UMLAUTE).lower()
    s = unicodedata.normalize("NFKD", s).encode("ascii", "ignore").decode("ascii")
    s = re.sub(r"[^a-z0-9]+", "-", s).strip("-")
    return s[:MAX_KENNUNG].strip("-")


def titel_sauber(wert: Any) -> str:
    return " ".join(str(wert or "").split())[:MAX_TITEL].strip()


def titel_aus(eintraege: list[dict[str, Any]]) -> str:
    """Titel, wenn Claude keinen nennt: Anfang der ersten Nachricht des Nutzers."""
    for e in eintraege:
        if e.get("rolle") == "nutzer":
            t = " ".join(str(e.get("text") or "").split())
            if len(t) > 60:
                t = t[:60].rsplit(" ", 1)[0] + " …"
            return t or "Chat"
    return "Chat"


def zeit_sauber(wert: Any, jetzt: datetime) -> str:
    """Zeitpunkt als ISO-Text mit Zeitzone; ohne Zone gilt die von ``jetzt``, Unlesbares wird ``jetzt``."""
    s = str(wert or "").strip()
    if s:
        try:
            d = datetime.fromisoformat(s.replace("Z", "+00:00"))
        except ValueError:
            d = None
        if d is not None:
            if d.tzinfo is None:
                d = d.replace(tzinfo=jetzt.tzinfo)
            return d.isoformat(timespec="seconds")
    return jetzt.isoformat(timespec="seconds")


def rolle_sauber(wert: Any) -> str:
    r = str(wert or "").strip().lower()
    r = ROLLE_ALIAS.get(r, r)
    return r if r in ROLLEN else ""


def text_sauber(wert: Any) -> str:
    """Wortlaut wie geschrieben – nur Zeilenenden vereinheitlicht und Leerzeilen am Anfang und Ende weg."""
    t = str(wert if wert is not None else "").replace("\r\n", "\n").replace("\r", "\n")
    t = "\n".join(z.rstrip() for z in t.split("\n")).strip("\n")
    if len(t) > MAX_TEXT:
        t = t[:MAX_TEXT] + GEKUERZT
    return t


def eintraege_sauber(roh: Any, jetzt: datetime) -> tuple[list[dict[str, str]], list[str]]:
    """Einträge eines Aufrufs prüfen: [{rolle, text, zeit}] und Hinweise zu Übersprungenem.

    Nimmt auch JSON-Text und die englischen Feldnamen (role, content)."""
    if isinstance(roh, str):
        try:
            roh = json.loads(roh)
        except ValueError:
            return [], ["Feld eintraege ist kein JSON (Liste aus {rolle, text, zeit})."]
    if isinstance(roh, dict):
        roh = [roh]
    if not isinstance(roh, list):
        return [], ["Feld eintraege fehlt (Liste aus {rolle, text, zeit})."]
    aus: list[dict[str, str]] = []
    hinweise: list[str] = []
    if len(roh) > MAX_JE_AUFRUF:
        hinweise.append(f"Mehr als {MAX_JE_AUFRUF} Einträge – der Rest bitte in einem weiteren Aufruf.")
        roh = roh[:MAX_JE_AUFRUF]
    for nr, e in enumerate(roh, 1):
        if not isinstance(e, dict):
            hinweise.append(f"Eintrag {nr} ist kein Objekt – übersprungen.")
            continue
        rolle = rolle_sauber(e.get("rolle") or e.get("role") or e.get("von"))
        text = text_sauber(e.get("text") if e.get("text") is not None else e.get("content", e.get("inhalt")))
        if not rolle:
            hinweise.append(f"Eintrag {nr}: rolle muss nutzer, claude oder hinweis sein – übersprungen.")
            continue
        if not text.strip():
            hinweise.append(f"Eintrag {nr} ohne Text – übersprungen.")
            continue
        aus.append({"rolle": rolle, "text": text, "zeit": zeit_sauber(e.get("zeit") or e.get("time"), jetzt)})
    return aus, hinweise


# ---------------------------------------------------------------- Zusammenführen


def _schluessel(e: dict[str, Any]) -> tuple[str, str]:
    return str(e.get("rolle") or ""), " ".join(str(e.get("text") or "").split())


def _enthalten(alt: list[tuple[str, str]], neu: list[tuple[str, str]]) -> bool:
    n = len(neu)
    return any(alt[i:i + n] == neu for i in range(len(alt) - n + 1))


def zusammenfuehren(alt: list[dict[str, Any]], neu: list[dict[str, Any]]) -> tuple[list[dict[str, Any]], int]:
    """Neue Einträge an die alten hängen – ohne das, was schon da ist. Rückgabe: Liste und Zahl der neuen.

    - Überlappung: Stimmen die letzten k alten mit den ersten k neuen überein (Wiederholung desselben Aufrufs oder
      Nachricht und Antwort noch einmal mitgeschickt), kommt nur der Rest dazu.
    - Ein längerer Block (ab zwei Einträgen, zusammen ab 200 Zeichen), der weiter oben schon steht, kommt nicht noch
      einmal (späte Wiederholung). Kurze Nachrichten wie „Ja“ dürfen sich dagegen wiederholen.
    """
    if not neu:
        return list(alt), 0
    a = [_schluessel(e) for e in alt]
    n = [_schluessel(e) for e in neu]
    for k in range(min(len(a), len(n)), 0, -1):
        if a[-k:] == n[:k]:
            return [*alt, *neu[k:]], len(neu) - k
    if len(n) >= 2 and sum(len(t) for _, t in n) >= 200 and _enthalten(a, n):
        return list(alt), 0
    return [*alt, *neu], len(neu)


# ---------------------------------------------------------------- Übersicht, Anzeige, Datei


def uebersicht(chat: dict[str, Any]) -> dict[str, Any]:
    """Eintrag für die Liste (ohne Texte)."""
    eintraege = chat.get("eintraege") or []
    zeiten = [e.get("zeit") for e in eintraege if e.get("zeit")]
    erste = next((e for e in eintraege if e.get("rolle") == "nutzer"), None)
    vorschau = " ".join(str((erste or {}).get("text") or "").split())
    if len(vorschau) > VORSCHAU:
        vorschau = vorschau[:VORSCHAU].rsplit(" ", 1)[0] + " …"
    return {
        "kennung": chat.get("kennung") or "",
        "titel": chat.get("titel") or titel_aus(eintraege),
        "angelegt": chat.get("angelegt") or "",
        "geaendert": chat.get("geaendert") or "",
        "beginn": min(zeiten) if zeiten else chat.get("angelegt") or "",
        "ende": max(zeiten) if zeiten else chat.get("geaendert") or "",
        "anzahl": len(eintraege),
        "nutzer": sum(1 for e in eintraege if e.get("rolle") == "nutzer"),
        "claude": sum(1 for e in eintraege if e.get("rolle") == "claude"),
        "zeichen": sum(len(str(e.get("text") or "")) for e in eintraege),
        "vorschau": vorschau,
    }


def zeit_text(iso: Any) -> str:
    """„28.12.2026, 13:22 Uhr“ – in der Zeitzone, mit der der Zeitpunkt gespeichert ist."""
    try:
        d = datetime.fromisoformat(str(iso or "").replace("Z", "+00:00"))
    except ValueError:
        return str(iso or "")
    return f"{d:%d.%m.%Y}, {d:%H:%M} Uhr"


def ordner_sauber(wert: Any) -> str:
    """Ordner in Synology Drive als WebDAV-Pfad: mit „/“ vorne, ohne „/“ am Ende, ohne „..“; sonst ""."""
    s = str(wert or "").strip().replace("\\", "/")
    s = re.sub(r"/{2,}", "/", s).rstrip("/")
    if not s.startswith("/") or len(s) < 2 or any(t in ("..", ".") for t in s.split("/")):
        return ""
    return s


def ordner_anzeige(pfad: str, wurzel: str = STANDARD_WURZEL) -> str:
    """So, wie man den Ordner in Synology Drive sieht: „/home/Drive/…“ heißt dort „Meine Dateien/…“."""
    p = str(pfad or "").rstrip("/")
    w = str(wurzel or STANDARD_WURZEL).rstrip("/")
    if p == w:
        return "Meine Dateien"
    if p.startswith(w + "/"):
        return "Meine Dateien/" + p[len(w) + 1:]
    return p.lstrip("/")


def dateiname(chat: dict[str, Any]) -> str:
    """„2026-12-28 13-22 Titel.md“ – nur Buchstaben, Ziffern, Leerzeichen und . _ - (Beginn des Chats und Titel)."""
    beginn = uebersicht(chat)["beginn"]
    try:
        d = datetime.fromisoformat(str(beginn).replace("Z", "+00:00"))
        vorne = f"{d:%Y-%m-%d %H-%M}"
    except ValueError:
        vorne = "Chat"
    titel = str(chat.get("titel") or "").translate(_DATEI_ERSATZ)
    titel = re.sub(r"[^\w .\-]", "", titel)
    titel = re.sub(r"\s+", " ", titel).strip(" .-")[:100].strip(" .-")
    return f"{vorne} {titel}.md" if titel else f"{vorne}.md"


MONATE = ("Januar", "Februar", "März", "April", "Mai", "Juni", "Juli", "August", "September", "Oktober",
          "November", "Dezember")


def drive_pfad(ordner: str, chat: dict[str, Any]) -> str:
    """Datei des Chats in Drive: <Ordner>/<Jahr>/<MM Monat>/<Dateiname> – Jahr und Monat vom Beginn des Chats,
    z. B. „…/2026/12 Dezember/2026-12-28 13-22 Titel.md“ (Wunsch des Nutzers: nach Jahr und Monat)."""
    name = dateiname(chat)
    if re.match(r"\d{4}-\d{2}-", name):
        monat = int(name[5:7])
        unter = f"{name[:4]}/{monat:02d} {MONATE[monat - 1]}" if 1 <= monat <= 12 else name[:4]
    else:
        unter = "ohne Datum"
    return f"{str(ordner).rstrip('/')}/{unter}/{name}"


def markdown(chat: dict[str, Any], jetzt: datetime) -> str:
    """Der ganze Chat als Markdown – so steht er in Synology Drive (und beim Kopieren in der Karte)."""
    u = uebersicht(chat)
    zeilen = [f"# {u['titel']}", ""]
    spanne = zeit_text(u["beginn"])
    if u["ende"] and zeit_text(u["ende"]) != spanne:
        spanne += f" bis {zeit_text(u['ende'])}"
    zeilen += [f"Chat mit Claude · {spanne} · {u['anzahl']} Einträge",
               f"Gesichert vom peBs Assistenten (Claude Chat-Archiv) · Stand {zeit_text(jetzt.isoformat())}", ""]
    for e in chat.get("eintraege") or []:
        rolle = e.get("rolle") or ""
        zeilen += ["---", ""]
        if rolle == "hinweis":
            zeilen += [f"> **Hinweis:** {z}" if i == 0 else f"> {z}"
                       for i, z in enumerate(str(e.get("text") or "").split("\n"))]
        else:
            zeilen += [f"**{ROLLE_NAME.get(rolle, rolle)}** · {zeit_text(e.get('zeit'))}", "", str(e.get("text") or "")]
        zeilen.append("")
    return "\n".join(zeilen).rstrip("\n") + "\n"


# ---------------------------------------------------------------- Suche


def norm(text: Any) -> str:
    """Für die Suche: klein, ohne Akzente – Zeichen für Zeichen, damit die Stellen im Original gleich bleiben."""
    aus = []
    for c in str(text or ""):
        z = unicodedata.normalize("NFD", c)[:1].lower()[:1]
        aus.append(z or c)
    return "".join(aus)


def suchwoerter(suche: Any) -> list[str]:
    return [w for w in norm(suche).split() if w][:8]


def _ausschnitt(text: str, pos: int, laenge: int) -> str:
    start = max(0, pos - AUSSCHNITT)
    ende = min(len(text), pos + laenge + AUSSCHNITT)
    if start > 0:
        leer = text.rfind(" ", 0, start + 15)
        start = leer + 1 if leer >= start - 15 else start
    s = " ".join(text[start:ende].split())
    return ("… " if start > 0 else "") + s + (" …" if ende < len(text) else "")


def suchen(chats: dict[str, tuple[dict[str, Any], list[str]]], suche: str, stellen_max: int = 3
           ) -> dict[str, dict[str, Any]]:
    """Volltextsuche: chats = Kennung → (Chat, normierte Texte: Titel, dann je Eintrag). Ein Chat passt, wenn alle
    Suchwörter irgendwo darin stehen. Rückgabe je Kennung: anzahl (Fundstellen aller Wörter) und stellen – die ersten
    Einträge mit einem Treffer (nr ab 0, rolle, ausschnitt)."""
    woerter = suchwoerter(suche)
    if not woerter:
        return {}
    aus: dict[str, dict[str, Any]] = {}
    for kennung, (chat, normen) in chats.items():
        gesamt = "\n".join(normen)
        if not all(w in gesamt for w in woerter):
            continue
        anzahl = sum(gesamt.count(w) for w in woerter)
        stellen = []
        eintraege = chat.get("eintraege") or []
        for nr, n in enumerate(normen[1:]):
            if len(stellen) >= stellen_max:
                break
            treffer = [(n.find(w), w) for w in woerter if w in n]
            if not treffer:
                continue
            pos, w = min(treffer)
            e = eintraege[nr] if nr < len(eintraege) else {}
            stellen.append({"nr": nr, "rolle": e.get("rolle") or "", "zeit": e.get("zeit") or "",
                            "ausschnitt": _ausschnitt(str(e.get("text") or ""), pos, len(w))})
        aus[kennung] = {"anzahl": anzahl, "stellen": stellen, "titel": any(w in normen[0] for w in woerter)}
    return aus


def normen(chat: dict[str, Any]) -> list[str]:
    """Normierte Texte eines Chats für die Suche: zuerst der Titel, dann je Eintrag."""
    return [norm(chat.get("titel")), *(norm(e.get("text")) for e in chat.get("eintraege") or [])]
