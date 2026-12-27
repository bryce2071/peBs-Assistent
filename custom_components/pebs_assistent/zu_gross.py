"""Dateien verkleinern, die Paperless als Bild zu groß sind (ab 1.93.0) – ohne Home Assistant, blockierend.

Paperless macht aus jeder Seite ein Bild. Hat es mehr als 178.956.970 Pixel, bricht Pillow dort ab
(„DecompressionBombError: Image size (… pixels) exceeds limit of … pixels“). Das passiert auch bei kleinen Dateien –
etwa wenn eine Scan-App die Seite so groß anlegt wie das Foto Pixel hat (mehrere Meter).

- PDF mit übergroßer Seite: nur das Seitenmaß wird kleiner, Bilder und Text bleiben in voller Schärfe.
- PDF mit übergroßem Bild bzw. ein Foto: das Bild wird heruntergerechnet.
- Weder noch erkennbar (Paperless meldet es trotzdem): beides um den Faktor, der aus der Meldung folgt.
"""

from __future__ import annotations

import io
import math
import re
from typing import Any

GRENZE = 178_956_970  # so viele Pixel erlaubt Pillow höchstens
RESERVE = 0.9  # nicht genau an die Grenze gehen: Paperless rundet und rechnet je nach Schritt etwas anders
DPI = 400  # damit rechnet Paperless Seiten in Bilder um (3264 × 2448 Punkt → 246,6 Mio. Pixel)
MAX_PIXEL = 600_000_000  # größere Bilder nicht anfassen – sie würden Home Assistant den Speicher nehmen

_MELDUNG = re.compile(r"image size \((\d+) pixels\) exceeds limit of (\d+) pixels", re.IGNORECASE)


class ZuGrossFehler(Exception):
    """Verkleinern geht nicht (Grund für die Karte)."""


def meldung(text: Any) -> tuple[int, int] | None:
    """(Pixel, erlaubt) aus der Fehlermeldung von Paperless – None, wenn es ein anderer Fehler ist."""
    m = _MELDUNG.search(str(text or ""))
    return (int(m.group(1)), int(m.group(2))) if m else None


def umwandlung_fehlt(text: Any) -> bool:
    """Konnte Paperless eine Office-Datei nicht in ein PDF umwandeln (Gotenberg)?"""
    return "converting document to pdf" in str(text or "").lower()


def erklaeren(text: Any, hinweis: str = "") -> str:
    """Verständlicher Grund für die Karte ("" = keiner von diesen Fehlern)."""
    if umwandlung_fehlt(text):
        return ("Die Office-Datei ließ sich auch beim erneuten Versuch nicht in ein PDF umwandeln. Meist startet "
                "LibreOffice im Container Gotenberg zu langsam – später noch einmal versuchen oder die Datei als PDF "
                "speichern.")
    zahlen = meldung(text)
    if zahlen:
        return (f"Als Bild zu groß ({megapixel(zahlen[0])} Megapixel, erlaubt sind {megapixel(zahlen[1])}) und nicht "
                f"zu verkleinern{': ' + hinweis if hinweis else '.'}")
    return ""


def megapixel(pixel: Any) -> int:
    return round(int(pixel or 0) / 1_000_000)


def _faktor(pixel: float, grenze: float) -> float:
    """Faktor je Seite des Bilds, damit es höchstens ``grenze`` Pixel hat (1.0 = passt schon)."""
    return min(1.0, math.sqrt(grenze / pixel)) if pixel > 0 else 1.0


def _bild_kleiner(bild: Any, grenze: float) -> Any:
    from PIL import Image  # noqa: PLC0415

    f = _faktor(bild.width * bild.height, grenze)
    if f >= 1.0:
        return bild
    if bild.mode in ("1", "P"):
        bild = bild.convert("L" if bild.mode == "1" else "RGB")
    return bild.resize((max(1, int(bild.width * f)), max(1, int(bild.height * f))), Image.Resampling.LANCZOS,
                       reducing_gap=2.0)


def _foto(daten: bytes, grenze: float) -> tuple[bytes, str]:
    from PIL import Image  # noqa: PLC0415

    with Image.open(io.BytesIO(daten)) as bild:
        if bild.width * bild.height > MAX_PIXEL:
            raise ZuGrossFehler(f"Das Bild hat {megapixel(bild.width * bild.height)} Megapixel – zu viel zum Verkleinern.")
        art = bild.format or "JPEG"
        exif = bild.info.get("exif")
        klein = _bild_kleiner(bild, grenze)
        if klein is bild:
            raise ZuGrossFehler("Das Bild ist gar nicht zu groß.")
        zusatz: dict[str, Any] = {"exif": exif} if exif else {}
        if art == "JPEG":
            zusatz["quality"] = 90
        aus = io.BytesIO()
        klein.save(aus, art, **zusatz)
        return aus.getvalue(), "bild"


def _pdf(daten: bytes, grenze: float, notfall: float) -> tuple[bytes, str]:
    from pypdf import PdfReader, PdfWriter  # noqa: PLC0415

    leser = PdfReader(io.BytesIO(daten))
    if leser.is_encrypted:
        raise ZuGrossFehler("Das PDF ist mit einem Passwort geschützt.")
    schreiber = PdfWriter(clone_from=leser)
    seite_kleiner = bild_kleiner = False

    def bilder(seite: Any, hoechstens: float, faktor: float = 1.0) -> bool:
        geaendert = False
        for b in list(seite.images):
            res = getattr(b, "indirect_reference", None)
            if b.image is None or res is None:  # eingebettet im Seiteninhalt – lässt sich nicht ersetzen
                continue
            pixel = b.image.width * b.image.height
            ziel = min(hoechstens, pixel * faktor * faktor)
            if pixel > ziel and pixel <= MAX_PIXEL:
                b.replace(_bild_kleiner(b.image, ziel), quality=88)
                geaendert = True
        return geaendert

    for seite in schreiber.pages:
        einheit = float(seite.get("/UserUnit", 1.0) or 1.0)
        kasten = seite.mediabox
        pixel = (float(kasten.width) * einheit / 72 * DPI) * (float(kasten.height) * einheit / 72 * DPI)
        f = _faktor(pixel, grenze)
        if f < 1.0:
            seite.scale_by(f)
            seite_kleiner = True
        bild_kleiner = bilder(seite, grenze) or bild_kleiner
    if not seite_kleiner and not bild_kleiner and notfall < 1.0:
        for seite in schreiber.pages:
            bild_kleiner = bilder(seite, grenze, notfall) or bild_kleiner
            seite.scale_by(notfall)
            seite_kleiner = True
    if not seite_kleiner and not bild_kleiner:
        raise ZuGrossFehler("Keine übergroße Seite und kein übergroßes Bild gefunden.")
    aus = io.BytesIO()
    schreiber.write(aus)
    return aus.getvalue(), "bild" if bild_kleiner else "seite"


def verkleinern(daten: bytes, pixel: int = 0, erlaubt: int = GRENZE) -> tuple[bytes, str]:
    """(neue Datei, „seite“ = nur das Seitenmaß | „bild“ = Bild heruntergerechnet). ``pixel``/``erlaubt`` aus der
    Meldung von Paperless. ZuGrossFehler, wenn es nicht geht."""
    from PIL import Image  # noqa: PLC0415

    grenze = min(int(erlaubt or GRENZE), GRENZE) * RESERVE
    schutz, Image.MAX_IMAGE_PIXELS = Image.MAX_IMAGE_PIXELS, MAX_PIXEL  # sonst bricht Pillow auch hier ab
    try:
        if b"%PDF-" in daten[:1024]:
            return _pdf(daten, grenze, _faktor(pixel, grenze) if pixel else 1.0)
        return _foto(daten, grenze)
    except ZuGrossFehler:
        raise
    except Exception as err:  # noqa: BLE001 – pypdf und Pillow werfen je nach Datei Verschiedenes
        raise ZuGrossFehler(f"{type(err).__name__}: {err}"[:200]) from err
    finally:
        Image.MAX_IMAGE_PIXELS = schutz
