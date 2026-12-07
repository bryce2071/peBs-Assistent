"""Ablauf mit Attrappen: hochladen → Drive → Paperless → Auswertung → Paperless-Daten, Aufgaben, Ablage, Sofort-Start."""

import base64
import io
import os

from PIL import Image
import pytest

import ha_attrappe
from conftest import AUSWERTUNG, ROUTINE, TOKEN, dienst, einrichten, fertig

PDF = b"%PDF-1.4\n% Testdokument\n"


def foto():
    ausgabe = io.BytesIO()
    Image.new("RGB", (600, 800), (240, 240, 240)).save(ausgabe, "JPEG")
    return ausgabe.getvalue()


async def hochladen(kern, name="Rechnung.pdf", inhalt=PDF, **kw):
    erg = await kern.async_hochladen(inhalt, name, von="Peter", **kw)
    await fertig(kern)
    return erg


def dok(kern, erg):
    return kern.daten["dokumente"][erg["id"]]


@pytest.mark.asyncio
async def test_einsortieren_aus_bleibt_im_import(hass, paperless, webdav):
    kern = await einrichten(hass, paperless, webdav)
    erg = await hochladen(kern)
    d = dok(kern, erg)
    assert d["status"] == "wartet" and d["paperless_id"] == 101 and not d["duplikat"]
    assert d["drive_pfad"] == "/home/Drive/HA Dokumentenimport/Rechnung.pdf"
    assert webdav.dateien[d["drive_pfad"]] == PDF
    assert d["lokal"] == "" and not os.path.exists(hass.config.path("pebs_assistent", "eingang", d["id"]))
    assert paperless.gesendet[0]["tags"] == [paperless.namen_daten["tags"]["HA-Import"]]
    assert ("tags", "HA-Import", False) in paperless.angelegt
    assert hass.states.get("sensor.pebs_assistent_in_arbeit").state == "1"

    offen = await dienst(hass, "offene_dokumente")
    assert offen["anzahl_offen"] == 1 and offen["einsortieren"] == "aus"
    assert "ablage" not in offen and webdav.baum_aufrufe == 0  # Ordner werden nicht angesehen
    eintrag = offen["dokumente"][0]
    assert "zahlbar bis 20.12.2026" in eintrag["text"] and eintrag["paperless_jetzt"]["korrespondent"] == \
        "Stadtwerke Musterstadt"
    assert offen["haushalt"] == ["Gast", "Peter"]
    assert "HA-Import" not in offen["paperless"]["tags"]

    antwort = await dienst(hass, "auswertung_speichern", id=d["id"], auswertung=AUSWERTUNG)
    assert antwort["ok"], antwort
    assert "Einsortieren ist aus" in antwort["ablage"]["hinweis"]
    assert "Gibtsnicht" in antwort["paperless"]["hinweis"]
    assert d["status"] == "ausgewertet" and d["drive_pfad"].startswith("/home/Drive/HA Dokumentenimport/")
    assert d["ablage"] == {}  # kein Vorschlag, solange Einsortieren aus ist
    nr, werte = paperless.geaendert[-1]
    assert nr == 101 and werte["title"] == "Stromrechnung Dezember 2026"
    assert werte["correspondent"] == 3 and werte["document_type"] == 5
    erledigen = paperless.namen_daten["tags"]["Zu erledigen"]
    assert set(werte["tags"]) == {paperless.namen_daten["tags"]["HA-Import"], 7, erledigen}
    assert paperless.daten_gesetzt == [(101, "2026-12-01")]
    assert "Zu tun:" in paperless.notizen[0][1] and "DE89" not in paperless.notizen[0][1]
    assert hass.states.get("sensor.pebs_assistent_zu_tun").state == "2"
    assert hass.states.get("sensor.pebs_assistent_in_arbeit").state == "0"

    # Aufgaben abhaken – der Tag „Zu erledigen“ geht erst, wenn alles erledigt ist
    liste = hass.entitaeten["todo.pebs_assistent_zu_tun"]
    assert [i.summary for i in liste.todo_items][0].startswith("123,45")
    a1, a2 = d["aufgaben"]
    await dienst(hass, "aufgabe", id=d["id"], aufgabe=a1["id"], erledigt=True)
    await hass.spaeter_ausloesen()
    assert erledigen in paperless.dokumente[101]["tags"]
    item = next(i for i in liste.todo_items if i.uid.endswith(a2["id"]))
    item.status = ha_attrappe.TodoItemStatus.COMPLETED
    await liste.async_update_todo_item(item)
    await hass.spaeter_ausloesen()
    assert erledigen not in paperless.dokumente[101]["tags"]
    assert hass.states.get("sensor.pebs_assistent_zu_tun").state == "0"


@pytest.mark.asyncio
async def test_einsortieren_automatisch(hass, paperless, webdav):
    kern = await einrichten(hass, paperless, webdav, {"einsortieren": "automatisch"})
    erg = await hochladen(kern, "scan.pdf")
    offen = await dienst(hass, "offene_dokumente")
    assert offen["ablage"]["ordner"] == ["Haus", "Versicherungen", "Versicherungen/Auto"]
    assert offen["ablage"]["import_ordner"] == "HA Dokumentenimport"
    antwort = await dienst(hass, "auswertung_speichern", id=erg["id"], auswertung=AUSWERTUNG)
    assert antwort["ablage"]["ok"], antwort
    d = dok(kern, erg)
    ziel = "/home/Drive/Haus/Strom/2026-12-01 Stadtwerke Musterstadt – Stromrechnung.pdf"
    assert d["drive_pfad"] == ziel and ziel in webdav.dateien and d["status"] == "abgelegt"
    assert d["ablage"]["neue_ordner"] == ["Haus/Strom"]

    # Ordner, den es nicht gibt, ohne „neu“: nichts verschieben, Hinweis
    erg2 = await hochladen(kern, "zwei.pdf")
    falsch = {**AUSWERTUNG, "ablage": {"ordner": "Gibt/Es/Nicht", "neu": False, "dateiname": "x"}}
    antwort = await dienst(hass, "auswertung_speichern", id=erg2["id"], auswertung=falsch)
    assert not antwort["ablage"]["ok"] and "gibt es nicht" in antwort["ablage"]["fehler"]
    d2 = dok(kern, erg2)
    assert d2["status"] == "ausgewertet" and d2["drive_pfad"].startswith("/home/Drive/HA Dokumentenimport/")
    # von Hand ablegen (Knopf in der Karte) – auch in einen neuen Ordner
    antwort = await dienst(hass, "ablegen", id=erg2["id"], ordner="Haus")
    assert antwort["ok"] and dok(kern, erg2)["drive_pfad"].startswith("/home/Drive/Haus/x")


@pytest.mark.asyncio
async def test_duplikat_wird_ausgewertet_aber_nicht_geaendert(hass, paperless, webdav):
    paperless.modus = "duplikat"
    kern = await einrichten(hass, paperless, webdav)
    erg = await hochladen(kern)
    d = dok(kern, erg)
    assert d["status"] == "wartet" and d["duplikat"] and d["paperless_id"] == 42
    antwort = await dienst(hass, "auswertung_speichern", id=erg["id"], auswertung=AUSWERTUNG)
    assert "War schon in Paperless (#42)" in antwort["paperless"]["hinweis"]
    assert paperless.geaendert == [] and paperless.notizen == []
    antwort = await dienst(hass, "entfernen", id=erg["id"], paperless_loeschen=True)
    assert antwort["ok"] and paperless.geloescht == [] and "nicht gelöscht" in antwort["hinweise"][0]


@pytest.mark.asyncio
async def test_paperless_fehler_und_wiederholen(hass, paperless, webdav):
    paperless.modus = "fehler"
    kern = await einrichten(hass, paperless, webdav)
    erg = await hochladen(kern)
    d = dok(kern, erg)
    assert d["status"] == "fehler" and "Kaputte Datei" in d["fehler"]
    assert d["lokal"] and os.path.exists(d["lokal"])  # bleibt für den nächsten Versuch
    paperless.modus = "ok"
    assert (await dienst(hass, "wiederholen", id=erg["id"]))["ok"]
    await fertig(kern)
    assert d["status"] == "wartet" and d["fehler"] == "" and len(paperless.gesendet) == 2


@pytest.mark.asyncio
async def test_paperless_haengt(hass, paperless, webdav):
    """Steht eine Datei über 12 Stunden in der Warteschlange, ist etwas faul."""
    paperless.modus = "haengt"
    kern = await einrichten(hass, paperless, webdav)
    erg = await hochladen(kern)
    d = dok(kern, erg)
    assert d["status"] == "fehler" and "12 Stunden" in d["fehler"]
    assert d["schritte"]["paperless"]["abgelaufen_bei"] == "wartet"


@pytest.mark.asyncio
async def test_paperless_warteschlange_ist_kein_fehler(hass, paperless, webdav):
    """Paperless liest die Dateien nacheinander: über eine Stunde in der Warteschlange ist normal (bis 1.1.4 ein
    Fehler nach 45 Minuten). Paperless 3 meldet die Kennung in related_document_ids."""
    paperless.modus = "schlange"
    paperless.uhr_schritt_min = 20
    kern = await einrichten(hass, paperless, webdav)
    erg = await hochladen(kern)
    d = dok(kern, erg)
    s = d["schritte"]["paperless"]
    assert d["status"] == "wartet" and d["fehler"] == "" and d["paperless_id"] == 101 and d["seiten"] == 2
    assert s["gefunden_ueber"] == "verarbeitung" and s["stand"] == "fertig" and s["begonnen"]


@pytest.mark.asyncio
async def test_paperless_liest_zu_lange_und_geht_von_selbst_weiter(hass, paperless, webdav):
    paperless.modus = "liest_ewig"
    paperless.uhr_schritt_min = 10
    kern = await einrichten(hass, paperless, webdav)
    erg = await hochladen(kern)
    d = dok(kern, erg)
    s = d["schritte"]["paperless"]
    assert d["status"] == "fehler" and "2 Stunden" in d["fehler"] and s["abgelaufen_bei"] == "liest"
    # liest immer noch: nicht wieder aufnehmen
    ha_attrappe.UHR.vor(minutes=20)
    await kern._takt()  # noqa: SLF001
    await fertig(kern)
    assert d["status"] == "fehler" and s["nachgefragt"]
    # zu früh: nicht schon wieder nachfragen
    paperless.aufgaben[s["kennung"]] = [{"task_id": s["kennung"], "status": "SUCCESS", "related_document": "150"}]
    paperless.dokumente[150] = {"id": 150, "title": "Brief", "content": paperless.text, "tags": []}
    await kern._takt()  # noqa: SLF001
    await fertig(kern)
    assert d["status"] == "fehler"
    # später: Paperless ist fertig – es geht von selbst weiter
    ha_attrappe.UHR.vor(minutes=20)
    await kern._takt()  # noqa: SLF001
    await fertig(kern)
    assert d["status"] == "wartet" and d["paperless_id"] == 150 and d["fehler"] == ""
    assert "abgelaufen" not in s and "nachgefragt" not in s


@pytest.mark.asyncio
async def test_zeitueberschreitung_aus_1_1_4_wird_wieder_aufgenommen(hass, paperless, webdav):
    paperless.modus = "haengt"
    kern = await einrichten(hass, paperless, webdav)
    erg = await hochladen(kern)
    d = dok(kern, erg)
    s = d["schritte"]["paperless"]
    for schluessel in ("abgelaufen", "abgelaufen_bei", "stand", "gesehen", "begonnen"):  # Stand wie nach 1.1.4
        s.pop(schluessel, None)
    d["fehler"] = ("Paperless hat die Datei nach 45 Minuten noch nicht verarbeitet – läuft Paperless? „Erneut "
                   "versuchen“ fragt noch einmal nach.")
    kern._alte_zeitueberschreitungen()  # noqa: SLF001 – passiert beim Laden
    assert s["abgelaufen"] == s["gesendet"]
    paperless.modus = "ok"
    paperless.dokumente[160] = {"id": 160, "title": "Brief", "content": paperless.text, "tags": []}
    paperless.aufgaben[s["kennung"]] = [{"task_id": s["kennung"], "status": "pending"},
                                        {"task_id": s["kennung"], "status": "success", "related_document_ids": [160]}]
    await kern._takt()  # noqa: SLF001
    await fertig(kern)
    assert d["status"] == "wartet" and d["paperless_id"] == 160 and d["fehler"] == ""


@pytest.mark.asyncio
async def test_anzeige_warteschlange(hass, paperless, webdav):
    kern = await einrichten(hass, paperless, webdav)
    ergs = [await hochladen(kern, f"{n}.pdf", inhalt=PDF + n.encode()) for n in ("eins", "zwei", "drei")]
    for nr, (erg, stand) in enumerate(zip(ergs, ("liest", "wartet", "wartet"), strict=True)):
        d = dok(kern, erg)
        d["status"] = "paperless"
        d["schritte"]["paperless"].update(ok=False, stand=stand, gesendet=f"2026-12-07T12:0{nr}:00+01:00")
    anzeige = {d["id"]: d for d in kern.ergebnis()["dokumente"]}
    assert anzeige[ergs[0]["id"]]["status_text"] == "Paperless liest den Text"
    assert anzeige[ergs[1]["id"]]["status_text"] == "Wartet in Paperless (1 davor)"
    assert anzeige[ergs[2]["id"]]["status_text"] == "Wartet in Paperless (2 davor)"
    assert anzeige[ergs[2]["id"]]["paperless_stand"] == "wartet" and anzeige[ergs[0]["id"]]["paperless_stand"] == "liest"
    assert kern.zaehler()["bei_paperless"] == 3
    kern._speichern()  # noqa: SLF001 – meldet die Änderung an Sensoren und Karte
    assert hass.states.get("sensor.pebs_assistent_in_arbeit").attributes["bei_paperless"] == 3


@pytest.mark.asyncio
async def test_drive_fehler_wird_nachgeholt(hass, paperless, webdav):
    webdav.kaputt = True
    kern = await einrichten(hass, paperless, webdav)
    erg = await hochladen(kern)
    d = dok(kern, erg)
    assert d["status"] == "wartet" and d["warnung"].startswith("Synology Drive") and os.path.exists(d["lokal"])
    webdav.kaputt = False
    ha_attrappe.UHR.vor(minutes=10)
    await kern._takt()  # noqa: SLF001
    await fertig(kern)
    assert d["warnung"] == "" and d["drive_pfad"] in webdav.dateien and d["lokal"] == ""


@pytest.mark.asyncio
async def test_stapel_wird_ein_pdf(hass, paperless, webdav):
    kern = await einrichten(hass, paperless, webdav)
    stapel = "abcdef1234567890"
    erg = await kern.async_hochladen(foto(), "seite1.jpg", stapel=stapel, nr=1, anzahl=3, titel="Brief Finanzamt")
    assert erg == {"ok": True, "fertig": False, "fehlen": 2}
    await kern.async_hochladen(foto(), "seite3.jpg", stapel=stapel, nr=3, anzahl=3, titel="Brief Finanzamt")
    erg = await kern.async_hochladen(foto(), "seite2.jpg", stapel=stapel, nr=2, anzahl=3, titel="Brief Finanzamt")
    await fertig(kern)
    assert erg["fertig"] and erg["seiten"] == 3
    d = dok(kern, erg)
    assert d["name"] == "Brief Finanzamt.pdf" and paperless.gesendet[0]["mime"] == "application/pdf"
    assert paperless.gesendet[0]["daten"].startswith(b"%PDF") and paperless.gesendet[0]["titel"] == "Brief Finanzamt"
    assert not os.path.exists(hass.config.path("pebs_assistent", "eingang", f"stapel-{stapel}"))
    # Typen und Größen
    assert not (await kern.async_hochladen(b"x", "virus.exe"))["ok"]
    assert not (await kern.async_hochladen(b"", "leer.pdf"))["ok"]


@pytest.mark.asyncio
async def test_sofort_start(hass, paperless, webdav):
    kern = await einrichten(hass, paperless, webdav)
    schluessel = await dienst(hass, "schluessel_vorbereiten")
    block = base64.b64decode(schluessel["schluessel"])
    wert = base64.b64encode(bytes(a ^ b for a, b in zip(TOKEN.encode(), block, strict=False))).decode()
    antwort = await dienst(hass, "schluessel_setzen", id=schluessel["id"], wert=wert, adresse=ROUTINE)
    assert antwort["ok"] and antwort["sofort"]["aktiv"] and "token" not in str(antwort["sofort"]).lower().replace(
        '"token": true', "").replace("'token': true", "").replace("token_seit", "")
    assert os.stat(hass.config.path("pebs_assistent", "sofort.json")).st_mode & 0o777 == 0o600

    erg = await hochladen(kern)
    assert await hass.spaeter_ausloesen() >= 1
    aufruf = ha_attrappe.SITZUNG.aufrufe[-1]
    assert aufruf["url"].endswith(f"{ROUTINE}/fire") and aufruf["headers"]["Authorization"] == f"Bearer {TOKEN}"
    assert erg["id"] in aufruf["data"] and dok(kern, erg)["starts"] == 1

    # zweites Dokument, solange der Lauf nicht gemeldet hat: nachstarten statt doppelt starten
    await hochladen(kern, "zwei.pdf")
    await hass.spaeter_ausloesen()
    assert len(ha_attrappe.SITZUNG.aufrufe) == 1 and kern.daten["sofort"]["nachstarten"]
    await dienst(hass, "lauf", text="1 Dokument ausgewertet", anzahl=1, sofort=True)
    await hass.spaeter_ausloesen()
    assert len(ha_attrappe.SITZUNG.aufrufe) == 2

    # abgelehnter Token
    ha_attrappe.SITZUNG.antworten.append((401, '{"error": {"message": "invalid"}}'))
    await dienst(hass, "lauf", text="x")
    await hass.spaeter_ausloesen()
    assert "abgelehnt" in kern.sofort_status()["fehler"]
    assert TOKEN not in str(kern.ergebnis())


@pytest.mark.asyncio
async def test_rechte_nur_admins(hass, paperless, webdav):
    await einrichten(hass, paperless, webdav)
    with pytest.raises(ha_attrappe.Unauthorized):
        await dienst(hass, "offene_dokumente", user_id="kind")
    assert (await dienst(hass, "offene_dokumente", user_id="admin"))["anzahl_offen"] == 0


@pytest.mark.asyncio
async def test_neu_auswerten_behaelt_erledigte_aufgaben(hass, paperless, webdav):
    kern = await einrichten(hass, paperless, webdav)
    erg = await hochladen(kern)
    await dienst(hass, "auswertung_speichern", id=erg["id"], auswertung=AUSWERTUNG)
    d = dok(kern, erg)
    await dienst(hass, "aufgabe", id=erg["id"], aufgabe=d["aufgaben"][0]["id"], erledigt=True)
    assert (await dienst(hass, "neu_auswerten", id=erg["id"]))["ok"]
    assert d["status"] == "wartet" and kern.ergebnis()["dokumente"][0]["status_text"] == "Wird neu ausgewertet"
    offen = await dienst(hass, "offene_dokumente")
    assert offen["dokumente"][0]["neu_auswerten"] and offen["dokumente"][0]["bisher"]["titel"]
    await dienst(hass, "auswertung_speichern", id=erg["id"], auswertung=AUSWERTUNG)
    assert d["aufgaben"][0]["erledigt"] and not d["aufgaben"][1]["erledigt"] and d["status"] == "ausgewertet"
    assert len(paperless.notizen) == 2


@pytest.mark.asyncio
async def test_entfernen_einstellungen_pruefen_karte(hass, paperless, webdav):
    kern = await einrichten(hass, paperless, webdav)
    erg = await hochladen(kern)
    karte = kern.ergebnis()
    eintrag = karte["dokumente"][0]
    assert "lokal" not in eintrag and "schritte" not in eintrag
    assert eintrag["paperless_url"] == "http://paperless.test:8000/documents/101/details"
    assert eintrag["im_import"] and karte["einstellungen"]["einsortieren"] == "aus"
    assert karte["zaehler"]["wartet"] == 1

    pruefung = await dienst(hass, "verbindung_pruefen")
    assert pruefung["ok"] and pruefung["webdav"]["ablage_wurzel"] and webdav.baum_aufrufe == 0

    assert (await dienst(hass, "einstellungen", einsortieren="vorschlag"))["geaendert"]
    assert hass.config_entries.aktualisiert[-1]["einsortieren"] == "vorschlag"

    pfad = dok(kern, erg)["drive_pfad"]
    antwort = await dienst(hass, "entfernen", id=erg["id"], paperless_loeschen=True, drive_loeschen=True)
    assert antwort["ok"] and paperless.geloescht == [101] and pfad not in webdav.dateien
    assert kern.daten["dokumente"] == {}


@pytest.mark.asyncio
async def test_hochladen_ueber_http(hass, paperless, webdav):
    kern = await einrichten(hass, paperless, webdav)
    ansicht = next(a for a in hass.http.ansichten if a.url.endswith("/hochladen"))

    class Datei:
        filename = "Brief.pdf"
        file = io.BytesIO(PDF)

    class Anfrage(dict):
        async def post(self):
            return {"datei": Datei(), "titel": "Brief der Bank"}

    antwort = await ansicht.post(Anfrage(hass_user=ha_attrappe.Benutzer("Peter", True)))
    await fertig(kern)
    assert antwort["status"] == 200 and antwort["json"]["ok"]
    d = kern.daten["dokumente"][antwort["json"]["id"]]
    assert d["von"] == "Peter" and d["titel_eingabe"] == "Brief der Bank" and d["status"] == "wartet"
    verboten = await ansicht.post(Anfrage(hass_user=ha_attrappe.Benutzer("Kind", False)))
    assert verboten["status"] == 403


@pytest.mark.asyncio
async def test_datei_importieren(hass, paperless, webdav):
    kern = await einrichten(hass, paperless, webdav, {"nur_admins": False})
    os.makedirs(hass.config.path("scans"), exist_ok=True)
    quelle = hass.config.path("scans", "Brief.txt")
    with open(quelle, "w", encoding="utf-8") as datei:
        datei.write("Testbrief")
    with pytest.raises(ha_attrappe.Unauthorized):  # auch ohne „nur Administratoren“ nur für Admins
        await dienst(hass, "datei_importieren", user_id="kind", pfad="scans/Brief.txt")
    assert not (await dienst(hass, "datei_importieren", pfad="/etc/passwd"))["ok"]
    assert not (await dienst(hass, "datei_importieren", pfad="secrets.yaml"))["ok"]
    assert not (await dienst(hass, "datei_importieren", pfad="scans/../../x.pdf"))["ok"]
    erg = await dienst(hass, "datei_importieren", user_id="admin", pfad="scans/Brief.txt", titel="Test", loeschen=True)
    await fertig(kern)
    assert erg["ok"] and erg["geloescht"] and not os.path.exists(quelle)
    d = kern.daten["dokumente"][erg["id"]]
    assert d["status"] == "wartet" and d["mime"] == "text/plain" and d["von"] == "Dienst"


@pytest.mark.asyncio
async def test_erfolg_ohne_kennung_findet_dokument_ueber_pruefsumme(hass, paperless, webdav):
    paperless.modus = "ohne_kennung"
    kern = await einrichten(hass, paperless, webdav)
    erg = await hochladen(kern)
    d = dok(kern, erg)
    assert d["status"] == "wartet" and d["paperless_id"] == 101 and not d["duplikat"]
    assert d["schritte"]["paperless"]["antwort"]["status"] == "SUCCESS"


@pytest.mark.asyncio
async def test_wiederholen_findet_schon_angekommenes_dokument(hass, paperless, webdav):
    kern = await einrichten(hass, paperless, webdav)
    erg = await hochladen(kern)
    d = dok(kern, erg)
    # Zustand wie nach einem Fehler der Version 1.1.0: angekommen, aber ohne Kennung aufgegeben, keine Prüfsumme
    d["schritte"]["paperless"] = {"kennung": "task-1", "aufgegeben": True}
    d.update(status="fehler", paperless_id=None, lokal=kern._eingang(d["id"], d["name"]))  # noqa: SLF001
    import os as _os
    _os.makedirs(_os.path.dirname(d["lokal"]), exist_ok=True)
    with open(d["lokal"], "wb") as datei:
        datei.write(PDF)
    paperless.dokumente[101]["md5"] = __import__("hashlib").md5(PDF).hexdigest()
    assert (await dienst(hass, "wiederholen", id=erg["id"]))["ok"]
    await fertig(kern)
    assert d["status"] == "wartet" and d["paperless_id"] == 101 and len(paperless.gesendet) == 1
    assert d["lokal"] == ""


@pytest.mark.asyncio
async def test_suche_ueber_titel_und_diagnose(hass, paperless, webdav):
    paperless.modus = "ohne_kennung"
    kern = await einrichten(hass, paperless, webdav)
    alt_suche = paperless.suche_pruefsumme

    async def keine(*werte):
        return None

    paperless.suche_pruefsumme = keine
    paperless.text = "x"
    paperless.titelsuche = True  # Dokument ist da, aber nur über den Titel zu finden
    erg = await kern.async_hochladen(PDF, "a.pdf", titel="Brief", von="P")
    await fertig(kern)
    d = dok(kern, erg)
    assert d["paperless_id"] == 101 and d["schritte"]["paperless"]["gefunden_ueber"] == "name"
    paperless.suche_pruefsumme = alt_suche
    from custom_components.pebs_assistent import diagnostics
    diag = await diagnostics.async_get_config_entry_diagnostics(hass, kern.entry)
    assert diag["dokumente"][0]["schritte"]["paperless"]["antwort"]["status"] == "SUCCESS"
    assert "text" not in str(diag["dokumente"][0]).lower().replace("text/plain", "")


@pytest.mark.asyncio
async def test_schon_in_paperless_wird_nicht_doppelt_gesendet(hass, paperless, webdav):
    """Paperless 3 nimmt Duplikate an – die Integration prüft vorher selbst über die Prüfsumme."""
    kern = await einrichten(hass, paperless, webdav)
    import hashlib as _h
    paperless.dokumente[77] = {"id": 77, "title": "Alt", "content": paperless.text, "tags": [7],
                               "md5": _h.sha256(PDF).hexdigest()}
    erg = await hochladen(kern)
    d = dok(kern, erg)
    assert d["paperless_id"] == 77 and d["duplikat"] and d["status"] == "wartet" and paperless.gesendet == []
    assert d["schritte"]["paperless"]["gefunden_ueber"] == "pruefsumme"
    assert d["drive_pfad"] in webdav.dateien  # in Drive trotzdem abgelegt
