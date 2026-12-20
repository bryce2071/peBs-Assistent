"""peBs-Verbund (ab 1.69.0): Regeln der Zentrale ohne Home Assistant – Bezüge, dieselbe Sache, Kurzzeile, Texte.

Jede peBs-Integration mit Meldungen, Aufgaben oder Fragen meldet ihre Einträge mit Bezügen (``art:wert``, siehe
docs/verbund.md). Die Zentrale verknüpft Einträge verschiedener Integrationen:

- **dieselbe Sache** (wird gemeinsam erledigt): gleiches Thema und mindestens ein gemeinsamer starker Bezug – oder von
  Hand bestätigt (Vorschlag);
- **verwandt** (wird nur angezeigt): mindestens ein gemeinsamer starker Bezug.

Claude-Fragen und Aufgaben, die aus einem Eintrag entstanden sind, hängen an seinem Schlüssel (Baustein
„Weitergeben“) und werden mit ihm erledigt.
"""

from __future__ import annotations

from datetime import date
import re
from typing import Any

STARK = frozenset({"buchung", "vertrag", "bestellnr", "vertragsnr", "rechnungsnr", "paperless", "mail", "dokument",
                   "eintrag", "aufgabe"})
SCHWACH = frozenset({"haendler", "konto", "person", "betrag", "produkt"})
STATUS = ("offen", "erledigt", "ignoriert", "spaeter")
GESCHLOSSEN = ("erledigt", "ignoriert")
MAX_BEZUEGE = 80
_ART = re.compile(r"^[a-z_]{2,20}$")
_WERT = re.compile(r"^[^\s<>\"'`]{1,120}$")


def bezug_sauber(t: Any) -> str | None:
    """„art:wert“ prüfen und vereinheitlichen (Art klein, Nummern groß und ohne Leerzeichen); sonst None."""
    art, _, wert = str(t or "").strip().partition(":")
    art = art.strip().lower()
    wert = wert.strip()
    if not _ART.match(art) or not wert:
        return None
    if art in ("bestellnr", "vertragsnr", "rechnungsnr"):
        wert = re.sub(r"\s+", "", wert).upper()
    if art in SCHWACH:
        wert = wert.lower()
    if not _WERT.match(wert):
        return None
    return f"{art}:{wert}"


def bezuege_sauber(liste: Any) -> list[str]:
    if not isinstance(liste, (list, tuple)):
        return []
    return list(dict.fromkeys(b for b in (bezug_sauber(x) for x in liste[: MAX_BEZUEGE * 2]) if b))[:MAX_BEZUEGE]


def stark(bezuege: list[str]) -> set[str]:
    return {b for b in bezuege if b.split(":", 1)[0] in STARK}


def schluessel(herkunft: str, eintrag_id: str) -> str:
    return f"{herkunft}|{eintrag_id}"


def gleiche_sache(a: dict[str, Any], b: dict[str, Any], links: set[frozenset[str]] | None = None) -> bool:
    """Werden a und b gemeinsam erledigt? Nie innerhalb einer Integration (dort sind es verschiedene Hinweise)."""
    if a.get("herkunft") == b.get("herkunft"):
        return False
    ka, kb = schluessel(a["herkunft"], a["id"]), schluessel(b["herkunft"], b["id"])
    if links and frozenset((ka, kb)) in links:
        return True
    if a.get("schluessel") and f"eintrag:{a['schluessel']}" in (b.get("bezuege") or []):
        return True  # b ist aus a entstanden
    if b.get("schluessel") and f"eintrag:{b['schluessel']}" in (a.get("bezuege") or []):
        return True
    thema = str(a.get("thema") or "")
    if not thema or thema != str(b.get("thema") or ""):
        return False
    # ab 1.72.3: tragen beide ein Datum, liegen sie nah beieinander – zwei Beitragserhöhungen desselben Vertrags in
    # verschiedenen Jahren sind zwei Sachen
    ta, tb = _tag(a.get("datum")), _tag(b.get("datum"))
    if ta and tb and abs((ta - tb).days) > GLEICH_TAGE:
        return False
    return bool(stark(a.get("bezuege") or []) & stark(b.get("bezuege") or []))


GLEICH_TAGE = 120


def _tag(t: Any) -> date | None:
    try:
        return date.fromisoformat(str(t or "")[:10])
    except ValueError:
        return None


def verwandt(a: dict[str, Any], b: dict[str, Any]) -> bool:
    return a.get("herkunft") != b.get("herkunft") and bool(
        stark(a.get("bezuege") or []) & stark(b.get("bezuege") or []))


def datum_de(iso: Any) -> str:
    t = str(iso or "")[:10]
    return f"{t[8:10]}.{t[5:7]}.{t[:4]}" if re.fullmatch(r"\d{4}-\d{2}-\d{2}", t) else ""


def status_text(status: str, name: str = "", zeit: Any = None) -> str:
    """„erledigt in peBs Bestellliste am 20.12.2026“ bzw. „offen“."""
    wort = {"erledigt": "erledigt", "ignoriert": "ignoriert", "spaeter": "später"}.get(status, "offen")
    if wort == "offen":
        return "offen"
    am = datum_de(zeit)
    return " ".join(x for x in (wort, f"in {name}" if name else "", f"am {am}" if am else "") if x)


def kurz(gruppen: list[dict[str, Any]]) -> str:
    """Kurzzeile: „Bestellliste 2 · Dokumente · Claude-Fragen“ (Namen ohne „peBs “, gleiche Namen zusammen)."""
    zaehl: dict[str, int] = {}
    for g in gruppen:
        n = len(g.get("treffer") or [])
        if n:
            name = str(g.get("kurz") or g.get("name") or "").removeprefix("peBs ").strip()
            zaehl[name] = zaehl.get(name, 0) + n
    return " · ".join(f"{name} {n}" if n > 1 else name for name, n in zaehl.items())


def zusammenlegen(gruppen: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Gruppen derselben Integration (Einträge und Treffer) zu einer – Einträge zuerst."""
    aus: dict[tuple[str, str], dict[str, Any]] = {}
    for g in gruppen:
        k = (str(g.get("domain") or ""), str(g.get("name") or ""))
        if k in aus:
            aus[k]["treffer"] = list(aus[k].get("treffer") or []) + list(g.get("treffer") or [])
        else:
            aus[k] = {**g, "treffer": list(g.get("treffer") or [])}
    return list(aus.values())


def anzahl(gruppen: list[dict[str, Any]]) -> int:
    return sum(len(g.get("treffer") or []) for g in gruppen)


def wg_schluessel(quelle: str, eintrag_id: str) -> str:
    """Schlüssel eines Eintrags wie PebsWeitergeben.schluessel in den Karten (FNV-1a über UTF-16, Basis 36) – damit
    findet die Zentrale das Dokument bzw. die Mail des Assistenten hinter „eintrag:<Schlüssel>“ (ab 1.72.2)."""
    h = 0x811C9DC5
    roh = f"{quelle}|{eintrag_id}".encode("utf-16-le")
    for i in range(0, len(roh), 2):
        h ^= roh[i] | (roh[i + 1] << 8)
        h = (h * 0x01000193) & 0xFFFFFFFF
    ziffern = "0123456789abcdefghijklmnopqrstuvwxyz"
    aus = ""
    while True:
        h, r = divmod(h, 36)
        aus = ziffern[r] + aus
        if not h:
            return f"w{aus}"
