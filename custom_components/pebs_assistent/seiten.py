"""Seiten eines Dokuments als Bilder für Claude (ab 1.48.0) – blockierend, im Executor aufrufen.

Gescannte PDFs bestehen je Seite aus einem großen Bild. Genommen wird je Seite das größte Bild, wenn es die Seite
ausfüllt (Seitenverhältnis wie die Seite, mindestens ``SCAN_DPI_MIN``): so gedreht, wie es auf der Seite steht
(``/Rotate`` der Seite und Drehung beim Zeichnen), in Graustufen, mit angehobenem Kontrast. Hochformat-Seiten werden
in eine obere und eine untere Hälfte mit Überlappung geteilt, damit kleine Schrift auch in der Bildgröße, die Claude
sieht (lange Kante ``KANTE`` Pixel), lesbar bleibt. Bild-Dateien (JPG, PNG, TIFF – auch mehrseitig) gehen direkt.
Seiten ohne Scan (am Rechner erzeugte PDFs) liefern kein Bild – deren Text ist in Paperless ohnehin lesbar.
"""

from __future__ import annotations

import io
import math
from typing import Any

KANTE = 1568  # längste Kante eines Teils – so groß nimmt Claude ein Bild, ohne es weiter zu verkleinern
MAX_SEITEN = 3  # so viele Seiten je Dokument (Gehaltsabrechnungen und Bescheinigungen haben eine bis zwei)
UEBERLAPPUNG = 0.06  # Anteil der Seitenhöhe, um den sich obere und untere Hälfte überlappen
HOCHFORMAT_AB = 1.15  # höher als breit um diesen Faktor → in zwei Hälften teilen
SCAN_DPI_MIN = 90  # darunter ist ein Bild eher ein Logo als eine gescannte Seite
# Kassenzettel (ab 1.101.2): lange, schmale Seiten legen manche Scan-Apps in A4-Breite ab – die dpi sagen dann nichts über
# die Lesbarkeit (695 Pixel für einen 8 cm breiten Bon sind gut lesbar, ergeben auf A4-Breite aber nur 84 dpi)
BON_VERHAELTNIS_AB = 2.0
BON_BREITE_MIN = 400  # Pixel
SEITENVERHAELTNIS_TOLERANZ = 0.2
JPEG_QUALITAET = 82
MAX_PIXEL = 80_000_000  # größere Bilder werden nicht geöffnet (Pillow schützt erst ab der doppelten Größe)
MAX_BILDER_JE_SEITE = 40
MAX_OPERATIONEN = 20_000  # Inhalt der Seite nach der Drehung des Bildes durchsuchen – nur bis hierhin


class SeitenFehler(Exception):
    """Die Datei lässt sich nicht als PDF oder Bild lesen."""


def teile(daten: bytes, max_seiten: int = MAX_SEITEN) -> list[dict[str, Any]]:
    """Bild-Teile der ersten Seiten: [{"seite": 1, "teil": "oben" | "unten" | "ganz", "jpeg": bytes, "breite",
    "hoehe"}]. Leere Liste, wenn keine Seite ein Scan ist."""
    try:
        from PIL import Image  # noqa: PLC0415, F401 – Pillow gehört zu Home Assistant
    except ImportError as err:  # pragma: no cover
        raise SeitenFehler("Pillow fehlt – Seiten lassen sich nicht als Bild zeigen.") from err
    if not daten:
        return []
    seiten = _pdf_seiten(daten, max_seiten) if ist_pdf(daten) else _bild_seiten(daten, max_seiten)
    aus: list[dict[str, Any]] = []
    for nr, bild in seiten:
        aus.extend(_zerlegen(nr, _aufbereiten(bild)))
    return aus


def ist_pdf(daten: bytes) -> bool:
    return b"%PDF-" in daten[:1024]


def bezeichnung(teil: dict[str, Any]) -> str:
    """„Seite 1 · obere Hälfte“ – für die Anzeige und für Claude."""
    art = {"oben": "obere Hälfte", "unten": "untere Hälfte"}.get(teil.get("teil"), "ganze Seite")
    return f"Seite {teil.get('seite')} · {art}"


# ---------------------------------------------------------------- PDF


def _pdf_seiten(daten: bytes, max_seiten: int) -> list[tuple[int, Any]]:
    try:
        from pypdf import PdfReader  # noqa: PLC0415
    except ImportError as err:  # pragma: no cover – steht in den requirements
        raise SeitenFehler("pypdf fehlt – PDF-Seiten lassen sich nicht lesen.") from err
    try:
        leser = PdfReader(io.BytesIO(daten))
        if leser.is_encrypted:
            leser.decrypt("")
        seiten = list(leser.pages)[:max(1, max_seiten)]
    except Exception as err:  # noqa: BLE001 – pypdf wirft je nach Schaden verschiedene Fehler
        raise SeitenFehler("Das PDF lässt sich nicht lesen.") from err
    aus = []
    for nr, seite in enumerate(seiten, start=1):
        try:
            bild = _scan_der_seite(seite)
        except Exception:  # noqa: BLE001 – eine kaputte Seite soll die anderen nicht verhindern
            bild = None
        if bild is not None:
            aus.append((nr, bild))
    return aus


def _scan_der_seite(seite: Any) -> Any | None:
    """Das Bild, das die Seite ausfüllt (oder None), so gedreht, wie es auf der Seite erscheint."""
    breite_pt = float(seite.mediabox.width)
    hoehe_pt = float(seite.mediabox.height)
    if breite_pt <= 0 or hoehe_pt <= 0:
        return None
    ressourcen = seite.get("/Resources")
    ressourcen = ressourcen.get_object() if ressourcen is not None else {}
    xobjekte = ressourcen.get("/XObject") if hasattr(ressourcen, "get") else None
    xobjekte = xobjekte.get_object() if xobjekte is not None else {}
    beste, beste_px, groesse = None, 0, (0, 0)
    for i, (name, ref) in enumerate(xobjekte.items()):
        if i >= MAX_BILDER_JE_SEITE:
            break
        obj = ref.get_object()
        if obj.get("/Subtype") != "/Image":
            continue
        try:
            b, h = int(obj.get("/Width") or 0), int(obj.get("/Height") or 0)
        except (TypeError, ValueError):
            continue
        if b * h > beste_px:
            beste, beste_px, groesse = str(name), b * h, (b, h)
    if beste is None or beste_px > MAX_PIXEL:
        return None
    winkel = _zeichenwinkel(seite, beste)
    b, h = groesse
    if winkel % 180:  # quer gezeichnet: auf der Seite sind Breite und Höhe vertauscht
        b, h = h, b
    if not _fuellt_seite(b, h, breite_pt, hoehe_pt):
        return None
    bild = seite.images[beste].image
    if bild is None:
        return None
    drehung = int(seite.get("/Rotate") or 0) % 360
    # PIL dreht gegen den Uhrzeigersinn; /Rotate dreht die Seite beim Anzeigen im Uhrzeigersinn
    gesamt = (winkel - drehung) % 360
    if gesamt:
        bild = bild.rotate(gesamt, expand=True)
    return bild


def _fuellt_seite(b: int, h: int, breite_pt: float, hoehe_pt: float) -> bool:
    if b <= 0 or h <= 0:
        return False
    seite_v, bild_v = breite_pt / hoehe_pt, b / h
    if abs(bild_v - seite_v) / seite_v > SEITENVERHAELTNIS_TOLERANZ:
        return False
    dpi = b / (breite_pt / 72)
    return dpi >= SCAN_DPI_MIN or (hoehe_pt >= BON_VERHAELTNIS_AB * breite_pt and b >= BON_BREITE_MIN)


def _zeichenwinkel(seite: Any, name: str) -> int:
    """Drehung (0, 90, 180, 270 – gegen den Uhrzeigersinn), mit der das Bild auf die Seite gezeichnet wird."""
    try:
        inhalt = seite.get_contents()
        operationen = inhalt.operations if inhalt is not None else []
    except Exception:  # noqa: BLE001
        return 0
    stapel: list[list[float]] = []
    ctm = [1.0, 0.0, 0.0, 1.0, 0.0, 0.0]
    for i, (operanden, op) in enumerate(operationen):
        if i >= MAX_OPERATIONEN:
            break
        if op == b"q":
            stapel.append(ctm)
        elif op == b"Q":
            ctm = stapel.pop() if stapel else [1.0, 0.0, 0.0, 1.0, 0.0, 0.0]
        elif op == b"cm" and len(operanden) == 6:
            try:
                ctm = _mal([float(x) for x in operanden], ctm)
            except (TypeError, ValueError):
                continue
        elif op == b"Do" and operanden and str(operanden[0]) == name:
            a, b = ctm[0], ctm[1]
            if a == 0 and b == 0:
                return 0
            return int(round(math.degrees(math.atan2(b, a)) / 90.0)) % 4 * 90
    return 0


def _mal(m: list[float], n: list[float]) -> list[float]:
    """PDF-Matrizen [a b c d e f] multiplizieren: erst m, dann n."""
    a1, b1, c1, d1, e1, f1 = m
    a2, b2, c2, d2, e2, f2 = n
    return [a1 * a2 + b1 * c2, a1 * b2 + b1 * d2, c1 * a2 + d1 * c2, c1 * b2 + d1 * d2,
            e1 * a2 + f1 * c2 + e2, e1 * b2 + f1 * d2 + f2]


# ---------------------------------------------------------------- Bild-Dateien


def _bild_seiten(daten: bytes, max_seiten: int) -> list[tuple[int, Any]]:
    from PIL import Image, ImageOps, ImageSequence  # noqa: PLC0415

    try:
        bild = Image.open(io.BytesIO(daten))
        if bild.width * bild.height > MAX_PIXEL:
            return []
        aus = []
        for nr, rahmen in enumerate(ImageSequence.Iterator(bild), start=1):
            if nr > max(1, max_seiten):
                break
            aus.append((nr, ImageOps.exif_transpose(rahmen.copy())))
        return aus
    except Exception as err:  # noqa: BLE001 – Pillow wirft je nach Format verschiedene Fehler
        raise SeitenFehler("Die Datei ist weder ein PDF noch ein lesbares Bild.") from err


# ---------------------------------------------------------------- Aufbereiten und teilen


def _aufbereiten(bild: Any) -> Any:
    """Graustufen, schwarze Schrift auf hellem Grund, Kontrast angehoben."""
    from PIL import Image, ImageOps, ImageStat  # noqa: PLC0415

    if bild.mode in ("RGBA", "LA", "P"):
        bild = bild.convert("RGBA")
        weiss = Image.new("RGB", bild.size, (255, 255, 255))
        weiss.paste(bild, mask=bild.split()[-1])
        bild = weiss
    if bild.mode != "L":
        bild = bild.convert("L")
    if ImageStat.Stat(bild).mean[0] < 100:  # Schablone oder negativ gespeichert: Papier ist hell
        bild = ImageOps.invert(bild)
    return ImageOps.autocontrast(bild, cutoff=1)


def _zerlegen(nr: int, bild: Any) -> list[dict[str, Any]]:
    b, h = bild.size
    if h > b * HOCHFORMAT_AB:
        mitte = h / 2
        rand = h * UEBERLAPPUNG
        stuecke = [("oben", (0, 0, b, int(mitte + rand))), ("unten", (0, int(mitte - rand), b, h))]
    else:
        stuecke = [("ganz", (0, 0, b, h))]
    aus = []
    for teil, kasten in stuecke:
        stueck = _verkleinern(bild.crop(kasten))
        puffer = io.BytesIO()
        stueck.save(puffer, "JPEG", quality=JPEG_QUALITAET)
        aus.append({"seite": nr, "teil": teil, "jpeg": puffer.getvalue(), "breite": stueck.width,
                    "hoehe": stueck.height})
    return aus


def _verkleinern(bild: Any) -> Any:
    from PIL import Image  # noqa: PLC0415

    lang = max(bild.size)
    if lang <= KANTE:
        return bild
    faktor = KANTE / lang
    return bild.resize((max(1, round(bild.width * faktor)), max(1, round(bild.height * faktor))),
                       Image.Resampling.LANCZOS)


def platzhalter(text: str) -> bytes:
    """Kleines Bild für einen freien Platz („Platz 1 ist frei“)."""
    from PIL import Image, ImageDraw, ImageFont  # noqa: PLC0415

    bild = Image.new("L", (640, 160), 245)
    zeichnen = ImageDraw.Draw(bild)
    try:
        schrift = ImageFont.load_default(size=30)
    except TypeError:  # pragma: no cover – ältere Pillow-Versionen ohne Größe
        schrift = ImageFont.load_default()
    zeichnen.text((24, 58), text, fill=60, font=schrift)
    puffer = io.BytesIO()
    bild.save(puffer, "JPEG", quality=80)
    return puffer.getvalue()
