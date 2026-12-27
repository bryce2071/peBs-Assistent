"""Posteingang: Import-Ordner in Synology Drive beobachten und an andere peBs-Integrationen weitergeben.

Alle Daten sind frei erfunden; die anderen Integrationen (Kontoauszüge, Fahrtenbuch, Versicherungen) sind hier kleine
Dienst-Attrappen.
"""

import io
import zipfile

from PIL import Image
import pytest

import ha_attrappe
from conftest import AUSWERTUNG, dienst, einrichten, fertig

PDF = b"%PDF-1.4\n% Testdokument\n"
IMPORT = "/home/Drive/HA Dokumentenimport"
NEU = "/home/Drive/00 Eingang"
KA_ORDNER = "/Gemeinsame Dateien/Finanzen/finanzguru export"


def foto(farbe=(240, 240, 240)):
    ausgabe = io.BytesIO()
    Image.new("RGB", (300, 400), farbe).save(ausgabe, "JPEG")
    return ausgabe.getvalue()


def excel(*texte: str) -> bytes:
    """Kleine Excel-Datei (nur das, was die Erkennung liest): gemeinsame Texte mit den Spaltenüberschriften."""
    puffer = io.BytesIO()
    with zipfile.ZipFile(puffer, "w") as zf:
        zf.writestr("[Content_Types].xml", "<Types/>")
        zf.writestr("xl/sharedStrings.xml", "<sst>" + "".join(f"<si><t>{t}</t></si>" for t in texte) + "</sst>")
    return puffer.getvalue()


FINANZGURU = excel("Buchungstag", "Referenzkonto", "Betrag", "Analyse-Hauptkategorie", "Analyse-Unterkategorie")


async def warten(minuten: float) -> None:
    ha_attrappe.UHR.vor(minutes=minuten)


# ---------------------------------------------------------------- reine Logik


def test_logik_hilfen():
    from custom_components.pebs_assistent import logik

    for name in (".DS_Store", "~$Brief.docx", "_Originale", "#recycle", "@eaDir", "Thumbs.db", "scan.pdf.part",
                 "x.crdownload", ""):
        assert logik.ignorieren(name), name
    assert not logik.ignorieren("Brief Finanzamt.pdf") and not logik.ignorieren("_scan.pdf")
    # Ordner mit „_“ vorne gehören dem System (z. B. „_Unsortiert“ von peBs Ordnerstruktur), Dateien nicht
    assert logik.ignorieren("_Unsortiert", ordner=True) and logik.ignorieren("_Originale", ordner=True)
    assert not logik.ignorieren("_scan.pdf", ordner=False) and not logik.ignorieren("Brief Finanzamt", ordner=True)
    for name in (".DS_Store", "@eaDir", "Thumbs.db", "desktop.ini", ""):
        assert logik.muell(name), name
    for name in ("#recycle", "~$Brief.docx", "Brief.pdf", "_Originale"):
        assert not logik.muell(name), name

    assert logik.finanzguru_erkennen("20261207-Export-Alle_Buchungen.xlsx")
    assert logik.finanzguru_erkennen("Kontoauszug.xlsx", FINANZGURU)
    assert not logik.finanzguru_erkennen("Tabelle.xlsx", excel("Datum", "Betrag"))
    assert not logik.finanzguru_erkennen("Tabelle.xlsx", b"kein zip")
    assert not logik.finanzguru_erkennen("Export-Alle_Buchungen.pdf")
    heute = logik.date(2026, 12, 7)
    assert logik.finanzguru_dateiname("20261205-Export-Alle_Buchungen.xlsx", heute) == \
        "20261205-Export-Alle_Buchungen.xlsx"
    assert logik.finanzguru_dateiname("Kontoauszug.xlsx", heute) == "20261207-Export-Alle_Buchungen.xlsx"
    assert logik.finanzguru_titel("20261205-Export-Alle_Buchungen.xlsx") == "Finanzguru-Export 05.12.2026"
    assert logik.finanzguru_titel("Kontoauszug.xlsx") == "Finanzguru-Export"

    assert logik.paperless_titel("Tankbeleg Musterstadt 05.12.2026") == "Tankquittung Musterstadt 05.12.2026"
    assert logik.paperless_titel("tankbeleg") == "Tankquittung"
    assert logik.paperless_titel("Tankbelege 2026") == "Tankbelege 2026"
    assert logik.paperless_titel("Stromrechnung") == "Stromrechnung"

    erlaubt = ("fahrtenbuch", "krankenkasse", "versicherungen", "strom_wasser")
    ziele, hinweise = logik.ziele_pruefen(["Strom & Wasser", "kk", "quatsch", "strom_wasser"], erlaubt)
    assert ziele == ["strom_wasser", "krankenkasse"] and len(hinweise) == 1 and "quatsch" in hinweise[0]
    assert logik.ziele_pruefen("fahrtenbuch", erlaubt)[0] == ["fahrtenbuch"]
    assert logik.ziele_pruefen([], erlaubt) == ([], [])
    assert logik.ziele_raten("Tankquittung", "Tankquittung Musterstadt") == ["fahrtenbuch"]
    assert logik.ziele_raten("Bescheid", "Grundsteuerbescheid 2027") == ["strom_wasser"]
    assert logik.ziele_raten("Information", "Rentenauskunft 2026") == []

    assert logik.fahrtenbuch_aktion("als Tankung vorschlagen")[0] == ""  # Probelauf-Text zählt nicht
    assert logik.fahrtenbuch_aktion("als Tankung vorgeschlagen")[0] == "ok"
    assert logik.fahrtenbuch_aktion("an die Tankung vom 05.12.2026 gehängt") == (
        "ok", "Tankbeleg erkannt – im Fahrtenbuch an die Tankung vom 05.12.2026 gehängt.")
    assert logik.fahrtenbuch_aktion("Tankung vom 05.12.2026 hat schon einen Beleg")[0] == "hinweis"
    assert logik.fahrtenbuch_aktion("kein Tankbeleg")[0] == "nein"
    zustand, text = logik.fahrtenbuch_aktion("älter als 60 Tage (07.02.2025) – nicht als Tankung vorgeschlagen")
    assert zustand == "hinweis" and text.startswith("Tankbeleg vom 07.02.2025 – älter als 60 Tage")

    zeit = logik.webdav_zeit("Mon, 07 Dec 2026 17:05:01 GMT")
    assert zeit is not None and zeit.hour == 17 and zeit.utcoffset().total_seconds() == 0
    assert logik.webdav_zeit("") is None and logik.webdav_zeit("Unsinn") is None
    assert sorted(["Seite 10.jpg", "Seite 2.jpg", "seite 1.jpg"], key=logik.natuerlich) == \
        ["seite 1.jpg", "Seite 2.jpg", "Seite 10.jpg"]

    aus, fehler, _ = logik.auswertung_pruefen(AUSWERTUNG, heute=heute, endung_datei=".pdf", einsortieren="aus",
                                             ziele_erlaubt=erlaubt)
    assert not fehler and aus["ziel"] is None  # ohne „ziel“: die Integration rät selbst
    aus, fehler, hinweise = logik.auswertung_pruefen({**AUSWERTUNG, "ziel": ["Strom & Wasser"]}, heute=heute,
                                                    endung_datei=".pdf", einsortieren="aus", ziele_erlaubt=erlaubt)
    assert not fehler and aus["ziel"] == ["strom_wasser"]


# ---------------------------------------------------------------- Import-Ordner beobachten


@pytest.fixture(autouse=True)
def _frisch_gestartet(monkeypatch):
    """Wie kurz nach einem Neustart des Rechners: time.monotonic() ist klein – fremde Dateien dürfen trotzdem nicht als
    eigene Kopien gelten (nur im Posteingang ersetzt, die Ereignisschleife behält ihre Uhr)."""
    from types import SimpleNamespace

    from custom_components.pebs_assistent import posteingang

    monkeypatch.setattr(posteingang, "time", SimpleNamespace(monotonic=lambda: 60.0))


@pytest.mark.asyncio
async def test_ordner_grundstand_ruhezeit_und_eigene_kopien(hass, paperless, webdav):
    kern = await einrichten(hass, paperless, webdav)
    # in der Karte hochgeladen: liegt als Kopie im Import-Ordner – darf nie noch einmal importiert werden
    erg = await kern.async_hochladen(PDF, "Rechnung.pdf", von="Peter")
    await fertig(kern)
    assert f"{IMPORT}/Rechnung.pdf" in webdav.dateien
    webdav.ablegen(f"{IMPORT}/Alt.pdf", b"%PDF-1.4 alt", stunden_alt=48)  # lag schon vor dem Einschalten dort
    webdav.ablegen(f"{IMPORT}/.DS_Store", b"x")

    await kern.post.pruefen()  # erstes Ansehen: was schon da ist, bleibt liegen
    st = kern.daten["beobachten"]
    assert st["grundstand"] and set(st["bekannt"]) == {"Rechnung.pdf", "Alt.pdf"} and not st["kandidaten"]
    webdav.ablegen(f"{IMPORT}/Heute.pdf", b"%PDF-1.4 heute")
    await kern.post.pruefen()
    assert set(st["kandidaten"]) == {"Heute.pdf"}
    assert len(kern.daten["dokumente"]) == 1

    await warten(3)
    webdav.ablegen(f"{IMPORT}/Brief.pdf", b"%PDF-1.4 brief")  # nachgelegt: die 5 Minuten beginnen neu
    await kern.post.pruefen()
    await warten(3)
    await kern.post.pruefen()
    assert len(kern.daten["dokumente"]) == 1 and set(st["kandidaten"]) == {"Heute.pdf", "Brief.pdf"}
    status = kern.ergebnis()["beobachten"]
    assert status["an"] and len(status["wartend"]) == 2 and status["import_um"]

    await warten(3)
    await kern.post.pruefen()
    await fertig(kern)
    neu = [d for d in kern.daten["dokumente"].values() if d["id"] != erg["id"]]
    assert sorted(d["name"] for d in neu) == ["Brief.pdf", "Heute.pdf"]
    for d in neu:
        assert d["quelle"] == "drive" and d["von"] == "Synology Drive" and d["status"] == "wartet"
        assert d["drive_pfad"] == f"{IMPORT}/{d['name']}"  # bleibt, wo es ist – keine Kopie
    assert webdav.hochgeladen == [f"{IMPORT}/Rechnung.pdf"]
    assert {g["datei"] for g in paperless.gesendet} == {"Rechnung.pdf", "Heute.pdf", "Brief.pdf"}
    assert not st["kandidaten"] and {"Heute.pdf", "Brief.pdf"} <= set(st["bekannt"])

    # weitere Durchgänge: nichts doppelt
    await warten(10)
    await kern.post.pruefen()
    await fertig(kern)
    assert len(kern.daten["dokumente"]) == 3
    assert [x["name"] for x in kern.ergebnis()["beobachten"]["importiert"]] == ["Brief.pdf", "Heute.pdf"]


@pytest.mark.asyncio
async def test_unterordner_wird_ein_dokument(hass, paperless, webdav):
    kern = await einrichten(hass, paperless, webdav)
    await kern.post.pruefen()  # Grundstand (Ordner gibt es noch nicht)
    webdav.ablegen(f"{IMPORT}/Brief Finanzamt/Seite 2.jpg", foto((200, 200, 200)))
    webdav.ablegen(f"{IMPORT}/Brief Finanzamt/Seite 1.jpg", foto())
    webdav.ablegen(f"{IMPORT}/Brief Finanzamt/Thumbs.db", b"x")
    webdav.ablegen(f"{IMPORT}/Unbekannt.zip", b"PK")
    await kern.post.pruefen()
    assert set(kern.daten["beobachten"]["kandidaten"]) == {"Brief Finanzamt", "Unbekannt.zip"}
    await warten(6)
    await kern.post.pruefen()
    await fertig(kern)
    (d,) = kern.daten["dokumente"].values()
    assert d["name"] == "Brief Finanzamt.pdf" and d["titel_eingabe"] == "Brief Finanzamt"
    assert d["seiten_hochgeladen"] == 2 and d["quelle"] == "drive-ordner"
    assert webdav.dateien[f"{IMPORT}/Brief Finanzamt.pdf"].startswith(b"%PDF")  # das zusammengefügte PDF
    assert f"{IMPORT}/_Originale/Brief Finanzamt/Seite 1.jpg" in webdav.dateien  # Originale beiseite, nicht gelöscht
    assert f"{IMPORT}/Brief Finanzamt" not in webdav.ordner
    uebersprungen = kern.ergebnis()["beobachten"]["uebersprungen"]
    assert uebersprungen[0]["name"] == "Unbekannt.zip" and "Dateityp" in uebersprungen[0]["grund"]
    # das eigene PDF im Import-Ordner wird nicht noch einmal importiert
    await warten(10)
    await kern.post.pruefen()
    await fertig(kern)
    assert len(kern.daten["dokumente"]) == 1


@pytest.mark.asyncio
async def test_beobachten_ausschalten_und_gleicher_inhalt(hass, paperless, webdav):
    kern = await einrichten(hass, paperless, webdav, {"ordner_beobachten": False})
    webdav.ablegen(f"{IMPORT}/Neu.pdf", PDF)
    await kern.post.pruefen()
    assert not kern.daten["beobachten"] and not kern.ergebnis()["beobachten"]["an"]

    kern = await einrichten(hass, paperless, webdav)
    await kern.post.pruefen()  # Grundstand: Neu.pdf lag schon da und bleibt liegen
    assert not kern.daten["beobachten"]["kandidaten"]
    webdav.ablegen(f"{IMPORT}/Neu2.pdf", PDF)
    await kern.post.pruefen()
    await warten(6)
    await kern.post.pruefen()
    await fertig(kern)
    assert len(kern.daten["dokumente"]) == 1
    webdav.ablegen(f"{IMPORT}/Kopie von Neu.pdf", PDF)  # gleicher Inhalt
    await kern.post.pruefen()
    await warten(6)
    await kern.post.pruefen()
    await fertig(kern)
    assert len(kern.daten["dokumente"]) == 1
    assert "Dublette" in kern.ergebnis()["beobachten"]["uebersprungen"][0]["grund"]
    assert f"{IMPORT}/Kopie von Neu.pdf" not in webdav.dateien and f"{IMPORT}/Neu2.pdf" in webdav.dateien


@pytest.mark.asyncio
async def test_duplikate_beiseite(hass, paperless, webdav):
    """Ab 1.83.0: schon importierte Dateien nach „_Duplikate“ – die Datei des Dokuments und Fremdes bleiben."""
    kern = await einrichten(hass, paperless, webdav)
    await kern.async_hochladen(PDF, "Rechnung.pdf", von="Peter")
    await fertig(kern)
    webdav.ablegen(f"{IMPORT}/Kopie.pdf", PDF, stunden_alt=48)
    webdav.ablegen(f"{IMPORT}/Fremd.pdf", b"%PDF-1.4 fremd", stunden_alt=48)
    webdav.ablegen(f"{IMPORT}/_Duplikate/Kopie.pdf", b"%PDF-1.4 anderes", stunden_alt=48)
    await kern.post.pruefen()  # Grundstand und Durchsicht
    assert f"{IMPORT}/Rechnung.pdf" in webdav.dateien and f"{IMPORT}/Fremd.pdf" in webdav.dateien
    assert f"{IMPORT}/Kopie.pdf" not in webdav.dateien
    assert webdav.dateien[f"{IMPORT}/_Duplikate/Kopie.pdf"] == b"%PDF-1.4 anderes"  # nichts überschrieben
    assert webdav.dateien[f"{IMPORT}/_Duplikate/Kopie (2).pdf"] == PDF
    dup = kern.ergebnis()["beobachten"]["duplikate"]
    assert dup["verschoben"] == 1 and [r["name"] for r in dup["rest"]] == ["Fremd.pdf"]
    assert len(kern.daten["dokumente"]) == 1

    webdav.ablegen(f"{IMPORT}/Nochmal.pdf", PDF)  # später dazugelegt
    await kern.post.pruefen()
    await warten(6)
    await kern.post.pruefen()
    await fertig(kern)
    assert f"{IMPORT}/Nochmal.pdf" not in webdav.dateien and f"{IMPORT}/_Duplikate/Nochmal.pdf" not in webdav.dateien
    assert [m["orte"] for m in kern.ergebnis()["dubletten"]] == [["Synology Drive"]]  # ab 1.87.0: gelöscht, gemeldet
    assert f"{IMPORT}/Rechnung.pdf" in webdav.dateien and len(kern.daten["dokumente"]) == 1

    # Dokument weder in Paperless noch in Drive: die Datei bleibt liegen
    (d,) = kern.daten["dokumente"].values()
    d.update(paperless_id=None, drive_pfad="")
    webdav.ablegen(f"{IMPORT}/Bleibt.pdf", PDF, stunden_alt=48)
    kern.daten["beobachten"]["bekannt"]["Bleibt.pdf"] = "x"
    kern.daten["beobachten"].pop("duplikate")
    await kern.post.pruefen()
    assert f"{IMPORT}/Bleibt.pdf" in webdav.dateien

    # Drive gerade nicht lesbar: nicht als erledigt merken, sondern noch einmal versuchen
    from custom_components.pebs_assistent.quellen import QuellenFehler

    laden = webdav.laden

    async def kaputt(*_a, **_k):
        raise QuellenFehler("nicht erreichbar")

    d.update(paperless_id=1)
    kern.daten["beobachten"].pop("duplikate")
    webdav.laden = kaputt
    await kern.post.pruefen()
    assert kern.daten["beobachten"]["duplikate"]["stand"] == 0 and f"{IMPORT}/Bleibt.pdf" in webdav.dateien
    webdav.laden = laden
    await kern.post.pruefen()
    assert kern.daten["beobachten"]["duplikate"]["stand"] == 1 and f"{IMPORT}/Bleibt.pdf" not in webdav.dateien


# ---------------------------------------------------------------- Finanzguru-Export → peBs Kontoauszüge


def kontoauszuege_attrappe(hass, neu=37):
    aufrufe = []

    async def daten(call):
        aufrufe.append(("daten", dict(call.data)))
        return {"ablage": {"ordner": [KA_ORDNER]}}

    async def importieren(call):
        aufrufe.append(("importieren", dict(call.data)))
        return {"status": "ok", "meldungen": [], "neu": neu, "importe": [
            {"datei": call.data.get("datei"), "neu": neu, "von": "2026-01-02", "bis": "2026-12-05"}]}

    hass.services.async_register("pebs_kontoauszuege", "daten", daten)
    hass.services.async_register("pebs_kontoauszuege", "importieren", importieren)
    return aufrufe


@pytest.mark.asyncio
async def test_finanzguru_export_aus_der_karte(hass, paperless, webdav):
    aufrufe = kontoauszuege_attrappe(hass)
    kern = await einrichten(hass, paperless, webdav)
    erg = await kern.async_hochladen(FINANZGURU, "20261207-Export-Alle_Buchungen.xlsx", von="Peter")
    assert erg["ok"] and "Finanzguru-Export erkannt" in erg["erkannt"]
    await fertig(kern)
    d = kern.daten["dokumente"][erg["id"]]
    assert d["status"] == "weitergegeben" and d["art_fest"] == "finanzguru"
    assert d["titel_eingabe"] == "Finanzguru-Export 07.12.2026"
    (w,) = d["weitergaben"]
    assert w["ziel"] == "kontoauszuege" and w["status"] == "ok"
    assert w["text"].startswith("Danke! Finanzguru-Export erkannt – 37 neue Buchungen bis 05.12.2026")
    assert webdav.dateien[f"{KA_ORDNER}/20261207-Export-Alle_Buchungen.xlsx"] == FINANZGURU
    assert not any(p.startswith(IMPORT) for p in webdav.dateien)  # keine Kopie im Import-Ordner
    assert paperless.gesendet == []  # nicht an Paperless …
    assert (await dienst(hass, "offene_dokumente"))["anzahl_offen"] == 0  # … und nicht an Claude
    assert aufrufe[-1] == ("importieren", {"datei": "20261207-Export-Alle_Buchungen.xlsx", "neu_lesen": False})
    assert d["lokal"] == ""
    karte = next(x for x in kern.ergebnis()["dokumente"] if x["id"] == d["id"])
    assert karte["weitergaben"][0]["kurz"] == "Kontoauszüge" and "sha256" not in karte


@pytest.mark.asyncio
async def test_finanzguru_export_aus_dem_import_ordner_und_umbenannt(hass, paperless, webdav):
    kontoauszuege_attrappe(hass, neu=0)
    kern = await einrichten(hass, paperless, webdav)
    await kern.post.pruefen()
    webdav.ablegen(f"{IMPORT}/Kontoauszug.xlsx", FINANZGURU)  # umbenannt – an den Spalten erkannt
    await kern.post.pruefen()
    await warten(6)
    await kern.post.pruefen()
    await fertig(kern)
    (d,) = kern.daten["dokumente"].values()
    ziel = f"{KA_ORDNER}/20261207-Export-Alle_Buchungen.xlsx"
    assert d["status"] == "weitergegeben" and d["drive_pfad"] == ziel
    assert (f"{IMPORT}/Kontoauszug.xlsx", ziel) in webdav.verschoben and f"{IMPORT}/Kontoauszug.xlsx" not in \
        webdav.dateien  # verschoben, nicht kopiert
    assert "keine neuen Buchungen" in d["weitergaben"][0]["text"]
    assert paperless.gesendet == []


@pytest.mark.asyncio
async def test_finanzguru_ohne_kontoauszuege_und_wiederholen(hass, paperless, webdav):
    kern = await einrichten(hass, paperless, webdav)
    erg = await kern.async_hochladen(FINANZGURU, "20261207-Export-Alle_Buchungen.xlsx", von="Peter")
    await fertig(kern)
    d = kern.daten["dokumente"][erg["id"]]
    assert d["status"] == "fehler" and "nicht eingerichtet" in d["fehler"] and paperless.gesendet == []
    assert d["lokal"]  # die Datei bleibt, bis sie übergeben ist
    kontoauszuege_attrappe(hass)
    assert (await dienst(hass, "wiederholen", id=d["id"]))["ok"]
    await fertig(kern)
    assert d["status"] == "weitergegeben" and d["lokal"] == ""


# ---------------------------------------------------------------- Fahrtenbuch, Versicherungen & Co.


def fahrtenbuch_attrappe(hass, aktion="als Tankung vorgeschlagen", ok=True):
    aufrufe = []

    async def suchen(call):
        aufrufe.append(dict(call.data))
        if not ok:
            return {"ok": False, "fehler": "Das Fahrtenbuch startet noch."}
        return {"ok": True, "ergebnis": [{"id": 101, "titel": "x", "aktion": aktion}]}

    hass.services.async_register("fahrtenbuch", "tankbelege_suchen", suchen)
    return aufrufe


@pytest.mark.asyncio
async def test_tankbeleg_geht_ans_fahrtenbuch(hass, paperless, webdav):
    aufrufe = fahrtenbuch_attrappe(hass)
    kern = await einrichten(hass, paperless, webdav)
    erg = await kern.async_hochladen(foto(), "IMG_0001.jpg", titel="Tankbeleg Musterstadt", von="Peter")
    await fertig(kern)
    assert paperless.gesendet[0]["titel"] == "Tankquittung Musterstadt"  # sonst hielte das Fahrtenbuch ihn für eigen
    d = kern.daten["dokumente"][erg["id"]]
    assert d["status"] == "wartet" and not d["weitergaben"]
    await hass.spaeter_ausloesen()  # nach kurzem Sammeln wird das Fahrtenbuch gefragt
    assert aufrufe == [{"tage": 3}]
    (w,) = d["weitergaben"]
    assert w["status"] == "ok" and "schlägt die Tankung vor" in w["text"] and "Zu entscheiden" in w["text"]
    # die Auswertung bestätigt es – das Fahrtenbuch wird nicht noch einmal gefragt, keine Aufgabe
    auswertung = {**AUSWERTUNG, "titel": "Tankbeleg Musterstadt", "art": "Tankquittung", "ziel": ["fahrtenbuch"],
                  "handlung": {"stufe": "nein", "text": "Nichts zu tun."}, "aufgaben": [],
                  "paperless": {**AUSWERTUNG["paperless"], "titel": "Tankbeleg Musterstadt"}}
    antwort = await dienst(hass, "auswertung_speichern", id=d["id"], auswertung=auswertung)
    assert antwort["ok"] and antwort["weitergabe"] == []
    assert paperless.geaendert[-1][1]["title"] == "Tankquittung Musterstadt"
    await hass.spaeter_ausloesen()
    assert len(aufrufe) == 1 and not d["aufgaben"]


@pytest.mark.asyncio
async def test_tankbeleg_den_das_fahrtenbuch_nicht_lesen_kann(hass, paperless, webdav):
    fahrtenbuch_attrappe(hass, aktion="kein Tankbeleg")
    kern = await einrichten(hass, paperless, webdav)
    erg = await kern.async_hochladen(foto(), "IMG_0002.jpg", von="Peter")
    await fertig(kern)
    await hass.spaeter_ausloesen()
    d = kern.daten["dokumente"][erg["id"]]
    assert not d["weitergaben"]  # nur angeboten – kein Tankbeleg, nichts zu zeigen
    auswertung = {**AUSWERTUNG, "art": "Tankquittung", "ziel": ["fahrtenbuch"], "aufgaben": [],
                  "handlung": {"stufe": "nein", "text": "Nichts zu tun."}}
    antwort = await dienst(hass, "auswertung_speichern", id=d["id"], auswertung=auswertung)
    assert antwort["weitergabe"] == ["fahrtenbuch"]
    await hass.spaeter_ausloesen()
    (w,) = d["weitergaben"]
    assert w["status"] == "hinweis" and "nicht sicher lesen" in w["text"]
    assert [a["text"] for a in d["aufgaben"]] == ["Tankung im Fahrtenbuch eintragen (Beleg liegt in Paperless)"]


def fahrtenbuch_wechselnd(hass, aktionen):
    """Fahrtenbuch, dessen Antwort sich ändern lässt: aktionen["stapel"] für die Suche der letzten Tage (None = das
    Dokument liegt nicht darin), aktionen["einzeln"] für das Nachsehen eines einzelnen Dokuments."""
    aufrufe = []

    async def suchen(call):
        aufrufe.append(dict(call.data))
        if call.data.get("paperless_id"):
            aktion = aktionen.get("erzwingen") if call.data.get("erzwingen") else aktionen["einzeln"]
            return {"ok": True, "ergebnis": [{"id": call.data["paperless_id"], "titel": "x", "aktion": aktion}]}
        if aktionen["stapel"] is None:
            return {"ok": True, "ergebnis": []}
        return {"ok": True, "ergebnis": [{"id": 101, "titel": "x", "aktion": aktionen["stapel"]}]}

    hass.services.async_register("fahrtenbuch", "tankbelege_suchen", suchen)
    return aufrufe


LOHN = {**AUSWERTUNG, "art": "Lohnabrechnung", "titel": "Verdienstabrechnung Oktober 2026", "ziel": [],
        "aufgaben": [], "handlung": {"stufe": "nein", "text": "Nichts zu tun."}}


@pytest.mark.asyncio
async def test_falscher_tankbeleg_verliert_den_hinweis_nach_der_auswertung(hass, paperless, webdav):
    """1.57.1: Das Fahrtenbuch hielt eine Lohnabrechnung für einen Tankbeleg, dort wurde er verworfen – nach der
    Auswertung („kein Ziel“) sieht der Assistent nach und nimmt „Tankbeleg erkannt“ weg."""
    aktionen = {"stapel": "als Tankung vorgeschlagen", "einzeln": "schon geprüft"}
    aufrufe = fahrtenbuch_wechselnd(hass, aktionen)
    kern = await einrichten(hass, paperless, webdav)
    erg = await kern.async_hochladen(PDF, "Lohnabrechnung.pdf", von="Peter")
    await fertig(kern)
    await hass.spaeter_ausloesen()
    d = kern.daten["dokumente"][erg["id"]]
    assert d["weitergaben"][0]["status"] == "ok"
    aktionen["stapel"] = "schon geprüft"  # im Fahrtenbuch verworfen
    antwort = await dienst(hass, "auswertung_speichern", id=d["id"], auswertung=LOHN)
    assert antwort["ok"] and antwort["weitergabe"] == []
    await hass.spaeter_ausloesen()
    assert aufrufe == [{"tage": 3}, {"tage": 3}]
    assert d["weitergaben"] == [] and not d["aufgaben"]


@pytest.mark.asyncio
async def test_tankbeleg_noch_im_fahrtenbuch_bleibt_nach_der_auswertung(hass, paperless, webdav):
    aktionen = {"stapel": "als Tankung vorgeschlagen", "einzeln": "schon im Fahrtenbuch"}
    fahrtenbuch_wechselnd(hass, aktionen)
    kern = await einrichten(hass, paperless, webdav)
    erg = await kern.async_hochladen(PDF, "Beleg.pdf", von="Peter")
    await fertig(kern)
    await hass.spaeter_ausloesen()
    d = kern.daten["dokumente"][erg["id"]]
    aktionen["stapel"] = "schon im Fahrtenbuch"
    await dienst(hass, "auswertung_speichern", id=d["id"], auswertung=LOHN)
    await hass.spaeter_ausloesen()
    (w,) = d["weitergaben"]
    assert w["status"] == "ok" and w["text"] == "Der Tankbeleg ist schon im Fahrtenbuch."


@pytest.mark.asyncio
async def test_fahrtenbuch_abgleich_einmal_nach_dem_update(hass, paperless, webdav):
    """Einmal nach dem Update: unbestätigte „Tankbeleg erkannt“ nachsehen – ältere Dokumente einzeln und nur als
    Probelauf (dabei wird nichts vorgeschlagen); bestätigte bleiben unberührt."""
    aktionen = {"stapel": "als Tankung vorgeschlagen", "einzeln": "schon geprüft"}
    aufrufe = fahrtenbuch_wechselnd(hass, aktionen)
    kern = await einrichten(hass, paperless, webdav)
    erg = await kern.async_hochladen(PDF, "Lohnabrechnung.pdf", von="Peter")
    await fertig(kern)
    await hass.spaeter_ausloesen()
    d = kern.daten["dokumente"][erg["id"]]
    assert d["weitergaben"][0]["status"] == "ok"
    bestaetigt = await kern.async_hochladen(PDF + b"2", "Tankbeleg.pdf", von="Peter")
    await fertig(kern)
    await hass.spaeter_ausloesen()
    b = kern.daten["dokumente"][bestaetigt["id"]]
    b["ziele"] = ["fahrtenbuch"]
    b["weitergaben"] = [{"ziel": "fahrtenbuch", "status": "ok", "text": "Der Tankbeleg ist schon im Fahrtenbuch."}]
    aufrufe.clear()
    kern.daten["weitergabe"] = {}  # Stand vor dem Update
    aktionen["stapel"] = None  # liegt nicht mehr in den letzten Tagen
    kern.post.fahrtenbuch_abgleichen()
    await hass.spaeter_ausloesen()
    assert aufrufe == [{"tage": 3}, {"paperless_id": d["paperless_id"], "probelauf": True}]
    assert d["weitergaben"] == []
    assert b["weitergaben"][0]["status"] == "ok"  # laut Auswertung ein Tankbeleg – nicht nachgesehen
    from custom_components.pebs_assistent.posteingang import FAHRTENBUCH_ABGLEICH_V

    assert kern.daten["weitergabe"]["fahrtenbuch_abgleich"] == FAHRTENBUCH_ABGLEICH_V
    aufrufe.clear()
    kern.post.fahrtenbuch_abgleichen()  # nur einmal
    await hass.spaeter_ausloesen()
    assert aufrufe == []


TANK = {**AUSWERTUNG, "art": "Tankquittung", "titel": "Tankquittung Musterstadt 02.12.2026", "ziel": ["fahrtenbuch"],
        "aufgaben": [], "handlung": {"stufe": "nein", "text": "Nichts zu tun."}}


@pytest.mark.asyncio
async def test_bestaetigter_tankbeleg_ausserhalb_der_letzten_tage_einzeln(hass, paperless, webdav):
    """1.57.2: Lag der Tankbeleg nicht in den letzten 3 Tagen (Altbestand), fragt der Assistent genau dieses Dokument
    an – kein „nicht gefunden“ mehr. Hier hat die Tankung im Fahrtenbuch schon einen Beleg: Hinweis, keine Aufgabe."""
    aktionen = {"stapel": None, "einzeln": "Tankung vom 02.12.2026 hat schon einen Beleg"}
    aufrufe = fahrtenbuch_wechselnd(hass, aktionen)
    kern = await einrichten(hass, paperless, webdav)
    erg = await kern.async_hochladen(PDF, "tankbeleg.pdf", von="Peter")
    await fertig(kern)
    await hass.spaeter_ausloesen()
    d = kern.daten["dokumente"][erg["id"]]
    aufrufe.clear()
    antwort = await dienst(hass, "auswertung_speichern", id=d["id"], auswertung=TANK)
    assert antwort["weitergabe"] == ["fahrtenbuch"]
    await hass.spaeter_ausloesen()
    assert aufrufe == [{"tage": 3}, {"paperless_id": d["paperless_id"]}]  # richtig, kein Probelauf
    (w,) = d["weitergaben"]
    assert w["status"] == "hinweis" and "02.12.2026 hat schon einen Beleg" in w["text"]
    assert not [a for a in d["aufgaben"] if not a.get("erledigt")]


@pytest.mark.asyncio
async def test_alter_tankbeleg_aus_dem_altbestand_ohne_aufgabe(hass, paperless, webdav):
    """Schon geprüft → erzwingen; das Fahrtenbuch (ab 1.13.2) schlägt einen alten Beleg nicht vor – Hinweis, keine
    Aufgabe „Tankung im Fahrtenbuch eintragen“."""
    aktionen = {"stapel": None, "einzeln": "schon geprüft",
                "erzwingen": "älter als 60 Tage (07.02.2025) – nicht als Tankung vorgeschlagen"}
    aufrufe = fahrtenbuch_wechselnd(hass, aktionen)
    kern = await einrichten(hass, paperless, webdav)
    erg = await kern.async_hochladen(PDF, "e-receipt.pdf", von="Peter")
    await fertig(kern)
    await hass.spaeter_ausloesen()
    d = kern.daten["dokumente"][erg["id"]]
    aufrufe.clear()
    await dienst(hass, "auswertung_speichern", id=d["id"], auswertung=TANK)
    await hass.spaeter_ausloesen()
    assert aufrufe == [{"tage": 3}, {"paperless_id": d["paperless_id"]},
                       {"paperless_id": d["paperless_id"], "erzwingen": True}]
    (w,) = d["weitergaben"]
    assert w["status"] == "hinweis" and w["text"].startswith("Tankbeleg vom 07.02.2025 – älter als 60 Tage")
    assert not d["aufgaben"]


@pytest.mark.asyncio
async def test_offene_fahrtenbuch_aufgabe_wird_nach_dem_update_neu_angeboten(hass, paperless, webdav):
    """Bis 1.57.1: „hat den Beleg in Paperless nicht gefunden“ samt Aufgabe – nach dem Update einmal einzeln anbieten."""
    aktionen = {"stapel": None, "einzeln": "an die Tankung vom 02.12.2026 gehängt"}
    aufrufe = fahrtenbuch_wechselnd(hass, aktionen)
    kern = await einrichten(hass, paperless, webdav)
    erg = await kern.async_hochladen(PDF, "tankbeleg.pdf", von="Peter")
    await fertig(kern)
    await hass.spaeter_ausloesen()
    d = kern.daten["dokumente"][erg["id"]]
    d["ziele"] = ["fahrtenbuch"]
    d["weitergaben"] = [{"ziel": "fahrtenbuch", "status": "hinweis", "text": "Laut Auswertung ein Tankbeleg – das "
                         "Fahrtenbuch hat den Beleg in Paperless nicht gefunden. Bitte die Tankung dort eintragen."}]
    d["aufgaben"] = [{"id": "a1", "text": "Tankung im Fahrtenbuch eintragen (Beleg liegt in Paperless)", "bis": None,
                      "stufe": "sollte", "erledigt": None, "geloescht": False, "system": "fahrtenbuch",
                      "erstellt": "2026-12-18T20:24:40+01:00"}]
    aufrufe.clear()
    kern.daten["weitergabe"] = {"fahrtenbuch_abgleich": 1}  # Stand nach 1.57.1
    kern.post.fahrtenbuch_abgleichen()
    await hass.spaeter_ausloesen()
    assert aufrufe == [{"tage": 3}, {"paperless_id": d["paperless_id"]}]
    (w,) = d["weitergaben"]
    assert w["status"] == "ok" and "an die Tankung vom 02.12.2026 gehängt" in w["text"]
    assert d["aufgaben"] == []


@pytest.mark.asyncio
async def test_einzeln_nachsehen_schlaegt_nichts_vor_und_wiederholt_nicht(hass, paperless, webdav):
    aktionen = {"stapel": "als Tankung vorgeschlagen", "einzeln": "als Tankung vorschlagen"}  # Wortlaut im Probelauf
    aufrufe = fahrtenbuch_wechselnd(hass, aktionen)
    kern = await einrichten(hass, paperless, webdav)
    erg = await kern.async_hochladen(PDF, "Beleg.pdf", von="Peter")
    await fertig(kern)
    await hass.spaeter_ausloesen()
    d = kern.daten["dokumente"][erg["id"]]
    aufrufe.clear()
    kern.daten["weitergabe"] = {}
    aktionen["stapel"] = None
    kern.post.fahrtenbuch_abgleichen()
    await hass.spaeter_ausloesen()
    assert aufrufe == [{"tage": 3}, {"paperless_id": d["paperless_id"], "probelauf": True}]  # kein zweiter Versuch
    assert d["weitergaben"][0]["status"] == "ok"  # unklar – bleibt, wie es war


@pytest.mark.asyncio
async def test_versicherung_wird_angestossen_einmal_fuer_mehrere(hass, paperless, webdav):
    aufrufe = []

    async def aktualisieren(call):
        aufrufe.append(dict(call.data))
        return {"status": "ok"}

    hass.services.async_register("pebs_versicherungen", "aktualisieren", aktualisieren)
    kern = await einrichten(hass, paperless, webdav)
    offen = None
    doks = []
    for name in ("Police.pdf", "Nachtrag.pdf"):
        erg = await kern.async_hochladen(PDF + name.encode(), name, von="Peter")
        await fertig(kern)
        doks.append(kern.daten["dokumente"][erg["id"]])
    offen = await dienst(hass, "offene_dokumente")
    assert list(offen["ziele"]) == ["versicherungen"]  # nur eingerichtete Ziele
    for d in doks:
        auswertung = {**AUSWERTUNG, "art": "Nachtrag", "ziel": ["versicherungen", "quatsch"]}
        antwort = await dienst(hass, "auswertung_speichern", id=d["id"], auswertung=auswertung)
        assert antwort["weitergabe"] == ["versicherungen"] and any("quatsch" in h for h in antwort["hinweise"])
        assert d["weitergaben"][0]["status"] == "geplant"
    await hass.spaeter_ausloesen()
    assert aufrufe == [{}]  # einmal für beide Dokumente
    for d in doks:
        (w,) = d["weitergaben"]
        assert w["status"] == "ok" and w["name"] == "peBs Versicherungen & Verträge"
    ziele = {z["ziel"]: z for z in kern.ergebnis()["ziele"]}
    assert ziele["versicherungen"]["da"] and not ziele["krankenkasse"]["da"]


@pytest.mark.asyncio
async def test_alte_anweisung_ohne_ziel_wird_geraten(hass, paperless, webdav):
    aufrufe = []

    async def aktualisieren(call):
        aufrufe.append(1)
        return {}

    hass.services.async_register("pebs_strom_wasser", "aktualisieren", aktualisieren)
    kern = await einrichten(hass, paperless, webdav)
    erg = await kern.async_hochladen(PDF, "Rechnung.pdf", von="Peter")
    await fertig(kern)
    antwort = await dienst(hass, "auswertung_speichern", id=erg["id"], auswertung=AUSWERTUNG)  # ohne „ziel“
    assert antwort["weitergabe"] == ["strom_wasser"]
    await hass.spaeter_ausloesen()
    assert aufrufe == [1]


@pytest.mark.asyncio
async def test_orte_der_karten_in_den_dashboards(hass, paperless, webdav):
    from types import SimpleNamespace

    class Dashboard:
        def __init__(self, titel, views):
            self.config = {"title": titel}
            self._views = views

        async def async_load(self, force):
            return {"views": self._views}

    hass.data["lovelace"] = SimpleNamespace(dashboards={
        "dashboard-finanzen": Dashboard("Finanzen ", [
            {"title": "Versicherungen", "path": "versicherungen", "cards": [{"type": "custom:pebs-versicherungen-karte"}]},
            {"title": "Kontoauszüge", "path": "kontoauszuege", "type": "panel",
             "cards": [{"type": "custom:pebs-kontoauszuege-karte"}]}]),
        "dashboard-auto": Dashboard("Auto", [{"title": "Fahrten", "sections": [
            {"type": "grid", "cards": [{"type": "vertical-stack", "cards": [{"type": "custom:fahrtenbuch-karte"}]}]}]}]),
    })
    kern = await einrichten(hass, paperless, webdav)
    await kern.post.orte_laden()
    assert kern.post.orte["kontoauszuege"] == {"titel": "Finanzen › Kontoauszüge", "pfad": "/dashboard-finanzen/kontoauszuege"}
    assert kern.post.orte["fahrtenbuch"] == {"titel": "Auto › Fahrten", "pfad": "/dashboard-auto/0"}
    assert "strom_wasser" not in kern.post.orte
    assert await kern.post.ort_assistent() is None  # die eigene Karte steht noch nirgends
    hass.data["lovelace"].dashboards["pebs-assistent"] = Dashboard("Dokumente", [
        {"title": "Übersicht", "cards": [{"type": "custom:pebs-assistent-karte"}]}])
    kern.post._orte_zeit = 0
    assert await kern.post.ort_assistent() == {"titel": "Dokumente › Übersicht", "pfad": "/pebs-assistent/0"}
    zf = next(z for z in kern.post.ziele_status() if z["ziel"] == "fahrtenbuch")
    assert zf["domain"] == "fahrtenbuch"


def test_herkunft_nur_eigene_seiten():
    from custom_components.pebs_assistent import logik

    assert logik.herkunft_pruefen("/dashboard-mg/fahrtenbuch", "Fahrtenbuch › Tanken") == {
        "pfad": "/dashboard-mg/fahrtenbuch", "text": "Fahrtenbuch › Tanken"}
    assert logik.herkunft_pruefen("/dashboard-mg/1?tab=x", "")["text"] == "vorherige Seite"
    for falsch in ("https://boese.example/", "//boese.example/x", "/\\boese", "javascript:alert(1)", "", None,
                   "/a b", '/a"><script>'):
        assert logik.herkunft_pruefen(falsch, "x") is None, falsch


@pytest.mark.asyncio
async def test_upload_aus_dem_fahrtenbuch_unleserlich_wird_erzwungen(hass, paperless, webdav):
    aufrufe = []

    async def suchen(call):
        aufrufe.append(dict(call.data))
        aktion = "als Tankung vorgeschlagen" if call.data.get("erzwingen") else "kein Tankbeleg"
        return {"ok": True, "ergebnis": [{"id": 101, "titel": "x", "aktion": aktion}]}

    hass.services.async_register("fahrtenbuch", "tankbelege_suchen", suchen)
    kern = await einrichten(hass, paperless, webdav)
    herkunft = {"pfad": "/dashboard-auto/0", "text": "Fahrtenbuch › Tanken"}
    erg = await kern.async_hochladen(foto(), "IMG_0003.jpg", von="Peter", ziel="fahrtenbuch", herkunft=herkunft)
    await fertig(kern)
    d = kern.daten["dokumente"][erg["id"]]
    assert d["ziel_hinweis"] == "fahrtenbuch" and d["herkunft"] == herkunft
    await hass.spaeter_ausloesen()
    assert aufrufe == [{"tage": 3}, {"paperless_id": 101, "erzwingen": True}]
    (w,) = d["weitergaben"]
    assert w["status"] == "ok" and "nicht sicher lesbar" in w["text"] and not d["aufgaben"]
    daten = kern.ergebnis()
    eintrag = next(x for x in daten["dokumente"] if x["id"] == d["id"])
    assert eintrag["herkunft"] == herkunft and eintrag["ziel_hinweis"] == "fahrtenbuch"


@pytest.mark.asyncio
async def test_upload_aus_der_krankenkasse_geht_gleich_dorthin(hass, paperless, webdav):
    aufrufe = []

    async def aktualisieren(call):
        aufrufe.append(dict(call.data))
        return {"status": "ok"}

    hass.services.async_register("pebs_kk_leistungen", "aktualisieren", aktualisieren)
    kern = await einrichten(hass, paperless, webdav)
    erg = await kern.async_hochladen(PDF, "Leistungsauskunft.pdf", von="Peter", ziel="krankenkasse")
    await fertig(kern)
    d = kern.daten["dokumente"][erg["id"]]
    assert d["status"] == "wartet"  # noch nicht ausgewertet …
    await hass.spaeter_ausloesen()
    assert aufrufe == [{}]  # … aber schon an die Krankenkasse übergeben
    (w,) = [x for x in d["weitergaben"] if x["ziel"] == "krankenkasse"]
    assert w["status"] == "ok"
    # die Auswertung (ohne Ziel) nimmt die Weitergabe nicht wieder weg und stößt nicht noch einmal an
    auswertung = {**AUSWERTUNG, "ziel": []}
    await dienst(hass, "auswertung_speichern", id=d["id"], auswertung=auswertung)
    await hass.spaeter_ausloesen()
    assert aufrufe == [{}] and [x["ziel"] for x in d["weitergaben"]] == ["krankenkasse"]
    # unbekannte Ziele werden nicht gemerkt
    erg = await kern.async_hochladen(PDF, "Brief.pdf", von="Peter", ziel="irgendwas")
    assert "ziel_hinweis" not in kern.daten["dokumente"][erg["id"]]


# ---------------------------------------------------------------- Import-Ordner wechseln: Umzug


@pytest.mark.asyncio
async def test_import_ordner_wechseln_zieht_um(hass, paperless, webdav):
    from custom_components.pebs_assistent.const import CONF_IMPORT_ORDNER

    kern = await einrichten(hass, paperless, webdav)
    erg = await kern.async_hochladen(PDF, "Rechnung.pdf", von="Peter")  # Kopie im bisherigen Import-Ordner
    await fertig(kern)
    webdav.ablegen(f"{IMPORT}/Alt.pdf", b"%PDF-1.4 alt", stunden_alt=48)
    webdav.ablegen(f"{IMPORT}/_Originale/Brief/Seite 1.jpg", foto())
    webdav.ablegen(f"{IMPORT}/.DS_Store", b"x")
    await kern.post.pruefen()  # Grundstand; der Ordner wird gemerkt
    assert kern.daten["import"]["bisher"] == IMPORT
    webdav.ablegen(f"{IMPORT}/Wartet.pdf", b"%PDF-1.4 wartet")  # noch in der Ruhezeit
    await kern.post.pruefen()
    assert set(kern.daten["beobachten"]["kandidaten"]) == {"Wartet.pdf"}

    # im neuen Ordner liegt schon etwas: Unsortiertes von peBs Ordnerstruktur, ein gleichnamiges PDF, eigene Originale
    webdav.ablegen(f"{NEU}/_Unsortiert/Alte Scans/a.pdf", PDF + b"a", stunden_alt=24)
    webdav.ablegen(f"{NEU}/Alt.pdf", b"%PDF-1.4 anderes", stunden_alt=24)
    webdav.ablegen(f"{NEU}/_Originale/Anderes/Seite 1.jpg", foto((10, 10, 10)), stunden_alt=24)

    kern.opt[CONF_IMPORT_ORDNER] = NEU  # wie nach dem Ändern der Einstellungen
    await kern.post.pruefen()
    await fertig(kern)
    u = kern.daten["import"]["umzug"]
    assert (u["status"], u["von"], u["nach"], u["geloescht"], u["dokumente"]) == ("fertig", IMPORT, NEU, True, 1)
    assert u["verschoben"] == 4 and kern.daten["import"]["bisher"] == NEU
    assert IMPORT not in webdav.ordner and not [x for x in webdav.dateien if x.startswith(IMPORT + "/")]
    assert webdav.dateien[f"{NEU}/Alt.pdf"] == b"%PDF-1.4 anderes"  # nichts überschrieben
    assert webdav.dateien[f"{NEU}/Alt (2).pdf"] == b"%PDF-1.4 alt"
    assert {f"{NEU}/Rechnung.pdf", f"{NEU}/Wartet.pdf", f"{NEU}/_Originale/Brief/Seite 1.jpg",
            f"{NEU}/_Originale/Anderes/Seite 1.jpg", f"{NEU}/_Unsortiert/Alte Scans/a.pdf"} <= set(webdav.dateien)
    assert kern.daten["dokumente"][erg["id"]]["drive_pfad"] == f"{NEU}/Rechnung.pdf"
    st = kern.daten["beobachten"]
    assert st["pfad"] == NEU and {"Rechnung.pdf", "Alt.pdf", "Alt (2).pdf"} <= set(st["bekannt"])
    assert set(st["kandidaten"]) == {"Wartet.pdf"}  # wartete im bisherigen Ordner – wird im neuen importiert
    status = kern.ergebnis()["beobachten"]
    assert status["umzug"]["verschoben"] == 4 and "wege" not in status["umzug"] and not status["umzug_wartet"]

    await warten(6)
    await kern.post.pruefen()
    await fertig(kern)
    assert sorted(d["name"] for d in kern.daten["dokumente"].values()) == ["Rechnung.pdf", "Wartet.pdf"]

    # Ordner mit „_“ vorne (z. B. Unsortiertes von peBs Ordnerstruktur) werden nie importiert
    webdav.ablegen(f"{NEU}/_Unsortiert/Noch mehr/b.pdf", PDF + b"b")
    webdav.ablegen(f"{NEU}/_Unsortiert/c.pdf", PDF + b"c")
    await kern.post.pruefen()
    await warten(10)
    await kern.post.pruefen()
    await fertig(kern)
    assert len(kern.daten["dokumente"]) == 2 and not kern.daten["beobachten"]["kandidaten"]

    # kein zweiter Umzug: der Ordner bleibt derselbe
    await kern.post.pruefen()
    assert kern.daten["import"]["umzug"]["zeit"] == u["zeit"]


@pytest.mark.asyncio
async def test_umzug_wartet_auf_drive_und_hat_grenzen(hass, paperless, webdav, monkeypatch):
    from custom_components.pebs_assistent import posteingang
    from custom_components.pebs_assistent.const import CONF_IMPORT_ORDNER

    kern = await einrichten(hass, paperless, webdav)
    webdav.ablegen(f"{IMPORT}/Alt.pdf", PDF, stunden_alt=48)
    await kern.post.pruefen()
    kern.opt[CONF_IMPORT_ORDNER] = NEU
    webdav.kaputt = True  # Synology Drive nicht erreichbar: später erneut, solange wird nichts angesehen
    await kern.post.pruefen()
    u = kern.daten["import"]["umzug"]
    assert u["status"] == "wartet" and u["versuche"] == 1 and "nicht erreichbar" in u["fehler"]
    assert kern.post.umzug_wartet() and kern.ergebnis()["beobachten"]["umzug_wartet"]
    assert kern.daten["beobachten"]["pfad"] == IMPORT
    webdav.kaputt = False
    await kern.post.pruefen()
    u = kern.daten["import"]["umzug"]
    assert u["status"] == "fertig" and u["versuche"] == 1 and f"{NEU}/Alt.pdf" in webdav.dateien
    assert not kern.post.umzug_wartet() and kern.daten["beobachten"]["pfad"] == NEU

    # mehr Einträge als erlaubt: nichts verschoben, nur gewechselt
    monkeypatch.setattr(posteingang, "MAX_UMZUG", 1)
    webdav.ablegen(f"{NEU}/b.pdf", PDF + b"b")
    kern.opt[CONF_IMPORT_ORDNER] = "/home/Drive/Eingang neu"
    await kern.post.pruefen()
    u = kern.daten["import"]["umzug"]
    assert u["status"] == "uebersprungen" and "mehr als 1" in u["hinweis"] and f"{NEU}/Alt.pdf" in webdav.dateien
    assert kern.daten["import"]["bisher"] == "/home/Drive/Eingang neu"

    # der neue Ordner liegt im bisherigen: dort bleibt alles liegen
    webdav.ablegen("/home/Drive/Eingang neu/x.pdf", PDF + b"x")
    kern.opt[CONF_IMPORT_ORDNER] = "/home/Drive/Eingang neu/Unterordner"
    await kern.post.pruefen()
    u = kern.daten["import"]["umzug"]
    assert u["status"] == "uebersprungen" and "im bisherigen" in u["hinweis"]
    assert "/home/Drive/Eingang neu/x.pdf" in webdav.dateien


@pytest.mark.asyncio
async def test_umzug_laesst_die_ablage_in_ruhe(hass, paperless, webdav):
    from custom_components.pebs_assistent.const import CONF_IMPORT_ORDNER

    kern = await einrichten(hass, paperless, webdav, {"import_ordner": "/home/Drive"})
    webdav.ablegen("/home/Drive/Haus/Rechnung.pdf", PDF)
    await kern.post.pruefen()
    kern.opt[CONF_IMPORT_ORDNER] = "/Gemeinsam/Eingang"  # außerhalb der Ablage
    await kern.post.pruefen()
    u = kern.daten["import"]["umzug"]
    assert u["status"] == "uebersprungen" and "Ablage selbst" in u["hinweis"]
    assert "/home/Drive/Haus/Rechnung.pdf" in webdav.dateien and not webdav.verschoben



@pytest.mark.asyncio
async def test_weiterleiten_unsicher_fragt_erst(hass, paperless, webdav):
    """Ab 1.85.0: Sicheres geht automatisch weiter, Unsicheres erst nach „Ja“ – Nein und Neu auswerten bleiben dabei."""
    aufrufe = []

    async def lesen(call):
        aufrufe.append(1)
        return {}

    hass.services.async_register("pebs_versicherungen", "aktualisieren", lesen)
    hass.services.async_register("pebs_strom_wasser", "aktualisieren", lesen)
    kern = await einrichten(hass, paperless, webdav)
    erg = await kern.async_hochladen(PDF, "Unklar.pdf", von="Peter")
    await fertig(kern)
    d = kern.daten["dokumente"][erg["id"]]
    aus = {**AUSWERTUNG, "ziel": [], "ziel_unsicher": ["versicherungen", "krankenkasse"], "sicherheit": "mittel"}
    antwort = await dienst(hass, "auswertung_speichern", id=d["id"], auswertung=aus)
    assert antwort["weitergabe"] == [] and not d["weitergaben"]
    fragen = [a for a in d["aufgaben"] if a.get("system") == "weiterleiten"]
    assert [a["ziel"] for a in fragen] == ["versicherungen"]  # die Krankenkasse ist nicht eingerichtet
    assert fragen[0]["text"] == "Weiterleiten an peBs Versicherungen & Verträge?" and not fragen[0]["erledigt"]
    await hass.spaeter_ausloesen()
    assert aufrufe == []
    # Nein: nichts geht raus, auch nicht nach „Neu auswerten“ mit sicherem Ziel
    await dienst(hass, "aufgabe", id=d["id"], aufgabe=fragen[0]["id"], status="abgelehnt")
    assert d["ziele_antwort"] == {"versicherungen": "nein"}
    await dienst(hass, "auswertung_speichern", id=d["id"], auswertung={**AUSWERTUNG, "ziel": ["versicherungen"]})
    assert not d["weitergaben"] and not any(a.get("system") == "weiterleiten" and not a["erledigt"] for a in d["aufgaben"])
    # von Hand geht es trotzdem
    assert (await dienst(hass, "weiterleiten", id=d["id"], ziel="versicherungen"))["ok"]
    assert d["weitergaben"][0]["status"] == "geplant"
    await hass.spaeter_ausloesen()
    assert aufrufe == [1] and d["weitergaben"][0]["status"] == "ok"
    assert not (await dienst(hass, "weiterleiten", id=d["id"], ziel="krankenkasse"))["ok"]
    # unsichere Auswertung („niedrig“): auch das genannte Ziel wird erst gefragt; Ja gibt es weiter
    await dienst(hass, "auswertung_speichern", id=d["id"], auswertung={
        **AUSWERTUNG, "ziel": ["strom_wasser"], "sicherheit": "niedrig"})
    frage = next(a for a in d["aufgaben"] if a.get("system") == "weiterleiten" and not a["erledigt"])
    assert frage["ziel"] == "strom_wasser"
    await dienst(hass, "aufgabe", id=d["id"], aufgabe=frage["id"], status="erledigt")
    await hass.spaeter_ausloesen()
    assert next(w for w in d["weitergaben"] if w["ziel"] == "strom_wasser")["status"] == "ok"
