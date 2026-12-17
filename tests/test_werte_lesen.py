"""Werte lesen lassen (ab 1.48.0): Eine andere peBs-Integration gibt ein Paperless-Dokument mit Feldern, Claude sieht
die Seiten als Bilder (image.pebs_assistent_seite_N) und liest die Werte; die Integration holt sie mit „stand“.
Alle Daten frei erfunden (Musterfirma, Musterstadt)."""

import io

import pytest
from PIL import Image, ImageDraw
from pypdf import PdfReader, PdfWriter
from pypdf.generic import DecodedStreamObject, DictionaryObject, NameObject, NumberObject, StreamObject

from conftest import dienst, einrichten
from custom_components.pebs_assistent import logik, seiten

FELDER = [{"key": "brutto", "name": "Gesamt-Brutto", "typ": "zahl", "einheit": "€"},
          {"key": "netto", "name": "Netto", "typ": "zahl", "einheit": "€"},
          {"key": "monat", "name": "Abrechnungsmonat", "typ": "monat"},
          {"key": "Kaputt!", "name": "x"}, {"key": "netto", "name": "doppelt"}, {"key": "art", "typ": "farbe"}]


def _seite(b: int = 1240, h: int = 1754) -> Image.Image:
    bild = Image.new("RGB", (b, h), "white")
    z = ImageDraw.Draw(bild)
    z.rectangle((60, 60, b - 60, h - 60), outline="black", width=4)
    z.text((80, 80), "Musterfirma - Entgeltabrechnung", fill="black")
    z.text((80, h - 200), "Auszahlung 1.234,56", fill="black")
    return bild


def _pdf(*seiten_: Image.Image) -> bytes:
    puffer = io.BytesIO()
    seiten_[0].save(puffer, "PDF", resolution=150, save_all=True, append_images=list(seiten_[1:]))
    return puffer.getvalue()


def _bild_pdf(bild: Image.Image, inhalt: bytes, breite: int = 595, hoehe: int = 842) -> bytes:
    """PDF mit einem JPEG als XObject und eigenem Inhalt (z. B. gedreht gezeichnet)."""
    j = io.BytesIO()
    bild.save(j, "JPEG", quality=85)
    w = PdfWriter()
    seite = w.add_blank_page(breite, hoehe)
    img = StreamObject()
    img._data = j.getvalue()  # noqa: SLF001
    img.update({NameObject("/Type"): NameObject("/XObject"), NameObject("/Subtype"): NameObject("/Image"),
                NameObject("/Width"): NumberObject(bild.width), NameObject("/Height"): NumberObject(bild.height),
                NameObject("/ColorSpace"): NameObject("/DeviceRGB"), NameObject("/BitsPerComponent"): NumberObject(8),
                NameObject("/Filter"): NameObject("/DCTDecode")})
    seite[NameObject("/Resources")] = DictionaryObject(
        {NameObject("/XObject"): DictionaryObject({NameObject("/Im0"): w._add_object(img)})})  # noqa: SLF001
    strom = DecodedStreamObject()
    strom.set_data(inhalt)
    seite[NameObject("/Contents")] = w._add_object(strom)  # noqa: SLF001
    aus = io.BytesIO()
    w.write(aus)
    return aus.getvalue()


def _bild(teil: dict) -> Image.Image:
    return Image.open(io.BytesIO(teil["jpeg"]))


# ---------------------------------------------------------------- Seiten als Bilder


def test_scan_wird_in_haelften_geschnitten():
    teile = seiten.teile(_pdf(_seite(), _seite()))
    assert [(t["seite"], t["teil"]) for t in teile] == [(1, "oben"), (1, "unten"), (2, "oben"), (2, "unten")]
    oben = _bild(teile[0])
    assert oben.mode == "L" and max(oben.size) <= seiten.KANTE
    assert teile[0]["hoehe"] > 1754 / 2  # mit Überlappung
    assert seiten.bezeichnung(teile[1]) == "Seite 1 · untere Hälfte"
    # höchstens drei Seiten
    assert {t["seite"] for t in seiten.teile(_pdf(*[_seite()] * 5))} == {1, 2, 3}


def test_gedreht_gezeichnet_und_seite_gedreht():
    """Ein quer gespeichertes Bild, das um 90° gedreht auf die Seite gezeichnet wird, kommt aufrecht heraus; /Rotate
    der Seite zählt wie beim Anzeigen."""
    aufrecht = _seite()
    quer = aufrecht.rotate(-90, expand=True)
    teile = seiten.teile(_bild_pdf(quer, b"q 0 842 -595 0 595 0 cm /Im0 Do Q"))
    assert [t["teil"] for t in teile] == ["oben", "unten"]
    oben = _bild(teile[0])
    assert oben.width < oben.height * 1.5 and oben.width > oben.height  # obere Hälfte einer Hochformat-Seite
    leser = PdfReader(io.BytesIO(_pdf(aufrecht)))
    w = PdfWriter()
    w.add_page(leser.pages[0])
    w.pages[0].rotate(90)
    puffer = io.BytesIO()
    w.write(puffer)
    teile = seiten.teile(puffer.getvalue())
    assert [t["teil"] for t in teile] == ["ganz"] and teile[0]["breite"] > teile[0]["hoehe"]


def test_ohne_scan_und_bilddateien():
    logo = Image.new("RGB", (120, 60), "red")
    assert seiten.teile(_bild_pdf(logo, b"q 120 0 0 60 50 700 cm /Im0 Do Q")) == []  # Logo, kein Scan
    puffer = io.BytesIO()
    _seite().save(puffer, "TIFF", save_all=True, append_images=[_seite().convert("L")])
    assert [(t["seite"], t["teil"]) for t in seiten.teile(puffer.getvalue())] == [
        (1, "oben"), (1, "unten"), (2, "oben"), (2, "unten")]
    # negativ gespeichert (Schablone): heller Grund
    negativ = Image.eval(_seite().convert("L"), lambda x: 255 - x)
    puffer = io.BytesIO()
    negativ.save(puffer, "PNG")
    assert _bild(seiten.teile(puffer.getvalue())[0]).getpixel((5, 5)) > 200
    with pytest.raises(seiten.SeitenFehler):
        seiten.teile(b"kein Bild und kein PDF")
    assert seiten.teile(b"") == []
    assert _bild({"jpeg": seiten.platzhalter("Platz 1 ist frei")}).size == (640, 160)


# ---------------------------------------------------------------- Regeln und Prüfung


def test_felder_und_werte_pruefen():
    felder = logik.werte_felder_sauber(FELDER)
    assert [f["key"] for f in felder] == ["brutto", "netto", "monat"]
    assert felder[0] == {"key": "brutto", "name": "Gesamt-Brutto", "typ": "zahl", "einheit": "€"}
    werte, unsicher, fehler = logik.werte_pruefen(
        {"brutto": "3.210,98 €", "netto": 2109.874, "monat": "2026-3"}, ["netto", "gibts", "netto"], felder)
    assert werte == {"brutto": 3210.98, "netto": 2109.87, "monat": "2026-03"} and unsicher == ["netto"]
    assert fehler == []
    # null: steht nicht auf dem Dokument; Unbekanntes und Unsinn gehen zurück, der Rest bleibt
    werte, _u, fehler = logik.werte_pruefen('{"brutto": null, "netto": "unleserlich", "iban": "DE00"}', [], felder)
    assert werte == {"brutto": None}
    assert any("netto" in f for f in fehler) and any("iban" in f for f in fehler)
    assert logik.werte_pruefen(None, [], felder)[2][0].startswith("werte fehlt")
    assert logik.werte_pruefen({"monat": "März"}, [], felder)[2] == ["monat: Monat als JJJJ-MM."]
    assert "ha_get_camera_image" in logik.WERTE_ANLEITUNG and "auftrag_speichern" in logik.WERTE_ANLEITUNG


# ---------------------------------------------------------------- Ablauf in Home Assistant


@pytest.mark.asyncio
async def test_werte_lesen_ablauf(hass, paperless, webdav):
    kern = await einrichten(hass, paperless, webdav)
    paperless.dokumente[512] = {"id": 512, "title": "Entgeltabrechnung März 2026", "content": "Gesamt-Br8tto 3.2l0,98",
                                "tags": [], "created": "2026-03-31", "page_count": 1, "datei": _pdf(_seite())}
    ereignisse = []
    hass.bus.async_listen("pebs_assistent_werte_gelesen", lambda e: ereignisse.append(e.data))
    bilder = [f"image.pebs_assistent_seite_{n}" for n in range(1, 7)]
    assert all(b in hass.entitaeten for b in bilder)
    frei = await hass.entitaeten[bilder[0]].async_image()
    assert Image.open(io.BytesIO(frei)).size == (640, 160)  # „Platz 1 ist frei“

    neu = dict(herkunft="pebs_gehaltsabrechnungen", schluessel="d512", titel="Gehaltsabrechnung März 2026",
               paperless_id=512, felder=FELDER, hinweis="Monatswerte, nicht die Jahreswerte.", wann="lauf")
    for falsch, fehler in ((dict(neu, paperless_id="x"), "paperless_id"), (dict(neu, felder=[]), "felder"),
                           (dict(neu, schluessel="!"), "Schlüssel")):
        antwort = await dienst(hass, "werte_lesen", **falsch)
        assert not antwort["ok"] and fehler in antwort["fehler"], antwort
    antwort = await dienst(hass, "werte_lesen", **neu)
    assert antwort["ok"] and antwort["auftrag"].startswith("q")
    nochmal = await dienst(hass, "werte_lesen", **neu)  # kein zweiter Auftrag
    assert nochmal["schon"] and nochmal["auftrag"] == antwort["auftrag"]
    # die Karte des Assistenten zählt und zeigt ihn nicht als Rückfrage
    assert kern.zaehler()["rueckfragen"] == 0 and kern.zaehler()["werte_lesen"] == 1

    offen = await dienst(hass, "offene_auftraege")
    eintrag = offen["auftraege"][0]
    wl = eintrag["dokument"]["werte_lesen"]
    assert [f["key"] for f in wl["felder"]] == ["brutto", "netto", "monat"]
    assert wl["hinweis"] == "Monatswerte, nicht die Jahreswerte." and "Gesamt-Br8tto" in wl["text"]
    assert [b["bild"] for b in wl["bilder"]] == bilder[:2] and wl["bilder"][0]["teil"] == "Seite 1 · obere Hälfte"
    assert hass.states.get(bilder[0]).attributes["belegt"] is True
    seite = Image.open(io.BytesIO(await hass.entitaeten[bilder[0]].async_image()))
    assert seite.mode == "L" and seite.width > 1000

    # Fehler gehen einmal zurück, beim zweiten Mal bleibt, was passt
    kennung = eintrag["auftrag"]
    falsch = await dienst(hass, "auftrag_speichern", auftrag=kennung, antwort="Gelesen.",
                          werte={"brutto": "3210,98", "iban": "DE00"})
    assert not falsch["ok"] and "iban" in falsch["fehler"]
    gut = await dienst(hass, "auftrag_speichern", auftrag=kennung, antwort="Brutto und Monat gelesen, Netto unsicher.",
                       werte={"brutto": "3210,98", "netto": 2109.87, "monat": "2026-03", "iban": "DE00"},
                       unsicher=["netto"])
    assert gut["ok"] and gut["werte"] == 3 and gut["nicht_uebernommen"], gut
    assert ereignisse == [{"herkunft": "pebs_gehaltsabrechnungen", "schluessel": "d512", "auftrag": kennung,
                           "anzahl": 3}]
    assert hass.states.get(bilder[0]).attributes["belegt"] is False  # Plätze wieder frei
    assert kern.zaehler()["antworten_neu"] == 0  # keine ungelesene Antwort im Assistenten

    stand = await dienst(hass, "werte_lesen", aktion="stand", herkunft="pebs_gehaltsabrechnungen")
    e = stand["eintraege"][0]
    assert (e["schluessel"], e["status"], e["paperless_id"]) == ("d512", "beantwortet", 512)
    assert e["werte"] == {"brutto": 3210.98, "netto": 2109.87, "monat": "2026-03"} and e["unsicher"] == ["netto"]
    # die Karte des Assistenten bekommt keine Werte
    sicht = kern.fragen_fuer("pebs_gehaltsabrechnungen")["fragen"][0]["auftraege"][0]
    assert sicht["lesen"] is True and "werte" not in sicht and "antwort" not in sicht

    # neu lesen lassen: neuer Auftrag, abbrechen gibt die Plätze frei
    zwei = await dienst(hass, "werte_lesen", **dict(neu, wann="sofort"))
    assert zwei["ok"] and zwei["auftrag"] != kennung and not zwei.get("schon")
    await dienst(hass, "offene_auftraege")
    assert hass.states.get(bilder[0]).attributes["belegt"] is True
    weg = await dienst(hass, "werte_lesen", aktion="abbrechen", herkunft="pebs_gehaltsabrechnungen", schluessel="d512")
    assert weg == {"ok": True, "abgebrochen": 1}
    assert hass.states.get(bilder[0]).attributes["belegt"] is False
    assert (await dienst(hass, "werte_lesen", aktion="stand", herkunft="pebs_gehaltsabrechnungen"))[
        "eintraege"][0]["status"] == "abgebrochen"


@pytest.mark.asyncio
async def test_plaetze_reichen_nicht_fuer_alle(hass, paperless, webdav):
    """Drei Seiten (sechs Bilder) belegen alle Plätze – der nächste Auftrag wartet, bis sie frei sind."""
    await einrichten(hass, paperless, webdav)
    paperless.dokumente[7] = {"id": 7, "title": "Lang", "content": "", "tags": [], "page_count": 3,
                              "datei": _pdf(_seite(), _seite(), _seite())}
    paperless.dokumente[8] = {"id": 8, "title": "Kurz", "content": "Text", "tags": [], "page_count": 1,
                              "datei": _pdf(_seite())}
    for nr in (7, 8):
        assert (await dienst(hass, "werte_lesen", herkunft="pebs_test", schluessel=f"d{nr}", titel=f"Dokument {nr}",
                             paperless_id=nr, felder=FELDER[:1], wann="lauf"))["ok"]
    offen = await dienst(hass, "offene_auftraege")
    assert len(offen["auftraege"]) == 1 and len(offen["auftraege"][0]["dokument"]["werte_lesen"]["bilder"]) == 6
    assert "freie Plätze" in offen["hinweis"]
    erster = offen["auftraege"][0]["auftrag"]
    assert (await dienst(hass, "auftrag_speichern", auftrag=erster, antwort="Gelesen.", werte={"brutto": 1}))["ok"]
    offen = await dienst(hass, "offene_auftraege")
    assert [len(a["dokument"]["werte_lesen"]["bilder"]) for a in offen["auftraege"]] == [2]
    # ohne Scan: keine Bilder, nur Text
    paperless.dokumente[9] = {"id": 9, "title": "Digital", "content": "Brutto 100,00", "tags": [], "page_count": 1,
                              "datei": _bild_pdf(Image.new("RGB", (120, 60), "red"), b"q 120 0 0 60 50 700 cm /Im0 Do Q")}
    assert (await dienst(hass, "werte_lesen", herkunft="pebs_test", schluessel="d9", titel="Digital", paperless_id=9,
                         felder=FELDER[:1], wann="lauf"))["ok"]
    offen = await dienst(hass, "offene_auftraege")
    wl = next(a for a in offen["auftraege"] if a["dokument"]["titel"] == "Digital")["dokument"]["werte_lesen"]
    assert wl["bilder"] == [] and "ein Scan" in wl["bilder_hinweis"] and "Brutto 100,00" in wl["text"]


@pytest.mark.asyncio
async def test_nach_neustart_wieder_faellig(hass, paperless, webdav):
    """Ab 1.48.1: Die Seitenbilder liegen nur im Speicher – ein abgeholter Auftrag wird nach dem Neustart wieder
    fällig, damit Claude ihn mit neu aufgelegten Seiten bekommt."""
    kern = await einrichten(hass, paperless, webdav)
    paperless.dokumente[5] = {"id": 5, "title": "Scan", "content": "", "tags": [], "page_count": 1,
                              "datei": _pdf(_seite())}
    assert (await dienst(hass, "werte_lesen", herkunft="pebs_test", schluessel="d5", titel="Scan", paperless_id=5,
                         felder=FELDER[:1], wann="lauf"))["ok"]
    assert len((await dienst(hass, "offene_auftraege"))["auftraege"]) == 1
    a = next(iter(kern.daten["fragen"].values()))["auftraege"][0]
    assert a["status"] == "laeuft"
    kern._speichern()  # noqa: SLF001 – so liegt es nach einem Neustart im Speicher
    await kern.async_laden()
    a = next(iter(kern.daten["fragen"].values()))["auftraege"][0]
    assert a["status"] == "faellig"
    assert "ist frei" in logik.WERTE_ANLEITUNG and "offene_auftraege erneut" in logik.WERTE_ANLEITUNG
