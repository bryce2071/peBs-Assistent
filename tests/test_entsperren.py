"""PDFs mit Passwort (ab 1.57.0): hinterlegen, beim Eingang entsperren, bestehende neu einlesen.

Alle Daten und Passwörter sind frei erfunden (Musterfirma GmbH, Stadtwerke Musterstadt).
"""

import base64
import io
import json
import os
import stat

from pypdf import PdfReader, PdfWriter
import pytest
from reportlab.pdfgen import canvas

import ha_attrappe
from conftest import dienst, einrichten, fertig

IMPORT = "/home/Drive/HA Dokumentenimport"
PASSWORT = "01.01.1980"  # erfunden
TEXT = "Musterfirma GmbH Entgeltabrechnung November 2026 Brutto 1.234,56 EUR"


def pdf(text: str = TEXT, seiten: int = 1) -> bytes:
    puffer = io.BytesIO()
    c = canvas.Canvas(puffer)
    c.setTitle("Entgeltabrechnung")
    for nr in range(seiten):
        c.drawString(72, 750, f"{text} – Seite {nr + 1}")
        c.showPage()
    c.save()
    return puffer.getvalue()


def gesperrt(daten: bytes | None = None, passwort: str = PASSWORT, algorithmus: str = "AES-256",
             eigentuemer: str | None = "chef") -> bytes:
    schreiber = PdfWriter(clone_from=PdfReader(io.BytesIO(daten or pdf())))
    schreiber.encrypt(user_password=passwort, owner_password=eigentuemer, algorithm=algorithmus)
    puffer = io.BytesIO()
    schreiber.write(puffer)
    return puffer.getvalue()


def verschluesselt(daten: bytes) -> bool:
    return PdfReader(io.BytesIO(daten)).is_encrypted


def text_von(daten: bytes) -> str:
    return PdfReader(io.BytesIO(daten)).pages[0].extract_text()


async def passwort_speichern(hass, passwort: str = PASSWORT, name: str = "Gehaltsabrechnungen", **kw):
    """Wie die Karte: Einmalschlüssel holen, Passwort (UTF-8) damit verschlüsseln, speichern."""
    s = await dienst(hass, "schluessel_vorbereiten")
    block = base64.b64decode(s["schluessel"])
    roh = passwort.encode("utf-8")
    wert = base64.b64encode(bytes(a ^ b for a, b in zip(roh, block, strict=False))).decode("ascii")
    return await dienst(hass, "pdf_passwort", aktion="neu", id=s["id"], wert=wert, bezeichnung=name, **kw)


def dok(kern, kennung):
    return kern.daten["dokumente"][kennung]


# ---------------------------------------------------------------- reine Logik


def test_entsperren_alle_verfahren():
    from custom_components.pebs_assistent import pdf_schutz

    roh = pdf(seiten=2)
    for algorithmus in ("AES-256", "AES-256-R5", "AES-128", "RC4-128", "RC4-40"):
        daten = gesperrt(roh, algorithmus=algorithmus)
        erg = pdf_schutz.entsperren(daten, [("a", "falsch"), ("b", PASSWORT)])
        assert erg["status"] == "entsperrt" and erg["passwort"] == "b" and erg["seiten"] == 2, algorithmus
        assert not verschluesselt(erg["daten"]) and "Brutto 1.234,56" in text_von(erg["daten"])
        assert PdfReader(io.BytesIO(erg["daten"])).metadata.title == "Entgeltabrechnung"  # Angaben bleiben
        # das Rechte-Passwort öffnet auch
        assert pdf_schutz.entsperren(daten, [("c", "chef")])["status"] == "entsperrt"
        falsch = pdf_schutz.entsperren(daten, [("a", "falsch"), ("x", "")])
        assert falsch["status"] == "falsch" and falsch["versucht"] == 1 and falsch["daten"] is None
        assert pdf_schutz.entsperren(daten, [])["status"] == "falsch"


def test_nichts_zu_tun_und_unlesbar():
    from custom_components.pebs_assistent import pdf_schutz

    assert pdf_schutz.entsperren(pdf(), [("a", PASSWORT)])["status"] == "offen"
    # nur ein Rechte-Passwort: öffnet ohne Passwort und bleibt, wie es ist (z. B. wegen einer Signatur)
    assert pdf_schutz.entsperren(gesperrt(passwort=""), [("a", PASSWORT)])["status"] == "offen"
    assert pdf_schutz.entsperren(b"kein PDF", [("a", PASSWORT)])["status"] == "offen"
    kaputt = pdf_schutz.entsperren(b"%PDF-1.4\n% kaputt\n", [("a", PASSWORT)])
    assert kaputt["status"] == "unlesbar" and "nicht lesen" in kaputt["fehler"]
    # Umlaute und Sonderzeichen
    assert pdf_schutz.entsperren(gesperrt(passwort="Grüße€ 1"), [("a", "Grüße€ 1")])["status"] == "entsperrt"
    assert pdf_schutz.entsperren(gesperrt(passwort="Grüße", algorithmus="RC4-128"),
                                 [("a", "Grüße")])["status"] == "entsperrt"


def test_eingaben_pruefen():
    from custom_components.pebs_assistent import logik, pdf_schutz

    assert pdf_schutz.passwort_sauber(" a b ") == " a b "  # Leerzeichen gehören zum Passwort
    for falsch in ("", None, 12345, "x" * 128, "zwei\nzeilen", "tab\tweg"):
        assert pdf_schutz.passwort_sauber(falsch) is None, falsch
    assert pdf_schutz.name_sauber("  Gehalts   abrechnungen ") == "Gehalts abrechnungen"
    # Einmalschlüssel: Passwörter kommen als UTF-8 (Token bleiben ASCII)
    block = base64.b64encode(bytes(range(1, 65))).decode("ascii")
    roh = "Grüße".encode()
    wert = base64.b64encode(bytes(a ^ b for a, b in zip(roh, bytes(range(1, 65)), strict=False))).decode("ascii")
    assert logik.entschluesseln(wert, block, "utf-8") == "Grüße"
    assert logik.entschluesseln(wert, block) == ""


def test_angaben_der_alten_fassung():
    from custom_components.pebs_assistent.entsperren import angaben_uebernehmen

    alt = {"title": "Entgeltabrechnung 2026-11", "correspondent": 3, "document_type": 12, "tags": [7, 9],
           "custom_fields": [{"field": 2, "value": "2026-11"}]}
    neu = {"title": "abrechnung_112026", "correspondent": None, "document_type": 5, "tags": [9, 11]}
    assert angaben_uebernehmen(alt, neu) == {"title": "Entgeltabrechnung 2026-11", "correspondent": 3,
                                             "tags": [9, 11, 7], "custom_fields": [{"field": 2, "value": "2026-11"}]}
    assert angaben_uebernehmen({"title": "", "tags": []}, {"title": "x", "tags": [1]}) == {}


def test_zusammenfuegen_mit_passwort():
    from custom_components.pebs_assistent import pdf_bauen

    teile = [("1.pdf", gesperrt(pdf("Teil eins"))), ("2.pdf", pdf("Teil zwei", seiten=2))]
    with pytest.raises(pdf_bauen.ZusammenfuegenFehler, match="mit Passwort"):
        pdf_bauen.zusammenfuegen(teile)
    daten = pdf_bauen.zusammenfuegen(teile, [("a", "falsch"), ("b", PASSWORT)])
    leser = PdfReader(io.BytesIO(daten))
    assert not leser.is_encrypted and len(leser.pages) == 3 and "Teil eins" in leser.pages[0].extract_text()
    # nur ein Rechte-Passwort: lässt sich ohne Passwort zusammenfügen
    assert len(PdfReader(io.BytesIO(pdf_bauen.zusammenfuegen([("1.pdf", gesperrt(passwort="")),
                                                               ("2.pdf", pdf())]))).pages) == 2


# ---------------------------------------------------------------- Ablauf


@pytest.mark.asyncio
async def test_ohne_passwort_wartet_neues_passwort_entsperrt(hass, paperless, webdav):
    kern = await einrichten(hass, paperless, webdav)
    daten = gesperrt()
    erg = await kern.async_hochladen(daten, "Entgeltabrechnung.pdf", von="Peter")
    await fertig(kern)
    d = dok(kern, erg["id"])
    assert d["status"] == "fehler" and d["pdf_schutz"]["status"] == "gesperrt" and d["pdf_schutz"]["grund"] == "falsch"
    assert "noch kein Passwort hinterlegt" in d["fehler"]
    assert not paperless.gesendet and not webdav.hochgeladen  # nichts Unlesbares nach Drive und Paperless
    assert d["lokal"] and os.path.exists(d["lokal"])  # bleibt im Eingang, bis es weitergeht
    assert kern.zaehler()["fehler"] == 1

    # nur Administratoren dürfen Passwörter hinterlegen
    with pytest.raises(Exception):  # noqa: B017 – Unauthorized der Attrappe
        await passwort_speichern(hass, user_id="kind")
    antwort = await passwort_speichern(hass)
    assert antwort["ok"] and antwort["versucht"] == 1, antwort
    await fertig(kern)
    assert d["status"] == "wartet" and d["pdf_schutz"]["status"] == "entsperrt" and not d["fehler"]
    assert d["pdf_schutz"]["name"] == "Gehaltsabrechnungen"
    # Drive und Paperless haben nur die Fassung ohne Passwort
    gesendet = paperless.gesendet[0]["daten"]
    assert not verschluesselt(gesendet) and "Brutto 1.234,56" in text_von(gesendet)
    assert webdav.dateien[d["drive_pfad"]] == gesendet
    assert d["sha256"] != d["pdf_schutz"]["sha256_vorher"] and d["groesse"] == len(gesendet)

    # die Passwörter stehen nur in der eigenen Datei (Rechte 600) – nie in Karte, Diagnose, Liste oder Speicher
    pfad = hass.config.path("pebs_assistent", "pdf_passwoerter.json")
    assert stat.S_IMODE(os.stat(pfad).st_mode) == 0o600
    with open(pfad, encoding="utf-8") as datei:
        assert json.load(datei)["passwoerter"][0]["wert"] == PASSWORT
    ergebnis = kern.ergebnis()
    from custom_components.pebs_assistent import diagnostics

    diagnose = await diagnostics.async_get_config_entry_diagnostics(hass, kern.entry)
    for teil in (ergebnis, diagnose, kern.daten):
        assert PASSWORT not in json.dumps(teil, ensure_ascii=False, default=str)
    assert diagnose["pdf_passwoerter"] == 1 and diagnose["dokumente"][0]["pdf_schutz"]["status"] == "entsperrt"
    [p] = ergebnis["pdf_passwoerter"]
    assert p["name"] == "Gehaltsabrechnungen" and p["anzahl"] == 1 and p["zuletzt"] and "wert" not in p
    assert "sha256_vorher" not in ergebnis["dokumente"][0]["pdf_schutz"]

    # dieselbe Datei mit Passwort noch einmal: kommt als neues Dokument (Hochladen prüft nicht), aber gleich entsperrt
    erg2 = await kern.async_hochladen(daten, "Entgeltabrechnung.pdf", von="Peter")
    await fertig(kern)
    assert dok(kern, erg2["id"])["pdf_schutz"]["status"] == "entsperrt"
    assert kern.schutz.anzeige()[0]["anzahl"] == 2

    # zweimal dasselbe Passwort: kein zweiter Eintrag; entfernen
    doppelt = await passwort_speichern(hass, name="noch mal")
    assert doppelt["ok"] and "schon hinterlegt" in doppelt["hinweis"] and len(kern.schutz.anzeige()) == 1
    weg = await dienst(hass, "pdf_passwort", aktion="entfernen", kennung=p["id"])
    assert weg["ok"] and weg["passwoerter"] == [] and not os.path.exists(pfad)
    abgelaufen = await dienst(hass, "pdf_passwort", aktion="neu", id="gibtsnicht", wert="AAAA")
    assert not abgelaufen["ok"] and "abgelaufen" in abgelaufen["fehler"]


@pytest.mark.asyncio
async def test_falsches_passwort_und_ohne_entsperren_weiter(hass, paperless, webdav):
    kern = await einrichten(hass, paperless, webdav)
    assert (await passwort_speichern(hass, "falsch"))["ok"]
    daten = gesperrt()
    erg = await kern.async_hochladen(daten, "Brief.pdf", von="Peter")
    await fertig(kern)
    d = dok(kern, erg["id"])
    assert d["status"] == "fehler" and "keins der hinterlegten Passwörter passt" in d["fehler"]
    # „Ohne Entsperren weiter“: wie bisher – mit Passwort nach Drive und Paperless
    assert (await dienst(hass, "wiederholen", id=d["id"], ohne_entsperren=True))["ok"]
    await fertig(kern)
    assert d["status"] == "wartet" and d["pdf_schutz"]["status"] == "ohne"
    assert paperless.gesendet[0]["daten"] == daten and webdav.dateien[d["drive_pfad"]] == daten
    # ein später hinterlegtes Passwort ändert daran nichts mehr (dafür gibt es „Entsperren und neu einlesen“)
    assert (await passwort_speichern(hass))["versucht"] == 0


@pytest.mark.asyncio
async def test_stapel_aus_der_karte(hass, paperless, webdav):
    from test_kern import foto

    kern = await einrichten(hass, paperless, webdav)
    await passwort_speichern(hass)
    await kern.async_hochladen(gesperrt(), "a.pdf", stapel="abcdefgh", nr=1, anzahl=2, von="Peter")
    erg = await kern.async_hochladen(foto(), "b.jpg", stapel="abcdefgh", nr=2, anzahl=2, von="Peter")
    await fertig(kern)
    assert erg["ok"] and erg["seiten"] == 2
    gesendet = paperless.gesendet[0]["daten"]
    assert not verschluesselt(gesendet) and len(PdfReader(io.BytesIO(gesendet)).pages) == 2


@pytest.mark.asyncio
async def test_import_ordner_datei_wird_in_drive_ersetzt(hass, paperless, webdav, monkeypatch):
    from types import SimpleNamespace

    from custom_components.pebs_assistent import posteingang

    monkeypatch.setattr(posteingang, "time", SimpleNamespace(monotonic=lambda: 60.0))
    kern = await einrichten(hass, paperless, webdav)
    await passwort_speichern(hass)
    await kern.post.pruefen()  # Grundstand
    daten = gesperrt()
    webdav.ablegen(f"{IMPORT}/Abrechnung November.pdf", daten)
    await kern.post.pruefen()
    ha_attrappe.UHR.vor(minutes=6)
    await kern.post.pruefen()
    await fertig(kern)
    [d] = kern.daten["dokumente"].values()
    assert d["quelle"] == "drive" and d["pdf_schutz"]["status"] == "entsperrt"
    assert d["pdf_schutz"]["drive"] == "ersetzt" and d["drive_pfad"] == f"{IMPORT}/Abrechnung November.pdf"
    in_drive = webdav.dateien[d["drive_pfad"]]
    assert not verschluesselt(in_drive) and paperless.gesendet[0]["daten"] == in_drive
    # die ersetzte Datei wird nicht noch einmal importiert, dieselbe Datei mit Passwort auch nicht
    webdav.ablegen(f"{IMPORT}/Kopie.pdf", daten)
    for _ in range(3):
        ha_attrappe.UHR.vor(minutes=6)
        await kern.post.pruefen()
        await fertig(kern)
    assert len(kern.daten["dokumente"]) == 1
    assert "schon importiert" in kern.ergebnis()["beobachten"]["uebersprungen"][-1]["grund"]


@pytest.mark.asyncio
async def test_import_ordner_datei_inzwischen_geaendert(hass, paperless, webdav):
    """Liegt in Drive inzwischen etwas anderes, bleibt es dort, wie es ist."""
    kern = await einrichten(hass, paperless, webdav)
    await passwort_speichern(hass)
    pfad = f"{IMPORT}/Abrechnung.pdf"
    webdav.ablegen(pfad, b"%PDF-1.4 inzwischen etwas anderes")
    daten = gesperrt()
    d = await kern._anlegen(daten, "Abrechnung.pdf", "", "Synology Drive", quelle="drive", drive_pfad=pfad)  # noqa: SLF001
    await fertig(kern)
    assert d["pdf_schutz"]["drive"] == "geaendert" and webdav.dateien[pfad] == b"%PDF-1.4 inzwischen etwas anderes"
    assert not verschluesselt(paperless.gesendet[0]["daten"])


@pytest.mark.asyncio
async def test_direkt_in_paperless_wird_ersetzt(hass, paperless, webdav):
    paperless.namen_daten["tags"]["HA-Import"] = 9
    daten = gesperrt()
    paperless.direkt(300, "Entgeltabrechnung November", datei=daten)
    kern = await einrichten(hass, paperless, webdav)
    await passwort_speichern(hass)
    await kern.pl_eingang.pruefen()
    await fertig(kern)
    [d] = kern.daten["dokumente"].values()
    assert d["quelle"] == "paperless" and d["pdf_schutz"]["status"] == "entsperrt"
    # die Fassung ohne Passwort ist neu in Paperless, die alte im Papierkorb
    assert not verschluesselt(paperless.gesendet[0]["daten"]) and paperless.gesendet[0]["tags"] == [9]
    assert d["paperless_id"] == 101 and 300 in paperless.papierkorb and 300 not in paperless.dokumente
    assert d["pdf_schutz"]["ersetzt"]["erledigt"] and d["status"] == "wartet"
    assert not verschluesselt(webdav.dateien[d["drive_pfad"]])
    # beim nächsten Blick nichts doppelt
    await kern.pl_eingang.pruefen()
    await fertig(kern)
    assert len(kern.daten["dokumente"]) == 1


@pytest.mark.asyncio
async def test_bestehendes_dokument_neu_einlesen(hass, paperless, webdav):
    kern = await einrichten(hass, paperless, webdav)
    daten = gesperrt()
    erg = await kern.async_hochladen(daten, "Entgeltabrechnung.pdf", von="Peter", titel="Abrechnung November")
    await fertig(kern)
    await dienst(hass, "wiederholen", id=erg["id"], ohne_entsperren=True)  # wie vor 1.55: mit Passwort abgelegt
    await fertig(kern)
    alt = dok(kern, erg["id"])
    alt_pid = alt["paperless_id"]
    paperless.dokumente[alt_pid].update(title="Entgeltabrechnung 2026-11", document_type=12, tags=[7])
    alt_pfad = alt["drive_pfad"]
    assert verschluesselt(webdav.dateien[alt_pfad])

    ohne = await dienst(hass, "entsperren", id=alt["id"])
    assert not ohne["ok"] and "noch kein Passwort" in ohne["fehler"]
    await passwort_speichern(hass)
    antwort = await dienst(hass, "entsperren", id=alt["id"])
    assert antwort["ok"] and antwort["id"] != alt["id"], antwort
    assert (await dienst(hass, "entsperren", paperless_id=alt_pid))["text"] == "Wird schon neu eingelesen."
    await fertig(kern)

    neu = dok(kern, antwort["id"])
    assert neu["quelle"] == "entsperrt" and neu["titel_eingabe"] == "Abrechnung November" and neu["von"] == "Peter"
    assert neu["status"] == "wartet" and neu["pdf_schutz"]["ersetzt"]["erledigt"]
    assert not verschluesselt(paperless.dokumente[neu["paperless_id"]]["datei"])
    # Angaben der alten Fassung übernommen, die alte überall weg
    werte = paperless.dokumente[neu["paperless_id"]]
    assert werte["title"] == "Entgeltabrechnung 2026-11" and werte["document_type"] == 12 and 7 in werte["tags"]
    assert alt_pid in paperless.papierkorb and alt["id"] not in kern.daten["dokumente"]
    assert alt_pfad not in webdav.dateien or not verschluesselt(webdav.dateien[alt_pfad])
    assert not verschluesselt(webdav.dateien[neu["drive_pfad"]])

    nochmal = await dienst(hass, "entsperren", id=neu["id"])
    assert not nochmal["ok"] and "kein Passwort" in nochmal["fehler"]


@pytest.mark.asyncio
async def test_nur_in_paperless_neu_einlesen(hass, paperless, webdav):
    """Ein Dokument, das es nur in Paperless gibt (z. B. eine ältere Gehaltsabrechnung in „Zu entscheiden“)."""
    kern = await einrichten(hass, paperless, webdav)
    await passwort_speichern(hass)
    paperless.dokumente[77] = {"id": 77, "title": "Entgeltabrechnung Oktober", "content": "", "tags": [7],
                               "document_type": 12, "original_file_name": "abrechnung_102026.pdf",
                               "mime_type": "application/pdf", "datei": gesperrt()}
    falsch = await dienst(hass, "entsperren", paperless_id="abc")
    assert not falsch["ok"]
    antwort = await dienst(hass, "entsperren", paperless_id=77)
    assert antwort["ok"], antwort
    await fertig(kern)
    neu = dok(kern, antwort["id"])
    assert neu["name"] == "abrechnung_102026.pdf" and neu["von"] == "Paperless"
    assert 77 in paperless.papierkorb and neu["paperless_id"] != 77
    assert paperless.dokumente[neu["paperless_id"]]["document_type"] == 12
    # ein PDF ohne Passwort: nichts zu tun
    paperless.dokumente[78] = {"id": 78, "title": "Offen", "content": TEXT, "tags": [], "datei": pdf()}
    offen = await dienst(hass, "entsperren", paperless_id=78)
    assert not offen["ok"] and "hat kein Passwort" in offen["fehler"] and 78 in paperless.dokumente


@pytest.mark.asyncio
async def test_altbestand_nur_hinweis_und_neu_einlesen_bleibt_altbestand(hass, paperless, webdav):
    """Bei der einmaligen Durchsicht von Paperless (ab 1.56.0) wird nichts von selbst ersetzt – nur ein Hinweis."""
    paperless.namen_daten["tags"]["HA-Import"] = 9
    paperless.direkt(500, "Entgeltabrechnung 2025-03", datei=gesperrt(), stunden_alt=24 * 400)
    paperless.direkt(501, "Stromrechnung", datei=pdf(), stunden_alt=24 * 400)
    paperless.dokumente[500].update(document_type=12, tags=[7])
    kern = await einrichten(hass, paperless, webdav)
    await passwort_speichern(hass)
    assert (await dienst(hass, "altbestand", aktion="start"))["ok"]
    await fertig(kern)
    alt = next(d for d in kern.daten["dokumente"].values() if d["paperless_id"] == 500)
    offen = next(d for d in kern.daten["dokumente"].values() if d["paperless_id"] == 501)
    assert alt["altbestand"] and alt["pdf_schutz"]["status"] == "altbestand" and alt["status"] == "wartet"
    assert "pdf_schutz" not in offen
    assert paperless.gesendet == [] and 500 in paperless.dokumente  # nichts ersetzt, nichts hochgeladen
    # „Alle entsperren und neu einlesen“ (die Karte ruft je Dokument entsperren auf)
    antwort = await dienst(hass, "entsperren", id=alt["id"])
    assert antwort["ok"], antwort
    await fertig(kern)
    neu = dok(kern, antwort["id"])
    assert neu["altbestand"] and neu["schritte"]["drive"].get("aus") and not neu.get("drive_pfad")
    assert not verschluesselt(paperless.gesendet[0]["daten"]) and 500 in paperless.papierkorb
    assert paperless.dokumente[neu["paperless_id"]]["document_type"] == 12 and alt["id"] not in kern.daten["dokumente"]
