"""Belegformular (ab 1.106.0, mit peBs Einkäufe ab 1.14.0): Ein Kassenbeleg bekommt seine Tags in Paperless erst nach
dem Abschließen des Formulars – aus den Kategorien; bis dahin bleibt er für die Paperless-Ordnung tabu. Alles erfunden."""

import pytest

from conftest import dienst, einrichten, fertig
from custom_components.pebs_assistent import logik, ordnung_ablauf
from test_einkauf import BON, EINKAUF, HEUTE, PDF


def _formular_anmelden(hass):
    async def beleg(_call):
        return {"ok": True}

    hass.services.async_register("pebs_einkaeufe", "beleg", beleg)


def test_einkauf_kopf_und_rest():
    roh = dict(EINKAUF, mwst="0,61", netto=6.12, brutto="6,73", vermerk="Karte",
               rest="Vielen Dank\n\nKarte 1234567890123456\n  Musterstadt  ")
    e, _h, _p = logik.einkauf_pruefen(roh, HEUTE)
    assert (e["mwst"], e["netto"], e["brutto"], e["vermerk"]) == (0.61, 6.12, 6.73, "karte")
    assert e["rest"].split("\n") == ["Vielen Dank", "Karte [Nummer]", "Musterstadt"]
    e, _h, _p = logik.einkauf_pruefen(dict(EINKAUF, vermerk="irgendwie"), HEUTE)
    assert "vermerk" not in e and "mwst" not in e and "rest" not in e
    regel = logik.EINKAUF_ANLEITUNG
    assert "mwst" in regel and "vermerk" in regel and "rest:" in regel and "paperless.tags" in regel


def test_beleg_stand_sauber_und_ordnung():
    roh = [{"paperless_id": "101", "stand": "abgeschlossen", "tags": ["Lotto", "Lotto", "_neu", " Auto "]},
           {"paperless_id": 102, "stand": "offen", "tags": ["Lotto"]}, {"paperless_id": 103, "stand": "abgeschlossen"},
           {"paperless_id": 0, "stand": "offen"}, {"paperless_id": 104, "stand": "egal"}, "x"]
    assert logik.beleg_stand_sauber(roh) == [
        {"paperless_id": 101, "stand": "abgeschlossen", "tags": ["Lotto", "Auto"]},
        {"paperless_id": 102, "stand": "offen", "tags": None},
        {"paperless_id": 103, "stand": "abgeschlossen", "tags": None}]
    # offene Belege fallen aus den Befunden der Paperless-Ordnung
    o = {"befunde": [
        {"id": "ordnung_posteingang", "anzahl": 2, "aktion": {"was": "posteingang"},
         "dokumente": [{"id": 101, "fehlt": ["tag"]}, {"id": 200, "fehlt": ["tag"]}], "beispiele": []},
        {"id": "ordnung_ohne_tags", "anzahl": 1, "aktion": {"was": "tags"}, "dokumente": [{"id": 101}]},
        {"id": "ordnung_namen", "anzahl": 3}]}
    assert ordnung_ablauf.ohne_belege(o, {101}) == 2
    assert [b["id"] for b in o["befunde"]] == ["ordnung_posteingang", "ordnung_namen"]
    assert o["befunde"][0]["anzahl"] == 1 and [d["id"] for d in o["befunde"][0]["dokumente"]] == [200]
    assert ordnung_ablauf.ohne_belege(o, set()) == 0


@pytest.mark.asyncio
async def test_tags_erst_nach_dem_abschliessen(hass, paperless, webdav):
    kern = await einrichten(hass, paperless, webdav)
    _formular_anmelden(hass)
    paperless.namen_daten["tags"]["Lebensmittel"] = 31
    erg = await kern.async_hochladen(PDF, "Bon.pdf", von="Pia")
    await fertig(kern)
    bon = dict(BON, paperless=dict(BON["paperless"], tags=["Haus"]))
    antwort = await dienst(hass, "auswertung_speichern", id=erg["id"], auswertung=bon)
    assert antwort["ok"], antwort
    await fertig(kern)
    dok = kern.daten["dokumente"][erg["id"]]
    pid = dok["paperless_id"]
    # Claudes Tags aus der Auswertung werden nicht gesetzt – der Beleg wartet im Posteingang auf sein Formular
    assert 7 not in paperless.dokumente[pid]["tags"]
    assert kern.beleg_stand(pid) == "offen" and kern.belege_offen() == {pid}
    stand = await dienst(hass, "dokument_stand", paperless_ids=[pid, 999])
    assert stand["dokumente"][str(pid)]["beleg"] == "offen" and "999" not in stand["dokumente"]
    # er schließt sich auch nicht von selbst ab, solange das Formular offen ist
    assert kern._nichts_grund(dok, HEUTE, HEUTE.isoformat()) == "beleg"  # noqa: SLF001
    # peBs Einkäufe meldet: offen (nichts passiert), dann abgeschlossen mit den Tags aus den Kategorien
    r = await dienst(hass, "beleg_stand", belege=[{"paperless_id": pid, "stand": "offen"}])
    assert r["ok"] and r["ok_ids"] == [pid] and ("tags", "Lotto", False) not in paperless.angelegt
    r = await dienst(hass, "beleg_stand", belege=[{"paperless_id": pid, "stand": "abgeschlossen",
                                                   "tags": ["Lebensmittel", "Lotto"]}])
    assert r["ok"] and r["ok_ids"] == [pid]
    assert ("tags", "Lotto", False) in paperless.angelegt  # fehlender Tag wird angelegt
    lotto = paperless.namen_daten["tags"]["Lotto"]
    assert {31, lotto} <= set(paperless.dokumente[pid]["tags"])
    assert kern.beleg_stand(pid) == "abgeschlossen" and not kern.belege_offen()
    assert kern._nichts_grund(dok, HEUTE, HEUTE.isoformat()) != "beleg"  # noqa: SLF001
    # du änderst die Zuordnung: der alte Tag von hier fällt weg, der neue kommt dazu; fremde Tags bleiben
    paperless.dokumente[pid]["tags"].append(8)
    r = await dienst(hass, "beleg_stand", belege=[{"paperless_id": pid, "stand": "abgeschlossen", "tags": ["Lebensmittel"]}])
    assert r["ok"] and lotto not in paperless.dokumente[pid]["tags"] and {31, 8} <= set(paperless.dokumente[pid]["tags"])
    # alte Belege (ohne tags) ändern in Paperless nichts; Paperless nicht erreichbar → nicht als angekommen gemeldet
    vorher = list(paperless.dokumente[pid]["tags"])
    r = await dienst(hass, "beleg_stand", belege=[{"paperless_id": pid, "stand": "abgeschlossen"}])
    assert r["ok_ids"] == [pid] and paperless.dokumente[pid]["tags"] == vorher
    paperless.nicht_erreichbar = True
    r = await dienst(hass, "beleg_stand", belege=[{"paperless_id": pid, "stand": "abgeschlossen", "tags": ["Auto"]}])
    assert not r["ok"] and r["ok_ids"] == [] and "nicht erreichbar" in r["fehler"]
    assert (await dienst(hass, "beleg_stand", belege=[]))["ok"] is False


@pytest.mark.asyncio
async def test_ohne_formular_bleibt_alles_wie_bisher(hass, paperless, webdav):
    kern = await einrichten(hass, paperless, webdav)
    erg = await kern.async_hochladen(PDF, "Bon.pdf", von="Pia")
    await fertig(kern)
    bon = dict(BON, paperless=dict(BON["paperless"], tags=["Haus"]))
    assert (await dienst(hass, "auswertung_speichern", id=erg["id"], auswertung=bon))["ok"]
    await fertig(kern)
    pid = kern.daten["dokumente"][erg["id"]]["paperless_id"]
    assert 7 in paperless.dokumente[pid]["tags"] and kern.beleg_stand(pid) == "" and not kern.belege_offen()
