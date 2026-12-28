"""Ab 1.103.0: „Was steht drauf?“ – ein nicht lesbares Dokument selbst ablesen. Alles erfunden."""

from datetime import date

import pytest

from conftest import AUSWERTUNG, dienst, einrichten, fertig

from custom_components.pebs_assistent import logik

PDF = b"%PDF-1.4 erfundenes Foto"
HEUTE = date(2026, 12, 28)
UNKLAR = dict(AUSWERTUNG, titel="Foto – Text nicht erkannt", sicherheit="niedrig",
              handlung={"stufe": "sollte", "text": "Bitte ansehen."},
              aufgaben=[{"text": "Dokument ansehen – Text nicht erkannt", "stufe": "sollte"},
                        {"text": "Ablage prüfen", "stufe": "sollte"}])


def test_eingaben_pruefen():
    def stand(wert, **kw):
        return logik.ablesen_pruefen({"stand": wert, "sparte": "wasser", "datum": "2024-05-30", **kw}, HEUTE)
    assert stand("1.234,5")[0]["zaehler"] == {"sparte": "wasser", "stand": 1234.5, "datum": "2024-05-30"}
    assert stand("1.234")[0]["zaehler"]["stand"] == 1234 and stand("00987 m³")[0]["zaehler"]["stand"] == 987
    for falsch in (stand("12a34"), stand("-5"), stand("5", sparte=""), stand("5", datum=""),
                   stand("5", datum="2026-12-29"), logik.ablesen_pruefen({"text": "  "}, HEUTE)):
        assert falsch[0] is None and falsch[1]
    # Zähler gewählt, aber kein Stand: nur der Text zählt
    assert "zaehler" not in logik.ablesen_pruefen({"text": "Gaszähler alt", "sparte": "gas"}, HEUTE)[0]


@pytest.mark.asyncio
async def test_ablesen_hakt_ab_und_traegt_zaehler_ein(hass, paperless, webdav):
    kern = await einrichten(hass, paperless, webdav)
    rufe = []

    async def eintragen(call):
        rufe.append(dict(call.data))
        if call.data.get("stand") == 13:
            raise ValueError("geht nicht")
        return {"id": call.data.get("id")}

    erg = await kern.async_hochladen(PDF, "Foto.pdf")
    await fertig(kern)
    assert (await dienst(hass, "auswertung_speichern", id=erg["id"], auswertung=UNKLAR))["ok"]
    dok = kern._dok(erg["id"])
    stand = {"id": erg["id"], "sparte": "wasser", "stand": "1.234", "datum": "2024-05-30"}
    r = await dienst(hass, "ablesen", **stand)  # ohne peBs Strom & Wasser: nichts abgehakt
    assert not r["ok"] and "abgelesen" not in dok and len(logik.offene_aufgaben(dok)) == 2

    hass.services.async_register("pebs_strom_wasser", "zaehlerstand_eintragen", eintragen)
    r = await dienst(hass, "ablesen", **stand, text="Zähler im Keller")
    await fertig(kern)
    assert r["ok"] and "1.234 m³" in r["text"] and "abgehakt" in r["text"]
    assert rufe[-1]["id"] == f"assistent_{erg['id']}" and rufe[-1]["stand"] == 1234
    assert [a["text"] for a in logik.offene_aufgaben(dok)] == ["Ablage prüfen"]
    assert kern.ergebnis()["dokumente"][0]["abgelesen"]["zaehler"]["status"] == "ok"
    # Claude bekommt die Angaben, und die Aufgabe bleibt danach abgehakt
    offen = (await dienst(hass, "offene_dokumente"))["dokumente"][0]
    assert "Zählerstand Wasser: 1.234 m³" in offen["text"] and "Zähler im Keller" in offen["text"]
    assert "selbst eingetragen" in offen["hinweis"]
    assert (await dienst(hass, "auswertung_speichern", id=erg["id"], auswertung=UNKLAR))["ok"]
    assert [a["text"] for a in logik.offene_aufgaben(dok)] == ["Ablage prüfen"]

    # ändern überschreibt denselben Eintrag, ein Fehler steht am Dokument
    assert (await dienst(hass, "ablesen", **{**stand, "stand": "13"}))["ok"]
    await fertig(kern)
    assert dok["abgelesen"]["zaehler"]["status"] == "fehler" and "geht nicht" in dok["abgelesen"]["zaehler"]["fehler"]
    # rückgängig: Zählerstand weg, Aufgabe wieder offen
    assert (await dienst(hass, "ablesen", id=erg["id"], zurueck=True))["ok"]
    await fertig(kern)
    assert rufe[-1] == {"loeschen": f"assistent_{erg['id']}"} and "abgelesen" not in dok
    assert len(logik.offene_aufgaben(dok)) == 2
    assert not (await dienst(hass, "ablesen", id=erg["id"], zurueck=True))["ok"]
