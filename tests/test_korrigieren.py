"""Ab 1.88.0: Verarbeitetes aus dem Dokument heraus korrigieren und Geräte melden. Alles erfunden."""

from conftest import AUSWERTUNG, dienst, einrichten, fertig
import pytest

from custom_components.pebs_assistent import logik
from custom_components.pebs_assistent import verbund_logik as VL

ID = "d1a2b3c4d5e"
PDF = b"%PDF-1.4\n% Testdokument\n"


def _dok(kern, **mehr):
    kern.daten["dokumente"][ID] = {
        "id": ID, "name": "a.pdf", "paperless_id": 77, "status": "ausgewertet", "schritte": {"paperless": {"ok": True}},
        "auswertung": {"titel": "Muster", "eckdaten": []}, "ablage": {}, "weitergaben": [], "aufgaben": [], **mehr}
    return kern.daten["dokumente"][ID]


class Kasten:
    """Erfundene Integration mit verbund_korrektur."""

    def __init__(self, hass, domain, *, posten=None, orte=None, **stand):
        self.posten, self.stand, self.aufrufe = posten or [], stand, []

        async def korrektur(call):
            d = dict(call.data)
            if d["aktion"] == "stand":
                return {"ok": True, "name": f"peBs {domain}", "posten": self.posten, **self.stand}
            self.aufrufe.append(d)
            for p in self.posten:
                if p["id"] == d.get("id"):
                    p["weg"] = d["aktion"] == "weg"
            return {"ok": True, "text": "Gemerkt."}

        async def suchen(_call):
            return {"ok": True, "name": f"peBs {domain}", "treffer": orte or []}

        hass.services.async_register(domain, "verbund_korrektur", korrektur)
        hass.services.async_register(domain, "verbund_suchen", suchen)


def test_posten_einsetzen():
    ziele = [{"domain": "a", "name": "A", "status": "ok", "text": "", "orte": [{"id": "x", "titel": "X", "text": ""},
                                                                               {"id": "y", "titel": "Y", "text": ""}]}]
    VL.posten_einsetzen(ziele, "a", "A", [{"id": "k1", "treffer": "y", "weg_text": "Nein", "text": "neu"},
                                          {"id": "k2", "titel": "Z", "weg": True}])
    x, y, z = ziele[0]["orte"]
    assert "korrektur" not in x and y["korrektur"]["id"] == "k1" and y["text"] == "neu"
    assert z["titel"] == "Z" and z["korrektur"]["weg"] and ziele[0]["status"] == "ok"
    VL.posten_einsetzen(ziele, "a", "A", [{"id": "g", "titel": "Ganzes Dokument", "weg": True}])
    assert [o["titel"] for o in ziele[0]["orte"]] == ["Ganzes Dokument"] and ziele[0]["status"] == "weg"
    VL.posten_einsetzen(ziele, "b", "B", [])
    assert len(ziele) == 1
    VL.posten_einsetzen(ziele, "b", "B", [{"id": "k", "titel": "Weg", "weg": True}])
    assert ziele[1]["status"] == "weg" and ziele[1]["orte"][0]["korrektur"]["weg"]


@pytest.mark.asyncio
async def test_zuruecknehmen_aendern_und_weitergeben(hass, paperless, webdav):
    kern = await einrichten(hass, paperless, webdav)
    dok = _dok(kern, ziele=["versicherungen"], weitergaben=[
        {"ziel": "versicherungen", "status": "ok", "text": "An peBs Versicherungen übergeben.", "name": "peBs V"}])
    v = Kasten(hass, "pebs_versicherungen", posten=[{"id": "paperless:77", "titel": "Dokument", "weg": False,
                                                     "weg_text": "Keine Versicherung", "wahl": [{"wert": "v2", "name": "Zwei"}]}],
               orte=[{"bezug": "paperless:77", "id": "v1", "titel": "Vertrag: Eins"}])
    k = Kasten(hass, "pebs_kosten", annehmen="direkt", annehmen_wahl=[{"wert": "g1", "name": "Haus"}])
    Kasten(hass, "pebs_einkaeufe", annehmen="lesen", lesen_hinweis="Füll das Feld einkauf.")
    r = await dienst(hass, "verteilung", id=ID)
    [z] = r["ziele"]
    assert z["orte"][0]["titel"] == "Vertrag: Eins" and z["orte"][0]["korrektur"]["weg_text"] == "Keine Versicherung"
    assert {m["domain"] for m in r["moeglich"]} >= {"pebs_kosten", "pebs_einkaeufe"}
    assert "pebs_versicherungen" not in {m["domain"] for m in r["moeglich"]}
    r = await dienst(hass, "korrigieren", id=ID, domain="pebs_versicherungen", aktion="aendern", eintrag="paperless:77",
                     wert="v2")
    assert r["ok"] and v.aufrufe[-1]["wert"] == "v2" and v.aufrufe[-1]["paperless_id"] == 77
    r = await dienst(hass, "korrigieren", id=ID, domain="pebs_versicherungen", aktion="weg", eintrag="paperless:77")
    assert r["ok"] and dok["ziele_antwort"] == {"versicherungen": "nein"} and not dok["weitergaben"] and not dok["ziele"]
    r = await dienst(hass, "korrigieren", id=ID, domain="pebs_versicherungen", aktion="zurueck", eintrag="paperless:77")
    assert r["ok"] and not dok["ziele_antwort"]
    # annehmen: mit Auswahl, sonst Rückfrage; „lesen“ wertet gezielt neu aus
    assert not (await dienst(hass, "korrigieren", id=ID, domain="pebs_kosten", aktion="annehmen"))["ok"]
    r = await dienst(hass, "korrigieren", id=ID, domain="pebs_kosten", aktion="annehmen", wert="g1")
    assert r["ok"] and k.aufrufe[-1]["angaben"]["titel"] == "Muster"
    r = await dienst(hass, "korrigieren", id=ID, domain="pebs_einkaeufe", aktion="annehmen")
    assert r["ok"] and dok["warte_auf_neu"] and dok["ziel_wunsch"][0]["hinweis"] == "Füll das Feld einkauf."
    for falsch in ({"domain": "gibtsnicht", "aktion": "weg"}, {"domain": "pebs_kosten", "aktion": "quatsch"},
                   {"domain": "pebs_kosten", "aktion": "weg"}, {"domain": "pebs_assistent", "aktion": "weg"}):
        assert not (await dienst(hass, "korrigieren", id=ID, **falsch))["ok"]


@pytest.mark.asyncio
async def test_steuer_heraus_und_wieder_hinein(hass, paperless, webdav):
    kern = await einrichten(hass, paperless, webdav)
    _dok(kern)["auswertung"]["steuer"] = {"relevant": True, "jahr": 2026, "posten": [{"bereich": "sonstiges"}]}
    eigen = (await dienst(hass, "verteilung", id=ID))["eigen"]
    assert eigen[0]["korrektur"]["id"] == "steuer"
    assert (await dienst(hass, "korrigieren", id=ID, domain="pebs_assistent", aktion="weg", eintrag="steuer"))["ok"]
    assert (await dienst(hass, "verteilung", id=ID))["eigen"][0]["korrektur"]["weg"]
    assert (await dienst(hass, "korrigieren", id=ID, domain="pebs_assistent", aktion="zurueck", eintrag="steuer"))["ok"]
    assert (await dienst(hass, "verteilung", id=ID))["eigen"][0]["titel"] == "Steuer 2026"


def test_geraete_pruefen():
    g = logik.geraete_pruefen([{"name": "Muster XS", "menge": "2", "kaufpreis": 19.999, "sicherheit": "hoch", "x": 1},
                               {"modell": "M1", "sicherheit": "egal", "menge": -1}, {"hersteller": "nur"}, "x"])
    assert g == [{"name": "Muster XS", "menge": 2, "kaufpreis": 20.0, "sicherheit": "hoch"},
                 {"modell": "M1", "name": "M1", "sicherheit": "mittel"}]
    assert logik.geraete_pruefen(None) == [] and "Verbrauchsmaterial" in logik.GERAETE_ANLEITUNG


@pytest.mark.asyncio
async def test_geraete_gehen_an_die_geraeteverwaltung(hass, paperless, webdav):
    kern = await einrichten(hass, paperless, webdav)
    erg = await kern.async_hochladen(PDF, "Rechnung.pdf", von="Max")
    await fertig(kern)
    assert "geraete_anleitung" not in await dienst(hass, "offene_dokumente")
    gemeldet, stand = [], {"kaputt": True}

    async def erkannt(call):
        gemeldet.append(dict(call.data))
        if stand["kaputt"]:
            raise RuntimeError("startet noch")
        return {"ok": True, "text": "Gerät angelegt."}

    hass.services.async_register("pebs_geraeteverwaltung", "geraete_erkannt", erkannt)
    dok = kern.daten["dokumente"][erg["id"]]
    dok["ziel_wunsch"] = [{"domain": "x", "name": "peBs X", "hinweis": "Füll y."}]
    offen = await dienst(hass, "offene_dokumente")
    assert offen["geraete_anleitung"] and offen["dokumente"][0]["wunsch"] == ["peBs X: Füll y."]
    mit = dict(AUSWERTUNG, geraete=[{"name": "Muster XS 100", "sicherheit": "hoch"}])
    r = await dienst(hass, "auswertung_speichern", id=erg["id"], auswertung=mit)
    assert r["ok"] and not r["geraete"]["ok"] and "ziel_wunsch" not in dok
    stand["kaputt"] = False
    await kern._takt()
    await kern._takt()
    assert len(gemeldet) == 2 and dok["geraete_stand"]["ok"] and gemeldet[-1]["geraete"][0]["name"] == "Muster XS 100"
    assert gemeldet[-1]["paperless_id"] == dok["paperless_id"] and "eckdaten" in gemeldet[-1]
    r = await dienst(hass, "auswertung_speichern", id=erg["id"], auswertung=AUSWERTUNG)  # jetzt kein Gerät mehr
    assert r["ok"] and gemeldet[-1]["geraete"] == [] and "geraete_stand" not in dok
