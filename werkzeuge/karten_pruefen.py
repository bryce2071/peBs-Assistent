"""Prüft peBs-Repos gegen die festen Regeln (docs/pruefliste.md) und zeigt nur Abweichungen.

    python werkzeuge/karten_pruefen.py ../peBs-ha-news ../peBs-ha-einkaeufe
    python werkzeuge/karten_pruefen.py ../repos/*        # alle; vergleicht dann auch die gemeinsamen Bausteine

Findet, was sich am Text erkennen lässt. Ob ein Hilfetext stimmt, muss man lesen. „Hinweis“ = ansehen, kann richtig sein.
"""

from __future__ import annotations

import collections
import glob
import hashlib
import json
import os
import re
import sys

BAUSTEINE = ["PebsLeeren", "PebsMarkieren", "PebsPosition", "PebsAktualisieren", "PebsKlappen", "PebsLeiste", "PebsAz", "PebsAuswahl",
             "PebsVerbund", "PebsWeitergeben", "PebsSpeichern", "PebsLaden", "PebsZoom", "PebsFelder", "PebsEinblenden", "PebsFuerDich"]
EIGENE_FASSUNG = {("hausanalyse-karte.js", "PebsWeitergeben"), ("pebs-versicherungen-karte.js", "PebsWeitergeben"),
                  ("pebs-logs-auswertung-karte.js", "PebsEinblenden")}

# Baustein (leer = immer) → Punkt, der in den Erklärungen stehen muss
ERKLAERT = [
    ("PebsLeiste", "Fragezeichen und Zahnrad", r"Fragezeichen und Zahnrad|<b>(Fragezeichen|Zahnrad)</b>"),
    ("PebsKlappen", "Auf- und Zuklappen", r"Auf- und Zuklappen|Doppelpfeil und reagiert"),
    ("PebsMarkieren", "Markieren und kopieren", r"<b>Markieren und kopieren"),
    ("PebsLeeren", "✕ zum Leeren", r"<b>✕ zum Leeren|✕ zum Leeren[:“]"),
    ("PebsPosition", "Ansicht bleibt stehen", r"<b>Ansicht bleibt stehen|Ansicht bleibt stehen"),
    ("PebsAz", "Auswahllisten von A bis Z", r"A bis Z"),
    ("PebsWeitergeben", "Claude antworten", r"<b>Antworten</b>|Claude antworten"),
    ("PebsZoom", "Mit zwei Fingern zoomen", r"zwei Fingern"),
    ("PebsLaden", "Dokument neu laden", r"Dokument neu laden"),
    ("PebsLeiste", "Volle Breite", r"<b>Volle Breite|ganze Breite des"),
]


def lesen(pfad: str) -> str:
    with open(pfad, encoding="utf-8") as f:
        return f.read()


def karten(repo: str) -> list[str]:
    muster = ["custom_components/*/frontend/*.js", "custom_components/*/www/*.js", "*.js", "dist/*.js"]
    return sorted(f for m in muster for f in glob.glob(os.path.join(repo, m)))


def ohne_kommentare(text: str) -> str:
    return "\n".join(z for z in text.split("\n") if not re.match(r"\s*(//|\*|/\*)", z))


def baustein(text: str, name: str) -> str:
    """Kennung der Fassung (ohne Kommentare und Einrückung), leer = nicht enthalten."""
    m = re.search(rf"^( *)(?:const|class) {name}\b", text, re.M)
    if not m:
        return ""
    ab, ein = text[m.start():], len(m.group(1))
    ende = re.search(rf"^ {{{ein}}}[}}\]][^\n]*$", ab[1:], re.M)
    block = ab[:ende.end() + 1] if ende else ab[:4000]
    block = re.sub(r"\s+", " ", "\n".join(re.sub(r"(^|\s)//.*", "", z) for z in block.split("\n"))).strip()
    return hashlib.md5(block.encode()).hexdigest()[:6]


def pruefen(repo: str, ueblich: dict[str, str]) -> list[str]:
    aus: list[str] = []
    dateien = [(os.path.basename(f), lesen(f)) for f in karten(repo)]
    alles = "\n".join(t for _, t in dateien)
    sicht = ohne_kommentare(alles)

    for name, text in dateien:
        for b in BAUSTEINE:
            k = baustein(text, b)
            if k and ueblich.get(b) and k != ueblich[b] and (name, b) not in EIGENE_FASSUNG:
                aus.append(f"{name}: {b} ist eine andere Fassung als in den meisten Karten")

    for b, punkt, muster in ERKLAERT:
        if re.search(rf"(?:const|class) {b}\b", alles) and not re.search(muster, sicht):
            aus.append(f"Erklärung fehlt: „{punkt}“")

    if re.search(r"(:host|ha-card)\s*\{[^}]*max-width:\s*\d+px", sicht):
        aus.append("Höchstbreite am äußeren Rahmen (volle Breite)")
    kurz = sorted({int(x) for x in re.findall(r"expires:\s*(\d+)", sicht) if int(x) < 3600})
    if kurz:
        aus.append(f"signierter Link gilt zu kurz: {kurz} s (mindestens 3600)")
    for name, text in dateien:
        for nr, z in enumerate(text.split("\n"), 1):
            if re.match(r"\s*(//|\*)", z):
                continue
            if re.search(r"""data-aktion="[^"]*([Oo]effnen|[Bb]eleg|[Dd]ok|[Dd]atei)[^"]*"[^>]*>(<ha-icon[^>]*></ha-icon>)?\s*(Ansehen|ansehen|öffnen)<""", z) and "nsehen(" not in z:
                aus.append(f"Hinweis {name}:{nr}: Knopf „Ansehen“/„öffnen“ ohne gemeinsame Ansicht?")
            if re.search(r"<b>[^\n]*(neuen Tab|neuem Tab|im eigenen Fenster)", z) and not re.search(r"wie früher|Ohne (ihn|den)|Google|claude\.ai", z):
                aus.append(f"Hinweis {name}:{nr}: Hilfetext spricht von neuem Tab/eigenem Fenster – stimmt das noch?")

    for f in glob.glob(os.path.join(repo, "custom_components/*/translations/*.json")):
        if re.search(r"<[A-Za-zÄÖÜäöü]", lesen(f)):
            aus.append(f"{os.path.basename(f)}: spitze Klammern im Text")
    versionen = {}
    for f in glob.glob(os.path.join(repo, "custom_components/*/manifest.json")):
        versionen["manifest.json"] = json.loads(lesen(f)).get("version")
    for name, text in dateien + [("const.py", lesen(f)) for f in glob.glob(os.path.join(repo, "custom_components/*/const.py"))]:
        m = re.search(r"""^\s*(?:const )?VERSION(?:: \w+)?\s*=\s*["'](\d+\.\d+\.\d+)["']""", text, re.M)
        if m and versionen:
            versionen[name] = m.group(1)
    if len(set(versionen.values())) > 1:
        aus.append(f"Versionsnummern ungleich: {versionen}")

    notiz = lesen(os.path.join(repo, "CLAUDE.md")) if os.path.exists(os.path.join(repo, "CLAUDE.md")) else ""
    if not notiz:
        aus.append("CLAUDE.md fehlt")
    else:
        if glob.glob(os.path.join(repo, "custom_components/*")) and "Neustart-Zentrale" not in notiz:
            aus.append("CLAUDE.md nennt die Neustart-Zentrale nicht")
        if "pruefliste.md" not in notiz:
            aus.append("CLAUDE.md verweist nicht auf die Prüfliste")
    if "Haftungsausschluss" not in (lesen(os.path.join(repo, "README.md")) if os.path.exists(os.path.join(repo, "README.md")) else ""):
        aus.append("README ohne Haftungsausschluss")
    if not os.path.exists(os.path.join(repo, "LICENSE")):
        aus.append("LICENSE fehlt")
    return aus


def main(repos: list[str]) -> int:
    repos = [r for r in repos if os.path.isdir(r)]
    if not repos:
        print(__doc__)
        return 2
    hier = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    fassungen: dict[str, collections.Counter] = {b: collections.Counter() for b in BAUSTEINE}
    for r in {hier, *map(os.path.abspath, repos)}:
        for f in karten(r):
            text = lesen(f)
            for b in BAUSTEINE:
                if k := baustein(text, b):
                    fassungen[b][k] += 1
    ueblich = {b: z.most_common(1)[0][0] for b, z in fassungen.items() if z}
    funde = 0
    for r in repos:
        liste = pruefen(r, ueblich)
        funde += len(liste)
        print(f"{'OK  ' if not liste else '--  '}{os.path.basename(os.path.abspath(r))}")
        for z in liste:
            print(f"      {z}")
    return 1 if funde else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
