"""Ab 1.101.0: eine Zeile eines Kassenzettels als Bild – gefunden über die Beträge im erkannten Text. Erfundener Bon."""

import io
from types import SimpleNamespace

from PIL import Image
from pypdf import PdfReader, PdfWriter
from pypdf.generic import DictionaryObject, NameObject

from conftest import dienst, einrichten
from test_werte_lesen import _bild_pdf

from custom_components.pebs_assistent import BonzeileAnsicht, bonzeile, logik, seiten

ZEILEN = ["LADEN MUSTER", "KERZE 0,40", "VASE 4,00", "TUCH 1,50", "BECHER 4,00", "SCHALE 4,00", "SUMME EUR 13,90"]
PREISE = [0.40, 4.0, 1.5, 4.0, 4.0]


def _bon(zeilen=ZEILEN) -> bytes:
    """Scan (Verlauf von oben schwarz nach unten weiß) mit unsichtbarem Text darüber, je Zeile 40 Punkt."""
    bild = Image.linear_gradient("L").resize((1190, 1684)).convert("RGB")
    text = "".join(f"BT /F1 12 Tf 3 Tr 1 0 0 1 60 {742 - 40 * i} Tm ({t}) Tj ET\n" for i, t in enumerate(zeilen))
    w = PdfWriter(clone_from=io.BytesIO(_bild_pdf(bild, f"q 595 0 0 842 0 0 cm /Im0 Do Q\n{text}".encode("latin-1"))))
    schrift = DictionaryObject({NameObject("/Type"): NameObject("/Font"), NameObject("/Subtype"): NameObject("/Type1"),
                                NameObject("/BaseFont"): NameObject("/Helvetica")})
    w.pages[0]["/Resources"][NameObject("/Font")] = DictionaryObject({NameObject("/F1"): schrift})
    aus = io.BytesIO()
    w.write(aus)
    return aus.getvalue()


def _hoehe(i: int) -> float:
    return 1 - (742 - 40 * i) / 842


def test_zeilen_der_reihe_nach():
    leser = PdfReader(io.BytesIO(_bon()))
    for nr in range(1, 6):  # dreimal 4,00 – jede an ihrer Stelle, nicht die Summe
        ort = bonzeile.lage(leser, PREISE, nr)
        assert ort["genau"] and ort["seite"] == 1 and ort["oben"] < _hoehe(nr) < ort["unten"], (nr, ort)
    assert bonzeile.lage(leser, PREISE, 6) is None and bonzeile.lage(leser, PREISE, 0) is None


def test_fehlender_preis_zwischen_den_nachbarn():
    zeilen = [z if "TUCH" not in z else "TUCH" for z in ZEILEN]
    ort = bonzeile.lage(PdfReader(io.BytesIO(_bon(zeilen))), PREISE, 3)
    assert not ort["genau"] and _hoehe(2) < ort["oben"] < _hoehe(3) and ort["unten"] < _hoehe(4)
    assert bonzeile.lage(PdfReader(io.BytesIO(_bon(["ohne Betrag"]))), PREISE, 1) is None


def test_ausschnitt_und_betraege():
    jpeg, ort = bonzeile.ausschnitt(_bon(), PREISE, 2)
    bild = Image.open(io.BytesIO(jpeg))
    assert bild.width == bonzeile.BREITE and 20 < bild.height < 400 and ort["genau"]
    r, _g, b = bild.getpixel((bild.width // 2, bild.height // 2))
    assert r > b + 20  # die Zeile ist hell unterlegt
    assert bonzeile.ausschnitt(b"kein pdf", PREISE, 1) is None
    assert bonzeile.preise_lesen("2 x 1,99  3.98 A 12.12.2026 1.234,56") == [199, 398]


def test_dokument_stand():
    doks = [{"id": "d1", "paperless_id": 5, "auswertung": {"titel": "x"}, "drive_pfad": "/A/b.pdf",
             "ablage": {"erledigt": "2026-12-28"}, "aufgaben": [{"id": "a"}, {"id": "b", "erledigt": "x"}]},
            {"id": "d2", "paperless_id": 6}]
    st = logik.dokument_stand(doks, [5, "7", "x"])
    assert st == {"5": {"dokument": "d1", "ausgewertet": True, "drive": "/A/b.pdf", "einsortiert": True, "aufgaben": 1,
                        "abgeschlossen": False}}


async def test_ansicht_und_dienst(hass, paperless, webdav):
    kern = await einrichten(hass, paperless, webdav)
    paperless.direkt(4711, "Kassenbon Muster", datei=_bon())
    ansicht = BonzeileAnsicht(hass)
    wer = {"hass_user": SimpleNamespace(is_admin=True)}
    args = ("4711", "2", "0.40_4.00_1.50_4.00_4.00")
    assert (await ansicht.get(wer, *args)).kwargs["status"] == 404  # nicht in der Liste
    kern.daten["dokumente"]["d1"] = {"id": "d1", "paperless_id": 4711}
    r = await ansicht.get(wer, *args)
    assert r.kwargs["content_type"] == "image/jpeg" and r.kwargs["body"][:2] == b"\xff\xd8"
    assert (await ansicht.get(wer, "4711", "9", "1.00")).kwargs["status"] == 404
    assert (await ansicht.get(wer, "4711", "x", "y")).kwargs["status"] == 404
    erg = await dienst(hass, "bonzeile", paperless_id=4711, nr=2, preise=PREISE)
    assert erg["gefunden"] and erg["genau"]
    erg = await dienst(hass, "dokument_stand", paperless_ids=[4711])
    assert erg["dokumente"]["4711"]["dokument"] == "d1"
    erg = await dienst(hass, "bonzeile", paperless_id=4711, nr=1, preise=[77.77])
    assert not erg["gefunden"] and erg["diagnose"]["seiten"][0]["scan"] and erg["diagnose"]["zuordnung"] == [None]


def test_schmaler_bon_auf_a4_breite():
    """Ab 1.101.2: 695 × 2894 Pixel auf 595 × 2479 Punkt sind nur 84 dpi – und trotzdem ein lesbarer Kassenzettel."""
    bild = Image.linear_gradient("L").resize((695, 2894)).convert("RGB")
    daten = _bild_pdf(bild, b"q 595 0 0 2479 0 0 cm /Im0 Do Q", 595, 2479)
    assert len(seiten.teile(daten)) == 2
    klein = Image.linear_gradient("L").resize((300, 1250)).convert("RGB")
    assert seiten.teile(_bild_pdf(klein, b"q 595 0 0 2479 0 0 cm /Im0 Do Q", 595, 2479)) == []
