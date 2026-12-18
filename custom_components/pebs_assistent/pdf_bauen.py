"""Mehrere Seiten (Fotos und PDFs) zu einem PDF zusammenfügen – blockierend, im Executor aufrufen.

Fotos vom Handy werden nach der EXIF-Angabe gedreht, in RGB umgewandelt und bei Bedarf verkleinert (lange Seite
höchstens 3500 Pixel – für A4 sind das gut 300 dpi, genug für die Texterkennung in Paperless).
"""

from __future__ import annotations

import io

from . import pdf_schutz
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


def pdfs_zusammenfuegen(pdfs: list[bytes], passwoerter: list[tuple[str, str]] | None = None) -> bytes:
    """PDFs hintereinander. Ein Teil mit Passwort wird ab 1.57.0 mit einem der hinterlegten Passwörter geöffnet
    (``passwoerter``: [(Kennung, Passwort)]) – das Ergebnis hat dann keins mehr."""
    try:
        from pypdf import PdfReader, PdfWriter  # noqa: PLC0415
    except ImportError as err:  # pragma: no cover
        raise ZusammenfuegenFehler("pypdf fehlt – PDFs lassen sich nicht zusammenfügen.") from err
    schreiber = PdfWriter()
    for nr, daten in enumerate(pdfs, 1):
        try:
            leser = PdfReader(io.BytesIO(daten))
            if leser.is_encrypted and not pdf_schutz.oeffnen(leser, passwoerter or []):
                raise ZusammenfuegenFehler(
                    f"Teil {nr} ist ein PDF mit Passwort, und keins der hinterlegten passt – bitte einzeln hochladen "
                    "oder das Passwort unter Einstellungen → „PDFs mit Passwort“ eintragen.")
            for seite in leser.pages:
                schreiber.add_page(seite)
        except ZusammenfuegenFehler:
            raise
        except Exception as err:  # noqa: BLE001
            raise ZusammenfuegenFehler(f"Teil {nr} ist kein lesbares PDF.") from err
    ausgabe = io.BytesIO()
    schreiber.write(ausgabe)
    return ausgabe.getvalue()


def zusammenfuegen(teile: list[tuple[str, bytes]], passwoerter: list[tuple[str, str]] | None = None) -> bytes:
    """Fotos und PDFs in der gegebenen Reihenfolge zu einem PDF. Aufeinanderfolgende Fotos werden gemeinsam
    umgewandelt; sind PDFs dabei, fügt pypdf die Stücke zusammen (PDFs mit Passwort: siehe pdfs_zusammenfuegen)."""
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
    return stuecke[0] if len(stuecke) == 1 else pdfs_zusammenfuegen(stuecke, passwoerter)


# ---------------------------------------------------------------- Mailtext als PDF (für Paperless)
# Kleines, eigenes PDF mit den Standardschriften Helvetica und Helvetica-Bold (WinAnsi): durchsuchbar, ohne
# zusätzliche Bibliothek. Zeichen außerhalb von Windows-1252 (z. B. Emojis) fallen weg.

_A4 = (595.28, 841.89)
_RAND = 50.0
# Zeichenbreiten von Helvetica in 1/1000 der Schriftgröße (aus der AFM-Datei); unbekannte Zeichen ≈ 556
_HELV = dict(zip(
    " !\"#$%&'()*+,-./0123456789:;<=>?@ABCDEFGHIJKLMNOPQRSTUVWXYZ[\\]^_`abcdefghijklmnopqrstuvwxyz{|}~",
    (278, 278, 355, 556, 556, 889, 667, 191, 333, 333, 389, 584, 278, 333, 278, 278, 556, 556, 556, 556, 556, 556,
     556, 556, 556, 556, 278, 278, 584, 584, 584, 556, 1015, 667, 667, 722, 722, 667, 611, 778, 722, 278, 500, 667, 556,
     833, 722, 778, 667, 778, 722, 667, 611, 722, 667, 944, 667, 667, 611, 278, 278, 278, 469, 556, 333, 556, 556, 500,
     556, 556, 278, 556, 556, 222, 222, 500, 222, 833, 556, 556, 556, 556, 333, 500, 278, 556, 500, 722, 500, 500,
     500, 334, 260, 334, 584), strict=True,
))
_HELV.update({"ä": 556, "ö": 556, "ü": 556, "Ä": 667, "Ö": 778, "Ü": 722, "ß": 611, "€": 556, "–": 556, "—": 1000,
              "„": 333, "“": 333, "”": 333, "‚": 222, "‘": 222, "’": 222, "…": 1000, "•": 350, "°": 400, "é": 556,
              "è": 556, "à": 556, "á": 556, "ç": 500, "ñ": 556, "§": 556})
_ERSATZ = {" ": " ", " ": " ", " ": " ", " ": " ", " ": " ", " ": " ", "‑": "-",
           "−": "-", "→": "->", "←": "<-", "✓": "v", "✔": "v", "✗": "x"}


def _winansi(s: str) -> str:
    s = "".join(_ERSATZ.get(z, z) for z in str(s or ""))
    return s.encode("cp1252", errors="ignore").decode("cp1252")


def _breite(s: str, groesse: float, fett: bool = False) -> float:
    b = sum(_HELV.get(z, 556) for z in s) * groesse / 1000
    return b * 1.06 if fett else b


def _umbrechen(zeile: str, groesse: float, max_breite: float, fett: bool = False) -> list[str]:
    """Eine Zeile an Wortgrenzen umbrechen; zu lange Wörter werden geteilt."""
    if not zeile.strip():
        return [""]
    aus: list[str] = []
    aktuell = ""
    for wort in zeile.split(" "):
        probe = f"{aktuell} {wort}" if aktuell else wort
        if _breite(probe, groesse, fett) <= max_breite:
            aktuell = probe
            continue
        if aktuell:
            aus.append(aktuell)
            aktuell = ""
        while _breite(wort, groesse, fett) > max_breite:  # sehr langes Wort (Link, Nummer): teilen
            schnitt = len(wort)
            while schnitt > 1 and _breite(wort[:schnitt], groesse, fett) > max_breite:
                schnitt -= 1
            aus.append(wort[:schnitt])
            wort = wort[schnitt:]
        aktuell = wort
    aus.append(aktuell)
    return aus


def _pdf_text(s: str) -> str:
    roh = _winansi(s).encode("cp1252", errors="ignore")
    aus = []
    for b in roh:
        z = chr(b)
        if z in "()\\":
            aus.append("\\" + z)
        elif b < 32 or b > 126:
            aus.append(f"\\{b:03o}")
        else:
            aus.append(z)
    return "".join(aus)


def text_zu_pdf(titel: str, kopf: list[tuple[str, str]], text: str, fuss: str = "") -> bytes:
    """Mail (oder ein anderer Text) als durchsuchbares PDF: Titel, Kopfzeilen (Von, An, Datum …) und der Text."""
    breite, hoehe = _A4
    nutz = breite - 2 * _RAND
    zeilen: list[tuple[str, float, bool, float]] = []  # (Text, Größe, fett, Abstand davor)
    for nr, teil in enumerate(_umbrechen(_winansi(titel or "E-Mail"), 14, nutz, True)):
        zeilen.append((teil, 14, True, 0 if nr else 0))
    zeilen.append(("", 6, False, 0))
    for name, wert in kopf:
        if not str(wert or "").strip():
            continue
        name = _winansi(name)
        einrueck = 70.0
        stuecke = _umbrechen(_winansi(" ".join(str(wert).split())), 9.5, nutz - einrueck)
        for nr, s in enumerate(stuecke):
            zeilen.append(((name + ":") if nr == 0 else "", 9.5, True, 0))
            zeilen[-1] = (zeilen[-1][0] + "\t" + s, 9.5, True, 0)
    zeilen.append(("", 8, False, 0))
    for absatz in _winansi(text or "").replace("\r\n", "\n").replace("\t", "    ").split("\n"):
        for s in _umbrechen(absatz.rstrip(), 10, nutz):
            zeilen.append((s, 10, False, 0))
    if fuss:
        zeilen.append(("", 8, False, 0))
        for s in _umbrechen(_winansi(fuss), 8, nutz):
            zeilen.append((s, 8, False, 0))

    seiten: list[list[str]] = [[]]
    y = hoehe - _RAND
    for inhalt, groesse, fett, _abstand in zeilen:
        zeilenhoehe = groesse * 1.32
        if y - zeilenhoehe < _RAND:
            seiten.append([])
            y = hoehe - _RAND
        y -= zeilenhoehe
        if not inhalt:
            continue
        if "\t" in inhalt:  # Kopfzeile: Name fett, Wert normal und eingerückt
            name, wert = inhalt.split("\t", 1)
            if name:
                seiten[-1].append(f"BT /F2 {groesse} Tf {_RAND:.2f} {y:.2f} Td ({_pdf_text(name)}) Tj ET")
            seiten[-1].append(f"BT /F1 {groesse} Tf {_RAND + 70:.2f} {y:.2f} Td ({_pdf_text(wert)}) Tj ET")
        else:
            schrift = "/F2" if fett else "/F1"
            seiten[-1].append(f"BT {schrift} {groesse} Tf {_RAND:.2f} {y:.2f} Td ({_pdf_text(inhalt)}) Tj ET")
    gesamt = len(seiten)
    for nr, s in enumerate(seiten, 1):
        if gesamt > 1:
            s.append(f"BT /F1 8 Tf {breite - _RAND - 40:.2f} {_RAND / 2:.2f} Td (Seite {nr}/{gesamt}) Tj ET")

    objekte: list[bytes] = []

    def neu(inhalt: bytes) -> int:
        objekte.append(inhalt)
        return len(objekte)

    katalog = neu(b"")  # wird unten gesetzt
    seitenbaum = neu(b"")
    f1 = neu(b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica /Encoding /WinAnsiEncoding >>")
    f2 = neu(b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica-Bold /Encoding /WinAnsiEncoding >>")
    kinder = []
    for s in seiten:
        strom = ("\n".join(s) or " ").encode("latin-1")
        inhalt_nr = neu(b"<< /Length " + str(len(strom)).encode() + b" >>\nstream\n" + strom + b"\nendstream")
        kinder.append(neu(
            f"<< /Type /Page /Parent {seitenbaum} 0 R /MediaBox [0 0 {breite:.2f} {hoehe:.2f}] "
            f"/Resources << /Font << /F1 {f1} 0 R /F2 {f2} 0 R >> >> /Contents {inhalt_nr} 0 R >>".encode()))
    objekte[katalog - 1] = f"<< /Type /Catalog /Pages {seitenbaum} 0 R >>".encode()
    objekte[seitenbaum - 1] = (f"<< /Type /Pages /Kids [{' '.join(f'{k} 0 R' for k in kinder)}] "
                               f"/Count {len(kinder)} >>").encode()
    ausgabe = bytearray(b"%PDF-1.4\n%\xe2\xe3\xcf\xd3\n")
    positionen = []
    for nr, inhalt in enumerate(objekte, 1):
        positionen.append(len(ausgabe))
        ausgabe += f"{nr} 0 obj\n".encode() + inhalt + b"\nendobj\n"
    xref = len(ausgabe)
    ausgabe += f"xref\n0 {len(objekte) + 1}\n0000000000 65535 f \n".encode()
    for pos in positionen:
        ausgabe += f"{pos:010d} 00000 n \n".encode()
    ausgabe += (f"trailer\n<< /Size {len(objekte) + 1} /Root {katalog} 0 R >>\nstartxref\n{xref}\n%%EOF\n").encode()
    return bytes(ausgabe)
