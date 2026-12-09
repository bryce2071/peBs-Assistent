"""Ablage und Abschluss: einsortieren (und abschließen), Namen je Dokument, anderer Ordner, zurück in den Import-Ordner,
alle auf einmal einsortieren, abschließen und wieder öffnen, Ordnerliste für die Karte."""

import pytest

from conftest import AUSWERTUNG, dienst, einrichten, fertig

PDF = b"%PDF-1.4\n% Testdokument\n"
IMPORT = "/home/Drive/HA Dokumentenimport"
OHNE_AUFGABEN = {**AUSWERTUNG, "handlung": {"stufe": "nein", "text": "Nur zur Info."}, "aufgaben": [],
                 "ablage": {"ordner": "Versicherungen", "neu": False, "dateiname": "2026-12-01 Info",
                            "grund": "Versicherung"}}


async def ausgewertet(hass, kern, name="Rechnung.pdf", auswertung=AUSWERTUNG, inhalt=PDF):
    erg = await kern.async_hochladen(inhalt, name, von="Peter")
    await fertig(kern)
    antwort = await dienst(hass, "auswertung_speichern", id=erg["id"], auswertung=auswertung)
    assert antwort["ok"], antwort
    return kern.daten["dokumente"][erg["id"]]


def karte(kern, dok_id):
    return next(d for d in kern.ergebnis()["dokumente"] if d["id"] == dok_id)


@pytest.mark.asyncio
async def test_einsortieren_und_abschliessen(hass, paperless, webdav):
    kern = await einrichten(hass, paperless, webdav, {"einsortieren": "vorschlag", "umbenennen": False})
    d = await ausgewertet(hass, kern)
    assert d["ablage"]["vorschlag"] == "Haus/Strom" and d["drive_pfad"] == f"{IMPORT}/Rechnung.pdf"

    antwort = await dienst(hass, "ablegen", id=d["id"], abschliessen=True)
    assert antwort["ok"], antwort
    assert d["drive_pfad"] == "/home/Drive/Haus/Strom/Rechnung.pdf"  # „Umbenennen“ ist aus: Name bleibt
    assert antwort["neue_ordner"] == ["Haus/Strom"] and antwort["aufgaben_offen"] == 2
    assert d["abgeschlossen"] and d["status"] == "abgelegt"
    assert d["ablage"]["von"] == f"{IMPORT}/Rechnung.pdf" and d["ablage"]["angelegt"] == ["Haus/Strom"]
    assert len([a for a in d["aufgaben"] if not a["erledigt"]]) == 2  # Aufgaben bleiben offen
    assert karte(kern, d["id"])["abgeschlossen"] == d["abgeschlossen"]
    assert kern.zaehler()["abgeschlossen"] == 1

    # schon einsortiert: nur noch abschließen geht, noch einmal einsortieren ohne Ziel nicht
    assert not (await dienst(hass, "ablegen", id=d["id"]))["ok"]
    assert (await dienst(hass, "abschliessen", id=d["id"], wieder_oeffnen=True))["ok"]
    assert d["abgeschlossen"] == "" and kern.zaehler()["abgeschlossen"] == 0
    antwort = await dienst(hass, "ablegen", id=d["id"], abschliessen=True)
    assert antwort["ok"] and d["abgeschlossen"] and d["drive_pfad"] == "/home/Drive/Haus/Strom/Rechnung.pdf"


@pytest.mark.asyncio
async def test_name_je_dokument_anderer_ordner_und_leere_ordner(hass, paperless, webdav):
    kern = await einrichten(hass, paperless, webdav, {"einsortieren": "vorschlag", "umbenennen": False})
    d = await ausgewertet(hass, kern)
    # eigener Name aus der Karte – gilt, obwohl „Umbenennen“ aus ist; die Endung bleibt
    antwort = await dienst(hass, "ablegen", id=d["id"], ordner="Haus/Strom", dateiname="2026-12-01 Strom: Dezember")
    assert antwort["ok"], antwort
    assert d["drive_pfad"] == "/home/Drive/Haus/Strom/2026-12-01 Strom Dezember.pdf"
    assert not d.get("abgeschlossen")

    # in einen anderen (vorhandenen) Ordner: der eben angelegte, jetzt leere Ordner wird wieder gelöscht
    antwort = await dienst(hass, "ablegen", id=d["id"], ordner="Versicherungen")
    assert antwort["ok"], antwort
    assert d["drive_pfad"] == "/home/Drive/Versicherungen/2026-12-01 Strom Dezember.pdf"
    assert antwort["geloeschte_ordner"] == ["Haus/Strom"] and "/home/Drive/Haus/Strom" not in webdav.ordner
    assert "/home/Drive/Haus" in webdav.ordner  # gab es schon vorher
    assert d["ablage"]["von"] == f"{IMPORT}/Rechnung.pdf"  # der Weg zurück bleibt der in den Import-Ordner

    # nur umbenennen (gleicher Ordner); gleicher Ort und Name ist kein Auftrag
    antwort = await dienst(hass, "ablegen", id=d["id"], dateiname="Neu")
    assert antwort["ok"] and d["drive_pfad"] == "/home/Drive/Versicherungen/Neu.pdf"
    antwort = await dienst(hass, "ablegen", id=d["id"], ordner="Versicherungen", dateiname="")
    assert not antwort["ok"] and "schon in diesem Ordner" in antwort["fehler"]


@pytest.mark.asyncio
async def test_zurueck_in_den_import_ordner(hass, paperless, webdav):
    kern = await einrichten(hass, paperless, webdav, {"einsortieren": "vorschlag", "umbenennen": True})
    d = await ausgewertet(hass, kern)
    antwort = await dienst(hass, "ablegen", id=d["id"], ordner="Neu/Unter", abschliessen=True)
    assert antwort["ok"], antwort
    assert d["drive_pfad"] == "/home/Drive/Neu/Unter/2026-12-01 Stadtwerke Musterstadt – Stromrechnung.pdf"
    assert set(d["ablage"]["angelegt"]) == {"Neu", "Neu/Unter"}

    antwort = await dienst(hass, "ablegen", id=d["id"], zurueck=True)
    assert antwort["ok"], antwort
    assert d["drive_pfad"] == f"{IMPORT}/Rechnung.pdf"  # mit dem alten Namen
    assert d["status"] == "ausgewertet" and d["abgeschlossen"] == "" and not d["ablage"].get("erledigt")
    assert d["ablage"]["vorschlag"] == "Haus/Strom"  # der Vorschlag bleibt
    assert antwort["geloeschte_ordner"] == ["Neu/Unter", "Neu"]  # tiefste zuerst
    assert webdav.ordner_geloescht == ["/home/Drive/Neu/Unter", "/home/Drive/Neu"]
    assert "Rechnung.pdf" in kern.post.st["bekannt"]  # nicht noch einmal als neue Datei einlesen
    assert karte(kern, d["id"])["im_import"]

    # ein Ordner mit fremdem Inhalt bleibt stehen
    assert (await dienst(hass, "ablegen", id=d["id"], ordner="Neu/Unter"))["ok"]
    webdav.ablegen("/home/Drive/Neu/anderes.pdf", PDF)
    antwort = await dienst(hass, "ablegen", id=d["id"], zurueck=True)
    assert antwort["geloeschte_ordner"] == ["Neu/Unter"] and "/home/Drive/Neu" in webdav.ordner
    assert not (await dienst(hass, "ablegen", id=d["id"], zurueck=True))["ok"]  # liegt schon im Import-Ordner


@pytest.mark.asyncio
async def test_alle_einsortieren(hass, paperless, webdav):
    kern = await einrichten(hass, paperless, webdav, {"einsortieren": "vorschlag", "umbenennen": True})
    a = await ausgewertet(hass, kern, "a.pdf", inhalt=PDF + b"a")
    b = await ausgewertet(hass, kern, "b.pdf", OHNE_AUFGABEN, inhalt=PDF + b"b")
    c = await ausgewertet(hass, kern, "c.pdf", {**OHNE_AUFGABEN, "ablage": {}}, inhalt=PDF + b"c")
    assert not c["ablage"].get("vorschlag")

    antwort = await dienst(hass, "ablegen", ids=[a["id"], b["id"], c["id"]], abschliessen=True)
    assert antwort["ok"], antwort
    assert antwort["eingeordnet"] == 2 and antwort["abgeschlossen"] == 1 and antwort["offen"] == 1
    assert [f["id"] for f in antwort["fehler"]] == [c["id"]]
    assert a["drive_pfad"].startswith("/home/Drive/Haus/Strom/") and not a.get("abgeschlossen")  # Aufgaben offen
    assert b["drive_pfad"] == "/home/Drive/Versicherungen/2026-12-01 Info.pdf" and b["abgeschlossen"]
    assert c["drive_pfad"].startswith(IMPORT) and not c.get("abgeschlossen")


@pytest.mark.asyncio
async def test_abschliessen_mit_aufgaben(hass, paperless, webdav):
    kern = await einrichten(hass, paperless, webdav)  # Einsortieren aus: abschließen geht trotzdem
    d = await ausgewertet(hass, kern)
    erledigen = paperless.namen_daten["tags"]["Zu erledigen"]
    assert erledigen in paperless.dokumente[101]["tags"]

    antwort = await dienst(hass, "abschliessen", id=d["id"])
    assert antwort["ok"] and antwort["aufgaben_offen"] == 2 and d["abgeschlossen"]
    assert (await dienst(hass, "abschliessen", id=d["id"], wieder_oeffnen=True))["ok"] and not d["abgeschlossen"]

    antwort = await dienst(hass, "abschliessen", id=d["id"], aufgaben_erledigen=True)
    assert antwort["aufgaben_erledigt"] == 2 and antwort["aufgaben_offen"] == 0
    assert all(a["erledigt"] and a["status"] == "erledigt" for a in d["aufgaben"])
    await hass.spaeter_ausloesen()
    assert erledigen not in paperless.dokumente[101]["tags"]
    assert hass.states.get("sensor.pebs_assistent_zu_tun").state == "0"
    assert d["drive_pfad"].startswith(IMPORT)  # ohne Einsortieren bleibt die Datei, wo sie ist
    assert not (await dienst(hass, "abschliessen", id="dunbekannt"))["ok"]


@pytest.mark.asyncio
async def test_ordnerliste_nur_wenn_einsortieren_an(hass, paperless, webdav):
    kern = await einrichten(hass, paperless, webdav)
    antwort = await dienst(hass, "ordner")
    assert not antwort["ok"] and webdav.baum_aufrufe == 0  # Ordner werden nicht angesehen
    assert (await dienst(hass, "einstellungen", einsortieren="vorschlag"))["geaendert"]
    kern.opt["einsortieren"] = "vorschlag"  # Home Assistant lädt den Eintrag dafür neu
    antwort = await dienst(hass, "ordner")
    assert antwort["ok"] and antwort["ordner"] == ["Haus", "Versicherungen", "Versicherungen/Auto"]


@pytest.mark.asyncio
async def test_neu_auswerten_nur_ohne_vorschlag(hass, paperless, webdav):
    kern = await einrichten(hass, paperless, webdav, {"einsortieren": "vorschlag"})
    mit = await ausgewertet(hass, kern, "a.pdf", inhalt=PDF + b"a")
    ohne = await ausgewertet(hass, kern, "b.pdf", {**OHNE_AUFGABEN, "ablage": {}}, inhalt=PDF + b"b")
    zu = await ausgewertet(hass, kern, "c.pdf", {**OHNE_AUFGABEN, "ablage": {}}, inhalt=PDF + b"c")
    await dienst(hass, "abschliessen", id=zu["id"])

    antwort = await dienst(hass, "neu_auswerten", alle_im_import=True, nur_ohne_vorschlag=True)
    assert antwort["ok"] and antwort["anzahl"] == 1
    assert ohne["status"] == "wartet" and mit["status"] == "ausgewertet" and zu["status"] == "ausgewertet"

    # ein abgeschlossenes Dokument einzeln neu auswerten holt es zurück in die Liste
    assert (await dienst(hass, "neu_auswerten", id=zu["id"]))["ok"]
    assert zu["status"] == "wartet" and zu["abgeschlossen"] == ""
