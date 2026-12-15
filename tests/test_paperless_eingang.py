"""Paperless-Eingang: Dokumente, die ohne den Assistenten in Paperless ankommen, übernehmen und auswerten lassen.

Alle Daten sind frei erfunden (Stadtwerke Musterstadt, Versicherung Beispiel AG).
"""

import pytest

import ha_attrappe
from conftest import AUSWERTUNG, dienst, einrichten, fertig

IMPORT_TAG = 9
IMPORT = "/home/Drive/HA Dokumentenimport"


def doks(kern):
    return [d for d in kern.daten["dokumente"].values()]


async def blick(kern):
    await kern.pl_eingang.pruefen()
    await fertig(kern)


# ---------------------------------------------------------------- reine Logik


def test_dateiname_aus_paperless():
    from custom_components.pebs_assistent import logik

    assert logik.paperless_dateiname("Brief Versicherung 2026-12-01 09-30.pdf", "x", "application/pdf") == \
        "Brief Versicherung 2026-12-01 09-30.pdf"
    # von manchen Programmen mit %20 geschickt
    assert logik.paperless_dateiname("Rechnung%20Dezember.pdf", "", "application/pdf") == "Rechnung Dezember.pdf"
    # ohne Originalnamen: Titel mit der Endung zum Dateityp
    assert logik.paperless_dateiname("", "Stadtwerke Abschlag", "image/jpeg") == "Stadtwerke Abschlag.jpg"
    assert logik.paperless_dateiname(None, "", "application/pdf") == "Dokument.pdf"
    # Originalname ohne bekannte Endung, Typ bekannt
    assert logik.paperless_dateiname("scan_0001", "Scan", "application/pdf") == "scan_0001.pdf"
    # unbekannter Typ bleibt erkennbar unbekannt (wird übersprungen)
    assert logik.endung(logik.paperless_dateiname("Mail.msg", "Mail", "application/vnd.ms-outlook")) not in \
        logik.ERLAUBTE_ENDUNGEN


# ---------------------------------------------------------------- Ablauf


@pytest.mark.asyncio
async def test_direkt_in_paperless_wird_uebernommen_und_eingetragen(hass, paperless, webdav):
    paperless.namen_daten["tags"]["HA-Import"] = IMPORT_TAG
    paperless.direkt(300, "Versicherung Beispiel Nachtrag 2026-12-07 09-30")
    paperless.direkt(301, "Vom Assistenten selbst", tags=[IMPORT_TAG])
    paperless.direkt(302, "Zu alt", stunden_alt=24 * 5)  # vor dem ersten Start (3 Tage)
    kern = await einrichten(hass, paperless, webdav)
    await blick(kern)

    alle = doks(kern)
    assert len(alle) == 1
    d = alle[0]
    assert d["quelle"] == "paperless" and d["paperless_id"] == 300 and not d["duplikat"]
    assert d["von"] == "Paperless" and d["status"] == "wartet"
    assert d["name"] == "Versicherung Beispiel Nachtrag 2026-12-07 09-30.pdf"
    assert d["aus_paperless"]["id"] == 300
    assert (d["schritte"]["paperless"] or {}).get("gefunden_ueber") == "paperless"
    # Kopie in den Import-Ordner – als eigene Datei, nicht noch einmal importiert
    assert webdav.hochgeladen == [f"{IMPORT}/Versicherung Beispiel Nachtrag 2026-12-07 09-30.pdf"]
    # nichts nach Paperless hochgeladen, dort vor der Auswertung nichts geändert
    assert paperless.gesendet == [] and paperless.geaendert == [] and paperless.notizen == []
    assert paperless.neu_aufrufe[-1]["ohne_tag"] == IMPORT_TAG

    # ein zweiter Blick übernimmt nichts doppelt
    await blick(kern)
    assert len(doks(kern)) == 1 and paperless.geladen == [300]

    # Auswertung: Aufgaben wie immer – und wie bei eigenen Uploads in Paperless eingetragen
    antwort = await dienst(hass, "auswertung_speichern", id=d["id"], auswertung=AUSWERTUNG)
    assert antwort["ok"] and antwort["paperless"]["ok"] and antwort["paperless"].get("notiz")
    nr, werte = paperless.geaendert[-1]
    assert nr == 300 and werte["title"] == "Stromrechnung Dezember 2026" and werte["correspondent"] == 3
    assert IMPORT_TAG in werte["tags"] and paperless.namen_daten["tags"]["Zu erledigen"] in werte["tags"]
    assert paperless.daten_gesetzt == [(300, "2026-12-01")] and paperless.notizen[0][0] == 300
    assert [a["text"] for a in d["aufgaben"]][0].startswith("123,45 €") and d.get("paperless_stand")

    # aus der Liste genommen (in Paperless bleibt es) – es kommt nicht wieder
    antwort = await dienst(hass, "entfernen", id=d["id"])
    assert antwort["ok"] and paperless.geloescht == [] and 300 in paperless.dokumente
    await blick(kern)
    assert doks(kern) == []

    st = kern.ergebnis()["paperless_eingang"]
    assert st["an"] and st["uebernommen"][0]["id"] == 300 and st["fehler"] == ""


@pytest.mark.asyncio
async def test_sofort_start_nach_der_uebernahme(hass, paperless, webdav):
    kern = await einrichten(hass, paperless, webdav)
    kern.start = kern.start.geaendert(token="sk-ant-oat01-" + "A1b2C3d4E5" * 8,
                                      url="https://api.anthropic.com/v1/claude_code/routines/trig_01Test/fire")
    paperless.direkt(310, "Stadtwerke Musterstadt Abschlag")
    await blick(kern)
    assert kern._sofort_timer is not None  # noqa: SLF001 – die Aufgabe startet nach der Sammelpause


@pytest.mark.asyncio
async def test_ohne_import_tag_hilft_die_kennung_und_der_inhalt(hass, paperless, webdav):
    """Gibt es den Import-Tag nicht, erkennt der Assistent seine eigenen Dokumente an Kennung und Inhalt."""
    kern = await einrichten(hass, paperless, webdav, {"import_tag": ""})
    # eigenes Dokument (in der Karte hochgeladen, ohne Tag) …
    hoch = await kern.async_hochladen(b"%PDF-1.4 eigener Brief", "Eigener Brief.pdf")
    await fertig(kern)
    eigen = kern.daten["dokumente"][hoch["id"]]
    nr = eigen["paperless_id"]
    paperless.dokumente[nr].update(added=ha_attrappe.UHR.now().isoformat(), original_file_name="Eigener Brief.pdf",
                                   mime_type="application/pdf", datei=b"%PDF-1.4 eigener Brief")
    # … und dieselbe Datei noch einmal direkt in Paperless (anderes Dokument, gleicher Inhalt)
    paperless.direkt(320, "Gleicher Inhalt", datei=b"%PDF-1.4 eigener Brief")
    await blick(kern)
    assert len(doks(kern)) == 1
    st = kern.pl_eingang.status()
    assert [u["art"] for u in st["uebersprungen"]] == ["doppelt"] and not st["uebersprungen"][0]["nachholbar"]


@pytest.mark.asyncio
async def test_unbekannter_typ_und_ladefehler(hass, paperless, webdav):
    kern = await einrichten(hass, paperless, webdav)
    paperless.direkt(330, "Outlook-Mail", original="Mail.msg", mime="application/vnd.ms-outlook")
    paperless.direkt(331, "Kaputt")
    paperless.laden_fehler.add(331)
    for _ in range(3):
        await blick(kern)
    assert doks(kern) == []
    gruende = {u["id"]: u for u in kern.pl_eingang.status()["uebersprungen"]}
    assert "Dateityp „.msg“" in gruende[330]["grund"] and not gruende[330]["nachholbar"]
    assert gruende[331]["art"] == "fehler" and "nicht abrufbar" in gruende[331]["grund"] and gruende[331]["nachholbar"]
    # wieder ladbar: „Doch übernehmen“
    paperless.laden_fehler.clear()
    antwort = await dienst(hass, "paperless_uebernehmen", paperless_id=331)
    await fertig(kern)
    assert antwort["ok"] and kern.daten["dokumente"][antwort["id"]]["paperless_id"] == 331
    assert 331 not in {u["id"] for u in kern.pl_eingang.status()["uebersprungen"]}


@pytest.mark.asyncio
async def test_tageslimit_und_doch_uebernehmen(hass, paperless, webdav, monkeypatch):
    from custom_components.pebs_assistent import paperless_eingang

    monkeypatch.setattr(paperless_eingang, "PAPERLESS_EINGANG_MAX_TAG", 2)
    kern = await einrichten(hass, paperless, webdav)
    for nr in (340, 341, 342):
        paperless.direkt(nr, f"Archiv {nr}", stunden_alt=2 - (nr - 340) * 0.1)
    await blick(kern)
    assert sorted(d["paperless_id"] for d in doks(kern)) == [340, 341]
    uebersprungen = kern.pl_eingang.status()["uebersprungen"]
    assert uebersprungen[0]["id"] == 342 and uebersprungen[0]["art"] == "tageslimit" and uebersprungen[0]["nachholbar"]
    antwort = await dienst(hass, "paperless_uebernehmen", paperless_id=342)
    await fertig(kern)
    assert antwort["ok"] and sorted(d["paperless_id"] for d in doks(kern)) == [340, 341, 342]
    # schon in der Liste: kein zweites Dokument
    antwort = await dienst(hass, "paperless_uebernehmen", paperless_id=342)
    assert antwort["ok"] and antwort["hinweis"] == "Steht schon in der Liste." and len(doks(kern)) == 3


@pytest.mark.asyncio
async def test_aus_und_wieder_an(hass, paperless, webdav):
    from custom_components.pebs_assistent.const import STANDARD

    kern = await einrichten(hass, paperless, webdav)

    def neu_laden():  # Home Assistant lädt den Eintrag nach geänderten Optionen neu
        kern.opt = {**STANDARD, **dict(kern.entry.options or {})}

    assert (await dienst(hass, "einstellungen", paperless_eingang=False))["geaendert"]
    assert hass.config_entries.aktualisiert[-1]["paperless_eingang"] is False
    neu_laden()
    assert not kern.ergebnis()["paperless_eingang"]["an"]
    paperless.direkt(350, "Kam im Aus an")
    await blick(kern)
    assert doks(kern) == [] and paperless.neu_aufrufe == []
    # wieder an: was schon in Paperless liegt, bleibt dort
    assert (await dienst(hass, "einstellungen", paperless_eingang=True))["geaendert"]
    neu_laden()
    await blick(kern)
    assert doks(kern) == []
    ha_attrappe.UHR.vor(minutes=5)
    paperless.direkt(351, "Kam danach", stunden_alt=0)
    await blick(kern)
    assert [d["paperless_id"] for d in doks(kern)] == [351]


@pytest.mark.asyncio
async def test_paperless_nicht_erreichbar(hass, paperless, webdav):
    kern = await einrichten(hass, paperless, webdav)
    paperless.nicht_erreichbar = True
    await blick(kern)
    st = kern.pl_eingang.status()
    assert "nicht erreichbar" in st["fehler"] and st["geprueft"]
    paperless.nicht_erreichbar = False
    paperless.direkt(360, "Danach")
    await blick(kern)
    assert kern.pl_eingang.status()["fehler"] == "" and [d["paperless_id"] for d in doks(kern)] == [360]


@pytest.mark.asyncio
async def test_unter_1_35_ausgewertete_werden_nachgetragen(hass, paperless, webdav):
    """1.35.0 führte direkt angekommene Dokumente als Duplikat und trug nichts in Paperless ein – wird nachgeholt."""
    kern = await einrichten(hass, paperless, webdav)
    paperless.direkt(370, "Versicherung Beispiel Nachtrag")
    await blick(kern)
    (d,) = doks(kern)
    assert (await dienst(hass, "auswertung_speichern", id=d["id"], auswertung=AUSWERTUNG))["ok"]
    # Stand wie unter 1.35.0: Duplikat, in Paperless nichts eingetragen
    d["duplikat"] = True
    d["schritte"]["paperless"]["duplikat"] = True
    d.pop("paperless_stand", None)
    paperless.geaendert.clear()
    paperless.notizen.clear()

    kern._direkte_umstellen()  # noqa: SLF001 – beim Laden nach dem Update
    assert not d["duplikat"] and d["paperless_nachtragen"] == 0
    # Paperless noch nicht geladen: kein Versuch verbraucht
    echt = kern._paperless  # noqa: SLF001
    kern._paperless = lambda: None  # noqa: SLF001
    await kern._paperless_nachtragen()  # noqa: SLF001
    assert d["paperless_nachtragen"] == 0 and paperless.geaendert == []
    kern._paperless = echt  # noqa: SLF001
    await kern._paperless_nachtragen()  # noqa: SLF001
    assert "paperless_nachtragen" not in d and d.get("paperless_stand")
    assert paperless.geaendert[-1][0] == 370 and paperless.notizen[-1][0] == 370
    # ein zweiter Takt trägt nicht noch einmal ein
    await kern._paperless_nachtragen()  # noqa: SLF001
    assert len(paperless.notizen) == 1


@pytest.mark.asyncio
async def test_noch_nicht_ausgewertet_braucht_kein_nachtragen(hass, paperless, webdav):
    kern = await einrichten(hass, paperless, webdav)
    paperless.direkt(380, "Wartet noch")
    await blick(kern)
    (d,) = doks(kern)
    d["duplikat"] = True  # wie unter 1.35.0, aber noch nicht ausgewertet
    kern._direkte_umstellen()  # noqa: SLF001
    assert not d["duplikat"] and "paperless_nachtragen" not in d
