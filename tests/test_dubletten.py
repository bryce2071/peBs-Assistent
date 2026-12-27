"""Dubletten (ab 1.87.0): sicher Doppeltes kommt ohne Aufgabe weg, Unsicheres wird gefragt. Alles frei erfunden."""

import hashlib

import pytest

from conftest import AUSWERTUNG, dienst, einrichten, fertig
from custom_components.pebs_assistent import dubletten_logik as DL

IMPORT = "/home/Drive/HA Dokumentenimport"
TEXT = """Stadtwerke Musterstadt GmbH
Beispielweg 1, 12345 Musterstadt
Jahresablesung der Zähler, Schreiben Nr. 2026-0815
Sehr geehrte Kundin, sehr geehrter Kunde,
wir haben Sie am 14.12.2026 leider nicht angetroffen. Bitte melden Sie uns die Stände Ihrer Zähler
innerhalb von zwei Werktagen. Ohne Meldung schätzen wir den Verbrauch.
Mit freundlichen Grüßen Ihre Stadtwerke Musterstadt"""


async def hoch(kern, name, inhalt, **kw):
    erg = await kern.async_hochladen(inhalt, name, von="Peter", **kw)
    await fertig(kern)
    return erg["id"]


def offene(kern):
    return [a for d in kern.daten["dokumente"].values() for a in d["aufgaben"] if not a.get("erledigt")]


def test_vergleichen():
    v = DL.vergleichen
    assert v(TEXT, 2, TEXT.replace("\n", "  "), 2) == ("sicher", 100)  # Umbrüche zählen nicht
    assert v(TEXT, 2, TEXT, 1)[0] == "unsicher"  # andere Seitenzahl
    assert v(TEXT, 2, TEXT, None)[0] == "sicher"
    assert v("Kurz 1", 1, "Kurz 1", 1) == ("", 0)
    assert v("", 1, "", 1) == ("", 0)
    assert v(TEXT, 2, TEXT.replace("freundlichen", "freund1ichen".replace("1", "i")), 2)[0] == "unsicher"  # Lesefehler
    assert v(TEXT, 2, TEXT.replace("14.12.2026", "14.12.2025"), 2) == ("", 0)  # anderes Jahr = anderes Schreiben
    brief = TEXT.replace("Kundin", "Anna")
    assert v(brief, 2, brief.replace("Anna", "Berta"), 2, ["Anna Muster", "Berta Muster"]) == ("", 0)


def test_suchstellen():
    s = DL.suchstellen(TEXT)
    assert 1 < len(s) <= DL.SUCHSTELLEN and all(x in TEXT for x in s) and "2026-0815" in " ".join(s)
    assert DL.suchstellen("") == [] and all(x in "wort " * 90 for x in DL.suchstellen("wort " * 90))


@pytest.mark.asyncio
async def test_gleicher_text_geht_weg_und_kommt_zurueck(hass, paperless, webdav):
    paperless.text = TEXT
    kern = await einrichten(hass, paperless, webdav)
    alt = await hoch(kern, "Brief.pdf", b"%PDF-1.4 eins")
    await dienst(hass, "auswertung_speichern", id=alt, auswertung=AUSWERTUNG)
    aufgaben = len(offene(kern))
    neu = await hoch(kern, "Brief nochmal.pdf", b"%PDF-1.4 zwei")
    assert list(kern.daten["dokumente"]) == [alt] and len(offene(kern)) == aufgaben
    assert paperless.geloescht == [102] and 101 in paperless.dokumente
    assert f"{IMPORT}/Brief nochmal.pdf" not in webdav.dateien and f"{IMPORT}/Brief.pdf" in webdav.dateien
    assert neu not in kern._laufend  # noqa: SLF001
    (m,) = kern.ergebnis()["dubletten"]
    assert m["original"] == 101 and m["dok"] == alt and not m["gesehen"] and m["zurueckholbar"]
    assert m["orte"] == ["Paperless (Papierkorb)", "Synology Drive"]

    erg = await dienst(hass, "dublette", aktion="zurueck", id=m["id"])
    await fertig(kern)
    d = kern.daten["dokumente"][erg["id"]]
    assert erg["ok"] and d["paperless_id"] == 102 and d["status"] == "wartet" and 102 in paperless.dokumente
    assert not (await dienst(hass, "dublette", aktion="zurueck", id=m["id"]))["ok"]
    assert kern.ergebnis()["dubletten"][0]["gesehen"]


@pytest.mark.asyncio
async def test_original_nur_in_paperless(hass, paperless, webdav):
    """Das vorhandene Exemplar steht nicht (mehr) in der Liste – trotzdem erkannt."""
    paperless.text = TEXT
    paperless.dokumente[50] = {"id": 50, "title": "Ablesung", "content": TEXT, "tags": [], "page_count": 1}
    kern = await einrichten(hass, paperless, webdav)
    await hoch(kern, "Brief.pdf", b"%PDF-1.4 eins")
    assert not kern.daten["dokumente"] and paperless.geloescht == [101]
    assert kern.ergebnis()["dubletten"][0]["titel"] == "Ablesung"
    # für eine Integration hochgeladen, die das vorhandene nicht kennt: normal weiter
    d = await hoch(kern, "Brief2.pdf", b"%PDF-1.4 zwei", ziel="krankenkasse")
    assert kern.daten["dokumente"][d]["status"] == "wartet" and paperless.geloescht == [101]


@pytest.mark.asyncio
async def test_gleiche_datei(hass, paperless, webdav):
    inhalt = b"%PDF-1.4 kurz"
    paperless.dokumente[77] = {"id": 77, "title": "Alt", "content": "kurz", "tags": [],
                               "md5": hashlib.sha256(inhalt).hexdigest(), "added": "2020-01-01T10:00:00+01:00"}
    kern = await einrichten(hass, paperless, webdav)
    await hoch(kern, "Kurz.pdf", inhalt)
    assert not kern.daten["dokumente"] and paperless.geloescht == [] and not webdav.dateien
    (m,) = kern.ergebnis()["dubletten"]
    assert m["geloescht"] is None and m["zurueckholbar"]
    # eben erst angekommen (eigener Upload nach einer Zeitüberschreitung): keine Dublette
    paperless.dokumente[77]["added"] = "2099-01-01T10:00:00+01:00"
    d = await hoch(kern, "Kurz.pdf", inhalt)
    assert kern.daten["dokumente"][d]["status"] == "wartet"


@pytest.mark.asyncio
async def test_unsicher_fragt_einmal(hass, paperless, webdav):
    paperless.text = TEXT
    kern = await einrichten(hass, paperless, webdav)
    alt = await hoch(kern, "Brief.pdf", b"%PDF-1.4 eins")
    paperless.text = TEXT.replace("leider", "leiber")
    neu = await hoch(kern, "Scan.pdf", b"%PDF-1.4 zwei")
    d = kern.daten["dokumente"][neu]
    assert d["dublette_frage"]["id"] == 101 and [a["system"] for a in d["aufgaben"]] == ["dublette"]
    assert paperless.geloescht == [] and not kern.ergebnis()["dubletten"]
    await dienst(hass, "auswertung_speichern", id=neu, auswertung=AUSWERTUNG)
    assert sum(a.get("system") == "dublette" for a in d["aufgaben"]) == 1  # bleibt nach der Auswertung
    assert (await dienst(hass, "dublette", aktion="nein", id=neu))["ok"]
    assert "dublette_frage" not in d and not any(a.get("system") for a in d["aufgaben"])

    drei = await hoch(kern, "Scan3.pdf", b"%PDF-1.4 drei")  # Text wie Scan.pdf
    assert drei not in kern.daten["dokumente"] and paperless.geloescht == [103]
    paperless.text = TEXT.replace("Verbrauch", "Verbrauoh")
    vier = await hoch(kern, "Scan4.pdf", b"%PDF-1.4 vier")
    assert (await dienst(hass, "dublette", aktion="ja", id=vier))["ok"]
    assert set(kern.daten["dokumente"]) == {alt, neu} and paperless.geloescht == [103, 104]


@pytest.mark.asyncio
async def test_claude_meldet_doppel(hass, paperless, webdav):
    """dublette_von: gelöscht wird nur, was der eigene Vergleich bestätigt – sonst Frage."""
    kern = await einrichten(hass, paperless, webdav)
    paperless.text = TEXT
    await hoch(kern, "A.pdf", b"%PDF-1.4 a")
    paperless.text = TEXT.replace("0815", "0816")
    b = await hoch(kern, "B.pdf", b"%PDF-1.4 b")
    erg = await dienst(hass, "auswertung_speichern", id=b, auswertung={**AUSWERTUNG, "dublette_von": 101})
    assert erg["ok"] and not erg.get("dublette") and kern.daten["dokumente"][b]["dublette_frage"]["art"] == "claude"
    c = await hoch(kern, "C.pdf", b"%PDF-1.4 c" + b"x")
    assert c not in kern.daten["dokumente"]  # wie B
    paperless.text = TEXT.replace("0815", "0817")
    e = await hoch(kern, "E.pdf", b"%PDF-1.4 e")
    paperless.dokumente[int(kern.daten["dokumente"][e]["paperless_id"])]["content"] = TEXT  # Text inzwischen gleich
    erg = await dienst(hass, "auswertung_speichern", id=e, auswertung={**AUSWERTUNG, "dublette_von": "#101"})
    assert erg["dublette"] and e not in kern.daten["dokumente"]


@pytest.mark.asyncio
async def test_paperless_fehler_loescht_nichts(hass, paperless, webdav):
    paperless.text = TEXT
    kern = await einrichten(hass, paperless, webdav)
    await hoch(kern, "A.pdf", b"%PDF-1.4 a")

    async def kaputt(**_k):
        raise paperless.quellen.QuellenFehler("weg")

    paperless.liste = kaputt
    b = await hoch(kern, "B.pdf", b"%PDF-1.4 b")
    assert kern.daten["dokumente"][b]["status"] == "wartet" and paperless.geloescht == []


@pytest.mark.asyncio
async def test_direkt_in_paperless_gleiche_datei(hass, paperless, webdav):
    kern = await einrichten(hass, paperless, webdav)
    await kern.pl_eingang.pruefen()
    await hoch(kern, "A.pdf", b"%PDF-1.4 a")
    paperless.direkt(300, "Scan", datei=b"%PDF-1.4 a", stunden_alt=0)
    await kern.pl_eingang.pruefen()
    await fertig(kern)
    assert paperless.geloescht == [300] and len(kern.daten["dokumente"]) == 1
    assert kern.ergebnis()["dubletten"][0]["geloescht"] == 300
