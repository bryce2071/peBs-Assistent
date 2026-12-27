"""Dateien, die Paperless als Bild zu groß sind, und Office-Dateien, die es nicht umwandeln konnte (alles erfunden)."""

import hashlib
import io

from PIL import Image
from pypdf import PdfReader
import pytest

from conftest import dienst, einrichten, fertig

IMPORT = "/home/Drive/HA Dokumentenimport"
MELDUNG = ("scan.pdf: Error occurred while consuming document scan.pdf: DecompressionBombError: Image size "
           "(246608800 pixels) exceeds limit of 178956970 pixels, could be decompression bomb DOS attack.")
OFFICE = "brief.docx: Error occurred while consuming document brief.docx: Error while converting document to PDF: "


def scan(breite=3264, hoehe=2448):
    """Scan, bei dem die Seite so viele Punkt groß ist wie das Foto Pixel hat."""
    aus = io.BytesIO()
    Image.new("RGB", (breite, hoehe), (240, 240, 230)).save(aus, "PDF", resolution=72)
    return aus.getvalue()


def senden_mit(paperless, fehler, wie_oft):
    """Die ersten ``wie_oft`` Dateien lehnt Paperless mit ``fehler`` ab (Antwort wie Paperless 3)."""
    echt = paperless.senden

    async def senden(*a, **k):
        kennung = await echt(*a, **k)
        if len(paperless.gesendet) <= wie_oft:
            paperless.dokumente.clear()
            paperless.aufgaben[kennung] = [{"task_id": kennung, "status": "failure", "result_data": {
                "traceback": "File x", "error_type": "ConsumerError", "error_message": fehler}}]
        return kennung

    paperless.senden = senden


def test_meldung_und_verkleinern():
    from custom_components.pebs_assistent import zu_gross

    assert zu_gross.meldung(MELDUNG) == (246608800, 178956970) and zu_gross.meldung("Kaputte Datei") is None
    klein, was = zu_gross.verkleinern(scan(), 246608800, 178956970)
    seite = PdfReader(io.BytesIO(klein)).pages[0]
    w, h = float(seite.mediabox.width), float(seite.mediabox.height)
    assert was == "seite" and (w / 72 * 400) * (h / 72 * 400) < 178956970
    assert abs(w / h - 3264 / 2448) < 0.01 and seite.images[0].image.size == (3264, 2448)  # volle Schärfe

    aus = io.BytesIO()
    Image.new("L", (15000, 14000), 200).save(aus, "PNG")
    klein, was = zu_gross.verkleinern(aus.getvalue())
    with Image.open(io.BytesIO(klein)) as bild:
        assert was == "bild" and bild.width * bild.height < 178956970 and abs(bild.width / bild.height - 15 / 14) < 0.01
    with pytest.raises(zu_gross.ZuGrossFehler):
        zu_gross.verkleinern(b"%PDF-1.4 kaputt", 246608800, 178956970)


@pytest.mark.asyncio
async def test_zu_gross_verkleinern_senden_ersetzen(hass, paperless, webdav):
    senden_mit(paperless, MELDUNG, 1)
    kern = await einrichten(hass, paperless, webdav)
    gross = scan()
    erg = await kern.async_hochladen(gross, "Scan.pdf", von="Peter")
    await fertig(kern)
    d = kern.daten["dokumente"][erg["id"]]
    assert d["status"] == "wartet" and d["paperless_id"] and not d["fehler"] and len(paperless.gesendet) == 2
    klein = paperless.gesendet[1]["daten"]
    assert klein != gross and webdav.dateien[f"{IMPORT}/Scan.pdf"] == klein  # die große ist ersetzt
    v = d["verkleinert"]
    assert v["status"] == "ersetzt" and v["art"] == "seite" and v["pixel"] == 246608800
    assert v["sha256_vorher"] == hashlib.sha256(gross).hexdigest()
    await kern.post.pruefen()
    assert not kern.daten["beobachten"]["kandidaten"]  # die neue Fassung kommt nicht noch einmal


@pytest.mark.asyncio
async def test_zu_gross_gibt_auf_und_drive_bleibt(hass, paperless, webdav):
    senden_mit(paperless, MELDUNG, 99)
    kern = await einrichten(hass, paperless, webdav)
    gross = scan()
    erg = await kern.async_hochladen(gross, "Scan.pdf", von="Peter")
    await fertig(kern)
    d = kern.daten["dokumente"][erg["id"]]
    assert d["status"] == "fehler" and "247 Megapixel" in d["fehler"] and len(paperless.gesendet) == 3
    assert webdav.dateien[f"{IMPORT}/Scan.pdf"] == gross


@pytest.mark.asyncio
async def test_office_noch_einmal(hass, paperless, webdav):
    senden_mit(paperless, OFFICE, 2)
    kern = await einrichten(hass, paperless, webdav)
    erg = await kern.async_hochladen(b"PK Brief", "Brief.docx", von="Peter")
    await fertig(kern)
    d = kern.daten["dokumente"][erg["id"]]
    assert d["status"] == "wartet" and len(paperless.gesendet) == 3
    senden_mit(paperless, OFFICE, 99)
    erg = await kern.async_hochladen(b"PK Brief 2", "Brief 2.docx", von="Peter")
    await fertig(kern)
    d = kern.daten["dokumente"][erg["id"]]
    assert d["status"] == "fehler" and "LibreOffice" in d["fehler"] and len(paperless.gesendet) == 6


@pytest.mark.asyncio
async def test_zwischenkopie_fehlt_und_doch_importieren(hass, paperless, webdav):
    from custom_components.pebs_assistent import dateien

    kern = await einrichten(hass, paperless, webdav)
    webdav.ablegen(f"{IMPORT}/Alt.pdf", b"%PDF-1.4 alt", stunden_alt=48)
    await kern.post.pruefen()
    assert "Alt.pdf" in kern.daten["beobachten"]["bekannt"]
    assert [r["name"] for r in kern.ergebnis()["beobachten"]["duplikate"]["rest"]] == ["Alt.pdf"]
    antwort = await dienst(hass, "ordner_importieren", namen=["Alt.pdf", "Weg.pdf"])
    assert antwort["ok"] and antwort["namen"] == ["Alt.pdf"] and antwort["fehler"][0]["name"] == "Weg.pdf"
    assert not kern.ergebnis()["beobachten"]["duplikate"]["rest"]
    import ha_attrappe

    await kern.post.pruefen()
    ha_attrappe.UHR.vor(minutes=6)
    paperless.nicht_erreichbar = True
    await kern.post.pruefen()
    await fertig(kern)
    (d,) = kern.daten["dokumente"].values()
    assert d["status"] == "fehler" and d["drive_pfad"] == f"{IMPORT}/Alt.pdf"
    dateien.ordner_loeschen(d["lokal"].rsplit("/", 1)[0])  # Zwischenkopie fehlt
    paperless.nicht_erreichbar = False
    await dienst(hass, "wiederholen", id=d["id"])
    await fertig(kern)
    assert d["status"] == "wartet" and paperless.gesendet[-1]["daten"] == b"%PDF-1.4 alt"
