"""Mehrere Seiten (Fotos und PDFs) zu einem PDF zusammenfügen – blockierend, im Executor aufrufen.

Fotos vom Handy werden nach der EXIF-Angabe gedreht, in RGB umgewandelt und bei Bedarf verkleinert (lange Seite
höchstens 3500 Pixel – für A4 sind das gut 300 dpi, genug für die Texterkennung in Paperless).
"""

from __future__ import annotations

import io

from .logik import endung, ist_bild

MAX_KANTE = 3500


class ZusammenfuegenFehler(Exception):
    """Eine Seite lässt sich nicht lesen oder zusammenfügen."""


def _bild_oeffnen(daten: bytes, name: str):  # noqa: ANN202 – PIL-Bild
    try:
        from PIL import Image, ImageOps  # noqa: PLC0415
    except ImportError as err:  # pragma: no cover – Pillow gehört zu Home Assistant
        raise ZusammenfuegenFehler("Pillow fehlt – Fotos lassen sich nicht zusammenfügen.") from err
    try:
        bild = Image.open(io.BytesIO(daten))
        bild.load()
    except Exception as err:  # noqa: BLE001 – Pillow wirft je nach Format verschiedene Fehler
        if endung(name) in (".heic", ".heif"):
            raise ZusammenfuegenFehler(
                f"„{name}“ ist ein HEIC-Foto – das lässt sich nicht zusammenfügen. Bitte als JPG aufnehmen "
                "oder einzeln hochladen."
            ) from err
        raise ZusammenfuegenFehler(f"„{name}“ ist kein lesbares Bild.") from err
    bild = ImageOps.exif_transpose(bild)
    if bild.mode in ("RGBA", "LA", "P"):
        bild = bild.convert("RGBA")
        weiss = Image.new("RGB", bild.size, (255, 255, 255))
        weiss.paste(bild, mask=bild.split()[-1])
        bild = weiss
    elif bild.mode != "RGB":
        bild = bild.convert("RGB")
    lang = max(bild.size)
    if lang > MAX_KANTE:
        faktor = MAX_KANTE / lang
        bild = bild.resize((max(1, round(bild.width * faktor)), max(1, round(bild.height * faktor))),
                           Image.Resampling.LANCZOS)
    return bild


def bilder_zu_pdf(bilder: list[tuple[str, bytes]]) -> bytes:
    """Fotos in der gegebenen Reihenfolge als Seiten eines PDFs."""
    if not bilder:
        raise ZusammenfuegenFehler("Keine Seiten.")
    seiten = [_bild_oeffnen(daten, name) for name, daten in bilder]
    # Seitengröße: Breite der ersten Seite ≈ A4-Breite (8,27 Zoll)
    aufloesung = max(72.0, min(600.0, seiten[0].width / 8.27))
    ausgabe = io.BytesIO()
    seiten[0].save(ausgabe, "PDF", save_all=True, append_images=seiten[1:], resolution=aufloesung, quality=88)
    return ausgabe.getvalue()


def pdfs_zusammenfuegen(pdfs: list[bytes]) -> bytes:
    try:
        from pypdf import PdfReader, PdfWriter  # noqa: PLC0415
    except ImportError as err:  # pragma: no cover
        raise ZusammenfuegenFehler("pypdf fehlt – PDFs lassen sich nicht zusammenfügen.") from err
    schreiber = PdfWriter()
    for nr, daten in enumerate(pdfs, 1):
        try:
            leser = PdfReader(io.BytesIO(daten))
            if leser.is_encrypted:
                raise ZusammenfuegenFehler(f"Teil {nr} ist ein geschütztes PDF – bitte einzeln hochladen.")
            for seite in leser.pages:
                schreiber.add_page(seite)
        except ZusammenfuegenFehler:
            raise
        except Exception as err:  # noqa: BLE001
            raise ZusammenfuegenFehler(f"Teil {nr} ist kein lesbares PDF.") from err
    ausgabe = io.BytesIO()
    schreiber.write(ausgabe)
    return ausgabe.getvalue()


def zusammenfuegen(teile: list[tuple[str, bytes]]) -> bytes:
    """Fotos und PDFs in der gegebenen Reihenfolge zu einem PDF. Aufeinanderfolgende Fotos werden gemeinsam
    umgewandelt; sind PDFs dabei, fügt pypdf die Stücke zusammen."""
    if not teile:
        raise ZusammenfuegenFehler("Keine Seiten.")
    for name, _daten in teile:
        if not (ist_bild(name) or endung(name) == ".pdf"):
            raise ZusammenfuegenFehler(f"„{name}“: zusammenfügen geht nur mit Fotos und PDFs.")
    if all(ist_bild(name) for name, _ in teile):
        return bilder_zu_pdf(teile)
    stuecke: list[bytes] = []
    bilder: list[tuple[str, bytes]] = []
    for name, daten in teile:
        if ist_bild(name):
            bilder.append((name, daten))
            continue
        if bilder:
            stuecke.append(bilder_zu_pdf(bilder))
            bilder = []
        stuecke.append(daten)
    if bilder:
        stuecke.append(bilder_zu_pdf(bilder))
    return stuecke[0] if len(stuecke) == 1 else pdfs_zusammenfuegen(stuecke)
