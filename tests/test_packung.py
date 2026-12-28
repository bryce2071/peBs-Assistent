"""Packungsfotos für peBs Medikamente und Antworten direkt an die fragende Integration (ab 1.76.0). Alles erfunden."""

from datetime import date

from conftest import AUSWERTUNG, dienst, einrichten, fertig
import pytest

from custom_components.pebs_assistent import logik

PDF = b"%PDF-1.4\n% Testdokument\n"
PACKUNG = {"name": "Beispielin Musterpharma 5 mg", "art": "medikament", "einheit": "Tabletten", "packung": "100",
           "packungen": 1, "pzn": "12345678", "verfall": "2028-03-31", "sicherheit": "hoch", "unbekannt": "x"}
FOTO = dict(AUSWERTUNG, art="Foto einer Packung", titel="Packungsfoto", aufgaben=[], zahlung=None,
            handlung={"stufe": "nein", "text": "Packung erkannt."}, packung=PACKUNG)


def medikamente(hass, antwort=None):
    gemeldet = []

    async def packung(call):
        gemeldet.append(dict(call.data))
        if antwort and "fehler" in antwort:
            raise RuntimeError(antwort["fehler"])
        return {"ok": True, "offen": True, "text": "Packung erkannt."}

    async def liste(_call):
        return {"ok": True, "artikel": [{"name": "Beispielin 5 mg", "kategorie": "Medikament", "bestand": 3}]}

    hass.services.async_register("pebs_medikamente", "packung", packung)
    hass.services.async_register("pebs_medikamente", "liste", liste)
    return gemeldet


def test_packung_pruefen():
    p, h = logik.packung_pruefen(PACKUNG, date(2026, 12, 21))
    assert p["packung"] == 100 and p["verfall"] == "2028-03-31" and "unbekannt" not in p and not h
    p, _h = logik.packung_pruefen({"name": "X", "art": "quatsch", "verfall": "bald", "packung": "viele"})
    assert p == {"name": "X", "art": "", "sicherheit": "mittel"}
    assert logik.packung_pruefen({"pzn": "1"})[0] is None and logik.packung_pruefen(None) == (None, [])
    for roh, soll in (("4 012345 678901", "4012345678901"), ("X001ABC234", None), (4012345678901, "4012345678901")):
        assert logik.packung_pruefen({"name": "X", "gtin": roh})[0].get("gtin") == soll  # EAN (ab 1.77.0)
    assert logik.packung_pruefen({"name": "X", "ean": "4012345678901"})[0]["gtin"] == "4012345678901"
    p, _h = logik.packung_pruefen({"name": "Dexcom G6 Sensor", "art": "cgm", "code": 1234, "hergestellt": "2026-02-01"})
    assert p["code"] == "1234" and p["hergestellt"] == "2026-02-01" and "Dexcom" in logik.PACKUNG_ANLEITUNG
    assert "Nahrungsergänzung" in logik.PACKUNG_ANLEITUNG and "nie die Nummer" in logik.PACKUNG_ANLEITUNG
    assert "packung_artikel" in logik.PACKUNG_ANLEITUNG and "nichts erfinden" in logik.PACKUNG_ANLEITUNG


@pytest.mark.asyncio
async def test_foto_geht_an_medikamente(hass, paperless, webdav):
    kern = await einrichten(hass, paperless, webdav)
    erg = await kern.async_hochladen(PDF, "Foto.pdf", von="Max")
    await fertig(kern)
    assert "packung_anleitung" not in await dienst(hass, "offene_dokumente")
    gemeldet = medikamente(hass)
    offen = await dienst(hass, "offene_dokumente")
    assert offen["packung_anleitung"] and offen["packung_artikel"] == [{"name": "Beispielin 5 mg",
                                                                        "kategorie": "Medikament"}]
    r = await dienst(hass, "auswertung_speichern", id=erg["id"], auswertung=FOTO)
    assert r["ok"] and r["packung"]["ok"], r
    dok = kern.daten["dokumente"][erg["id"]]
    assert gemeldet[0]["dokument"] == erg["id"] and gemeldet[0]["paperless_id"] == dok["paperless_id"]
    assert gemeldet[0]["packung"]["pzn"] == "12345678" and gemeldet[0]["hochgeladen"]
    await kern._takt()
    assert len(gemeldet) == 1  # nicht noch einmal


@pytest.mark.asyncio
async def test_medikamente_nicht_erreichbar(hass, paperless, webdav):
    kern = await einrichten(hass, paperless, webdav)
    stand = {"fehler": "startet noch"}
    gemeldet = medikamente(hass, stand)
    erg = await kern.async_hochladen(PDF, "Foto.pdf", von="Max")
    await fertig(kern)
    r = await dienst(hass, "auswertung_speichern", id=erg["id"], auswertung=FOTO)
    assert r["ok"] and not r["packung"]["ok"]  # die Auswertung geht trotzdem
    stand.clear()
    await kern._takt()
    await kern._takt()
    assert len(gemeldet) == 2 and kern.daten["dokumente"][erg["id"]]["packung_stand"]["ok"]


@pytest.mark.asyncio
async def test_antwort_geht_an_die_fragende_integration(hass, paperless, webdav):
    kern = await einrichten(hass, paperless, webdav)
    bekommen = []

    async def claude_antwort(call):
        bekommen.append(dict(call.data))
        return {"ok": True, "text": "eingetragen"}

    hass.services.async_register("pebs_medikamente", "claude_antwort", claude_antwort)
    frage = {"herkunft": "peBs Medikamente", "schluessel": "pzn-a1", "titel": "PZN", "kontext": "PZN: 12345678",
             "text": "Schlag nach.", "wann": "lauf"}
    r = await dienst(hass, "frage", **frage, antwort_an={"domain": "pebs_medikamente", "ziel": "a1"})
    offen = await dienst(hass, "offene_auftraege")
    assert [x["auftrag"] for x in offen["auftraege"]] == [r["auftrag"]]
    s = await dienst(hass, "auftrag_speichern", auftrag=r["auftrag"], antwort="Name: Beispielin\nPackungsgröße: 50 Stück")
    assert s["ok"] and s["uebergeben"]["ok"], s
    assert bekommen == [{"ziel": "a1", "auftrag": r["auftrag"], "antwort": "Name: Beispielin\nPackungsgröße: 50 Stück"}]
    a = kern._auftrag_finden(r["auftrag"])[0]
    assert a["gelesen"]
    # fremde Dienste gehen nicht
    assert logik.antwort_an_sauber({"domain": "light", "ziel": "x"}) is None
    r = await dienst(hass, "frage", **frage, antwort_an={"domain": "light", "ziel": "x"})
    assert "antwort_an" not in kern._auftrag_finden(r["auftrag"])[0]
