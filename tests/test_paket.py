"""Paket: Versionsnummern gleich, Dienste angemeldet und übersetzt, Übersetzungen gleich aufgebaut, Karte vorhanden."""

import json
import re

from conftest import PAKET
import yaml

KARTE = PAKET / "frontend" / "pebs-assistent-karte.js"
PLATZHALTER = {"{routinen}", "{token}", "{nr}"}  # {nr}: Name der Seitenbilder (translation_placeholders)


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


# ---------------------------------------------------------------- Anweisung für die Claude-Aufgabe

ANWEISUNG = PAKET / "anweisung"


def _erlaubte_dienste(text):
    """Dienste aus „pebs_assistent: a, b; pebs_versicherungen: c …“ im kurzen Text (feste Regeln)."""
    zeile = re.search(r"In Home Assistant nur diese Dienste – (.+?)\. Keine anderen", text, re.S).group(1)
    erlaubt = set()
    for teil in zeile.split(";"):
        domain, _, namen = teil.strip().partition(":")
        erlaubt |= {f"{domain.strip()}.{n.strip()}" for n in namen.split(",") if n.strip()}
    return erlaubt


def test_kurzer_text_erlaubt_alle_dienste_der_arbeitsanweisung():
    kurz = (ANWEISUNG / "aufgabe.md").read_text(encoding="utf-8")
    voll = (ANWEISUNG / "arbeitsanweisung.md").read_text(encoding="utf-8")
    mail = (PAKET / "mail_logik.py").read_text(encoding="utf-8")  # mail_anleitung kommt mit offene_dokumente
    erlaubt = _erlaubte_dienste(kurz)
    assert "pebs_assistent.anweisung" in erlaubt
    genutzt = set(re.findall(r"\b(pebs_(?:assistent|versicherungen|hausanalyse)\.[a-z_]+)", voll + mail))
    # die Liste am Anfang der Arbeitsanweisung muss ebenfalls in den festen Regeln stehen
    genutzt |= _erlaubte_liste_voll(voll)
    assert genutzt <= erlaubt, f"In den festen Regeln fehlen: {sorted(genutzt - erlaubt)}"
    # alle erlaubten Dienste des Assistenten gibt es wirklich
    dienste = set(yaml.safe_load((PAKET / "services.yaml").read_text()))
    assert {d.split(".", 1)[1] for d in erlaubt if d.startswith("pebs_assistent.")} <= dienste


def _erlaubte_liste_voll(voll):
    zeile = re.search(r"In Home Assistant rufst du nur diese Dienste auf – (.+?)\. Keine anderen", voll, re.S).group(1)
    erlaubt = set()
    for teil in zeile.split(";"):
        domain, _, namen = teil.strip().partition(":")
        erlaubt |= {f"{domain.strip()}.{n.strip()}" for n in namen.split(",") if n.strip()}
    return erlaubt


def test_vergleich_regeln_kommen_mit_den_daten():
    """Schritt 2n verweist auf vergleich_anleitung; die nutzt nur Dienste, die die festen Regeln erlauben."""
    from custom_components.pebs_assistent import logik

    voll = (ANWEISUNG / "arbeitsanweisung.md").read_text(encoding="utf-8")
    kurz = (ANWEISUNG / "aufgabe.md").read_text(encoding="utf-8")
    assert "vergleich_anleitung" in voll
    genutzt = {f"pebs_assistent.{d}" for d in re.findall(r"\b(paperless_suchen|kontoauszug_suchen)\b",
                                                         logik.VERGLEICH_ANLEITUNG)}
    assert genutzt == {"pebs_assistent.paperless_suchen", "pebs_assistent.kontoauszug_suchen"}
    assert genutzt <= _erlaubte_dienste(kurz)


def test_arbeitsanweisung_laesst_sich_selbst_einfuegen():
    """Unter 20.000 Zeichen – auch wenn der Editor auf claude.ai Zeilenumbrüche doppelt zählt."""
    voll = (ANWEISUNG / "arbeitsanweisung.md").read_text(encoding="utf-8").strip()
    voll = voll.replace("<Name>", "Mustermann").replace("<Bundesland>", "Baden-Württemberg")
    assert len(voll) + voll.count("\n") < 20000
    assert voll.rstrip().endswith("Keine weiteren Nachrichten.")


def test_vorlage_enthaelt_den_kurzen_text():
    kurz = (ANWEISUNG / "aufgabe.md").read_text(encoding="utf-8").strip()
    vorlage = (PAKET.parent.parent / "docs" / "auswertung-vorlage.md").read_text(encoding="utf-8")
    assert kurz in vorlage
    for platzhalter in ("<Name>", "<Bundesland>"):
        assert platzhalter in kurz
