"""Seiten zusammenfügen: Fotos (gedreht, mit Transparenz, groß) und PDFs zu einem PDF."""

import io

from PIL import Image
from pypdf import PdfReader
import pytest
from reportlab.pdfgen import canvas

from custom_components.pebs_assistent import pdf_bauen


def foto(breite=800, hoehe=1100, modus="RGB", format_="JPEG", exif_drehen=False):
    bild = Image.new(modus, (breite, hoehe), (200, 30, 30, 128) if modus == "RGBA" else (200, 30, 30))
    ausgabe = io.BytesIO()
    if exif_drehen:
        exif = Image.Exif()
        exif[0x0112] = 6  # 90° im Uhrzeigersinn
        bild.save(ausgabe, format_, exif=exif.tobytes())
    else:
        bild.save(ausgabe, format_)
    return ausgabe.getvalue()


def pdf(seiten=1):
    ausgabe = io.BytesIO()
    c = canvas.Canvas(ausgabe)
    for i in range(seiten):
        c.drawString(100, 750, f"Seite {i + 1}")
        c.showPage()
    c.save()
    return ausgabe.getvalue()


def seiten(daten):
    return PdfReader(io.BytesIO(daten)).pages


def test_fotos_zu_pdf():
    daten = pdf_bauen.zusammenfuegen([("1.jpg", foto()), ("2.png", foto(modus="RGBA", format_="PNG")),
                                      ("3.jpg", foto(5000, 7000))])
    s = seiten(daten)
    assert len(s) == 3
    # großes Foto wurde verkleinert (lange Kante 3500 Pixel) – Seitenverhältnis bleibt
    breite, hoehe = float(s[2].mediabox.width), float(s[2].mediabox.height)
    assert abs(breite / hoehe - 5000 / 7000) < 0.01


def test_exif_drehung():
    daten = pdf_bauen.bilder_zu_pdf([("quer.jpg", foto(1100, 800, exif_drehen=True))])
    s = seiten(daten)[0]
    assert float(s.mediabox.height) > float(s.mediabox.width)  # nach der Drehung hochkant


def test_gemischt_mit_pdfs():
    daten = pdf_bauen.zusammenfuegen([("a.pdf", pdf(2)), ("b.jpg", foto()), ("c.jpg", foto()), ("d.pdf", pdf(1))])
    assert len(seiten(daten)) == 5


def test_fehler():
    with pytest.raises(pdf_bauen.ZusammenfuegenFehler, match="kein lesbares Bild"):
        pdf_bauen.zusammenfuegen([("kaputt.jpg", b"nichts")])
    with pytest.raises(pdf_bauen.ZusammenfuegenFehler, match="HEIC"):
        pdf_bauen.zusammenfuegen([("foto.heic", b"nichts")])
    with pytest.raises(pdf_bauen.ZusammenfuegenFehler, match="nur mit Fotos und PDFs"):
        pdf_bauen.zusammenfuegen([("a.txt", b"x"), ("b.jpg", foto())])
    with pytest.raises(pdf_bauen.ZusammenfuegenFehler, match="kein lesbares PDF"):
        pdf_bauen.zusammenfuegen([("a.pdf", b"%PDF kaputt"), ("b.jpg", foto())])
    with pytest.raises(pdf_bauen.ZusammenfuegenFehler):
        pdf_bauen.zusammenfuegen([])
