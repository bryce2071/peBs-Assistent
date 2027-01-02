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
    js2 = re.search(r'const VERSION = "([^"]+)"', (KARTE.parent / "pebs-paperless-ordnung-karte.js").read_text()).group(1)
    assert manifest == const == js == js2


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


def _karte_ohne_kommentare():
    """Quelltext der Karte ohne Kommentare (die dürfen „<button>“ erwähnen)."""
    text = re.sub(r"/\*.*?\*/", "", KARTE.read_text(), flags=re.S)
    return re.sub(r"(?m)(^|\s)//\s.*$", r"\1", text)


def _methoden(text):
    """Methoden der Karten-Klassen: Name → (Parameter, Rumpf); gleichnamige aus mehreren Klassen zusammen."""
    aus = {}
    muster = r"^  (?:async |static |get )?(_\w+)\(([^)\n]*)\) \{(?:\n(.*?)^  \}$|([^\n]*)\}$)"
    for m in re.finditer(muster, text, re.M | re.S):
        name, param, rumpf, einzeilig = m.groups()
        p, r = aus.get(name, ("", ""))
        aus[name] = (f"{p} {param}", r + (rumpf if rumpf is not None else einzeilig))
    return aus


def _aufrufe(stueck):
    """this._methode(…) in einem Stück Quelltext: [(Name, Argumente)]."""
    aus = []
    for m in re.finditer(r"this\.(_\w+)\(", stueck):
        i, tiefe = m.end(), 1
        while tiefe and i < len(stueck):
            tiefe += {"(": 1, ")": -1}.get(stueck[i], 0)
            i += 1
        aus.append((m.group(1), stueck[m.end():i - 1]))
    return aus


def test_kein_knopf_im_knopf():
    """Ein <button> in einem <button> beendet der Browser schon vor dem inneren Knopf: Im Kopf eines Eintrags
    (button.d-kopf) rutschten so der Rest der Kopfzeile, der Pfeil und das Aufgeklappte aus dem Rahmen – „der Rahmen
    geht nicht ganz herum“ (Chip der Kostenaufstellung, behoben in 1.62.2). Geprüft wird jeder Knopf der Karte samt
    allem, was er (auch über weitere Methoden) hineinschreibt. Chips, die woanders Knöpfe sind, haben den Parameter
    imKopf (Tags aus kopfKnopf) und werden in einem Knopf mit true aufgerufen."""
    text = _karte_ohne_kommentare()
    methoden = _methoden(text)
    assert {"_dokHtml", "_mailHtml", "_kostenChip", "_einkaufChip"} <= set(methoden)
    koepfe = 0
    for m in re.finditer(r"<button\b", text):
        ende = text.find("</button>", m.end())
        block = text[m.end():ende]
        zeile = text.count("\n", 0, m.start()) + 1
        koepfe += 'class="d-kopf"' in block[:40]
        assert "<button" not in block, f"Zeile {zeile}: <button> im <button>"
        offen, gesehen = _aufrufe(block), set()
        while offen:
            name, args = offen.pop()
            if name in gesehen or name not in methoden:
                continue
            gesehen.add(name)
            param, rumpf = methoden[name]
            if "imKopf" in param:
                assert re.search(r"\btrue\s*$", args), f"Zeile {zeile}: this.{name}({args}) im Knopf ohne imKopf = true"
            assert "<button" not in rumpf, f"Zeile {zeile}: this.{name}(…) baut einen <button> – im Knopf nicht erlaubt"
            offen += _aufrufe(rumpf)
    assert koepfe >= 2  # Kopf von Dokument und Mail


def test_arbeitsanweisung_verweist_auf_aufgaben_anleitung():
    """Ab 1.70.0: Die Regeln zu Ausnahmen und Alter stehen in logik.AUFGABEN_ANLEITUNG (kommt mit offene_dokumente und
    offene_auftraege) – in der Arbeitsanweisung nur die Verweise (sie ist an der 20.000-Zeichen-Grenze)."""
    voll = (ANWEISUNG / "arbeitsanweisung.md").read_text(encoding="utf-8")
    assert voll.count("aufgaben_anleitung") >= 2 and "„hat_sich_erledigt“" in voll and "personen" in voll


def test_arbeitsanweisung_verweist_auf_labor_anleitung():
    """Ab 1.74.0: Die Regeln für Laborbefunde stehen in logik.LABOR_ANLEITUNG (kommt mit offene_dokumente, wenn es peBs
    Laborwerte gibt) – in der Arbeitsanweisung nur der Verweis in Schritt 2s; Claude braucht keinen neuen Dienst."""
    voll = (ANWEISUNG / "arbeitsanweisung.md").read_text(encoding="utf-8")
    assert "s) **labor**" in voll and "labor_anleitung" in voll
    kurz = (ANWEISUNG / "aufgabe.md").read_text(encoding="utf-8")
    assert "labor_belege" not in kurz and "labor_nachholen" not in kurz  # nur für peBs Laborwerte, nicht für Claude



def test_dubletten_alle_einblendbar():
    """Ab 1.107.0: jede Meldung „war eine Dublette“ lässt sich einblenden; gesammelt bestätigt wird nur Sichtbares."""
    karte = (PAKET / "frontend" / "pebs-assistent-karte.js").read_text(encoding="utf-8")
    assert "Einstellungen › Dubletten)" not in karte  # kein Verweis mehr woandershin
    assert "rücken nach, sobald du oben" not in karte
    for wo, aktion in (("dub", "dub-alle"), ("ent", "entmeld-alle")):
        assert f'this._dubMehrHtml("{wo}"' in karte
        assert f'a === "{aktion}"' in karte
    assert "Diese ${sicht.length} OK" in karte


def test_keine_antwort_nur_ohne_antwort():
    """Ab 1.108.1: „keine Antwort“ unter „Zu entscheiden“ steht nur bei Integrationen, die wirklich nicht (mit ok)
    antworten. In 1.106.0 bis 1.108.0 hing das „else“ an der Abfrage nach den Auswahllisten des Belegformulars – jede
    Integration ohne solche Listen bekam zusätzlich einen roten Kasten „keine Antwort“."""
    karte = KARTE.read_text(encoding="utf-8")
    assert "if (res?.ok && res.beleg_listen)" not in karte
    stelle = karte.index("if (res.beleg_listen) this._belegListen = res.beleg_listen;")
    danach = karte[stelle:stelle + 400]
    assert danach.index("} else aus.push(") < danach.index("catch (err)")


def test_gruppe_oben_steht_zuerst():
    """Ab 1.111.0: Bereiche mit `oben` stehen in „Zu tun“ als Allererstes, die anderen unter „Zu entscheiden“."""
    karte = (PAKET / "frontend" / "pebs-assistent-karte.js").read_text(encoding="utf-8")
    anfang = karte.index("  _zuTunHtml() {")
    teil = karte[anfang:karte.index("\n  }\n", anfang)]
    oben, hier, rest = (teil.index(x) for x in ('this._entsHtml(null, "oben")', "this._zuTunUebersicht(offen)",
                                                'this._entsHtml(null, "rest")'))
    assert oben < hier < rest
    assert 'if (!k && teil && (teil === "oben") !== !!g.oben) continue;' in karte


def test_vorschau_haengt_nicht():
    """Dokumente kommen nur über den Baustein PebsLaden (Zeitgrenze, neuer Versuch, „Neu laden“) – nie mit eigenem fetch,
    das hängen bleiben kann (Anlass 2.1.2027: „Wird geladen …“ blieb stehen)."""
    karte = KARTE.read_text(encoding="utf-8")
    assert karte.count("getDocument(") == 1 and karte.count("await fetch(s.path") == 1
    assert "await PebsLaden.los(" in karte and "PebsLaden.stopp(" in karte


def test_blaetter_wie_ein_pdf():
    """Ab 1.124.0: Word, Excel, Text und Listen werden zu Seiten, die sich wie ein PDF verhalten – und nur dort gesetzt."""
    ordner = KARTE.parent
    blaetter = (ordner / "pebs-blaetter.js").read_text(encoding="utf-8")
    ansicht = (ordner / "pebs-ansehen.js").read_text(encoding="utf-8")
    karte = KARTE.read_text(encoding="utf-8")
    for teil in ("numPages:", "getPage(nr)", "getViewport:", "render({ canvas", "destroy()"):
        assert teil in blaetter, teil
    assert "innerHTML" not in blaetter and "eval(" not in blaetter  # fremde Dateien werden nur gelesen, nie eingesetzt
    assert "./pebs-blaetter.js${new URL(import.meta.url).search}" in ansicht  # gleiche Nummer wie die Ansicht (Cache)
    assert "alsSeiten(daten, typ)" in karte and "liste(hass, { titel, html, quer })" in karte
    assert "data-pebs-kein-zoom" in karte and "}, { passive: true });" in karte
