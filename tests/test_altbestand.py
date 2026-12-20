"""Altbestand (ab 1.56.0): einmal alles durchsehen, was schon vor dem Assistenten in Paperless lag – in Schüben, wie
neu angekommene Dokumente, aber ohne Kopie nach Drive. Alle Daten frei erfunden (Stadtwerke Musterstadt)."""

from datetime import timedelta

import pytest

import ha_attrappe
from conftest import AUSWERTUNG, dienst, einrichten, fertig

IMPORT_TAG = 9


def alt(kern):
    return [d for d in kern.daten["dokumente"].values() if d.get("altbestand")]


def eigene_rechnung(nr):
    """AUSWERTUNG mit eigener Rechnungsnummer – sonst wären alle alten Dokumente dieselbe Rechnung (ab 1.63.0
    Doppel, die aussortiert werden)."""
    return {**AUSWERTUNG, "eckdaten": [{"name": "Betrag", "wert": "123,45 €"},
                                       {"name": "Rechnungsnummer", "wert": f"R-{nr}-2026"}]}


async def auswerten(hass, kern):
    for d in alt(kern):
        if d.get("status") == "wartet":
            assert (await dienst(hass, "auswertung_speichern", id=d["id"],
                                 auswertung=eigene_rechnung(d["paperless_id"])))["ok"]


@pytest.mark.asyncio
async def test_altbestand_in_schueben(hass, paperless, webdav):
    paperless.namen_daten["tags"]["HA-Import"] = IMPORT_TAG
    for nr in range(500, 520):  # 20 alte Dokumente, das älteste zuerst hinzugefügt
        paperless.direkt(nr, f"Altes Dokument {nr}", stunden_alt=24 * 400 - nr)
    paperless.direkt(520, "Schon vom Assistenten", tags=[IMPORT_TAG], stunden_alt=24 * 300)
    kern = await einrichten(hass, paperless, webdav)
    hochgeladen_vorher = list(webdav.hochgeladen)

    erg = await dienst(hass, "altbestand", aktion="start")
    await fertig(kern)
    assert erg["ok"] and erg["gesamt"] == 20 and erg["uebernommen"] == 15 and erg["offen"] == 5
    doks = alt(kern)
    assert len(doks) == 15 and {d["paperless_id"] for d in doks} == set(range(505, 520))  # die neuesten zuerst
    d = doks[0]
    assert d["von"] == "Paperless (Altbestand)" and d["status"] == "wartet" and d["quelle"] == "paperless"
    assert d["schritte"]["drive"].get("aus") and not d.get("drive_pfad") and "textebene" not in d
    assert webdav.hochgeladen == hochgeladen_vorher  # keine Kopie nach Drive
    assert paperless.gesendet == [] and paperless.geaendert == []  # vor der Auswertung nichts geändert
    st = kern.ergebnis()["paperless_eingang"]  # zählt nicht für den Paperless-Eingang
    assert st["heute"] == 0 and not st["uebernommen"]
    assert len(kern.altbestand.vorher) == 15 and kern.altbestand.vorher["510"]["title"] == "Altes Dokument 510"

    # Der nächste Schub kommt erst, wenn Claude den vorigen ausgewertet hat
    assert await kern.altbestand.takt(ha_attrappe.UHR.now() + timedelta(hours=5)) == 0
    jetzt = await dienst(hass, "altbestand", aktion="jetzt")
    assert jetzt["ok"] and "noch nicht ausgewertet" in jetzt["text"]

    # Neue Dokumente kommen bei Claude vor dem Altbestand dran
    paperless.direkt(600, "Neu angekommen", stunden_alt=0.1)
    await kern.pl_eingang.pruefen()
    await fertig(kern)
    offen = await dienst(hass, "offene_dokumente", max=3)
    assert offen["anzahl_offen"] == 16 and offen["dokumente"][0]["paperless_id"] == 600

    # Auswerten wie bei neuen Dokumenten: Aufgaben, Angaben in Paperless – aber kein Ablagevorschlag
    await dienst(hass, "einstellungen", einsortieren="vorschlag")
    antwort = await dienst(hass, "auswertung_speichern", id=d["id"], auswertung=AUSWERTUNG)
    assert antwort["ok"] and antwort["paperless"]["ok"] and "Altbestand" in antwort["ablage"]["hinweis"]
    assert d["aufgaben"] and not d["ablage"].get("vorschlag")
    nr, werte = next(x for x in paperless.geaendert if x[0] == d["paperless_id"])
    assert werte["title"] == "Stromrechnung Dezember 2026" and IMPORT_TAG in werte["tags"]
    await auswerten(hass, kern)

    # ausgewertet, aber noch keine 3,5 Stunden seit dem letzten Schub
    assert await kern.altbestand.takt(ha_attrappe.UHR.now() + timedelta(hours=1)) == 0
    assert await kern.altbestand.takt(ha_attrappe.UHR.now() + timedelta(hours=4)) == 5
    await fertig(kern)
    stand = (await dienst(hass, "altbestand", aktion="stand"))
    assert stand["status"] == "fertig" and stand["offen"] == 0 and stand["uebernommen"] == 20 and stand["fertig"]
    await auswerten(hass, kern)
    stand = (await dienst(hass, "altbestand", aktion="stand"))
    assert stand["ausgewertet"] == 20 and ("Rechnung", 20) in stand["arten"] and stand["aufgaben_offen"] >= 20

    # Zurücksetzen: Angaben in Paperless wie vor dem Übernehmen (eins oder alle)
    r = await dienst(hass, "altbestand", aktion="zuruecksetzen", paperless_id=510)
    assert r["ok"] and r["zurueckgesetzt"] == 1 and paperless.dokumente[510]["title"] == "Altes Dokument 510"
    assert paperless.dokumente[511]["title"] == "Stromrechnung Dezember 2026"
    assert not (await dienst(hass, "altbestand", aktion="zuruecksetzen", paperless_id=999))["ok"]


@pytest.mark.asyncio
async def test_altbestand_anhalten_abbrechen_und_rechte(hass, paperless, webdav):
    for nr in range(700, 720):
        paperless.direkt(nr, f"Brief {nr}", stunden_alt=24 * 200)
    paperless.direkt(720, "Notiz.msg", original="Notiz.msg", mime="application/vnd.ms-outlook", stunden_alt=24 * 199)
    kern = await einrichten(hass, paperless, webdav, {"nur_admins": False})
    with pytest.raises(ha_attrappe.Unauthorized):  # auch mit der Karte für alle nur für Administratoren
        await dienst(hass, "altbestand", user_id="kind", aktion="start")

    erg = await dienst(hass, "altbestand", user_id="admin", aktion="start")
    await fertig(kern)
    assert erg["ok"] and erg["gesamt"] == 21 and erg["uebernommen"] == 15 and erg["offen"] == 5
    assert "Dateityp" in erg["uebersprungen"][0]["grund"] and erg["uebersprungen"][0]["id"] == 720
    assert (await dienst(hass, "altbestand", aktion="start"))["ok"] is False  # läuft schon

    assert (await dienst(hass, "altbestand", aktion="pause"))["status"] == "pause"
    await auswerten(hass, kern)
    assert await kern.altbestand.takt(ha_attrappe.UHR.now() + timedelta(hours=5)) == 0  # angehalten
    del paperless.dokumente[701]  # nach dem Merken, vor seinem Schub in Paperless gelöscht
    weiter = await dienst(hass, "altbestand", aktion="weiter")  # Abstand gilt weiter
    assert weiter["ok"] and weiter["status"] == "laeuft" and weiter["uebernommen"] == 15
    assert await kern.altbestand.takt(ha_attrappe.UHR.now() + timedelta(hours=4)) == 4
    await fertig(kern)
    weiter = await dienst(hass, "altbestand", aktion="stand")
    assert weiter["uebernommen"] == 19 and weiter["offen"] == 0 and weiter["status"] == "fertig"
    assert {x["id"]: x["grund"] for x in weiter["uebersprungen"]}[701] == "nicht mehr in Paperless"

    abbr = await dienst(hass, "altbestand", aktion="abbrechen")
    assert abbr["ok"] and abbr["status"] == "aus" and abbr["abgebrochen"]
    assert len(alt(kern)) == 19

    # Paperless nicht erreichbar: nichts verloren, der Rest kommt beim nächsten Mal
    paperless.direkt(800, "Später", stunden_alt=24 * 100)
    await auswerten(hass, kern)
    paperless.nicht_erreichbar = True
    assert not (await dienst(hass, "altbestand", aktion="start"))["ok"]
    paperless.nicht_erreichbar = False
    erg = await dienst(hass, "altbestand", aktion="start")  # die .msg kommt wieder mit und wird übersprungen
    assert erg["ok"] and erg["gesamt"] == 2 and erg["uebernommen"] == 1 and erg["uebersprungen_anzahl"] == 1
