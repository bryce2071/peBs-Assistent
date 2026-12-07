"""Paket: Versionsnummern gleich, Dienste angemeldet und übersetzt, Übersetzungen gleich aufgebaut, Karte vorhanden."""

import json
import re

from conftest import PAKET
import yaml

KARTE = PAKET / "frontend" / "pebs-assistent-karte.js"
PLATZHALTER = {"{routinen}", "{token}"}


def test_versionen_gleich():
    manifest = json.loads((PAKET / "manifest.json").read_text())["version"]
    const = re.search(r'^VERSION = "([^"]+)"', (PAKET / "const.py").read_text(), re.M).group(1)
    js = re.search(r'const VERSION = "([^"]+)"', KARTE.read_text()).group(1)
    assert manifest == const == js


def test_dienste_angemeldet_und_uebersetzt():
    dienste = yaml.safe_load((PAKET / "services.yaml").read_text())
    const = (PAKET / "const.py").read_text()
    angemeldet = set(re.findall(r'^DIENST_\w+ = "(\w+)"', const, re.M))
    assert angemeldet == set(dienste)
    init = (PAKET / "__init__.py").read_text()
    for name in re.findall(r"^(DIENST_\w+) = ", const, re.M):
        assert name in init, name
    for sprache in ("de", "en"):
        t = json.loads((PAKET / "translations" / f"{sprache}.json").read_text())
        for name, inhalt in dienste.items():
            assert name in t["services"], (sprache, name)
            for feld in ((inhalt or {}).get("fields") or {}):
                assert feld in t["services"][name]["fields"], (sprache, name, feld)


def test_uebersetzungen_gleiche_schluessel():
    def schluessel(d, p=""):
        aus = set()
        for k, v in d.items():
            aus.add(p + k)
            if isinstance(v, dict):
                aus |= schluessel(v, p + k + ".")
        return aus

    de = json.loads((PAKET / "translations" / "de.json").read_text())
    en = json.loads((PAKET / "translations" / "en.json").read_text())
    assert schluessel(de) == schluessel(en)


def test_nur_bekannte_platzhalter():
    """hassfest liest {…} als Platzhalter – nur die vom Dialog gelieferten sind erlaubt."""

    def texte(x):
        if isinstance(x, dict):
            for v in x.values():
                yield from texte(v)
        elif isinstance(x, str):
            yield x

    for sprache in ("de", "en"):
        t = json.loads((PAKET / "translations" / f"{sprache}.json").read_text())
        for s in texte(t):
            assert set(re.findall(r"\{[^}]*\}", s)) <= PLATZHALTER, s
            assert "http" not in s, s  # hassfest: keine Adressen in Übersetzungen


def test_auswahllisten_uebersetzt():
    dienste = yaml.safe_load((PAKET / "services.yaml").read_text())
    for sprache in ("de", "en"):
        t = json.loads((PAKET / "translations" / f"{sprache}.json").read_text())
        for inhalt in dienste.values():
            for feld in ((inhalt or {}).get("fields") or {}).values():
                sel = (feld.get("selector") or {}).get("select")
                if sel and sel.get("translation_key"):
                    assert set(sel["options"]) <= set(t["selector"][sel["translation_key"]]["options"])


def test_karte_und_symbole_vorhanden():
    text = KARTE.read_text()
    assert 'customElements.define("pebs-assistent-karte"' in text
    assert "pebs_assistent/daten" in text or "${DOMAIN}/daten" in text
    for name in ("icon.png", "icon@2x.png"):
        assert (PAKET / "brand" / name).stat().st_size > 1000
    manifest = json.loads((PAKET / "manifest.json").read_text())
    assert manifest["domain"] == "pebs_assistent" and manifest["name"].startswith("peBs ")


def test_keine_kernpakete_in_den_voraussetzungen():
    """hassfest: Pakete, die Home Assistant selbst mitbringt (z. B. Pillow), nicht im Manifest aufführen."""
    manifest = json.loads((PAKET / "manifest.json").read_text())
    assert not [r for r in manifest["requirements"] if r.lower().startswith(("pillow", "aiohttp", "yarl"))]
