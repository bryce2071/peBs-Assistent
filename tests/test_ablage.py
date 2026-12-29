"""Ablage und Abschluss: einsortieren (und abschließen), Namen je Dokument, anderer Ordner, zurück in den Import-Ordner,
alle auf einmal einsortieren, abschließen und wieder öffnen, Ordnerliste für die Karte."""

import pytest

from conftest import AUSWERTUNG, dienst, einrichten, fertig

PDF = b"%PDF-1.4\n% Testdokument\n"
IMPORT = "/home/Drive/HA Dokumentenimport"
# Ein Info-Schreiben, keine Rechnung (ab 1.63.0 wären mehrere gleiche Rechnungen Doppel und würden aussortiert)
OHNE_AUFGABEN = {**AUSWERTUNG, "art": "Information", "handlung": {"stufe": "nein", "text": "Nur zur Info."},
                 "aufgaben": [],
                 "ablage": {"ordner": "Versicherungen", "neu": False, "dateiname": "2026-12-01 Info",
                            "grund": "Versicherung"}}


async def ausgewertet(hass, kern, name="Rechnung.pdf", auswertung=AUSWERTUNG, inhalt=PDF):
    erg = await kern.async_hochladen(inhalt, name, von="Pia")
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
async def test_alle_mit_nichts_zu_tun_abschliessen(hass, paperless, webdav):
    """Ab 1.65.0: „Alle mit „nichts zu tun“ abschließen“ – nur, was „nichts zu tun“ trägt und keinen Blick mehr braucht
    (Feld nichts_grund für die Karte, Dienst abschliessen mit nichts_zu_tun); „Rückgängig“ über wieder_oeffnen."""
    kern = await einrichten(hass, paperless, webdav)  # Einsortieren aus: auch was im Import-Ordner liegt, kommt mit
    a = await ausgewertet(hass, kern, "a.pdf", OHNE_AUFGABEN, inhalt=PDF + b"a")
    b = await ausgewertet(hass, kern, "b.pdf", OHNE_AUFGABEN, inhalt=PDF + b"b")
    mit = await ausgewertet(hass, kern, "c.pdf", inhalt=PDF + b"c")  # Rechnung mit offenen Aufgaben
    problem = await ausgewertet(hass, kern, "d.pdf", OHNE_AUFGABEN, inhalt=PDF + b"d")
    problem["warnung"] = "Weitergabe fehlgeschlagen"
    frage = await ausgewertet(hass, kern, "e.pdf", OHNE_AUFGABEN, inhalt=PDF + b"e")
    frage["auftraege"] = [{"id": "x1", "status": "beantwortet", "text": "Und?", "antwort": "So."}]  # ungelesen
    ohne_aufgabe = {**OHNE_AUFGABEN, "art": "Rechnung", "titel": "Rechnung Musterhandel",
                    "zahlung": {"betrag": 55.0, "art": "ueberweisung", "faellig": "2026-12-28", "referenz": "R-1001"},
                    "eckdaten": [{"name": "Betrag", "wert": "55,00 €"}, {"name": "Rechnungsnummer", "wert": "R-1001"}]}
    offen = await ausgewertet(hass, kern, "f.pdf", ohne_aufgabe, inhalt=PDF + b"f")  # zu überweisen, ohne Aufgabe
    abbuchung = {**ohne_aufgabe, "titel": "Beitrag Musterversicherung", "eckdaten": [],
                 "zahlung": {"betrag": 19.87, "art": "lastschrift", "faellig": "2026-12-28", "referenz": "R-1002"}}
    lastschrift = await ausgewertet(hass, kern, "g.pdf", abbuchung, inhalt=PDF + b"g")
    assert karte(kern, offen["id"])["rechnung"]["stand"] == "offen"
    assert karte(kern, lastschrift["id"])["rechnung"]["stand"] == "erwartet"
    assert {x["id"]: x["nichts_grund"] for x in kern.ergebnis()["dokumente"]} == {
        a["id"]: "", b["id"]: "", mit["id"]: None, problem["id"]: "problem", frage["id"]: "rueckfrage",
        offen["id"]: "zahlung", lastschrift["id"]: ""}

    ids = [a["id"], b["id"], mit["id"], problem["id"], frage["id"], offen["id"], lastschrift["id"]]
    antwort = await dienst(hass, "abschliessen", ids=ids, nichts_zu_tun=True)
    assert antwort["ok"] and antwort["anzahl"] == 3, antwort
    assert set(antwort["ids"]) == {a["id"], b["id"], lastschrift["id"]}
    assert antwort["gruende"] == {"anders": 1, "problem": 1, "rueckfrage": 1, "zahlung": 1}
    assert antwort["uebersprungen"] == 4
    assert all(d["abgeschlossen"] for d in (a, b, lastschrift))
    assert not any(d.get("abgeschlossen") for d in (mit, problem, frage, offen))
    assert not any(x["erledigt"] for x in mit["aufgaben"])  # Aufgaben werden nie abgehakt
    assert a["drive_pfad"].startswith(IMPORT)  # verschoben wird nichts
    assert karte(kern, lastschrift["id"])["rechnung"]["stand"] == "erwartet"  # die Lastschrift wird weiter gesucht
    assert karte(kern, a["id"])["nichts_grund"] is None and kern.zaehler()["abgeschlossen"] == 3

    # schon abgeschlossen bzw. inzwischen etwas zu tun: nichts mehr abzuschließen
    antwort = await dienst(hass, "abschliessen", ids=[a["id"], mit["id"]], nichts_zu_tun=True)
    assert not antwort["ok"] and antwort["anzahl"] == 0 and antwort["gruende"] == {"anders": 2}
    assert "inzwischen" in antwort["fehler"]
    assert not (await dienst(hass, "abschliessen", ids=["dunbekannt"], nichts_zu_tun=True))["ok"]

    # „Rückgängig“: genau die eben abgeschlossenen zurück
    antwort = await dienst(hass, "abschliessen", ids=[a["id"], b["id"], lastschrift["id"]], wieder_oeffnen=True)
    assert antwort["ok"] and antwort["anzahl"] == 3 and not any(d["abgeschlossen"] for d in (a, b, lastschrift))

    # ohne Kennungen: alle, die mitkommen – die Gründe zählen nur, was „nichts zu tun“ trägt
    antwort = await dienst(hass, "abschliessen", nichts_zu_tun=True)
    assert antwort["ok"] and set(antwort["ids"]) == {a["id"], b["id"], lastschrift["id"]}
    assert antwort["gruende"] == {"problem": 1, "rueckfrage": 1, "zahlung": 1}
    antwort = await dienst(hass, "abschliessen", nichts_zu_tun=True)
    assert not antwort["ok"] and antwort["anzahl"] == 0 and "„nichts zu tun“" in antwort["fehler"]


@pytest.mark.asyncio
async def test_nichts_zu_tun_wartet_aufs_einsortieren(hass, paperless, webdav):
    """Ab 1.65.0: Ist Einsortieren an, bleibt, was noch im Import-Ordner liegt – dafür gibt es „Alle einsortieren“ mit
    „danach abschließen“; einsortiert kommt es mit."""
    kern = await einrichten(hass, paperless, webdav, {"einsortieren": "vorschlag", "umbenennen": False})
    d = await ausgewertet(hass, kern, "a.pdf", OHNE_AUFGABEN)
    assert karte(kern, d["id"])["nichts_grund"] == "einsortieren"
    antwort = await dienst(hass, "abschliessen", ids=[d["id"]], nichts_zu_tun=True)
    assert not antwort["ok"] and antwort["gruende"] == {"einsortieren": 1} and not d.get("abgeschlossen")
    assert (await dienst(hass, "ablegen", id=d["id"]))["ok"]
    assert karte(kern, d["id"])["nichts_grund"] == ""
    antwort = await dienst(hass, "abschliessen", ids=[d["id"]], nichts_zu_tun=True)
    assert antwort["ok"] and antwort["ids"] == [d["id"]] and d["abgeschlossen"]


@pytest.mark.asyncio
async def test_abschliessen_mehr_als_200(hass, paperless, webdav):
    """Ab 1.65.0: Abschließen (und Rückgängig) nimmt bis zu MAX_ABSCHLUSS Kennungen – nicht mehr nur 200 wie beim
    Einsortieren; es setzt nur einen Zeitpunkt."""
    kern = await einrichten(hass, paperless, webdav)
    d = await ausgewertet(hass, kern, "a.pdf", OHNE_AUFGABEN)
    viele = [f"d{i:010d}" for i in range(250)] + [d["id"]]  # der echte steht hinter 250 unbekannten
    antwort = await dienst(hass, "abschliessen", ids=viele, nichts_zu_tun=True)
    assert antwort["ok"] and antwort["ids"] == [d["id"]]
    assert (await dienst(hass, "abschliessen", ids=viele, wieder_oeffnen=True))["ok"] and not d["abgeschlossen"]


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


# ---------------------------------------------------------------- zwei Ablagen (Bereiche aus peBs Ordnerstruktur)

def _ordnerstruktur(hass, bereiche=None):
    """peBs Ordnerstruktur nachbilden: Dienst „ablageorte“ mit der eigenen Ablage und einem gemeinsamen Ordner."""
    aufrufe = []

    async def ablageorte(call):
        aufrufe.append(call.data)
        return {"bereiche": bereiche if bereiche is not None else [
            {"ziel": "drive", "name": "Meine Dateien", "wurzel": "/home/Drive", "gemeinsam": False, "struktur": True},
            {"ziel": "gemeinsam", "name": "Familie", "wurzel": "/Familie", "gemeinsam": True, "struktur": True}]}

    hass.services.async_register("pebs_ordnerstruktur", "ablageorte", ablageorte)
    return aufrufe


@pytest.mark.asyncio
async def test_zweite_ablage_aus_ordnerstruktur(hass, paperless, webdav):
    _ordnerstruktur(hass)
    for o in ("/Familie", "/Familie/02 Versicherungen", "/Familie/05 Haus", "/Familie/_Duplikate",
              "/home/Drive/_Duplikate"):
        webdav.ordner.add(o)
    kern = await einrichten(hass, paperless, webdav, {"einsortieren": "vorschlag", "umbenennen": False})

    # Rahmen für Claude: eigene Ablage relativ, der gemeinsame Ordner mit vollständigen Pfaden, Regeln dabei
    rahmen = await kern._ablage_rahmen()  # noqa: SLF001
    assert "Versicherungen" in rahmen["ordner"] and "_Duplikate" not in rahmen["ordner"]
    assert rahmen["name"] == "Meine Dateien" and "gemeinsam" in rahmen["anleitung"]
    weitere = rahmen["weitere"]
    assert [b["name"] for b in weitere] == ["Familie"] and weitere[0]["gemeinsam"]
    assert "/Familie/02 Versicherungen" in weitere[0]["ordner"] and "/Familie/_Duplikate" not in weitere[0]["ordner"]
    liste = await dienst(hass, "ordner")
    assert liste["ok"] and liste["weitere"][0]["wurzel"] == "/Familie" and liste["name"] == "Meine Dateien"

    # Auswertung mit Ordner im gemeinsamen Bereich; ein unbekannter Bereich wird abgelehnt
    falsch = {**AUSWERTUNG, "ablage": {"ordner": "/Woanders/Haus", "neu": False, "grund": "x"}}
    erg = await kern.async_hochladen(PDF, "Rechnung.pdf", von="Pia")
    await fertig(kern)
    antwort = await dienst(hass, "auswertung_speichern", id=erg["id"], auswertung=falsch)
    assert not antwort["ok"] and "ablage.weitere" in antwort["fehler"]
    gut = {**AUSWERTUNG, "ablage": {"ordner": "/Familie/05 Haus/Strom", "neu": True, "grund": "Haushalt"}}
    antwort = await dienst(hass, "auswertung_speichern", id=erg["id"], auswertung=gut)
    assert antwort["ok"], antwort
    d = kern.daten["dokumente"][erg["id"]]
    assert d["ablage"]["vorschlag"] == "/Familie/05 Haus/Strom"

    # Einsortieren: in den gemeinsamen Ordner, der neue Unterordner steht mit vollständigem Pfad da
    antwort = await dienst(hass, "ablegen", id=d["id"])
    assert antwort["ok"], antwort
    assert d["drive_pfad"] == "/Familie/05 Haus/Strom/Rechnung.pdf"
    assert antwort["neue_ordner"] == ["/Familie/05 Haus/Strom"] and d["ablage"]["angelegt"] == ["/Familie/05 Haus/Strom"]

    # in die eigene Ablage umziehen: der eben angelegte, jetzt leere Ordner im gemeinsamen Bereich verschwindet
    antwort = await dienst(hass, "ablegen", id=d["id"], ordner="Versicherungen")
    assert antwort["ok"] and d["drive_pfad"] == "/home/Drive/Versicherungen/Rechnung.pdf"
    assert antwort["geloeschte_ordner"] == ["/Familie/05 Haus/Strom"] and "/Familie/05 Haus" in webdav.ordner

    # von Hand: Pfad mit „/“ außerhalb der Bereiche geht nicht, auch nicht die Wurzel selbst
    for ordner in ("/Woanders/Haus", "/Familie"):
        antwort = await dienst(hass, "ablegen", id=d["id"], ordner=ordner)
        assert not antwort["ok"] and "Ordnerstruktur" in antwort["fehler"], ordner

    # zurück in den Import-Ordner
    antwort = await dienst(hass, "ablegen", id=d["id"], ordner="/Familie/02 Versicherungen")
    assert antwort["ok"] and d["drive_pfad"] == "/Familie/02 Versicherungen/Rechnung.pdf"
    antwort = await dienst(hass, "ablegen", id=d["id"], zurueck=True)
    assert antwort["ok"] and d["drive_pfad"] == f"{IMPORT}/Rechnung.pdf"
    assert "/Familie/02 Versicherungen" in webdav.ordner  # gab es schon vorher – bleibt


@pytest.mark.asyncio
async def test_ohne_ordnerstruktur_nur_eigene_ablage(hass, paperless, webdav):
    kern = await einrichten(hass, paperless, webdav, {"einsortieren": "vorschlag"})
    rahmen = await kern._ablage_rahmen()  # noqa: SLF001
    assert rahmen["weitere"] == [] and "name" not in rahmen and rahmen["anleitung"]
    assert await kern.ablage_bereiche() == []


@pytest.mark.asyncio
async def test_bereiche_ueberschneiden_sich_nicht(hass, paperless, webdav):
    aufrufe = _ordnerstruktur(hass, [
        {"name": "Meine Dateien", "wurzel": "/home/Drive"}, {"name": "Unter", "wurzel": "/home/Drive/Unter"},
        {"name": "Oben", "wurzel": "/home"}, {"name": "Familie", "wurzel": "/Familie/"}, {"name": "", "wurzel": ""}])
    kern = await einrichten(hass, paperless, webdav, {"einsortieren": "vorschlag"})
    bereiche = await kern.ablage_bereiche()
    assert [b["wurzel"] for b in bereiche] == ["/Familie"]
    await kern.ablage_bereiche()
    assert len(aufrufe) == 1  # gemerkt
    await kern.ablage_bereiche(neu=True)
    assert len(aufrufe) == 2


@pytest.mark.asyncio
async def test_pfade_umziehen_nach_ordnerstruktur(hass, paperless, webdav):
    """peBs Ordnerstruktur meldet verschobene Dateien und Ordner: die Pfade der Dokumente ziehen mit, nichts wandert."""
    kern = await einrichten(hass, paperless, webdav, {"einsortieren": "vorschlag", "umbenennen": False})
    d = await ausgewertet(hass, kern)
    assert (await dienst(hass, "ablegen", id=d["id"]))["ok"]
    assert d["drive_pfad"] == "/home/Drive/Haus/Strom/Rechnung.pdf"
    e = await ausgewertet(hass, kern, name="Brief.pdf")
    vorher = dict(webdav.dateien)

    # ganzer Ordner in den anderen Bereich; ein fremder Weg und Unsinn ändern nichts
    antwort = await dienst(hass, "pfade_umziehen", wege=[
        {"von": "/home/Drive/Haus", "nach": "/Familie/05 Haus"},
        {"von": "/home/Drive/Anderes/x.pdf", "nach": "/Familie/x.pdf"},
        {"von": "/", "nach": "/Familie"}, {"von": "../a", "nach": "/b"}, "kaputt"])
    assert antwort["ok"] and antwort["geaendert"] == 1 and antwort["dokumente"] == [d["id"]], antwort
    assert d["drive_pfad"] == "/Familie/05 Haus/Strom/Rechnung.pdf"
    assert d["ablage"]["ziel"] == d["drive_pfad"] and d["ablage"]["ordner"] == "/Familie/05 Haus/Strom"
    assert e["drive_pfad"] == f"{IMPORT}/Brief.pdf"  # liegt woanders – bleibt
    assert webdav.dateien == vorher  # es wird nichts verschoben

    # einzelne Datei; der genaue Weg zählt vor dem Ordner darüber
    antwort = await dienst(hass, "pfade_umziehen", wege=[
        {"von": "/Familie/05 Haus", "nach": "/Familie/Haus alt"},
        {"von": "/Familie/05 Haus/Strom/Rechnung.pdf", "nach": "/home/Drive/Haus/Strom/Rechnung (2).pdf"}])
    assert antwort["geaendert"] == 1 and d["drive_pfad"] == "/home/Drive/Haus/Strom/Rechnung (2).pdf"
    assert d["ablage"]["ordner"] == "Haus/Strom"
    assert (await dienst(hass, "pfade_umziehen", wege=[]))["geaendert"] == 0


@pytest.mark.asyncio
async def test_mehrere_dokumente_auf_einmal(hass, paperless, webdav):
    """Ab 1.82.0: mehrere markieren – ein Ordner für alle, zurück, Person, neu auswerten, entfernen."""
    kern = await einrichten(hass, paperless, webdav, {"einsortieren": "vorschlag", "umbenennen": True})
    a = await ausgewertet(hass, kern, "a.pdf", inhalt=PDF + b"a")
    b = await ausgewertet(hass, kern, "b.pdf", OHNE_AUFGABEN, inhalt=PDF + b"b")
    c = await ausgewertet(hass, kern, "c.pdf", {**OHNE_AUFGABEN, "ablage": {}}, inhalt=PDF + b"c")
    ids = [a["id"], b["id"], c["id"]]

    # ein Ordner für alle – auch ohne Vorschlag; danach abschließen nur ohne offene Aufgaben
    antwort = await dienst(hass, "ablegen", ids=ids, ordner="Archiv/2026", abschliessen=True)
    assert antwort["ok"] and antwort["eingeordnet"] == 3 and not antwort["fehler"], antwort
    assert antwort["abgeschlossen"] == 2 and antwort["offen"] == 1 and not a.get("abgeschlossen")
    assert all(d["drive_pfad"].startswith("/home/Drive/Archiv/2026/") for d in (a, b, c))

    # alle zurück in den Import-Ordner; ein zweites Mal geht nicht mehr
    antwort = await dienst(hass, "ablegen", ids=ids, zurueck=True)
    assert antwort["ok"] and antwort["ids"] == ids and not b["abgeschlossen"]
    assert all(d["drive_pfad"].startswith(IMPORT) for d in (a, b, c))
    antwort = await dienst(hass, "ablegen", ids=ids, zurueck=True)
    assert not antwort["ok"] and len(antwort["fehler"]) == 3

    # schon einsortiert: ein anderer Ordner verschiebt, der Name bleibt
    assert (await dienst(hass, "ablegen", ids=[b["id"]]))["ok"]
    name = b["drive_pfad"].rsplit("/", 1)[-1]
    assert (await dienst(hass, "ablegen", ids=[b["id"]], ordner="Archiv"))["ok"]
    assert b["drive_pfad"] == f"/home/Drive/Archiv/{name}"

    antwort = await dienst(hass, "person", ids=ids, person="Anna")
    assert antwort["anzahl"] == 3 and all(d["fuer_hand"] == "Anna" for d in (a, b, c))
    assert (await dienst(hass, "person", ids=ids, automatisch=True))["ok"] and "fuer_hand" not in a

    antwort = await dienst(hass, "neu_auswerten", ids=ids)
    assert antwort["anzahl"] == 3 and all(d["warte_auf_neu"] for d in (a, b, c))

    antwort = await dienst(hass, "entfernen", ids=[a["id"], b["id"]])
    assert antwort["ok"] and antwort["anzahl"] == 2 and set(kern.daten["dokumente"]) == {c["id"]}
    assert webdav.dateien.get(a["drive_pfad"]) is not None  # ohne Häkchen bleibt die Datei
    assert not (await dienst(hass, "entfernen", ids=["dunbekannt"]))["ok"]


@pytest.mark.asyncio
async def test_alte_ohne_aufgabe_schliessen_sich_ab(hass, paperless, webdav):
    """Ab 1.94.0: alt und „nichts zu tun“ → von selbst abgeschlossen, einmal; Zurückgeholtes bleibt offen."""
    from datetime import timedelta

    from homeassistant.util import dt as dt_util

    kern = await einrichten(hass, paperless, webdav)
    alt = await ausgewertet(hass, kern, "a.pdf", OHNE_AUFGABEN, inhalt=PDF + b"a")
    neu = await ausgewertet(hass, kern, "b.pdf", OHNE_AUFGABEN, inhalt=PDF + b"b")
    aufgabe = await ausgewertet(hass, kern, "c.pdf", inhalt=PDF + b"c")
    ohne = await ausgewertet(hass, kern, "d.pdf", OHNE_AUFGABEN, inhalt=PDF + b"d")
    jetzt = dt_util.now()
    tag = lambda n: (jetzt.date() - timedelta(days=n)).isoformat()  # noqa: E731
    alt["auswertung"]["datum"] = aufgabe["auswertung"]["datum"] = tag(200)
    neu["auswertung"]["datum"], ohne["auswertung"]["datum"] = tag(80), ""

    assert kern._alte_abschliessen(jetzt) == 0  # gerade erst ausgewertet
    spaeter = jetzt + timedelta(hours=1)
    assert kern._alte_abschliessen(spaeter) == 3  # ab 1.105.0 jedes ohne Aufgabe, egal wie alt
    assert alt["abgeschlossen"] and alt["auto_zu"] == alt["abgeschlossen"]
    assert neu["abgeschlossen"] and ohne["abgeschlossen"] and not aufgabe.get("abgeschlossen")

    assert (await dienst(hass, "abschliessen", ids=[alt["id"]], wieder_oeffnen=True))["ok"]
    assert kern._alte_abschliessen(spaeter) == 0 and not alt["abgeschlossen"]
    assert kern.ergebnis()["einstellungen"]["alte_abschliessen"] is True
