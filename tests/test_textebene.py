"""Textebene (ab 1.49.0): Scans ohne Text in Drive durch die Fassung aus Paperless mit Texterkennung ersetzen.

Alle Beispieldaten sind frei erfunden.
"""

import io

from PIL import Image
from pypdf import PdfWriter
import pytest
from reportlab.pdfgen import canvas

import ha_attrappe
from conftest import einrichten, fertig
from custom_components.pebs_assistent import pdf_bauen, textebene

IMPORT = "/home/Drive/HA Dokumentenimport"


def foto(farbe=(235, 235, 235)):
    ausgabe = io.BytesIO()
    Image.new("RGB", (300, 400), farbe).save(ausgabe, "JPEG")
    return ausgabe.getvalue()


def scan(seiten=2):
    """PDF nur aus Bildern – wie ein Scan ohne Texterkennung."""
    return pdf_bauen.bilder_zu_pdf([(f"{i}.jpg", foto((230 + i, 230, 230))) for i in range(seiten)])


def mit_text(seiten=2, text="Stadtwerke Musterstadt – Abrechnung"):
    ausgabe = io.BytesIO()
    c = canvas.Canvas(ausgabe)
    for i in range(seiten):
        c.drawString(72, 750, f"{text}, Seite {i + 1}")
        c.showPage()
    c.save()
    return ausgabe.getvalue()


def dok_von(kern, kennung):
    return kern.daten["dokumente"][kennung]


# ---------------------------------------------------------------- reine Logik


def test_pruefen():
    assert textebene.pruefen(mit_text(2)) == {"pdf": True, "seiten": 2, "ohne_text": [], "fehler": ""}
    assert textebene.pruefen(scan(3))["ohne_text"] == [1, 2, 3]
    gemischt = pdf_bauen.pdfs_zusammenfuegen([mit_text(1), scan(1), mit_text(1)])
    assert textebene.pruefen(gemischt)["ohne_text"] == [2]
    # nur eine Seitenzahl o. Ä. zählt nicht als Text
    assert textebene.pruefen(mit_text(1, text="3"))["ohne_text"] == [1]
    assert textebene.pruefen(b"Hallo")["fehler"] == "kein PDF"
    kaputt = textebene.pruefen(b"%PDF-1.4\nkaputt")
    assert kaputt["fehler"].startswith("nicht lesbar") and not kaputt["ohne_text"]
    assert textebene.pruefen(scan(3), max_seiten=2)["fehler"] == "mehr als 2 Seiten"
    schreiber = PdfWriter()
    schreiber.append(io.BytesIO(scan(1)))
    schreiber.encrypt(user_password="geheim", algorithm="RC4-128")
    puffer = io.BytesIO()
    schreiber.write(puffer)
    assert textebene.pruefen(puffer.getvalue())["fehler"] == "verschlüsselt"


def test_lohnt():
    vorher = {"pdf": True, "seiten": 3, "ohne_text": [1, 3], "fehler": ""}
    assert textebene.lohnt(vorher, {"pdf": True, "seiten": 3, "ohne_text": [], "fehler": ""}) == ""
    assert textebene.lohnt(vorher, {"pdf": True, "seiten": 3, "ohne_text": [3], "fehler": ""}) == ""
    assert "auch nichts erkannt" in textebene.lohnt(vorher, {"pdf": True, "seiten": 3, "ohne_text": [1, 3],
                                                             "fehler": ""})
    assert "fehlt Text" in textebene.lohnt(vorher, {"pdf": True, "seiten": 3, "ohne_text": [2], "fehler": ""})
    assert "2 statt 3 Seiten" in textebene.lohnt(vorher, {"pdf": True, "seiten": 2, "ohne_text": [], "fehler": ""})
    assert "kein lesbares PDF" in textebene.lohnt(vorher, {"pdf": False, "seiten": 0, "ohne_text": [],
                                                           "fehler": "kein PDF"})


# ---------------------------------------------------------------- Ablauf in Home Assistant


@pytest.mark.asyncio
async def test_scan_wird_in_drive_ersetzt(hass, paperless, webdav):
    kern = await einrichten(hass, paperless, webdav)
    original, archiv = scan(2), mit_text(2)
    paperless.archiv = archiv
    erg = await kern.async_hochladen(original, "Scan.pdf", von="Peter")
    await fertig(kern)
    dok = dok_von(kern, erg["id"])
    t = dok["textebene"]
    assert t["status"] == "ersetzt" and t["seiten"] == 2 and t["ohne_text"] == 2 and t["nachher_ohne"] == 0
    assert webdav.dateien[f"{IMPORT}/Scan.pdf"] == archiv  # gleicher Name, gleicher Ort
    assert dok["drive_pfad"] == f"{IMPORT}/Scan.pdf"
    assert paperless.gesendet[0]["daten"] == original  # Paperless bekam das Original – es bleibt dort
    assert dok["status"] == "wartet"  # die Auswertung läuft wie immer
    karte = kern.ergebnis()
    assert karte["dokumente"][0]["textebene"]["status"] == "ersetzt" and karte["einstellungen"]["textebene"] is True
    # die neue Fassung gilt als schon importiert (z. B. wenn sie jemand noch einmal in den Import-Ordner legt)
    assert kern.post._schon_da(archiv)  # noqa: SLF001
    assert kern.pl_eingang._gleicher_inhalt(archiv)["id"] == erg["id"]  # noqa: SLF001
    # der Takt fasst es nicht noch einmal an
    hochgeladen = list(webdav.hochgeladen)
    ha_attrappe.UHR.vor(hours=2)
    await kern._takt()  # noqa: SLF001
    await fertig(kern)
    assert webdav.hochgeladen == hochgeladen


@pytest.mark.asyncio
async def test_pdf_mit_text_bleibt(hass, paperless, webdav):
    kern = await einrichten(hass, paperless, webdav)
    paperless.archiv = mit_text(2, text="Andere Fassung aus Paperless")
    original = mit_text(2)
    erg = await kern.async_hochladen(original, "Brief.pdf")
    await fertig(kern)
    assert dok_von(kern, erg["id"])["textebene"]["status"] == "vorhanden"
    assert webdav.dateien[f"{IMPORT}/Brief.pdf"] == original
    assert not paperless.geladen  # nichts aus Paperless geholt


@pytest.mark.asyncio
async def test_ohne_gewinn_oder_andere_seitenzahl_bleibt(hass, paperless, webdav):
    kern = await einrichten(hass, paperless, webdav)
    paperless.archiv = scan(2)  # Paperless hat auch nichts erkannt
    erg = await kern.async_hochladen(scan(2), "Leer.pdf")
    await fertig(kern)
    t = dok_von(kern, erg["id"])["textebene"]
    assert t["status"] == "unveraendert" and "auch nichts erkannt" in t["hinweis"]
    assert webdav.hochgeladen == [f"{IMPORT}/Leer.pdf"]  # nur die erste Kopie

    paperless.archiv = mit_text(1)
    erg = await kern.async_hochladen(scan(2), "Zwei Seiten.pdf")
    await fertig(kern)
    t = dok_von(kern, erg["id"])["textebene"]
    assert t["status"] == "unveraendert" and "1 statt 2 Seiten" in t["hinweis"]

    paperless.archiv = None  # Paperless hat keine archivierte Fassung angelegt
    erg = await kern.async_hochladen(scan(1), "Ohne Archiv.pdf")
    await fertig(kern)
    t = dok_von(kern, erg["id"])["textebene"]
    assert t["status"] == "unveraendert" and "keine Fassung" in t["hinweis"]


@pytest.mark.asyncio
async def test_andere_datei_in_paperless(hass, paperless, webdav):
    kern = await einrichten(hass, paperless, webdav)
    paperless.archiv = mit_text(2)
    original = scan(2)

    async def anders(dok_id):  # Paperless nennt eine andere Prüfsumme (z. B. über den Namen gefunden)
        return {"original_checksum": "0" * 32, "has_archive_version": True}

    paperless.metadaten = anders
    erg = await kern.async_hochladen(original, "Scan.pdf")
    await fertig(kern)
    t = dok_von(kern, erg["id"])["textebene"]
    assert t["status"] == "unveraendert" and "nicht genau diese Datei" in t["hinweis"]
    assert webdav.dateien[f"{IMPORT}/Scan.pdf"] == original


@pytest.mark.asyncio
async def test_drive_inzwischen_geaendert(hass, paperless, webdav):
    kern = await einrichten(hass, paperless, webdav)
    paperless.archiv = mit_text(2)
    original = scan(2)
    geaendert = scan(3)
    laden = paperless.laden

    async def laden_und_aendern(dok_id, **art):
        erg = await laden(dok_id, **art)
        webdav.dateien[f"{IMPORT}/Scan.pdf"] = geaendert  # jemand legt währenddessen eine neue Fassung ab
        return erg

    paperless.laden = laden_und_aendern
    erg = await kern.async_hochladen(original, "Scan.pdf")
    await fertig(kern)
    t = dok_von(kern, erg["id"])["textebene"]
    assert t["status"] == "unveraendert" and "inzwischen geändert" in t["hinweis"]
    assert webdav.dateien[f"{IMPORT}/Scan.pdf"] == geaendert


@pytest.mark.asyncio
async def test_fehler_takt_und_erneut_versuchen(hass, paperless, webdav):
    kern = await einrichten(hass, paperless, webdav)
    archiv = mit_text(2)
    paperless.archiv = archiv
    laden = paperless.laden

    async def laden_drive_weg(dok_id, **art):
        erg = await laden(dok_id, **art)
        webdav.kaputt = True  # Drive ist kurz nicht erreichbar
        return erg

    paperless.laden = laden_drive_weg
    erg = await kern.async_hochladen(scan(2), "Scan.pdf")
    await fertig(kern)
    dok = dok_von(kern, erg["id"])
    t = dok["textebene"]
    assert t["status"] == "offen" and t["versuche"] == 1 and "nicht erreichbar" in t["fehler"]
    assert not dok.get("lokal")  # aufgeräumt – der nächste Versuch nimmt die Datei aus Drive
    webdav.kaputt = False
    paperless.laden = laden

    ha_attrappe.UHR.vor(minutes=10)  # zu früh für den nächsten Versuch
    assert not kern._text_faellig(dok, ha_attrappe.UHR.now())  # noqa: SLF001
    ha_attrappe.UHR.vor(minutes=6)
    await kern._takt()  # noqa: SLF001
    await fertig(kern)
    assert t["status"] == "ersetzt"
    assert webdav.dateien[f"{IMPORT}/Scan.pdf"] == archiv

    # dreimal nicht erreichbar: aufgegeben, „Erneut versuchen“ holt es zurück
    erg = await kern.async_hochladen(scan(1), "Zweiter Scan.pdf")
    paperless.archiv = mit_text(1)
    paperless.nicht_erreichbar = False

    async def nie(dok_id):
        raise paperless.quellen.QuellenFehler("Paperless nicht erreichbar (Test).")

    metadaten = paperless.metadaten
    paperless.metadaten = nie
    await fertig(kern)
    dok2 = dok_von(kern, erg["id"])
    for _ in range(2):
        ha_attrappe.UHR.vor(hours=1)
        await kern._takt()  # noqa: SLF001
        await fertig(kern)
    t2 = dok2["textebene"]
    assert t2["status"] == "unveraendert" and t2["wiederholbar"] and t2["versuche"] == 3
    assert kern.ergebnis()["dokumente"][0]["textebene"]["wiederholbar"] is True  # Karte: „Erneut versuchen“
    paperless.metadaten = metadaten
    assert (await kern._wiederholen({"id": erg["id"]}))["ok"]  # noqa: SLF001
    await fertig(kern)
    assert t2["status"] == "ersetzt" and not t2["wiederholbar"]


@pytest.mark.asyncio
async def test_aus_dem_import_ordner_und_zusammengefuegte_fotos(hass, paperless, webdav):
    kern = await einrichten(hass, paperless, webdav)
    paperless.archiv = mit_text(1)
    await kern.post.pruefen()  # Grundstand
    original = scan(1)
    webdav.ablegen(f"{IMPORT}/Genius.pdf", original)
    await kern.post.pruefen()
    ha_attrappe.UHR.vor(minutes=6)
    await kern.post.pruefen()
    await fertig(kern)
    dok = next(d for d in kern.daten["dokumente"].values() if d["name"] == "Genius.pdf")
    assert dok["quelle"] == "drive" and dok["textebene"]["status"] == "ersetzt"
    assert webdav.dateien[f"{IMPORT}/Genius.pdf"] == paperless.archiv
    # die ersetzte Datei wird nicht noch einmal importiert
    ha_attrappe.UHR.vor(minutes=10)
    await kern.post.pruefen()
    ha_attrappe.UHR.vor(minutes=10)
    await kern.post.pruefen()
    await fertig(kern)
    assert len(kern.daten["dokumente"]) == 1

    # mehrere Fotos in der Karte → ein PDF ohne Text → bekommt die Fassung aus Paperless
    paperless.archiv = mit_text(2)
    for nr in (1, 2):
        erg = await kern.async_hochladen(foto(), f"Seite {nr}.jpg", stapel="abcdefgh12", nr=nr, anzahl=2,
                                         titel="Zwei Fotos")
    await fertig(kern)
    dok = dok_von(kern, erg["id"])
    assert dok["name"].endswith(".pdf") and dok["textebene"]["status"] == "ersetzt"
    assert webdav.dateien[dok["drive_pfad"]] == paperless.archiv


@pytest.mark.asyncio
async def test_aus_und_alte_dokumente(hass, paperless, webdav):
    kern = await einrichten(hass, paperless, webdav, {"textebene": False})
    paperless.archiv = mit_text(1)
    original = scan(1)
    erg = await kern.async_hochladen(original, "Scan.pdf")
    await fertig(kern)
    dok = dok_von(kern, erg["id"])
    assert "textebene" not in dok and webdav.dateien[f"{IMPORT}/Scan.pdf"] == original
    assert kern.ergebnis()["einstellungen"]["textebene"] is False
    # später eingeschaltet: ältere Dokumente (ohne Stand) bleiben, wie sie sind
    kern.opt["textebene"] = True
    ha_attrappe.UHR.vor(hours=2)
    await kern._takt()  # noqa: SLF001
    await fertig(kern)
    assert "textebene" not in dok and webdav.dateien[f"{IMPORT}/Scan.pdf"] == original
    # andere Dateitypen bekommen keinen Stand
    erg = await kern.async_hochladen(foto(), "Foto.jpg")
    await fertig(kern)
    assert "textebene" not in dok_von(kern, erg["id"])
    # Schalter über den Dienst der Karte
    assert kern._einstellungen({"textebene": True})["geaendert"]  # noqa: SLF001
    assert kern.entry.options["textebene"] is True
