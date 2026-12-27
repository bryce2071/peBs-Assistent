"""Dubletten erkennen (ab 1.87.0) – reine Regeln ohne Home Assistant.

Verglichen wird der erkannte Text zweier Paperless-Dokumente. Drei Ergebnisse:

- „sicher“: derselbe Text, dieselbe Seitenzahl, genug Text – kommt ohne Rückfrage weg.
- „unsicher“: fast derselbe Text mit denselben Zahlen (z. B. zweimal gescannt) – eine Frage.
- „“: kein Doppel. Andere Zahlen (Datum, Betrag, Rechnungsnummer) heißen: ein anderes Schreiben – Monatsrechnungen
  sehen sonst fast gleich aus. Ebenso ein anderer Name aus dem Haushalt (derselbe Brief an zwei Personen).
"""

from __future__ import annotations

from collections import Counter
from difflib import SequenceMatcher
import re
from typing import Any
import unicodedata

MIN_ZEICHEN = 150  # so viele Buchstaben und Ziffern braucht „sicher“ – ein kurzer Text kann zufällig gleich sein
AEHNLICH_AB = 0.93  # ab diesem Anteil gleicher Wörter „unsicher“
MAX_WOERTER = 4000  # für den Vergleich fast gleicher Texte
SUCHSTELLEN = 4
STELLE_MIN, STELLE_MAX = 18, 90

_WORT = re.compile(r"\w+", re.UNICODE)


def woerter(text: Any) -> list[str]:
    """Wörter und Zahlen klein geschrieben – Zeilenumbrüche, Leerzeichen und Satzzeichen zählen nicht."""
    return _WORT.findall(unicodedata.normalize("NFKC", str(text or "")).lower())


def _seiten(wert: Any) -> int:
    try:
        return int(wert or 0)
    except (TypeError, ValueError):
        return 0


def vergleichen(text: Any, seiten: Any, anderer: Any, andere_seiten: Any, namen: list[str] | tuple[str, ...] = ()
                ) -> tuple[str, int]:
    """(Urteil, gleicher Text in Prozent) – Urteil „sicher“, „unsicher“ oder „“."""
    a, b = woerter(text), woerter(anderer)
    if sum(map(len, a)) < MIN_ZEICHEN or sum(map(len, b)) < MIN_ZEICHEN:
        return "", 0
    s1, s2 = _seiten(seiten), _seiten(andere_seiten)
    gleiche_seiten = not s1 or not s2 or s1 == s2
    if "".join(a) == "".join(b):
        return ("sicher" if gleiche_seiten else "unsicher"), 100
    if not gleiche_seiten:
        return "", 0
    if Counter(w for w in a if any(z.isdigit() for z in w)) != Counter(w for w in b if any(z.isdigit() for z in w)):
        return "", 0
    haushalt = {w for n in namen for w in woerter(n)}
    if haushalt & set(a) != haushalt & set(b):
        return "", 0
    m = SequenceMatcher(None, a[:MAX_WOERTER], b[:MAX_WOERTER], autojunk=False)
    if m.real_quick_ratio() < AEHNLICH_AB or m.quick_ratio() < AEHNLICH_AB:
        return "", 0
    anteil = m.ratio()
    return ("unsicher", min(99, int(anteil * 100))) if anteil >= AEHNLICH_AB else ("", 0)


def suchstellen(text: Any) -> list[str]:
    """Kennzeichnende Stellen, mit denen Paperless nach demselben Text gefragt wird: Zeilen mit vielen Ziffern (Datum,
    Nummern, Beträge) zuerst, dann die längsten – ein Briefkopf allein träfe jedes Schreiben des Absenders."""
    stellen: list[str] = []
    for zeile in str(text or "").splitlines():
        z = zeile.strip()
        if len(z) > STELLE_MAX:
            z = z[:STELLE_MAX].rsplit(" ", 1)[0]
        if len(z) >= STELLE_MIN and z not in stellen:
            stellen.append(z)
    stellen.sort(key=lambda z: (-min(8, sum(c.isdigit() for c in z)), -len(z)))
    if len(stellen) <= SUCHSTELLEN:
        return stellen
    laengste = max(stellen[SUCHSTELLEN - 1:], key=len)  # eine Stelle ohne Rücksicht auf Ziffern
    return [*stellen[:SUCHSTELLEN - 1], laengste]
