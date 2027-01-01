"""Ablauf mit Attrappen: hochladen → Drive → Paperless → Auswertung → Paperless-Daten, Aufgaben, Ablage, Sofort-Start."""

import asyncio
import base64
import copy
import io
import os
from pathlib import Path
import threading

from PIL import Image
import pytest

import ha_attrappe
from custom_components.pebs_assistent import kern as kern_modul
from conftest import AUSWERTUNG, ROUTINE, TOKEN, dienst, einrichten, fertig

PDF = b"%PDF-1.4\n% Testdokument\n"


def foto():
    ausgabe = io.BytesIO()
    Image.new("RGB", (600, 800), (240, 240, 240)).save(ausgabe, "JPEG")
    return ausgabe.getvalue()


async def hochladen(kern, name="Rechnung.pdf", inhalt=PDF, **kw):
    erg = await kern.async_hochladen(inhalt, name, von="Pia", **kw)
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
    werte = hass.states.get("sensor.pebs_assistent_in_arbeit").attributes
    assert werte["dokumente_offen"] == 1 and werte["mails_neu"] == 0  # für peBs Menü-Zahlen

    offen = await dienst(hass, "offene_dokumente")
    assert offen["anzahl_offen"] == 1 and offen["einsortieren"] == "aus"
    assert "ablage" not in offen and webdav.baum_aufrufe == 0  # Ordner werden nicht angesehen
    # Regeln für vorher → nachher kommen mit (alter Betrag: erst Paperless, dann Kontoauszüge)
    assert "paperless_suchen" in offen["vergleich_anleitung"] and "kontoauszug_suchen" in offen["vergleich_anleitung"]
    eintrag = offen["dokumente"][0]
    assert "zahlbar bis 20.12.2026" in eintrag["text"] and eintrag["paperless_jetzt"]["korrespondent"] == \
        "Stadtwerke Musterstadt"
    assert offen["haushalt"] == ["Gast", "Pia"]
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

    antwort = await ansicht.post(Anfrage(hass_user=ha_attrappe.Benutzer("Pia", True)))
    await fertig(kern)
    assert antwort["status"] == 200 and antwort["json"]["ok"]
    d = kern.daten["dokumente"][antwort["json"]["id"]]
    assert d["von"] == "Pia" and d["titel_eingabe"] == "Brief der Bank" and d["status"] == "wartet"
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


# ---------------------------------------------------------------- Rückfragen an Claude, Aufgaben-Zustände


async def ausgewertet(hass, kern, name="Rechnung.pdf", auswertung=None, inhalt=None):
    """Dokument hochladen und auswerten lassen; liefert das gespeicherte Dokument."""
    erg = await hochladen(kern, name, inhalt=inhalt or PDF + name.encode())
    antwort = await dienst(hass, "auswertung_speichern", id=erg["id"], auswertung=auswertung or AUSWERTUNG)
    assert antwort["ok"], antwort
    return dok(kern, erg)


async def token_setzen(hass):
    schluessel = await dienst(hass, "schluessel_vorbereiten")
    block = base64.b64decode(schluessel["schluessel"])
    wert = base64.b64encode(bytes(a ^ b for a, b in zip(TOKEN.encode(), block, strict=False))).decode()
    assert (await dienst(hass, "schluessel_setzen", id=schluessel["id"], wert=wert, adresse=ROUTINE))["ok"]


@pytest.mark.asyncio
async def test_rueckfrage_sofort_mit_antwort_und_vorschlag(hass, paperless, webdav):
    kern = await einrichten(hass, paperless, webdav)
    d = await ausgewertet(hass, kern)
    await token_setzen(hass)
    await hass.spaeter_ausloesen()
    ha_attrappe.SITZUNG.aufrufe.clear()
    await dienst(hass, "lauf", text="fertig")  # der Lauf für das Dokument ist gemeldet

    antwort = await dienst(hass, "auftrag", id=d["id"], text="Such in den Kontoauszügen, ob das bezahlt ist.",
                           wann="sofort")
    assert antwort["ok"] and "gleich" in antwort["hinweis"]
    kennung = antwort["auftrag"]
    assert await hass.spaeter_ausloesen() >= 1
    assert f"assistent-auftraege ids={kennung}" in ha_attrappe.SITZUNG.aufrufe[-1]["data"]

    offen = await dienst(hass, "offene_dokumente")
    assert offen["anzahl_offen"] == 0 and offen["auftraege_offen"] == 1
    fragen = await dienst(hass, "offene_auftraege")
    assert fragen["anzahl_offen"] == 1 and fragen["paperless"]["dokumenttypen"] == ["Bescheid", "Rechnung"]
    assert "paperless_suchen" in fragen["vergleich_anleitung"]  # Vergleich in der Antwort wie 2n
    eintrag = fragen["auftraege"][0]
    assert eintrag["auftrag"] == kennung and "zahlbar bis 20.12.2026" in eintrag["dokument"]["text"]
    aufgaben = eintrag["dokument"]["aufgaben"]
    assert aufgaben[0]["status"] == "offen" and aufgaben[0]["text"].startswith("123,45")
    assert d["auftraege"][0]["status"] == "laeuft"
    assert (await dienst(hass, "offene_auftraege"))["anzahl_offen"] == 0  # in Arbeit

    falsch = await dienst(hass, "auftrag_speichern", auftrag=kennung, antwort="x",
                          vorschlaege=[{"aufgabe": "gibtsnicht", "status": "erledigt"}])
    assert not falsch["ok"] and "unbekannte Aufgabe" in falsch["fehler"]
    gut = await dienst(hass, "auftrag_speichern", auftrag=kennung,
                       antwort="Bezahlt am 28.09.2026 (Konto DE89 3704 0044 0532 0130 00).",
                       vorschlaege=[{"aufgabe": aufgaben[0]["id"], "status": "erledigt",
                                     "notiz": "Zahlung am 28.09.2026 gefunden"}],
                       quellen=[{"paperless_id": 512, "titel": "Kontoauszug September 2026"}])
    assert gut["ok"], gut
    a = d["auftraege"][0]
    assert a["status"] == "beantwortet" and "[IBAN]" in a["antwort"] and "DE89" not in a["antwort"]
    assert kern.zaehler()["antworten_neu"] == 1 and kern.zaehler()["rueckfragen"] == 0

    assert (await dienst(hass, "auftrag", auftrag=kennung, aktion="uebernehmen", vorschlag=0))["ok"]
    erste = d["aufgaben"][0]
    assert erste["erledigt"] and erste["status"] == "erledigt" and erste["notiz"] == "Zahlung am 28.09.2026 gefunden"
    assert a["vorschlaege"][0]["uebernommen"] and a["gelesen"]
    assert kern.zaehler()["antworten_neu"] == 0
    assert (await dienst(hass, "auftrag", auftrag=kennung, aktion="entfernen"))["ok"] and d["auftraege"] == []


@pytest.mark.asyncio
async def test_rueckfrage_zeitpunkte_ohne_token(hass, paperless, webdav):
    kern = await einrichten(hass, paperless, webdav)
    d = await ausgewertet(hass, kern)  # Uhr: 07.12.2026 12:00
    vorbei = await dienst(hass, "auftrag", id=d["id"], text="Frage", wann="mittag")
    assert not vorbei["ok"] and "vorbei" in vorbei["fehler"]
    abend = await dienst(hass, "auftrag", id=d["id"], text="Am Abend prüfen", wann="abend")
    assert abend["ok"] and "Ohne Token" in abend["hinweis"] and "frühestens heute 18:00" in abend["hinweis"]
    lauf = await dienst(hass, "auftrag", id=d["id"], text="Mit dem Lauf", wann="lauf")
    assert lauf["ok"] and "nächsten geplanten Lauf (heute 19:33)" in lauf["hinweis"]
    assert not (await dienst(hass, "auftrag", id=d["id"], text="", wann="sofort"))["ok"]
    assert not (await dienst(hass, "auftrag", id=d["id"], text="x", wann="stunden", stunden=99))["ok"]
    assert kern.ergebnis()["einstellungen"]["naechster_lauf"].startswith("2026-12-07T19:33")

    fragen = await dienst(hass, "offene_auftraege")
    assert [x["frage"] for x in fragen["auftraege"]] == ["Mit dem Lauf"]  # der Abend ist noch nicht dran
    ha_attrappe.UHR.vor(hours=6, minutes=1)
    fragen = await dienst(hass, "offene_auftraege")
    assert [x["frage"] for x in fragen["auftraege"]] == ["Am Abend prüfen"]
    assert ha_attrappe.SITZUNG.aufrufe == []  # ohne Token wird nichts gestartet

    # nicht beantwortet: nach einer Stunde wieder fällig, nach drei Versuchen gescheitert
    a = next(x for x in d["auftraege"] if x["text"] == "Am Abend prüfen")
    for _ in range(2):
        ha_attrappe.UHR.vor(minutes=61)
        await kern._takt()  # noqa: SLF001
        assert a["status"] == "faellig"
        await dienst(hass, "offene_auftraege")
    ha_attrappe.UHR.vor(minutes=61)
    await kern._takt()  # noqa: SLF001
    assert a["status"] == "fehler" and a["versuche"] == 3


@pytest.mark.asyncio
async def test_rueckfrage_zur_geplanten_zeit_mit_token(hass, paperless, webdav):
    kern = await einrichten(hass, paperless, webdav)
    d = await ausgewertet(hass, kern)
    await token_setzen(hass)
    await hass.spaeter_ausloesen()
    await dienst(hass, "lauf", text="fertig")
    await hass.spaeter_ausloesen()
    ha_attrappe.SITZUNG.aufrufe.clear()
    assert (await dienst(hass, "auftrag", id=d["id"], text="In zwei Stunden", wann="stunden", stunden=2))["ok"]
    await kern._takt()  # noqa: SLF001
    await hass.spaeter_ausloesen()
    assert ha_attrappe.SITZUNG.aufrufe == []  # noch nicht dran
    ha_attrappe.UHR.vor(hours=2, minutes=1)
    await kern._takt()  # noqa: SLF001
    await hass.spaeter_ausloesen()
    assert "assistent-auftraege" in ha_attrappe.SITZUNG.aufrufe[-1]["data"]


@pytest.mark.asyncio
async def test_aufgaben_zustaende(hass, paperless, webdav):
    kern = await einrichten(hass, paperless, webdav)
    d = await ausgewertet(hass, kern)
    a1 = d["aufgaben"][0]
    erg = await dienst(hass, "aufgabe", id=d["id"], aufgabe=a1["id"], status="zu klären", notiz="Bei der Bank fragen")
    assert erg["ok"] and erg["status"] == "zu_klaeren" and a1["notiz"] == "Bei der Bank fragen"
    assert not (await dienst(hass, "aufgabe", id=d["id"], aufgabe=a1["id"], status="vielleicht"))["ok"]
    liste = hass.entitaeten["todo.pebs_assistent_zu_tun"]
    item = next(i for i in liste.todo_items if i.uid.endswith(a1["id"]))
    assert "zu klären" in item.description and "Bei der Bank fragen" in item.description
    item.summary = "Umbenannt"
    await liste.async_update_todo_item(item)  # Umbenennen in der To-do-Liste lässt den Zustand stehen
    assert a1["status"] == "zu_klaeren" and not a1["erledigt"] and a1["text"] == "Umbenannt"
    await dienst(hass, "aufgabe", id=d["id"], aufgabe=a1["id"], erledigt=True)
    assert a1["status"] == "erledigt" and a1["erledigt"]
    await dienst(hass, "aufgabe", id=d["id"], aufgabe=a1["id"], erledigt=False)
    assert a1["status"] == "offen" and not a1["erledigt"]
    # Neu auswerten behält Zustand und Notiz
    await dienst(hass, "aufgabe", id=d["id"], aufgabe=d["aufgaben"][1]["id"], status="wartet", notiz="Antwort fehlt")
    await dienst(hass, "neu_auswerten", id=d["id"])
    await dienst(hass, "auswertung_speichern", id=d["id"], auswertung=AUSWERTUNG)
    zweite = d["aufgaben"][1]
    assert zweite["status"] == "wartet" and zweite["notiz"] == "Antwort fehlt"


@pytest.mark.asyncio
async def test_aufgaben_ohne_tun_abschliessen(hass, paperless, webdav):
    """Ab 1.59.0: hat sich erledigt, nein – mache ich nicht, ignoriert – abgeschlossen wie erledigt (aus „Zu tun“,
    in der To-do-Liste abgehakt), aber mit eigenem Zustand: bleibt beim Umbenennen und neu Auswerten."""
    kern = await einrichten(hass, paperless, webdav)
    d = await ausgewertet(hass, kern)
    a1, a2 = d["aufgaben"]
    erg = await dienst(hass, "aufgabe", id=d["id"], aufgabe=a2["id"], status="ignorieren")
    assert erg["ok"] and erg["status"] == "ignoriert" and a2["status"] == "ignoriert" and a2["erledigt"]
    assert erg["handlung"] == "muss" and hass.states.get("sensor.pebs_assistent_zu_tun").state == "1"
    zeit = a2["erledigt"]
    liste = hass.entitaeten["todo.pebs_assistent_zu_tun"]
    item = next(i for i in liste.todo_items if i.uid.endswith(a2["id"]))
    assert item.status == ha_attrappe.TodoItemStatus.COMPLETED and "ignoriert" in item.description
    item.summary = "Zählerstand irgendwann melden"
    await liste.async_update_todo_item(item)  # schickt den Haken mit – der Abschluss bleibt, wie er ist
    assert a2["status"] == "ignoriert" and a2["erledigt"] == zeit and a2["text"] == "Zählerstand irgendwann melden"
    ha_attrappe.UHR.vor(minutes=5)
    await dienst(hass, "aufgabe", id=d["id"], aufgabe=a2["id"], status="hat sich erledigt")
    assert a2["status"] == "hat_sich_erledigt" and a2["erledigt"] == zeit  # Wechsel behält den Zeitpunkt
    await dienst(hass, "aufgabe", id=d["id"], aufgabe=a2["id"], status="erledigt")
    assert a2["status"] == "erledigt" and a2["erledigt"] > zeit  # jetzt getan
    await dienst(hass, "aufgabe", id=d["id"], aufgabe=a2["id"], status="abgelehnt")
    await dienst(hass, "aufgabe", id=d["id"], aufgabe=a2["id"], erledigt=False)  # Kreis links: wieder offen
    assert a2["status"] == "offen" and not a2["erledigt"]
    fehler = await dienst(hass, "aufgabe", id=d["id"], aufgabe=a2["id"], status="vielleicht")
    assert not fehler["ok"] and "ignoriert" in fehler["fehler"]

    # alle ohne Tun abgeschlossen: „Nichts mehr zu tun“ statt „erledigt“; neu auswerten behält den Abschluss
    for a in (a1, a2):
        assert (await dienst(hass, "aufgabe", id=d["id"], aufgabe=a["id"], status="Nein, nicht erledigt"))["ok"]
    karte = next(x for x in kern.ergebnis()["dokumente"] if x["id"] == d["id"])
    assert karte["handlung"] == "nein" and [x["status"] for x in karte["aufgaben"]] == ["abgelehnt", "abgelehnt"]
    assert hass.states.get("sensor.pebs_assistent_zu_tun").state == "0"
    await dienst(hass, "neu_auswerten", id=d["id"])
    await dienst(hass, "auswertung_speichern", id=d["id"], auswertung=AUSWERTUNG)
    assert [(a["status"], bool(a["erledigt"])) for a in d["aufgaben"]] == [("abgelehnt", True)] * 2


@pytest.mark.asyncio
async def test_aufgabe_spaeter(hass, paperless, webdav):
    """Ab 1.61.0: „später“ – bis zu einem Tag zurückgestellt: nicht im Sensor und nicht in der To-do-Liste; am Tag wieder
    da, mit dem Tag als Eingang („neu“). Früher zurückholen, ein anderer Zustand oder abhaken beendet es."""
    kern = await einrichten(hass, paperless, webdav)
    d = await ausgewertet(hass, kern)
    a2 = d["aufgaben"][1]
    eingang = a2["erstellt"]
    await kern._takt()  # noqa: SLF001 – merkt sich den Tag
    assert hass.states.get("sensor.pebs_assistent_zu_tun").state == "2"
    zu_frueh = await dienst(hass, "aufgabe", id=d["id"], aufgabe=a2["id"], spaeter="2026-12-07")
    assert not zu_frueh["ok"] and "morgen" in zu_frueh["fehler"]
    erg = await dienst(hass, "aufgabe", id=d["id"], aufgabe=a2["id"], spaeter="2026-12-10")
    assert erg["ok"] and erg["spaeter"] == "2026-12-10" and erg["status"] == "offen"
    assert a2["erstellt"].startswith("2026-12-10T00:00:00") and a2["erstellt_vorher"] == eingang
    zustand = hass.states.get("sensor.pebs_assistent_zu_tun")
    assert zustand.state == "1" and zustand.attributes["spaeter"] == 1
    liste = hass.entitaeten["todo.pebs_assistent_zu_tun"]
    assert not any(i.uid.endswith(a2["id"]) for i in liste.todo_items)
    # neu auswerten behält „später“
    await dienst(hass, "neu_auswerten", id=d["id"])
    await dienst(hass, "auswertung_speichern", id=d["id"], auswertung=AUSWERTUNG)
    a2 = d["aufgaben"][1]
    assert a2["spaeter"] == "2026-12-10" and a2["erstellt_vorher"] == eingang
    # am Tag ist sie wieder da – der Takt meldet es, auch wenn sich sonst nichts ändert
    ha_attrappe.UHR.vor(days=3)
    await kern._takt()  # noqa: SLF001
    zustand = hass.states.get("sensor.pebs_assistent_zu_tun")
    assert zustand.state == "2" and zustand.attributes["spaeter"] == 0
    assert any(i.uid.endswith(a2["id"]) for i in liste.todo_items)
    # noch einmal zurückstellen und gleich zurückholen: der Eingang davor (der Tag, an dem sie wiederkam) gilt wieder
    await dienst(hass, "aufgabe", id=d["id"], aufgabe=a2["id"], spaeter="20.12.2026")
    assert a2["spaeter"] == "2026-12-20" and a2["erstellt_vorher"].startswith("2026-12-10T00:00:00")
    await dienst(hass, "aufgabe", id=d["id"], aufgabe=a2["id"], spaeter="")
    assert "spaeter" not in a2 and "erstellt_vorher" not in a2 and a2["erstellt"].startswith("2026-12-10T00:00:00")
    # ein anderer Zustand holt zurück; eine abgeschlossene ist mit „später“ wieder offen; abhaken beendet es
    await dienst(hass, "aufgabe", id=d["id"], aufgabe=a2["id"], spaeter="2026-12-20")
    await dienst(hass, "aufgabe", id=d["id"], aufgabe=a2["id"], status="zu klären")
    assert "spaeter" not in a2 and a2["status"] == "zu_klaeren" and a2["erstellt"].startswith("2026-12-10T00:00:00")
    await dienst(hass, "aufgabe", id=d["id"], aufgabe=a2["id"], status="ignoriert")
    erg = await dienst(hass, "aufgabe", id=d["id"], aufgabe=a2["id"], spaeter="2026-12-24")
    assert erg["ok"] and not a2["erledigt"] and a2["status"] == "offen" and erg["spaeter"] == "2026-12-24"
    await dienst(hass, "aufgabe", id=d["id"], aufgabe=a2["id"], erledigt=True)
    assert a2["erledigt"] and "spaeter" not in a2 and a2["erstellt"].startswith("2026-12-10T00:00:00")


@pytest.mark.asyncio
async def test_paperless_suchen(hass, paperless, webdav):
    kern = await einrichten(hass, paperless, webdav)
    paperless.namen_daten["document_types"]["Kontoauszug"] = 9
    paperless.dokumente[512] = {"id": 512, "title": "Kontoauszug September 2026", "document_type": 9,
                                "created": "2026-09-30", "tags": [],
                                "content": "28.09.2026 Lastschrift Stadtwerke Musterstadt Rechnung 4711 -123,45\n"
                                           "Gegenkonto DE89 3704 0044 0532 0130 00"}
    paperless.dokumente[300] = {"id": 300, "title": "Kontoauszug Januar 2026", "document_type": 9,
                                "created": "2026-01-31", "content": "Rechnung 4711 alt"}
    erg = await dienst(hass, "paperless_suchen", text="4711", dokumenttyp="kontoauszug", von="2026-09-01",
                       bis="2026-12-31", max=3)
    assert erg["ok"] and erg["anzahl"] == 1, erg
    treffer = erg["treffer"][0]
    assert treffer["paperless_id"] == 512 and treffer["dokumenttyp"] == "Kontoauszug" and treffer["datum"] == "2026-09-30"
    assert any("4711" in x for x in treffer["auszuege"]) and "DE89" not in str(treffer)
    aufruf = paperless.suchen_aufrufe[-1]
    assert aufruf["filter"]["document_type__id"] == 9 and aufruf["filter"]["created__gte"] == "2026-09-01"
    assert aufruf["filter"]["created__lt"] == "2027-01-01"
    await dienst(hass, "paperless_suchen", text="Rechnung 4711-0815")
    assert paperless.suchen_aufrufe[-1]["text"] == 'Rechnung "4711-0815"'  # Nummer als Ganzes suchen
    falsch = await dienst(hass, "paperless_suchen", text="x", dokumenttyp="Gibtsnicht")
    assert not falsch["ok"] and "Kontoauszug" in falsch["fehler"]
    ganz = await dienst(hass, "paperless_suchen", dokument=512)
    assert ganz["ok"] and "[IBAN]" in ganz["dokument"]["text"] and "Lastschrift" in ganz["dokument"]["text"]
    assert not (await dienst(hass, "paperless_suchen"))["ok"]


@pytest.mark.asyncio
async def test_beleg_suchen(hass, paperless, webdav):
    """Ab 1.53.0: Beleg zu einer Zahlung ohne Datei – Betrag (alle Schreibweisen) oder Nummer aus dem Buchungstext im
    Text, rund um das Datum der Zahlung; mit Betrag und Nummer zuerst (erfundene Dokumente)."""
    kern = await einrichten(hass, paperless, webdav)
    paperless.namen_daten["correspondents"]["Finanzamt Musterstadt"] = 4
    paperless.dokumente[701] = {"id": 701, "title": "Steuerbescheid 2025", "correspondent": 4, "created": "2026-11-20",
                                "content": "Steuernummer 12345/67890 ... Erstattung 1.234,56 EUR"}
    paperless.dokumente[702] = {"id": 702, "title": "Anderes Schreiben", "created": "2026-10-02",
                                "content": "Betrag 1234,56 an jemand anderen"}
    paperless.dokumente[703] = {"id": 703, "title": "Zu alt", "created": "2023-01-01",
                                "content": "Steuernummer 12345/67890"}
    erg = await dienst(hass, "beleg_suchen", betrag=-1234.56, datum="2026-12-11",
                       text="Finanzamt Musterstadt Erstatt.12345/67890 Eink.st 2025 1.234,56 Eur")
    assert erg["ok"] and erg["gesucht"] == ["1.234,56", "12345/67890"], erg
    assert [x["paperless_id"] for x in erg["treffer"]] == [701, 702]
    erster = erg["treffer"][0]
    assert erster["korrespondent"] == "Finanzamt Musterstadt" and "Betrag 1.234,56" in erster["warum"]
    assert "Nummer 12345/67890" in erster["warum"] and "1.234,56" in erster["auszug"] and erster["dokument"] == ""
    assert paperless.suchen_aufrufe[-1]["filter"]["created__date__gte"] == "2025-11-06"
    leer = await dienst(hass, "beleg_suchen", betrag=2.5, datum="2026-12-11", text="Parkhaus")
    assert leer["ok"] and leer["treffer"] == [] and leer["gesucht"] == []


def _aufraeum_dokumente(paperless) -> None:
    paperless.namen_daten["correspondents"].update({"Versicherung Muster AG": 4, "Volksbank Musterstadt eG": 5})
    paperless.namen_daten["document_types"]["Brief"] = 9
    paperless.dokumente.update({
        601: {"id": 601, "title": "Scan 2026-11-02 10-15", "correspondent": None, "document_type": None, "tags": [],
              "content": "Versicherung Muster AG\nMusterweg 1\nIhr Vertrag  4711\nKonto DE89 3704 0044 0532 0130 00\n"
                         + "Text " * 400},
        602: {"id": 602, "title": "Girokarte", "correspondent": None, "document_type": 9, "tags": [7],
              "content": "Volksbank Musterstadt eG – Ihre neue Girokarte"},
        603: {"id": 603, "title": "Stromrechnung", "correspondent": 3, "document_type": 5, "tags": [7],
              "content": "Stadtwerke Musterstadt Rechnung"},
        604: {"id": 604, "title": "Notiz ohne alles", "correspondent": None, "document_type": None, "tags": [],
              "content": ""},
    })


@pytest.mark.asyncio
async def test_paperless_liste(hass, paperless, webdav):
    await einrichten(hass, paperless, webdav)
    _aufraeum_dokumente(paperless)
    erg = await dienst(hass, "paperless_liste", ohne=["korrespondent"], anzahl=2, textlaenge=60)
    assert erg["ok"] and erg["gesamt"] == 3 and erg["seiten"] == 2 and erg["anzahl"] == 2, erg
    erster = erg["dokumente"][0]
    assert erster["paperless_id"] == 601 and erster["korrespondent"] == "" and erster["dateiname"].endswith(".pdf")
    assert erster["anfang"].startswith("Versicherung Muster AG Musterweg 1") and len(erster["anfang"]) <= 62
    assert erster["link"].endswith("/documents/601/details") and erster["hinzugefuegt"] == "2026-12-07"
    assert paperless.listen_aufrufe[-1]["filter"] == {"correspondent__isnull": "1"}
    zweite = await dienst(hass, "paperless_liste", ohne="korrespondent", seite=2, anzahl=2)
    assert [d["paperless_id"] for d in zweite["dokumente"]] == [604] and zweite["dokumente"][0]["anfang"] == ""
    lang = await dienst(hass, "paperless_liste", ids="601", textlaenge=2000)
    assert "[IBAN]" in lang["dokumente"][0]["anfang"] and "DE89" not in str(lang)  # IBAN nie im Klartext
    beide = await dienst(hass, "paperless_liste", ohne=["korrespondent", "dokumenttyp", "tags"])
    assert [d["paperless_id"] for d in beide["dokumente"]] == [601, 604]
    leer = await dienst(hass, "paperless_liste", ohne="korrespondent", seite=9)
    assert leer["ok"] and leer["dokumente"] == [] and "3 Dokumente" in leer["hinweis"]
    namen = await dienst(hass, "paperless_liste", namen=True)
    stadtwerke = next(k for k in namen["korrespondenten"] if k["name"] == "Stadtwerke Musterstadt")
    assert stadtwerke["anzahl"] == 1 and "dokumente" not in namen
    assert not (await dienst(hass, "paperless_liste"))["ok"]


@pytest.mark.asyncio
async def test_paperless_aendern(hass, paperless, webdav):
    await einrichten(hass, paperless, webdav)
    _aufraeum_dokumente(paperless)
    erg = await dienst(hass, "paperless_aendern", dokumente="601, 603", korrespondent="versicherung muster ag")
    assert erg["ok"] and erg["anzahl"] == 1, erg
    assert erg["geaendert"][0] == {"paperless_id": 601, "titel": "Scan 2026-11-02 10-15",
                                   "vorher": {"korrespondent": ""}, "nachher": {"korrespondent": "Versicherung Muster AG"}}
    assert paperless.dokumente[601]["correspondent"] == 4 and paperless.dokumente[603]["correspondent"] == 3
    assert "Stadtwerke Musterstadt" in erg["uebersprungen"][0]["grund"]  # anders belegt: bleibt ohne ueberschreiben
    # unbekannter Name: nicht anlegen, ähnliche vorschlagen
    falsch = await dienst(hass, "paperless_aendern", dokumente=[602], korrespondent="Volksbank")
    assert not falsch["ok"] and falsch["aehnlich"] == ["Volksbank Musterstadt eG"] and not paperless.angelegt
    neu = await dienst(hass, "paperless_aendern", dokumente=[602, 604], korrespondent="Sparkasse Muster",
                       anlegen=True, dokumenttyp="Brief")
    assert neu["angelegt"] == ["Sparkasse Muster"] and paperless.angelegt == [("correspondents", "Sparkasse Muster", True)]
    assert neu["geaendert"][0]["nachher"] == {"korrespondent": "Sparkasse Muster"}  # Typ war schon „Brief“
    assert "schon „Brief“" in neu["geaendert"][0]["hinweis"]
    assert neu["geaendert"][1]["nachher"] == {"korrespondent": "Sparkasse Muster", "dokumenttyp": "Brief"}
    # überschreiben und rückgängig machen
    ueber = await dienst(hass, "paperless_aendern", dokumente=[602], korrespondent="Volksbank Musterstadt eG",
                         ueberschreiben=True)
    assert ueber["geaendert"][0]["vorher"] == {"korrespondent": "Sparkasse Muster"}
    zurueck = await dienst(hass, "paperless_aendern", dokumente=[601], entfernen=["korrespondent"])
    assert zurueck["geaendert"][0]["nachher"] == {"korrespondent": ""} and paperless.dokumente[601]["correspondent"] is None
    nochmal = await dienst(hass, "paperless_aendern", dokumente=[601], entfernen="korrespondent")
    assert nochmal["anzahl"] == 0 and "schon leer" in nochmal["uebersprungen"][0]["grund"]
    # fehlende Dokumente und Unsinn
    fehlt = await dienst(hass, "paperless_aendern", dokumente=[999, 604], korrespondent="Versicherung Muster AG",
                         ueberschreiben=True)
    assert fehlt["ok"] and fehlt["fehler"][0]["paperless_id"] == 999 and fehlt["anzahl"] == 1
    assert not (await dienst(hass, "paperless_aendern", dokumente=[601]))["ok"]
    assert not (await dienst(hass, "paperless_aendern", dokumente="x", korrespondent="Brief"))["ok"]
    assert not (await dienst(hass, "paperless_aendern", dokumente=list(range(1, 102)), korrespondent="X"))["ok"]
    zwei = await dienst(hass, "paperless_aendern", dokumente=[601], korrespondent="X", entfernen=["korrespondent"])
    assert not zwei["ok"] and "entweder" in zwei["fehler"]


@pytest.mark.asyncio
async def test_paperless_aufraeumen_nur_fuer_administratoren(hass, paperless, webdav):
    await einrichten(hass, paperless, webdav, {"nur_admins": False})  # auch wenn die Karte für alle freigegeben ist
    _aufraeum_dokumente(paperless)
    for name, daten in (("paperless_liste", {"ohne": "korrespondent"}),
                        ("paperless_aendern", {"dokumente": [601], "korrespondent": "Versicherung Muster AG"})):
        with pytest.raises(ha_attrappe.Unauthorized):
            await dienst(hass, name, user_id="kind", **daten)
    assert paperless.dokumente[601]["correspondent"] is None
    erg = await dienst(hass, "paperless_aendern", user_id="admin", dokumente=[601], korrespondent="Versicherung Muster AG")
    assert erg["anzahl"] == 1


@pytest.mark.asyncio
async def test_paperless_titel(hass, paperless, webdav):
    await einrichten(hass, paperless, webdav, {"nur_admins": False})
    paperless.dokumente[701] = {"id": 701, "title": "PXL_20260101_101010", "content": "Rechnung"}
    paperless.dokumente[702] = {"id": 702, "title": "Screenshot_20260322_124718", "content": "Tankstelle"}
    paperless.dokumente[703] = {"id": 703, "title": "Stromrechnung Januar 2026", "content": "Strom"}
    # nur für Administratoren, auch wenn die Karte für alle freigegeben ist
    with pytest.raises(ha_attrappe.Unauthorized):
        await dienst(hass, "paperless_titel", user_id="kind", titel={"701": "Rechnung"})
    assert paperless.dokumente[701]["title"] == "PXL_20260101_101010"
    erg = await dienst(hass, "paperless_titel", user_id="admin", titel={
        "701": "Rechnung Stadtwerke Musterstadt Januar 2026",
        "#702": "Tankbeleg Musterstadt 22.03.2026",  # wie bei der Auswertung: „Tankquittung …“ (Fahrtenbuch)
        "703": "Stromrechnung Januar 2026",  # schon so
        "704": "Gibt es nicht",
        "abc": "Keine Kennung",
        "705": "  ",
    })
    assert erg["anzahl"] == 2 and erg["ok"], erg
    assert paperless.dokumente[701]["title"] == "Rechnung Stadtwerke Musterstadt Januar 2026"
    assert paperless.dokumente[702]["title"] == "Tankquittung Musterstadt 22.03.2026"
    vorher = {e["paperless_id"]: e["vorher"] for e in erg["geaendert"]}
    assert vorher == {701: "PXL_20260101_101010", 702: "Screenshot_20260322_124718"}
    assert erg["geaendert"][0]["link"].endswith("/documents/701/details")
    assert erg["uebersprungen"] == [{"paperless_id": 703, "titel": "Stromrechnung Januar 2026",
                                     "grund": "hat schon diesen Titel"}]
    assert {str(f["paperless_id"]) for f in erg["fehler"]} == {"704", "abc", "705"}
    assert all(d["title"] for d in paperless.dokumente.values())
    # Liste und JSON-Text gehen auch; die letzte Angabe je Dokument zählt; rückgängig mit den Werten von vorher
    zurueck = await dienst(hass, "paperless_titel", user_id="admin",
                           titel=[{"dokument": 701, "titel": "x"}, {"paperless_id": 701, "titel": vorher[701]}])
    assert zurueck["anzahl"] == 1 and paperless.dokumente[701]["title"] == "PXL_20260101_101010"
    text = await dienst(hass, "paperless_titel", user_id="admin", titel='{"703": "Stromrechnung 01/2026"}')
    assert text["anzahl"] == 1 and paperless.dokumente[703]["title"] == "Stromrechnung 01/2026"
    assert not (await dienst(hass, "paperless_titel", user_id="admin"))["ok"]
    assert not (await dienst(hass, "paperless_titel", user_id="admin", titel="{kaputt"))["ok"]
    viele = await dienst(hass, "paperless_titel", user_id="admin", titel={str(i): "x" for i in range(1, 102)})
    assert not viele["ok"] and "100" in viele["fehler"]
    paperless.nicht_erreichbar = True
    weg = await dienst(hass, "paperless_titel", user_id="admin", titel={"701": "Neu"})
    assert not weg["ok"] and weg["fehler"][0]["paperless_id"] == 701


# ---------------------------------------------------------------- Zahlungsabgleich mit peBs Kontoauszüge


class FakeKontoauszuege:
    """peBs Kontoauszüge im Speicher: Dienste buchungen (suchen), buchung (Notiz) und – ab 1.10.0 – belege.

    beginn: Tag der ersten Buchung im Konto – wie bei echten Kontoauszügen gibt es ältere Buchungen als die des
    Tests; ohne Datumsfilter meldet „von“ diesen Tag (ab 1.64.0 gelten Rechnungen davor als vermutlich erledigt).
    None: die erste Buchung der Liste."""

    def __init__(self, hass, buchungen, alt=False, beginn="2026-01-02"):
        self.buchungen = buchungen
        self.beginn = beginn
        self.notizen: list[dict] = []
        self.suchen: list[dict] = []
        self.belege: list[dict] = []  # alle Aufrufe des Dienstes belege (Einträge)
        hass.services.async_register("pebs_kontoauszuege", "buchungen", self._buchungen)
        hass.services.async_register("pebs_kontoauszuege", "buchung", self._buchung)
        if not alt:
            hass.services.async_register("pebs_kontoauszuege", "belege", self._belege)

    async def _buchungen(self, call):
        f = call.data
        self.suchen.append(dict(f))
        aus = [b for b in self.buchungen
               if (f.get("richtung") != "aus" or b["betrag"] < 0) and (f.get("richtung") != "ein" or b["betrag"] > 0)
               and (f.get("umbuchungen", True) or not b.get("umbuchung"))
               and (f.get("min") is None or abs(b["betrag"]) >= f["min"])
               and (f.get("max") is None or abs(b["betrag"]) <= f["max"])
               and (not f.get("von") or b["datum"] >= f["von"]) and (not f.get("bis") or b["datum"] <= f["bis"])
               and (not f.get("suche") or all(w in f"{b['gegenpartei']} {b['zweck']}".lower()
                                              for w in f["suche"].lower().split()))]
        if f.get("sortierung") in ("datum_auf", "datum_ab"):
            aus = sorted(aus, key=lambda b: b["datum"], reverse=f["sortierung"] == "datum_ab")
        pro, seite = int(f.get("pro_seite") or 100), int(f.get("seite") or 1)
        teil = aus[(seite - 1) * pro:seite * pro]
        # wie peBs Kontoauszüge: von/bis = frühester und spätester Tag aller Treffer (nicht nur dieser Seite)
        tage = [b["datum"] for b in aus] + ([self.beginn] if self.beginn and not (set(f) - {"pro_seite", "seite",
                                                                                           "sortierung"}) else [])
        return {"anzahl": len(aus), "von": min(tage, default=None),
                "bis": max((b["datum"] for b in aus), default=None), "seiten": max(1, -(-len(aus) // pro)),
                "buchungen": [{**b, "belege": self.belege_von(b["id"])} for b in teil]}

    def belege_von(self, uid):
        aus = []
        for e in self.belege:
            if e.get("entfernen"):
                aus = [x for x in aus if x["id"] != e["id"] or (e.get("buchung") and e["buchung"] != uid)]
            elif e.get("buchung") == uid:
                aus = [x for x in aus if x["id"] != e["id"]] + [e]
        return aus

    async def _buchung(self, call):
        self.notizen.append(dict(call.data))
        return {"buchung": call.data["id"]}

    async def _belege(self, call):
        self.belege += [dict(e) for e in call.data["eintraege"]]
        bekannt = {b["id"] for b in self.buchungen}
        return {"ok": True, "gesetzt": [], "entfernt": [],
                "fehlend": [e["buchung"] for e in call.data["eintraege"] if e.get("buchung") and
                            e["buchung"] not in bekannt]}


def buchung(nr, datum, betrag, gegenpartei, zweck, notiz=""):
    return {"id": f"fg:{nr}", "datum": datum, "konto": "Girokonto", "betrag": betrag, "gegenpartei": gegenpartei,
            "zweck": zweck, "kategorie": "Wohnen", "unterkategorie": "Strom", "notiz": notiz, "umbuchung": False}


@pytest.mark.asyncio
async def test_zahlungsabgleich_nach_import(hass, paperless, webdav):
    kern = await einrichten(hass, paperless, webdav)
    ka = FakeKontoauszuege(hass, [
        buchung(1, "2026-12-01", -50.0, "Stadtwerke Musterstadt", "Abschlag Dezember"),
        buchung(2, "2026-12-05", -123.45, "Stadtwerke Musterstadt", "Rechnung 4711 Kunde 99", notiz="Strom"),
        buchung(3, "2026-12-06", -123.45, "Musterbank", "Kartenzahlung Elektromarkt"),
    ])
    d = await ausgewertet(hass, kern)
    a1, a2 = d["aufgaben"]
    assert hass.spaeter and await hass.spaeter_ausloesen() >= 1  # nach der Auswertung wird abgeglichen
    assert a1["status"] == "erledigt" and a1["notiz"].startswith("Automatisch: bezahlt am 05.12.2026")
    assert not a2["erledigt"] and a2.get("status") is None  # „Zählerstand melden“ ist keine Zahlung
    z = d["zahlung"]
    assert z["buchung"] == "fg:2" and z["buchungen"] == ["fg:2"] and z["beleg"] and z["im_kontoauszug"]
    assert "Rechnungsnummer" in z["grund"] and z["differenz"] == 0 and z["abgehakt"] == [a1["id"]]
    # zuerst die erste Buchung überhaupt (ab 1.64.0), dann die Buchungen des Zeitraums ohne Umbuchungen
    assert ka.suchen[0] == {"pro_seite": 1, "sortierung": "datum_auf"}
    assert ka.suchen[1]["umbuchungen"] is False and ka.notizen == []
    assert kern.daten["abgleich"]["ab"] == "2026-01-02"
    assert ka.belege == [{"buchung": "fg:2", "quelle": "pebs_assistent", "id": d["id"],
                          "titel": "Stromrechnung Dezember 2026", "art": "Rechnung", "datum": "2026-12-01",
                          "betrag": 123.45, "hinweis": ""}]
    assert kern.daten["abgleich"]["text"].startswith("1 offene Rechnung geprüft, 1 bezahlt gefunden")
    assert kern.daten["abgleich"]["bis"] == "2026-12-06"
    # Paperless: Tag „Bezahlt“ (angelegt), „Zu erledigen“ bleibt (Zählerstand ist noch offen)
    assert ("tags", "Bezahlt", False) in paperless.angelegt
    bezahlt_nr = paperless.namen_daten["tags"]["Bezahlt"]
    assert bezahlt_nr in paperless.dokumente[d["paperless_id"]]["tags"]
    # Karte: Stand der Zahlung und Übersicht
    e = kern.ergebnis()
    eintrag = next(x for x in e["dokumente"] if x["id"] == d["id"])
    assert eintrag["rechnung"]["stand"] == "bezahlt" and eintrag["rechnung"]["text"] == "Bezahlt am 05.12.2026 · 123,45 €"
    assert e["rechnungen"] == {"anzahl": 1, "bezahlt": 1}
    # erneuter Import: nichts doppelt
    hass.bus.async_fire("pebs_kontoauszuege_import", {"neu": 3})
    await hass.spaeter_ausloesen()
    assert len(ka.belege) == 1


@pytest.mark.asyncio
async def test_tag_bezahlt_trotz_fehler_und_nach_dem_start(hass, paperless, webdav):
    """Legt jemand den Tag gleichzeitig an (Paperless meldet Fehler), wird der vorhandene genommen; fehlt der Tag
    trotzdem, zieht der Start ihn nach."""
    kern = await einrichten(hass, paperless, webdav)
    FakeKontoauszuege(hass, [buchung(2, "2026-12-05", -123.45, "Stadtwerke Musterstadt", "Rechnung 4711")])
    original = paperless.anlegen

    async def gleichzeitig(art, name, *, auto):
        if art == "tags" and name == "Bezahlt" and "Bezahlt" not in paperless.namen_daten["tags"]:
            await original(art, name, auto=auto)  # ein anderer war schneller
            raise paperless.quellen.QuellenFehler("Paperless antwortet mit Fehler 500")
        return await original(art, name, auto=auto)

    paperless.anlegen = gleichzeitig
    d = await ausgewertet(hass, kern)
    await hass.spaeter_ausloesen()
    await hass.spaeter_ausloesen()
    nr = paperless.namen_daten["tags"]["Bezahlt"]
    assert nr in paperless.dokumente[d["paperless_id"]]["tags"] and d["zahlung"]["tag"] == "Bezahlt"
    # Tag fehlt (z. B. Paperless war nicht erreichbar): nach dem Start wieder gesetzt
    paperless.dokumente[d["paperless_id"]]["tags"].remove(nr)
    d["zahlung"].pop("tag")
    kern._abgleich_nach_start()
    await hass.spaeter_ausloesen()
    await hass.spaeter_ausloesen()
    assert nr in paperless.dokumente[d["paperless_id"]]["tags"] and d["zahlung"]["tag"] == "Bezahlt"


@pytest.mark.asyncio
async def test_zahlungsabgleich_alte_kontoauszuege_mit_notiz(hass, paperless, webdav):
    """peBs Kontoauszüge vor 1.10.0 (ohne Dienst belege): wie bisher eine Notiz an der Buchung."""
    kern = await einrichten(hass, paperless, webdav)
    ka = FakeKontoauszuege(hass, [buchung(2, "2026-12-05", -123.45, "Stadtwerke Musterstadt", "Rechnung 4711",
                                          notiz="Strom")], alt=True)
    d = await ausgewertet(hass, kern)
    await hass.spaeter_ausloesen()
    assert d["zahlung"]["im_kontoauszug"] and not d["zahlung"]["beleg"]
    assert ka.notizen == [{"id": "fg:2", "notiz": "Strom · peBs Assistent: Zahlung zu „Stromrechnung Dezember 2026“ "
                                                  "(automatisch zugeordnet)"}]


@pytest.mark.asyncio
async def test_zahlungsabgleich_mahngebuehr_ohne_offene_aufgabe(hass, paperless, webdav):
    """Rechnung schon abgehakt, bezahlt mit 3,50 € Mahngebühr: Rechnungsnummer im Verwendungszweck genügt."""
    kern = await einrichten(hass, paperless, webdav)
    ka = FakeKontoauszuege(hass, [buchung(1, "2026-12-06", -126.95, "Stadtwerke Musterstadt",
                                          "Mahnung 2 / 4711 / 07.12.2026")])
    d = await ausgewertet(hass, kern)
    aufgabe_id = d["aufgaben"][0]["id"]
    kern.aufgabe_aendern({"id": d["id"], "aufgabe": aufgabe_id, "erledigt": True})
    await hass.spaeter_ausloesen()
    z = d["zahlung"]
    assert z["buchung"] == "fg:1" and z["betrag"] == 126.95 and z["differenz"] == 3.5 and z["abgehakt"] == []
    assert ka.belege[0]["hinweis"] == "3,50 € mehr als die Rechnung (z. B. Mahngebühr)"
    assert "3,50 € mehr" in kern.ergebnis()["dokumente"][0]["rechnung"]["text"]


@pytest.mark.asyncio
async def test_zahlungsabgleich_nur_wenn_eindeutig(hass, paperless, webdav):
    kern = await einrichten(hass, paperless, webdav)
    ohne_nummer = {**AUSWERTUNG, "eckdaten": [{"name": "Betrag", "wert": "123,45 €"}]}
    ka = FakeKontoauszuege(hass, [
        buchung(1, "2026-12-05", -123.45, "Stadtwerke Musterstadt", "Abschlag"),
        buchung(2, "2026-12-06", -123.45, "Stadtwerke Musterstadt", "Abschlag"),
    ])
    d = await ausgewertet(hass, kern, auswertung=ohne_nummer)
    await hass.spaeter_ausloesen()
    assert not d.get("zahlung") and not d["aufgaben"][0]["erledigt"] and ka.belege == []
    assert [v["buchung"] for v in d["zahlung_vorschlaege"]] == ["fg:2", "fg:1"]  # zum Bestätigen
    assert "1 mit möglicher Zahlung zum Bestätigen" in kern.daten["abgleich"]["text"]
    assert kern.zaehler()["zahlung_vorschlaege"] == 1
    # nur noch eine Abbuchung mit passendem Empfänger → eindeutig
    ka.buchungen.pop()
    erg = await dienst(hass, "zahlungen_abgleichen")
    assert erg["ok"] and erg["bezahlt"] == ["Stromrechnung Dezember 2026"] and d["zahlung"]["buchung"] == "fg:1"
    assert "zahlung_vorschlaege" not in d


def _rechnung_von(titel, absender, datum, eckdaten, aufgaben=(), zusammenfassung=""):
    """Auswertung einer Rechnung für die Tests (frei erfunden)."""
    return {**AUSWERTUNG, "titel": titel, "absender": absender, "datum": datum, "eckdaten": list(eckdaten),
            "zusammenfassung": zusammenfassung or f"Rechnung von {absender}.", "aufgaben": list(aufgaben),
            "handlung": {"stufe": "nein", "text": ""} if not aufgaben else AUSWERTUNG["handlung"],
            "paperless": {**AUSWERTUNG["paperless"], "titel": titel, "korrespondent": absender, "datum": datum},
            "ablage": {**AUSWERTUNG["ablage"], "dateiname": f"{datum} {absender}"}}


@pytest.mark.asyncio
async def test_rechnungen_vor_den_kontoauszuegen(hass, paperless, webdav):
    """Ab 1.64.0: Rechnungen vor der ersten Buchung in peBs Kontoauszüge gelten ohne gefundene Zahlung als vermutlich
    erledigt – nicht zu überweisen, keine Lastschrift erwartet, keine unsicheren Vorschläge. Eine sichere Zahlung zählt
    trotzdem, und gesucht wird in allen Kontoauszügen ab der ersten Buchung (bis 1.62 nur drei Jahre zurück)."""
    kern = await einrichten(hass, paperless, webdav)
    ka = FakeKontoauszuege(hass, [
        buchung(1, "2022-06-15", -77.77, "Anderer Laden", "Kartenzahlung"),  # gleicher Betrag: wäre ein Vorschlag
        buchung(2, "2023-02-01", -250.0, "Muster Versicherung AG", "Beitrag RE-2022-1234"),
        buchung(3, "2026-12-05", -10.0, "Musterladen", "Kartenzahlung"),
    ], beginn="2022-05-24")
    a = await ausgewertet(hass, kern, name="A.pdf", auswertung=_rechnung_von(
        "Rechnung Musterfirma Mai 2022", "Musterfirma", "2022-05-10",
        [{"name": "Betrag", "wert": "77,77 €"}, {"name": "Zahlbar bis", "wert": "24.05.2022"}],
        [{"text": "77,77 € an Musterfirma überweisen", "bis": "2022-05-24", "stufe": "muss"}]))
    b = await ausgewertet(hass, kern, name="B.pdf", auswertung=_rechnung_von(
        "Beitragsrechnung 2023", "Muster Versicherung AG", "2022-12-20",
        [{"name": "Betrag", "wert": "250,00 €"}, {"name": "Rechnungsnummer", "wert": "RE-2022-1234"}]))
    c = await ausgewertet(hass, kern, name="C.pdf", auswertung=_rechnung_von(
        "Beitrag Musterverein 2021", "Musterverein", "2021-11-02",
        [{"name": "Beitrag", "wert": "19,87 €"}, {"name": "Fälligkeit", "wert": "15.11.2021 (Lastschrift)"}]))
    await hass.spaeter_ausloesen()  # nach der Auswertung wird abgeglichen
    assert b["zahlung"]["buchung"] == "fg:2" and "Rechnungsnummer" in b["zahlung"]["grund"]
    assert ka.suchen[-1]["von"] < "2023-01-01"  # nicht mehr nur drei Jahre zurück
    erg = await dienst(hass, "zahlungen_abgleichen")
    assert erg["ok"] and erg["geprueft"] == 2 and erg["vorschlaege"] == 0
    abgl = kern.daten["abgleich"]
    assert abgl["ab"] == "2022-05-24" and abgl["vermutlich"] == 2
    assert "2 älter als die Kontoauszüge (vermutlich erledigt)" in abgl["text"]
    assert abgl["text"].endswith("Kontoauszüge vom 24.05.2022 bis 05.12.2026")
    heute = ha_attrappe.UHR.jetzt.date()
    st_a = kern.zahlung_status(a, heute, abgl["bis"])
    assert st_a["stand"] == "vermutlich" and "zahlung_vorschlaege" not in a  # kein unsicherer Vorschlag
    # (ab 1.96.0 ist die Zahlungsaufgabe dabei von selbst als „hat sich erledigt“ abgeschlossen worden)
    assert st_a["text"] == ("Vermutlich erledigt – Zahlungsdatensätze erst nach dem Rechnungsdatum vorhanden "
                            "(Kontoauszüge ab 24.05.2022) · Zahlungsaufgabe von selbst abgeschlossen")
    assert kern.zahlung_status(c, heute, abgl["bis"])["stand"] == "vermutlich"  # keine Lastschrift erwartet
    assert kern.zahlung_status(b, heute, abgl["bis"])["stand"] == "bezahlt"
    u = kern.zahlungen_uebersicht(liste=True)
    assert u["anzahl"] == 0 and u["liste"] == [] and u["vermutlich"] == 2 and u["ab"] == "2022-05-24"
    assert u["erwartet"] == 0 and kern.rechnungen_uebersicht()["vermutlich"] == 2
    karte = next(x for x in kern.ergebnis()["dokumente"] if x["id"] == a["id"])
    assert karte["rechnung"]["stand"] == "vermutlich" and kern.ergebnis()["abgleich"]["ab"] == "2022-05-24"

    # „Als bezahlt markieren“: erledigt und archiviert – ohne Suche nach einer Buchung; zurücknehmen: wieder vermutlich erledigt
    antwort = await dienst(hass, "zahlung", aktion="bezahlt", id=a["id"])
    assert antwort["ok"] and antwort["text"] == "Als bezahlt markiert und archiviert." and a["abgeschlossen"]
    assert a["aufgaben"][0]["notiz"].startswith("Automatisch: vermutlich erledigt")  # schon abgeschlossen, bleibt so
    st_a = kern.zahlung_status(a, heute, abgl["bis"])
    assert st_a["stand"] == "erledigt" and st_a["text"] == \
        "Als bezahlt markiert am 07.12.2026 – Zahlungsdatensätze erst nach dem Rechnungsdatum vorhanden"
    antwort = await dienst(hass, "zahlung", aktion="offen", id=a["id"])
    assert antwort["ok"] and antwort["text"].startswith("Markierung zurückgenommen")
    assert kern.zahlung_status(a, heute, abgl["bis"])["stand"] == "vermutlich" and not a["abgeschlossen"]

    # ohne erste Buchung (peBs Kontoauszüge leer) bleibt der letzte bekannte Tag
    ka.buchungen.clear()
    ka.beginn = None
    await dienst(hass, "zahlungen_abgleichen")
    assert kern.daten["abgleich"]["ab"] == "2022-05-24"


@pytest.mark.asyncio
async def test_vermutlich_erledigte_zahlungsaufgaben_schliessen_sich_ab(hass, paperless, webdav):
    """Ab 1.96.0 (Wunsch des Nutzers): Offene Zahlungsaufgaben von Rechnungen, die älter als die Kontoauszüge sind und
    als vermutlich erledigt gelten, schließt der Abgleich als „hat sich erledigt“ ab – der Stand bleibt „vermutlich“.
    Öffnest oder änderst du eine, gehört sie dir: alte Notiz zurück, nie wieder von selbst."""
    from custom_components.pebs_assistent import logik  # noqa: PLC0415
    kern = await einrichten(hass, paperless, webdav)
    FakeKontoauszuege(hass, [buchung(1, "2026-12-05", -10.0, "Musterladen", "Kartenzahlung")], beginn="2022-05-24")
    a = await ausgewertet(hass, kern, name="A.pdf", auswertung=_rechnung_von(
        "Rechnung Musterfirma März 2022", "Musterfirma", "2022-03-01",
        [{"name": "Betrag", "wert": "42,50 €"}, {"name": "Zahlbar bis", "wert": "15.03.2022"}],
        [{"text": "42,50 € an Musterfirma überweisen", "bis": "2022-03-15", "stufe": "muss"}]))
    n = await ausgewertet(hass, kern, name="N.pdf", auswertung={**_rechnung_von(
        "Beitrag Musterverein 2021", "Musterverein", "2021-09-01", [],
        [{"text": "Mitgliedsbeitrag an den Musterverein überweisen", "bis": "2021-09-30", "stufe": "muss"}]),
        "art": "Brief"})  # ohne Betrag: steht nur über die Zahlungsaufgabe im Reiter Zahlungen
    d = await ausgewertet(hass, kern, name="D.pdf", auswertung=_rechnung_von(
        "Stromrechnung Dezember 2026", "Stadtwerke Musterstadt", "2026-12-01",
        [{"name": "Betrag", "wert": "123,45 €"}, {"name": "Rechnungsnummer", "wert": "SW-4711"}],
        [{"text": "123,45 € an Stadtwerke Musterstadt überweisen", "bis": "2026-12-20", "stufe": "muss"}]))
    ta, tn, td = a["aufgaben"][0], n["aufgaben"][0], d["aufgaben"][0]
    ta["notiz"] = "Beleg liegt im Ordner"
    await hass.spaeter_ausloesen()  # nach der Auswertung wird abgeglichen
    heute = ha_attrappe.UHR.jetzt.date()
    bis = kern.daten["abgleich"]["bis"]
    notiz = ("Automatisch: vermutlich erledigt – Zahlungsdatensätze erst nach dem Rechnungsdatum vorhanden "
             "(Kontoauszüge ab 24.05.2022)")
    for e, t in ((a, ta), (n, tn)):
        assert t["erledigt"] and t["status"] == "hat_sich_erledigt" and t["mit_vermutung"] and t["notiz"] == notiz
        st = kern.zahlung_status(e, heute, bis)
        assert st["stand"] == "vermutlich" and st["abgehakt"] == 1 and st["text"].endswith(
            " · Zahlungsaufgabe von selbst abgeschlossen")
        assert logik.handlung_gesamt(e) == "nein"  # nichts mehr zu tun
    assert a["zahlung_vermutlich"]["notizen"] == {ta["id"]: "Beleg liegt im Ordner"}
    assert not td["erledigt"] and kern.zahlung_status(d, heute, bis)["stand"] in ("offen", "ueberfaellig")
    assert kern.daten["abgleich"]["vermutlich_abgehakt"] == 2
    assert "2 Zahlungsaufgaben vermutlich erledigter Rechnungen als „hat sich erledigt“ abgeschlossen" in \
        kern.daten["abgleich"]["text"]
    assert kern.zahlungen_uebersicht()["anzahl"] == 1  # nur die Stromrechnung
    erg = await dienst(hass, "zahlungen_abgleichen")  # nichts Neues abzuschließen
    assert erg["ok"] and kern.daten["abgleich"]["vermutlich_abgehakt"] == 0 and "abgeschlossen" not in erg["text"]
    # Umbenennen über die To-do-Liste (schickt den Haken mit) lässt eine von selbst abgeschlossene, wie sie ist
    assert (await dienst(hass, "aufgabe", id=a["id"], aufgabe=ta["id"], erledigt=True,
                         text="42,50 € an Musterfirma überweisen (März)"))["ok"]
    assert ta["mit_vermutung"] and ta["status"] == "hat_sich_erledigt" and ta["notiz"] == notiz
    assert kern.zahlung_status(a, heute, bis)["stand"] == "vermutlich"

    # wieder geöffnet: gehört dir – alte Notiz zurück, Stand weiter „vermutlich“, nie wieder von selbst
    assert (await dienst(hass, "aufgabe", id=a["id"], aufgabe=ta["id"], status="offen"))["ok"]
    assert not ta["erledigt"] and ta["notiz"] == "Beleg liegt im Ordner" and ta["vermutlich_nein"]
    assert "mit_vermutung" not in ta and "zahlung_vermutlich" not in a
    st = kern.zahlung_status(a, heute, bis)
    assert st["stand"] == "vermutlich" and "abgehakt" not in st and "von selbst" not in st["text"]
    await dienst(hass, "zahlungen_abgleichen")
    assert not ta["erledigt"] and kern.daten["abgleich"]["vermutlich_abgehakt"] == 0
    # auf „erledigt“ umgestellt (doch bezahlt): eine Markierung von dir – erledigt, ohne Suche nach einer Buchung
    assert (await dienst(hass, "aufgabe", id=n["id"], aufgabe=tn["id"], status="erledigt"))["ok"]
    assert tn["status"] == "erledigt" and tn["notiz"] == "" and tn["vermutlich_nein"] and "mit_vermutung" not in tn
    st = kern.zahlung_status(n, heute, bis)
    assert st["stand"] == "erledigt" and st["text"] == \
        "Abgehakt am 07.12.2026 – Zahlungsdatensätze erst nach dem Rechnungsdatum vorhanden"


@pytest.mark.asyncio
async def test_zahlung_bestaetigen_ablehnen_loesen(hass, paperless, webdav):
    kern = await einrichten(hass, paperless, webdav)
    ka = FakeKontoauszuege(hass, [buchung(1, "2026-12-05", -123.45, "Musterbank", "Kartenzahlung Elektromarkt"),
                                  buchung(2, "2026-11-25", -123.45, "Online-Shop", "Bestellung 99")])
    d = await ausgewertet(hass, kern)
    await hass.spaeter_ausloesen()
    erg = await dienst(hass, "zahlungen_abgleichen")
    assert not d.get("zahlung") and not d["aufgaben"][0]["erledigt"]  # nur der Betrag passt → nicht abhaken
    assert erg["vorschlaege"] == 1 and [v["buchung"] for v in d["zahlung_vorschlaege"]] == ["fg:1", "fg:2"]
    assert kern.ergebnis()["dokumente"][0]["rechnung"]["stand"] == "vorschlag"
    # einen Vorschlag verwerfen
    assert (await dienst(hass, "zahlung", aktion="ablehnen", id=d["id"], buchung="fg:2"))["ok"]
    assert [v["buchung"] for v in d["zahlung_vorschlaege"]] == ["fg:1"] and d["zahlung_abgelehnt"] == ["fg:2"]
    # den anderen bestätigen: Aufgabe abgehakt, Rechnung an der Buchung
    assert not (await dienst(hass, "zahlung", aktion="zuordnen", id=d["id"], buchung="fg:9"))["ok"]
    assert (await dienst(hass, "zahlung", aktion="zuordnen", id=d["id"], buchung="fg:1"))["ok"]
    aufgabe = d["aufgaben"][0]
    assert d["zahlung"]["manuell"] and aufgabe["erledigt"] and aufgabe["notiz"].startswith(
        "Zugeordnet: bezahlt am 05.12.2026 – Musterbank, 123,45 €")
    assert ka.belege[-1]["buchung"] == "fg:1" and "zahlung_vorschlaege" not in d
    assert "zahlung_abgelehnt" not in kern.ergebnis()["dokumente"][0]  # nicht an die Karte
    # Zuordnung lösen: Aufgabe wieder offen, Buchung verworfen, Rechnung von der Buchung gelöst
    assert (await dienst(hass, "zahlung", aktion="loesen", id=d["id"]))["ok"]
    assert "zahlung" not in d and not aufgabe["erledigt"] and aufgabe["status"] == "offen" and aufgabe["notiz"] == ""
    assert set(d["zahlung_abgelehnt"]) == {"fg:1", "fg:2"}
    assert ka.belege[-1] == {"quelle": "pebs_assistent", "id": d["id"], "entfernen": True}
    await hass.spaeter_ausloesen()
    assert paperless.namen_daten["tags"].get("Bezahlt") not in paperless.dokumente[d["paperless_id"]]["tags"]
    # beide verworfen: kein neuer Vorschlag
    erg = await dienst(hass, "zahlungen_abgleichen")
    assert erg["vorschlaege"] == 0 and not d.get("zahlung_vorschlaege") and not d.get("zahlung")
    assert not (await dienst(hass, "zahlung", aktion="unbekannt", id=d["id"]))["ok"]
    assert not (await dienst(hass, "zahlung", aktion="loesen", id="d000"))["ok"]


@pytest.mark.asyncio
async def test_lastschrift_ohne_aufgabe_wird_erwartet(hass, paperless, webdav):
    """Beitragsrechnung per Lastschrift (keine Zahlungsaufgabe): erst erwartet, nach dem Import abgebucht."""
    kern = await einrichten(hass, paperless, webdav)
    beitrag = {**AUSWERTUNG, "art": "Beitragsrechnung", "titel": "Beitrag Unfallversicherung", "absender": "Muster Versicherung",
               "aufgaben": [{"text": "Beitrag für die Steuererklärung vormerken", "stufe": "sollte"}],
               "handlung": {"stufe": "sollte", "text": "Der Beitrag wird automatisch abgebucht."},
               "eckdaten": [{"name": "Vertragsnummer", "wert": "1234567-8"}, {"name": "Beitrag", "wert": "19,87 €"},
                            {"name": "Fälligkeit", "wert": "11.12.2026 (Lastschrift)"}]}
    monate = [buchung(m, f"2026-{m:02d}-11", -19.87, "Muster Versicherung AG", "Vertrag 1234567-8") for m in (10, 11)]
    ka = FakeKontoauszuege(hass, list(monate))
    d = await ausgewertet(hass, kern, auswertung=beitrag)
    await hass.spaeter_ausloesen()
    assert not d.get("zahlung") and not d.get("zahlung_vorschlaege")  # die Abbuchung vom November ist es nicht
    assert kern.ergebnis()["dokumente"][0]["rechnung"]["text"] == "Lastschrift am 11.12.2026 erwartet"
    ka.buchungen.append(buchung(12, "2026-12-07", -19.87, "Muster Versicherung AG", "Vertrag 1234567-8"))
    hass.bus.async_fire("pebs_kontoauszuege_import", {"neu": 1})
    await hass.spaeter_ausloesen()
    assert d["zahlung"]["buchung"] == "fg:12"
    # die Abbuchung hakt die Steuer-Aufgabe nicht ab; ab 1.66.0 schließt sie die Steuerliste („hat sich erledigt“)
    a = d["aufgaben"][0]
    assert a["status"] == "hat_sich_erledigt" and a.get("mit_steuer") and not a.get("mit_zahlung")


@pytest.mark.asyncio
async def test_dokument_entfernen_loest_rechnung_von_der_buchung(hass, paperless, webdav):
    kern = await einrichten(hass, paperless, webdav)
    ka = FakeKontoauszuege(hass, [buchung(2, "2026-12-05", -123.45, "Stadtwerke Musterstadt", "Rechnung 4711")])
    d = await ausgewertet(hass, kern)
    await hass.spaeter_ausloesen()
    assert d["zahlung"]["beleg"]
    assert (await dienst(hass, "entfernen", id=d["id"]))["ok"]
    assert ka.belege[-1] == {"quelle": "pebs_assistent", "id": d["id"], "entfernen": True}


# ---------------------------------------------------------------- Reiter Zahlungen (ab 1.42.0)

NUR_ZAHLUNG = {**AUSWERTUNG, "aufgaben": [{"text": "123,45 € an Stadtwerke Musterstadt überweisen", "bis": "2026-12-20",
                                           "stufe": "muss"}]}


@pytest.mark.asyncio
async def test_bezahlt_von_hand_archiviert_und_buchung_spaeter(hass, paperless, webdav):
    """„Bezahlt“: Zahlungsaufgabe abgehakt, Dokument abgeschlossen, in Paperless „Bezahlt“. Der Abgleich sucht weiter
    und findet die Überweisung nach dem nächsten Import – dann steht sie auf bezahlt, die Rechnung an der Buchung."""
    kern = await einrichten(hass, paperless, webdav)
    ka = FakeKontoauszuege(hass, [buchung(1, "2026-12-01", -50.0, "Stadtwerke Musterstadt", "Abschlag Dezember")])
    d = await ausgewertet(hass, kern, auswertung=NUR_ZAHLUNG)
    await hass.spaeter_ausloesen()
    st = next(x for x in kern.ergebnis()["dokumente"] if x["id"] == d["id"])["rechnung"]
    assert st["stand"] == "offen" and (st["zweck_name"], st["zweck"]) == ("Rechnungsnummer", "4711")
    assert st["empfaenger"] == "Stadtwerke Musterstadt" and st["betrag"] == 123.45
    u = kern.zahlungen_uebersicht(liste=True)
    assert (u["anzahl"], u["summe"], u["naechste_faelligkeit"]) == (1, 123.45, "2026-12-20")
    assert u["liste"] == [{"titel": "Stromrechnung Dezember 2026", "empfaenger": "Stadtwerke Musterstadt",
                           "betrag": 123.45, "rest": 123.45, "faellig": "2026-12-20", "stand": "offen",
                           "quelle": "dokument"}]
    assert kern.ergebnis()["zahlungen"]["anzahl"] == 1
    sensor = hass.states.get("sensor.pebs_assistent_zu_ueberweisen")
    assert sensor.state == "1" and sensor.attributes["summe"] == 123.45

    erg = await dienst(hass, "zahlung", aktion="bezahlt", id=d["id"])
    assert erg["ok"] and erg["archiviert"] and erg["text"].startswith("Als bezahlt markiert und archiviert"), erg
    a = d["aufgaben"][0]
    assert a["erledigt"] and a["mit_zahlung"]
    assert a["notiz"] == "Von dir als bezahlt markiert (07.12.2026) – die Buchung wird in den Kontoauszügen gesucht"
    assert d["abgeschlossen"] and d["zahlung_archiv"]["abgeschlossen"] and d["zahlung_hand"]["datum"] == "2026-12-07"
    await hass.spaeter_ausloesen()  # Tags und der Abgleich, der die Buchung gleich sucht
    assert paperless.namen_daten["tags"]["Bezahlt"] in paperless.dokumente[d["paperless_id"]]["tags"]
    st = next(x for x in kern.ergebnis()["dokumente"] if x["id"] == d["id"])["rechnung"]
    assert st["stand"] == "markiert" and st["von_hand"]
    assert st["text"] == "Als bezahlt markiert am 07.12.2026 – die Buchung wird in den Kontoauszügen gesucht " \
                         "(bisher bis 01.12.2026)"
    u = kern.zahlungen_uebersicht()
    assert u["anzahl"] == 0 and u["markiert"] == 1 and hass.states.get("sensor.pebs_assistent_zu_ueberweisen").state == "0"

    # die Überweisung kommt mit dem nächsten Export
    ha_attrappe.UHR.vor(days=2)
    ka.buchungen.append(buchung(2, "2026-12-08", -123.45, "Stadtwerke Musterstadt", "Rechnung 4711"))
    hass.bus.async_fire("pebs_kontoauszuege_import", {"neu": 1})
    await hass.spaeter_ausloesen()
    assert d["zahlung"]["buchung"] == "fg:2" and d["zahlung_hand"] and d["abgeschlossen"]
    assert ka.belege[-1]["buchung"] == "fg:2" and ka.belege[-1]["id"] == d["id"]
    assert next(x for x in kern.ergebnis()["dokumente"] if x["id"] == d["id"])["rechnung"]["stand"] == "bezahlt"
    # gefunden: „Wieder offen“ geht nicht mehr, nur „Zuordnung lösen“ – das lässt die Markierung von Hand stehen
    assert not (await dienst(hass, "zahlung", aktion="offen", id=d["id"]))["ok"]
    assert (await dienst(hass, "zahlung", aktion="loesen", id=d["id"]))["ok"]
    assert "zahlung" not in d and d["abgeschlossen"] and d["zahlung_hand"]
    assert (await dienst(hass, "zahlung", aktion="bezahlt", id="d000"))["ok"] is False


@pytest.mark.asyncio
async def test_bezahlt_rueckgaengig_fehlende_buchung_und_keine_zahlung(hass, paperless, webdav):
    kern = await einrichten(hass, paperless, webdav)
    ka = FakeKontoauszuege(hass, [buchung(1, "2026-12-01", -50.0, "Stadtwerke Musterstadt", "Abschlag Dezember")])
    d = await ausgewertet(hass, kern, auswertung=NUR_ZAHLUNG)
    await hass.spaeter_ausloesen()
    a = d["aufgaben"][0]
    kern.aufgabe_aendern({"id": d["id"], "aufgabe": a["id"], "notiz": "Überweisung vorbereitet"})

    # „Bezahlt“ und wieder zurück: Aufgabe offen mit der alten Notiz, Dokument wieder in der Liste, Tag weg
    assert (await dienst(hass, "zahlung", aktion="bezahlt", id=d["id"], datum="2026-12-02"))["ok"]
    assert d["zahlung_hand"]["datum"] == "2026-12-02" and d["abgeschlossen"]
    await hass.spaeter_ausloesen()
    erg = await dienst(hass, "zahlung", aktion="offen", id=d["id"])
    assert erg["ok"] and erg["aufgaben"] == 1
    assert not a["erledigt"] and a["status"] == "offen" and a["notiz"] == "Überweisung vorbereitet"
    assert "mit_zahlung" not in a and not d["abgeschlossen"] and "zahlung_archiv" not in d and "zahlung_hand" not in d
    await hass.spaeter_ausloesen()
    assert paperless.namen_daten["tags"]["Bezahlt"] not in paperless.dokumente[d["paperless_id"]]["tags"]

    # Bezahlt am 02.12., die Kontoauszüge reichen bis zum 10.12. – keine Buchung: Hinweis „fehlt“
    assert (await dienst(hass, "zahlung", aktion="bezahlt", id=d["id"], datum="2026-12-02"))["ok"]
    ha_attrappe.UHR.vor(days=5)
    ka.buchungen.append(buchung(3, "2026-12-10", -9.99, "Musterladen", "Kartenzahlung"))
    hass.bus.async_fire("pebs_kontoauszuege_import", {"neu": 1})
    await hass.spaeter_ausloesen()
    st = next(x for x in kern.ergebnis()["dokumente"] if x["id"] == d["id"])["rechnung"]
    assert st["stand"] == "fehlt" and st["text"] == \
        "Als bezahlt markiert am 02.12.2026 – bis 10.12.2026 keine Buchung in den Kontoauszügen"
    assert kern.zahlungen_uebersicht()["buchung_fehlt"] == 1
    assert hass.states.get("sensor.pebs_assistent_zu_ueberweisen").attributes["buchung_fehlt"] == 1
    # „Als bezahlt markieren“ bei „Buchung fehlt“ (bestaetigen; PayPal, anderes Konto …): kein Hinweis mehr
    assert (await dienst(hass, "zahlung", aktion="bestaetigen", id=d["id"]))["ok"]
    st = next(x for x in kern.ergebnis()["dokumente"] if x["id"] == d["id"])["rechnung"]
    assert st["stand"] == "erledigt" and st["text"].startswith("Von dir als bezahlt bestätigt am 12.12.2026")
    assert kern.zahlungen_uebersicht()["buchung_fehlt"] == 0 and d["abgeschlossen"]

    # die Aufgabe, die „Bezahlt“ abgehakt hat, von Hand wieder öffnen: dann ist es auch nicht bezahlt
    assert (await dienst(hass, "aufgabe", id=d["id"], aufgabe=a["id"], erledigt=False))["ok"]
    assert "zahlung_hand" not in d and not d["abgeschlossen"] and "zahlung_archiv" not in d

    # Keine Zahlung nötig: abgelegt, ohne Tag „Bezahlt“, nicht mehr zu überweisen
    erg = await dienst(hass, "zahlung", aktion="bezahlt", id=d["id"], art="keine")
    assert erg["ok"] and erg["text"] == "Keine Zahlung nötig – erledigt und archiviert."
    await hass.spaeter_ausloesen()
    st = next(x for x in kern.ergebnis()["dokumente"] if x["id"] == d["id"])["rechnung"]
    assert st["stand"] == "keine" and kern.zahlungen_uebersicht()["anzahl"] == 0 and d["abgeschlossen"]
    assert paperless.namen_daten["tags"]["Bezahlt"] not in paperless.dokumente[d["paperless_id"]]["tags"]
    assert not (await dienst(hass, "zahlung", aktion="bezahlt", id=d["id"], art="irgendwie"))["ok"]


def _zahlung_von(kern, d):
    return next(x for x in kern.ergebnis()["dokumente"] if x["id"] == d["id"])


@pytest.mark.asyncio
async def test_nochmals_suchen_ohne_treffer_und_trotzdem_erledigt(hass, paperless, webdav):
    """Ab 1.67.0: „Nochmals suchen“ gleicht ab und sucht weiter gefasst; findet es nichts, beendet „Keine Zahlung
    gefunden – trotzdem erledigt“ die Sache – abgehakt, archiviert, kein „Buchung fehlt“, keine Vorschläge mehr."""
    kern = await einrichten(hass, paperless, webdav)
    ka = FakeKontoauszuege(hass, [buchung(1, "2026-12-01", -50.0, "Stadtwerke Musterstadt", "Abschlag Dezember")])
    d = await ausgewertet(hass, kern, auswertung=NUR_ZAHLUNG)
    await hass.spaeter_ausloesen()
    a = d["aufgaben"][0]
    kern.aufgabe_aendern({"id": d["id"], "aufgabe": a["id"], "notiz": "Überweisung vorbereitet"})
    vorher = len(ka.suchen)
    erg = await dienst(hass, "zahlung", aktion="suchen", id=d["id"])
    assert erg["ok"] and erg["ergebnis"] == "keine", erg
    assert erg["text"].startswith("Keine passende Zahlung gefunden (Kontoauszüge bis 01.12.2026).")
    assert len(ka.suchen) > vorher  # der ganze Abgleich lief
    s = d["zahlung_suche"]
    assert s["zeit"] and (s["bis"], s["treffer"], s["neu"]) == ("2026-12-01", 0, 0)
    eintrag = _zahlung_von(kern, d)
    assert eintrag["zahlung_suche"] == s and eintrag["rechnung"]["stand"] == "offen"

    erg = await dienst(hass, "zahlung", aktion="erledigt", id=d["id"])
    assert erg == {"ok": True, "text": "Als erledigt abgehakt und archiviert – ohne Buchung, kein Hinweis mehr.",
                   "archiviert": True}
    assert a["status"] == "erledigt" and a["erledigt"] and a["mit_zahlung"]
    assert a["notiz"] == "Keine Zahlung gefunden – von dir am 07.12.2026 als erledigt bestätigt"
    h = d["zahlung_hand"]
    assert (h["bestaetigt"], h["grund"], h["art"], h["aufgaben"]) == ("2026-12-07", "nicht_gefunden", "ueberwiesen",
                                                                       [a["id"]])
    assert d["abgeschlossen"] and d["zahlung_archiv"]["abgeschlossen"]
    st = _zahlung_von(kern, d)["rechnung"]
    assert st["stand"] == "erledigt" and st["text"] == "Keine Zahlung gefunden – von dir am 07.12.2026 als erledigt bestätigt"
    assert kern.zahlungen_uebersicht()["anzahl"] == 0
    await hass.spaeter_ausloesen()
    assert paperless.namen_daten["tags"]["Bezahlt"] in paperless.dokumente[d["paperless_id"]]["tags"]

    # zwei Wochen später: kein „Buchung fehlt“, und ein unsicherer Treffer kommt nicht mehr als Vorschlag
    ha_attrappe.UHR.vor(days=14)
    ka.buchungen.append(buchung(2, "2026-12-18", -123.45, "Online-Shop", "Bestellung 99"))
    hass.bus.async_fire("pebs_kontoauszuege_import", {"neu": 1})
    await hass.spaeter_ausloesen()
    assert _zahlung_von(kern, d)["rechnung"]["stand"] == "erledigt" and not d.get("zahlung_vorschlaege")
    assert kern.zahlungen_uebersicht()["buchung_fehlt"] == 0
    # … sicher Gefundenes zählt aber weiter (still unter „Bezahlt & archiviert“)
    ka.buchungen.append(buchung(3, "2026-12-19", -123.45, "Stadtwerke Musterstadt", "Rechnung 4711"))
    hass.bus.async_fire("pebs_kontoauszuege_import", {"neu": 1})
    await hass.spaeter_ausloesen()
    assert d["zahlung"]["buchung"] == "fg:3" and _zahlung_von(kern, d)["rechnung"]["stand"] == "bezahlt"
    assert (await dienst(hass, "zahlung", aktion="erledigt", id=d["id"]))["text"].startswith("Schon bezahlt")
    assert (await dienst(hass, "zahlung", aktion="suchen", id=d["id"]))["ergebnis"] == "bezahlt"

    # „Wieder offen“ nach „trotzdem erledigt“: Aufgabe offen mit der alten Notiz, Dokument zurück in der Liste
    assert (await dienst(hass, "zahlung", aktion="loesen", id=d["id"]))["ok"]
    erg = await dienst(hass, "zahlung", aktion="offen", id=d["id"])
    assert erg["ok"] and erg["aufgaben"] == 1
    assert not a["erledigt"] and a["status"] == "offen" and a["notiz"] == "Überweisung vorbereitet"
    assert "zahlung_hand" not in d and not d["abgeschlossen"] and "zahlung_archiv" not in d


@pytest.mark.asyncio
async def test_nochmals_suchen_findet_mehr_als_der_abgleich(hass, paperless, webdav):
    """Ab 1.67.0: Monatlich derselbe Betrag an die Stadtwerke (wiederkehrend) – der Abgleich nimmt nur eine Abbuchung
    nahe der Fälligkeit. „Nochmals suchen“ schlägt die frühere vor; die Treffer bleiben beim nächsten Abgleich stehen,
    verworfene kommen nicht wieder, „Keine davon – trotzdem erledigt“ beendet die Sache."""
    kern = await einrichten(hass, paperless, webdav)
    monate = [buchung(m, f"2026-{m:02d}-03", -123.45, "Stadtwerke Musterstadt", "Abschlag") for m in (10, 11, 12)]
    ka = FakeKontoauszuege(hass, list(monate))
    ohne_nummer = {**NUR_ZAHLUNG, "eckdaten": [{"name": "Betrag", "wert": "123,45 €"}]}  # ohne Rechnungsnummer
    d = await ausgewertet(hass, kern, auswertung=ohne_nummer)
    await hass.spaeter_ausloesen()
    assert not d.get("zahlung") and not d.get("zahlung_vorschlaege")  # 17 Tage vor der Fälligkeit: zu weit weg
    erg = await dienst(hass, "zahlung", aktion="suchen", id=d["id"])
    assert erg["ok"] and erg["ergebnis"] == "vorschlag", erg
    assert erg["text"] == "1 mögliche Zahlung gefunden (Kontoauszüge bis 03.12.2026) – bitte bestätigen oder verwerfen."
    v = d["zahlung_vorschlaege"]
    assert [(x["buchung"], x["suche"], x["grund"]) for x in v] == [("fg:12", True, "Betrag auf den Cent, Empfänger passt")]
    assert d["zahlung_suche"]["treffer"] == 1 and _zahlung_von(kern, d)["rechnung"]["stand"] == "vorschlag"
    # der nächste Abgleich lässt den Treffer stehen; eine zweite Suche bringt ihn nicht doppelt
    hass.bus.async_fire("pebs_kontoauszuege_import", {"neu": 0})
    await hass.spaeter_ausloesen()
    assert [x["buchung"] for x in d["zahlung_vorschlaege"]] == ["fg:12"]
    erg = await dienst(hass, "zahlung", aktion="suchen", id=d["id"])
    assert erg["ergebnis"] == "vorschlag" and [x["buchung"] for x in d["zahlung_vorschlaege"]] == ["fg:12"]
    # verworfen: weg, auch nach Abgleich und neuer Suche
    assert (await dienst(hass, "zahlung", aktion="ablehnen", id=d["id"], buchung="fg:12"))["ok"]
    hass.bus.async_fire("pebs_kontoauszuege_import", {"neu": 0})
    await hass.spaeter_ausloesen()
    erg = await dienst(hass, "zahlung", aktion="suchen", id=d["id"])
    assert erg["ergebnis"] == "keine" and not d.get("zahlung_vorschlaege") and d["zahlung_suche"]["treffer"] == 0
    # ein Treffer aus der Suche lässt sich zuordnen wie jeder Vorschlag
    ka.buchungen.append(buchung(13, "2026-12-04", -128.45, "Stadtwerke Musterstadt", "Zahlung mit Gebuehr"))
    erg = await dienst(hass, "zahlung", aktion="suchen", id=d["id"])
    assert erg["ergebnis"] == "vorschlag" and [x["buchung"] for x in d["zahlung_vorschlaege"]] == ["fg:13"]
    assert d["zahlung_vorschlaege"][0]["grund"] == "Empfänger passt, Betrag 128,45 € statt 123,45 €"
    assert (await dienst(hass, "zahlung", aktion="zuordnen", id=d["id"], buchung="fg:13"))["ok"]
    assert d["zahlung"]["manuell"] and d["aufgaben"][0]["erledigt"] and "zahlung_vorschlaege" not in d
    # Zuordnung wieder lösen, neu suchen und dann „Keine davon – trotzdem erledigt“
    assert (await dienst(hass, "zahlung", aktion="loesen", id=d["id"]))["ok"]
    ka.buchungen.append(buchung(14, "2026-12-05", -123.45, "Stadtwerke Musterstadt", "Abschlag Januar"))
    assert (await dienst(hass, "zahlung", aktion="suchen", id=d["id"]))["ergebnis"] == "vorschlag"
    assert (await dienst(hass, "zahlung", aktion="erledigt", id=d["id"]))["ok"]
    assert "zahlung_vorschlaege" not in d and d["zahlung_hand"]["grund"] == "nicht_gefunden"
    hass.bus.async_fire("pebs_kontoauszuege_import", {"neu": 0})
    await hass.spaeter_ausloesen()
    assert not d.get("zahlung_vorschlaege") and _zahlung_von(kern, d)["rechnung"]["stand"] == "erledigt"


@pytest.mark.asyncio
async def test_nochmals_suchen_gleicht_zuerst_ab_und_prueft(hass, paperless, webdav):
    """Ab 1.67.0: Die Suche gleicht zuerst ab – eine neue Buchung mit Rechnungsnummer wird wie immer zugeordnet. Ohne
    peBs Kontoauszüge, ohne Betrag, bei „Keine Zahlung nötig“ oder einem Doppel sucht sie nicht."""
    kern = await einrichten(hass, paperless, webdav)
    d = await ausgewertet(hass, kern, auswertung=NUR_ZAHLUNG)
    erg = await dienst(hass, "zahlung", aktion="suchen", id=d["id"])
    assert not erg["ok"] and "nicht eingerichtet" in erg["fehler"]
    ka = FakeKontoauszuege(hass, [buchung(1, "2026-12-01", -50.0, "Stadtwerke Musterstadt", "Abschlag Dezember")])
    await hass.spaeter_ausloesen()
    ka.buchungen.append(buchung(2, "2026-12-06", -123.45, "Stadtwerke Musterstadt", "Rechnung 4711"))  # ohne Import
    erg = await dienst(hass, "zahlung", aktion="suchen", id=d["id"])
    assert erg == {"ok": True, "ergebnis": "bezahlt",
                   "text": "Zahlung gefunden: 123,45 € am 06.12.2026 – bezahlt und archiviert."}
    assert d["zahlung"]["buchung"] == "fg:2" and d["abgeschlossen"] and "zahlung_suche" not in d
    # „Keine Zahlung nötig“: nicht suchen
    d2 = await ausgewertet(hass, kern, name="Zweite.pdf", auswertung={**NUR_ZAHLUNG, "titel": "Zweite Rechnung",
        "eckdaten": [{"name": "Betrag", "wert": "77,00 €"}, {"name": "Rechnungsnummer", "wert": "5813"}],
        "aufgaben": [{"text": "77,00 € an Stadtwerke Musterstadt überweisen", "bis": "2026-12-20", "stufe": "muss"}]})
    assert (await dienst(hass, "zahlung", aktion="bezahlt", id=d2["id"], art="keine"))["ok"]
    erg = await dienst(hass, "zahlung", aktion="suchen", id=d2["id"])
    assert not erg["ok"] and "Keine Zahlung nötig" in erg["fehler"]
    # ohne erkannten Betrag
    d3 = await ausgewertet(hass, kern, name="Dritte.pdf", auswertung={**NUR_ZAHLUNG, "titel": "Ohne Betrag",
        "zusammenfassung": "Bitte überweisen.", "eckdaten": [],
        "aufgaben": [{"text": "Rechnung an Stadtwerke Musterstadt überweisen", "stufe": "muss"}]})
    erg = await dienst(hass, "zahlung", aktion="suchen", id=d3["id"])
    assert not erg["ok"] and "Ohne erkannten Betrag" in erg["fehler"]
    assert not (await dienst(hass, "zahlung", aktion="suchen", id="d000"))["ok"]
    assert "suchen, erledigt" in (await dienst(hass, "zahlung", aktion="irgendwas", id=d["id"]))["fehler"]


@pytest.mark.asyncio
async def test_zahlungsaufgabe_ohne_tun_heisst_keine_zahlung(hass, paperless, webdav):
    """Ab 1.59.0: Zahlungsaufgabe mit „hat sich erledigt“, „nein – mache ich nicht“ oder „ignoriert“ abgeschlossen –
    keine Zahlung: keine Suche nach der Buchung, kein „Buchung fehlt“, keine unsicheren Vorschläge. Auch nach „Als
    bezahlt markieren“: umentschieden heißt keine Zahlung nötig."""
    kern = await einrichten(hass, paperless, webdav)
    ka = FakeKontoauszuege(hass, [buchung(1, "2026-12-01", -50.0, "Stadtwerke Musterstadt", "Abschlag Dezember")])
    d = await ausgewertet(hass, kern, auswertung=NUR_ZAHLUNG)
    await hass.spaeter_ausloesen()
    a = d["aufgaben"][0]
    d["zahlung_vorschlaege"] = [{"buchung": "fg:1", "grund": "gleicher Empfänger"}]  # unsicher
    assert (await dienst(hass, "aufgabe", id=d["id"], aufgabe=a["id"], status="hat_sich_erledigt"))["ok"]
    assert "zahlung_vorschlaege" not in d
    st = next(x for x in kern.ergebnis()["dokumente"] if x["id"] == d["id"])["rechnung"]
    assert st["stand"] == "keine" and st["text"] == \
        "Keine Zahlung – Zahlungsaufgabe am 07.12.2026 als „nichts zu tun“ abgeschlossen"
    assert kern.zahlungen_uebersicht()["anzahl"] == 0
    # eine Woche später reichen die Kontoauszüge weiter: kein Hinweis, keine neuen Vorschläge
    ha_attrappe.UHR.vor(days=8)
    ka.buchungen.append(buchung(3, "2026-12-14", -9.99, "Musterladen", "Kartenzahlung"))
    hass.bus.async_fire("pebs_kontoauszuege_import", {"neu": 1})
    await hass.spaeter_ausloesen()
    st = next(x for x in kern.ergebnis()["dokumente"] if x["id"] == d["id"])["rechnung"]
    assert st["stand"] == "keine" and "zahlung_vorschlaege" not in d
    assert kern.zahlungen_uebersicht()["buchung_fehlt"] == 0
    # doch erledigt: jetzt abgehakt – die Buchung wird ab heute gesucht
    await dienst(hass, "aufgabe", id=d["id"], aufgabe=a["id"], status="erledigt")
    st = next(x for x in kern.ergebnis()["dokumente"] if x["id"] == d["id"])["rechnung"]
    assert st["stand"] == "markiert" and st["markiert"] == "2026-12-15"

    # „Als bezahlt markieren“, dann umentschieden auf „ignoriert“: keine Zahlung nötig, abgelegt bleibt es
    await dienst(hass, "aufgabe", id=d["id"], aufgabe=a["id"], erledigt=False)
    assert (await dienst(hass, "zahlung", aktion="bezahlt", id=d["id"]))["ok"]
    assert a["mit_zahlung"] and d["zahlung_hand"]["art"] == "ueberwiesen" and d["abgeschlossen"]
    assert (await dienst(hass, "aufgabe", id=d["id"], aufgabe=a["id"], status="ignoriert"))["ok"]
    assert d["zahlung_hand"]["art"] == "keine" and d["abgeschlossen"]
    st = next(x for x in kern.ergebnis()["dokumente"] if x["id"] == d["id"])["rechnung"]
    assert st["stand"] == "keine" and st["text"] == "Keine Zahlung nötig – von dir am 15.12.2026 markiert"
    await hass.spaeter_ausloesen()
    tags = paperless.namen_daten["tags"]  # „Bezahlt“ nicht am Dokument (angelegt wird der Tag dafür gar nicht erst)
    assert "Bezahlt" not in tags or tags["Bezahlt"] not in paperless.dokumente[d["paperless_id"]]["tags"]


# ---------------------------------------------------------------- Bar bezahlt (ab 1.71.0)

BAR_BELEG = {**AUSWERTUNG, "art": "Restaurantrechnung", "titel": "Pizzeria Muster – Rechnung", "absender": "Pizzeria Muster",
             "datum": "2026-12-05", "zusammenfassung": "Rechnung über 18,60 € für zwei Pizzen. Bar bezahlt.",
             "handlung": {"stufe": "nein", "text": "Bar bezahlter Beleg – nichts zu tun."}, "aufgaben": [],
             "eckdaten": [{"name": "Betrag", "wert": "18,60 €"}, {"name": "Rechnungsnummer", "wert": "77412"},
                          {"name": "Zahlart", "wert": "bar"}],
             "paperless": {**AUSWERTUNG["paperless"], "titel": "Pizzeria Muster – Rechnung",
                           "korrespondent": "Pizzeria Muster", "dokumenttyp": "Kassenzettel"}}


@pytest.mark.asyncio
async def test_bar_bezahlt_von_hand(hass, paperless, webdav):
    """Ab 1.71.0: „Bar bezahlt“ hakt ab, archiviert und setzt in Paperless „Bezahlt“ – ohne Suche nach einer Buchung:
    keine unsicheren Vorschläge, kein „Buchung fehlt“, „Nochmals suchen“ geht nicht. „Rückgängig“ ohne Markierung davor
    ist „Wieder offen“."""
    from datetime import date  # noqa: PLC0415

    from custom_components.pebs_assistent import logik  # noqa: PLC0415
    kern = await einrichten(hass, paperless, webdav)
    ka = FakeKontoauszuege(hass, [buchung(1, "2026-12-01", -50.0, "Stadtwerke Musterstadt", "Abschlag Dezember")])
    d = await ausgewertet(hass, kern, auswertung=NUR_ZAHLUNG)
    await hass.spaeter_ausloesen()
    a = d["aufgaben"][0]
    erg = await dienst(hass, "zahlung", aktion="bezahlt", id=d["id"], art="bar")
    assert erg == {"ok": True, "text": "Bar bezahlt und archiviert – es wird keine Buchung gesucht.", "archiviert": True}
    assert a["erledigt"] and a["mit_zahlung"] and a["notiz"] == "Bar bezahlt – von dir am 07.12.2026 markiert"
    assert d["abgeschlossen"] and d["zahlung_archiv"]["grund"] == "bar" and "vorher" not in d["zahlung_hand"]
    st = _zahlung_von(kern, d)["rechnung"]
    assert st["stand"] == "bar" and st["bar"] == "hand" and st["text"] == "Bar bezahlt – von dir am 07.12.2026 markiert"
    await hass.spaeter_ausloesen()
    assert paperless.namen_daten["tags"]["Bezahlt"] in paperless.dokumente[d["paperless_id"]]["tags"]
    # eine Woche später: eine Kartenzahlung über genau den Betrag – ohne „bar“ wäre sie ein Vorschlag
    ha_attrappe.UHR.vor(days=8)
    ka.buchungen.append(buchung(3, "2026-12-14", -123.45, "Musterladen", "Kartenzahlung"))
    probe = logik.zahlung_finden(logik.rechnung_aus_dokument(d), [logik.buchung_vorbereiten(ka.buchungen[-1])],
                                 vergeben=set(), abgelehnt=set(), haeufig=set(), fremde_nummern=set(),
                                 heute=date(2026, 12, 15))
    assert probe["stand"] == "vorschlag"
    hass.bus.async_fire("pebs_kontoauszuege_import", {"neu": 1})
    await hass.spaeter_ausloesen()
    assert "zahlung_vorschlaege" not in d and _zahlung_von(kern, d)["rechnung"]["stand"] == "bar"
    u = kern.zahlungen_uebersicht()
    assert u["anzahl"] == 0 and u["buchung_fehlt"] == 0 and u["staende"].get("bar") == 1
    erg = await dienst(hass, "zahlung", aktion="suchen", id=d["id"])
    assert not erg["ok"] and "Bar bezahlt" in erg["fehler"]
    # Rückgängig ohne Markierung davor: wie „Wieder offen“
    erg = await dienst(hass, "zahlung", aktion="bar_zurueck", id=d["id"])
    assert erg["ok"] and erg["text"] == "Wieder offen – steht unter „Zu überweisen“."
    assert "zahlung_hand" not in d and not d["abgeschlossen"] and not a["erledigt"]


@pytest.mark.asyncio
async def test_bar_bezahlt_nach_als_bezahlt_markieren(hass, paperless, webdav):
    """Ab 1.71.0: Aus „Bezahlt – Buchung wird gesucht“ heraus „Bar bezahlt“ – die Suche endet, die abgehakte Aufgabe
    bekommt die neue Notiz. „Rückgängig“ holt die Markierung davor samt Notiz zurück."""
    kern = await einrichten(hass, paperless, webdav)
    FakeKontoauszuege(hass, [buchung(1, "2026-12-01", -50.0, "Stadtwerke Musterstadt", "Abschlag Dezember")])
    d = await ausgewertet(hass, kern, auswertung=NUR_ZAHLUNG)
    await hass.spaeter_ausloesen()
    a = d["aufgaben"][0]
    assert (await dienst(hass, "zahlung", aktion="bezahlt", id=d["id"]))["ok"]
    alt_notiz = a["notiz"]
    assert _zahlung_von(kern, d)["rechnung"]["stand"] == "markiert"
    erg = await dienst(hass, "zahlung", aktion="bezahlt", id=d["id"], art="bar")
    assert erg["ok"] and erg["text"] == "Bar bezahlt und archiviert – es wird keine Buchung gesucht."
    assert d["zahlung_hand"]["vorher"]["art"] == "ueberwiesen"
    assert a["notiz"] == "Bar bezahlt – von dir am 07.12.2026 markiert"
    assert _zahlung_von(kern, d)["rechnung"]["stand"] == "bar"
    assert (await dienst(hass, "zahlung", aktion="bezahlt", id=d["id"], art="bar"))["ok"]  # zweimal getippt
    assert d["zahlung_hand"]["vorher"]["art"] == "ueberwiesen"
    erg = await dienst(hass, "zahlung", aktion="bar_zurueck", id=d["id"])
    assert erg["ok"] and erg["text"].startswith("Zurückgenommen – Als bezahlt markiert am 07.12.2026"), erg
    assert d["zahlung_hand"]["art"] == "ueberwiesen" and "vorher" not in d["zahlung_hand"] and a["notiz"] == alt_notiz
    assert d["abgeschlossen"] and _zahlung_von(kern, d)["rechnung"]["stand"] == "markiert"
    assert not (await dienst(hass, "zahlung", aktion="bar_zurueck", id=d["id"]))["ok"]  # nicht (mehr) bar
    assert not (await dienst(hass, "zahlung", aktion="bezahlt", id=d["id"], art="irgendwie"))["ok"]
    assert "nicht_bar, bar_zurueck" in (await dienst(hass, "zahlung", aktion="irgendwas", id=d["id"]))["fehler"]


@pytest.mark.asyncio
async def test_bar_laut_beleg_und_doch_nicht_bar(hass, paperless, webdav):
    """Ab 1.71.0: Laut Auswertung bar bezahlt – nicht zu überweisen, keine Suche, keine unsicheren Vorschläge (auch
    nicht nach „Als bezahlt markieren“). „Doch nicht bar bezahlt“ macht daraus eine Rechnung wie jede andere,
    „Rückgängig“ erkennt sie wieder als bar."""
    kern = await einrichten(hass, paperless, webdav)
    ka = FakeKontoauszuege(hass, [buchung(1, "2026-12-01", -50.0, "Stadtwerke Musterstadt", "Abschlag Dezember")])
    d = await ausgewertet(hass, kern, name="Pizzeria.pdf", auswertung=BAR_BELEG)
    await hass.spaeter_ausloesen()
    st = _zahlung_von(kern, d)["rechnung"]
    assert st["stand"] == "bar" and st["bar"] == "beleg"
    assert st["text"] == "Laut Beleg bar bezahlt – keine Buchung zu erwarten"
    assert kern.zahlungen_uebersicht()["anzahl"] == 0 and _zahlung_von(kern, d)["nichts_grund"] != "zahlung"
    # eine Kartenzahlung über genau den Betrag – kein Vorschlag, auch nicht nach „Als bezahlt markieren“
    ka.buchungen.append(buchung(2, "2026-12-05", -18.6, "Musterladen", "Kartenzahlung"))
    hass.bus.async_fire("pebs_kontoauszuege_import", {"neu": 1})
    await hass.spaeter_ausloesen()
    assert "zahlung_vorschlaege" not in d
    assert (await dienst(hass, "zahlung", aktion="bezahlt", id=d["id"]))["ok"]
    await hass.spaeter_ausloesen()
    assert "zahlung_vorschlaege" not in d and _zahlung_von(kern, d)["rechnung"]["stand"] == "bar"
    assert not (await dienst(hass, "zahlung", aktion="suchen", id=d["id"]))["ok"]
    # „Doch nicht bar bezahlt“: wie jede andere Rechnung – hier als bezahlt markiert, die Kartenzahlung als Vorschlag
    erg = await dienst(hass, "zahlung", aktion="nicht_bar", id=d["id"])
    assert erg["ok"] and d["bar_nein"] and erg["stand"] == "markiert", erg
    await hass.spaeter_ausloesen()
    assert _zahlung_von(kern, d)["rechnung"]["stand"] == "vorschlag"
    erg = await dienst(hass, "zahlung", aktion="nicht_bar", id=d["id"], zurueck=True)
    assert erg == {"ok": True, "stand": "bar", "text": "Wieder laut Beleg bar bezahlt."}
    assert "bar_nein" not in d and "zahlung_vorschlaege" not in d
    await hass.spaeter_ausloesen()
    assert "zahlung_vorschlaege" not in d and _zahlung_von(kern, d)["rechnung"]["stand"] == "bar"


@pytest.mark.asyncio
async def test_gefundene_zahlung_archiviert_nur_ohne_weitere_aufgaben(hass, paperless, webdav):
    """Gefunden heißt bezahlt: ist am Dokument sonst nichts offen, wird es abgeschlossen; „Zuordnung lösen“ holt es
    zurück. Mit einer weiteren offenen Aufgabe bleibt es in der Liste."""
    kern = await einrichten(hass, paperless, webdav)
    ka = FakeKontoauszuege(hass, [buchung(2, "2026-12-05", -123.45, "Stadtwerke Musterstadt", "Rechnung 4711")])
    d = await ausgewertet(hass, kern, auswertung=NUR_ZAHLUNG)
    await hass.spaeter_ausloesen()
    assert d["zahlung"]["buchung"] == "fg:2" and d["abgeschlossen"] and d["zahlung_archiv"]["grund"] == "gefunden"
    assert (await dienst(hass, "zahlung", aktion="loesen", id=d["id"]))["ok"]
    assert not d["abgeschlossen"] and "zahlung_archiv" not in d and not d["aufgaben"][0]["erledigt"]
    assert ka.belege[-1] == {"quelle": "pebs_assistent", "id": d["id"], "entfernen": True}

    zwei = await ausgewertet(hass, kern, name="Zweite.pdf", auswertung={**AUSWERTUNG, "titel": "Rechnung 4712",
                             "eckdaten": [{"name": "Betrag", "wert": "60,00 €"}, {"name": "Rechnungsnummer",
                                                                                 "wert": "4712"}],
                             "aufgaben": [{"text": "60,00 € überweisen", "stufe": "muss"},
                                          {"text": "Zählerstand im Januar melden", "stufe": "sollte"}]})
    ka.buchungen.append(buchung(4, "2026-12-06", -60.0, "Stadtwerke Musterstadt", "Rechnung 4712"))
    await dienst(hass, "zahlungen_abgleichen")
    assert zwei["zahlung"]["buchung"] == "fg:4" and not zwei.get("abgeschlossen")
    assert zwei["zahlung_archiv"]["offen"] == 1 and not zwei["zahlung_archiv"]["abgeschlossen"]



SCAN = {**NUR_ZAHLUNG, "absender": "Stadtwerke Musterstadt GmbH",
        "aufgaben": [{"text": "123,45 € überweisen (Rechnung 4711)", "bis": "2026-12-20", "stufe": "muss"}]}


@pytest.mark.asyncio
async def test_doppelte_rechnung_wird_aussortiert(hass, paperless, webdav):
    """Ab 1.63.0: dieselbe Rechnung zweimal (etwa direkt in Paperless und noch einmal über den Assistenten) – die zweite
    wird aussortiert: Zahlungsaufgabe „hat sich erledigt“, archiviert, nicht in Summe, Sensor und Kostenaufstellung; die
    Buchung bekommt die behaltene. „Nicht doppelt“ holt sie zurück – dann sortiert die Erkennung das Paar nicht wieder aus."""
    kern = await einrichten(hass, paperless, webdav)
    ka = FakeKontoauszuege(hass, [buchung(1, "2026-12-01", -50.0, "Stadtwerke Musterstadt", "Abschlag Dezember")])
    a = await ausgewertet(hass, kern, auswertung=NUR_ZAHLUNG)
    ha_attrappe.UHR.vor(hours=2)
    b = await ausgewertet(hass, kern, name="Scan.pdf", auswertung=SCAN)
    await hass.spaeter_ausloesen()
    d = b["zahlung_doppelt"]
    assert d["von"] == a["id"] and not d["hand"]
    assert d["grund"] == "gleiche Nummer, gleicher Betrag, gleiches Rechnungsdatum"
    aufgabe = b["aufgaben"][0]
    assert aufgabe["status"] == "hat_sich_erledigt" and aufgabe["erledigt"] and aufgabe["mit_doppelt"]
    assert aufgabe["notiz"] == "Doppelt – dieselbe Zahlung wie „Stromrechnung Dezember 2026“ (bezahlt wird dort)"
    assert b["abgeschlossen"] and b["zahlung_archiv"]["grund"] == "doppelt"
    assert "zahlung_doppelt" not in a and not a["aufgaben"][0]["erledigt"] and not a.get("abgeschlossen")
    st = next(x for x in kern.ergebnis()["dokumente"] if x["id"] == b["id"])["rechnung"]
    assert st["stand"] == "doppelt" and st["doppelt_von"] == a["id"] and st["doppelt_zu"]["id"] == a["id"]
    assert st["text"] == ("Doppelt – dieselbe Zahlung wie „Stromrechnung Dezember 2026“ (Stadtwerke Musterstadt, "
                          "123,45 €), automatisch aussortiert")
    assert st["doppelt_zu"]["stand"] == "offen" and st["doppelt_zu"]["titel"] == "Stromrechnung Dezember 2026"
    u = kern.zahlungen_uebersicht()
    assert (u["anzahl"], u["summe"], u["doppelt"]) == (1, 123.45, 1)
    sensor = hass.states.get("sensor.pebs_assistent_zu_ueberweisen")
    assert sensor.state == "1" and sensor.attributes["summe"] == 123.45 and sensor.attributes["doppelt"] == 1
    belege = await dienst(hass, "kosten_belege")
    assert [x["id"] for x in belege["dokumente"]] == [a["id"]]  # zählt in der Kostenaufstellung nicht zweimal
    assert not (await dienst(hass, "zahlung", aktion="bezahlt", id=b["id"]))["ok"]  # bezahlt wird die andere

    # die Überweisung kommt: die Buchung bekommt die behaltene Rechnung, das Doppel bleibt aussortiert
    ha_attrappe.UHR.vor(days=2)
    ka.buchungen.append(buchung(2, "2026-12-08", -123.45, "Stadtwerke Musterstadt", "Rechnung 4711"))
    hass.bus.async_fire("pebs_kontoauszuege_import", {"neu": 1})
    await hass.spaeter_ausloesen()
    assert a["zahlung"]["buchung"] == "fg:2" and "zahlung" not in b and b["zahlung_doppelt"]["von"] == a["id"]
    st = next(x for x in kern.ergebnis()["dokumente"] if x["id"] == b["id"])["rechnung"]
    assert st["stand"] == "doppelt" and st["doppelt_zu"]["stand"] == "bezahlt"

    # „Nicht doppelt“: zurück in die Liste, Aufgabe wieder offen (alte Notiz) – und es bleibt so
    erg = await dienst(hass, "zahlung", aktion="nicht_doppelt", id=b["id"])
    assert erg["ok"] and erg["aufgaben"] == 1 and erg["text"] == "Nicht doppelt – steht wieder unter „Zu überweisen“."
    assert "zahlung_doppelt" not in b and b["doppelt_nein"] == [a["id"]] and not b["abgeschlossen"]
    assert aufgabe["status"] == "offen" and not aufgabe["erledigt"] and aufgabe["notiz"] == ""
    assert "mit_doppelt" not in aufgabe and "zahlung_archiv" not in b
    await dienst(hass, "zahlungen_abgleichen")
    assert "zahlung_doppelt" not in b and kern.zahlungen_uebersicht()["anzahl"] == 1

    # von Hand als doppelt markieren (Knopf „Doppelt“ und die andere Zahlung wählen)
    erg = await dienst(hass, "zahlung", aktion="doppelt", id=b["id"], von=a["id"])
    assert erg["ok"] and erg["archiviert"] and erg["von"] == a["id"]
    assert erg["text"] == "Als doppelt aussortiert und archiviert – bezahlt wird nur die andere."
    assert b["zahlung_doppelt"]["hand"] and "doppelt_nein" not in b and b["abgeschlossen"]
    st = next(x for x in kern.ergebnis()["dokumente"] if x["id"] == b["id"])["rechnung"]
    assert st["text"].endswith("von dir aussortiert") and st["doppelt_grund"] == "von dir als doppelt markiert"
    assert kern.zahlungen_uebersicht()["anzahl"] == 0
    # nicht zu sich selbst, nicht die schon bezahlte, nicht ohne die andere, nicht im Kreis
    assert not (await dienst(hass, "zahlung", aktion="doppelt", id=b["id"], von=b["id"]))["ok"]
    assert not (await dienst(hass, "zahlung", aktion="doppelt", id=a["id"], von=b["id"]))["ok"]
    assert not (await dienst(hass, "zahlung", aktion="doppelt", id=b["id"]))["ok"]
    # die Aufgabe von Hand wieder öffnen: dann ist es auch nicht mehr doppelt (und bleibt es)
    assert (await dienst(hass, "aufgabe", id=b["id"], aufgabe=aufgabe["id"], erledigt=False))["ok"]
    assert "zahlung_doppelt" not in b and b["doppelt_nein"] == [a["id"]] and not b["abgeschlossen"]
    # „Wieder offen“ bei einem Doppel heißt „Nicht doppelt“
    assert (await dienst(hass, "zahlung", aktion="doppelt", id=b["id"], von=a["id"]))["ok"]
    erg = await dienst(hass, "zahlung", aktion="offen", id=b["id"])
    assert erg["ok"] and erg["text"].startswith("Nicht doppelt") and "zahlung_doppelt" not in b


@pytest.mark.asyncio
async def test_doppel_ohne_kontoauszuege_und_wenn_die_behaltene_fehlt(hass, paperless, webdav):
    """Ohne peBs Kontoauszüge wird gleich nach der Auswertung aussortiert. Fehlt die behaltene Rechnung später
    (entfernt), kommt das Doppel zurück; zeigt sie selbst auf eine andere, zeigt das Doppel dorthin."""
    kern = await einrichten(hass, paperless, webdav)
    a = await ausgewertet(hass, kern, auswertung=NUR_ZAHLUNG)
    ha_attrappe.UHR.vor(hours=2)
    b = await ausgewertet(hass, kern, name="Scan.pdf", auswertung=SCAN)
    assert b["zahlung_doppelt"]["von"] == a["id"] and b["abgeschlossen"]
    assert kern.zahlungen_uebersicht()["anzahl"] == 1
    # eine dritte, von Hand als Doppel von b markiert, zeigt nach dem nächsten Blick auf a
    ha_attrappe.UHR.vor(hours=2)
    c = await ausgewertet(hass, kern, name="Mail.pdf", auswertung={**SCAN, "datum": "2026-11-01"})
    assert "zahlung_doppelt" not in c  # einen Monat früher: von selbst nicht
    assert (await dienst(hass, "zahlung", aktion="doppelt", id=c["id"], von=b["id"]))["ok"]
    assert c["zahlung_doppelt"]["von"] == a["id"]  # b ist selbst ein Doppel – es gilt die, die bleibt
    # a wird entfernt: beide kommen zurück
    assert (await dienst(hass, "entfernen", id=a["id"]))["ok"]
    assert kern._doppelte_pruefen() == 0
    for x in (b, c):
        assert "zahlung_doppelt" not in x and not x["abgeschlossen"] and not x["aufgaben"][0]["erledigt"]
        assert "doppelt_nein" not in x
    assert kern.zahlungen_uebersicht()["anzahl"] == 2

@pytest.mark.asyncio
async def test_schon_bezahltes_wird_einmal_nachgezogen(hass, paperless, webdav):
    """Nach dem Update: was schon bezahlt ist und sonst nichts offen hat, wird einmal archiviert – danach nicht noch
    einmal (wer es wieder öffnet, bleibt dabei)."""
    kern = await einrichten(hass, paperless, webdav)
    FakeKontoauszuege(hass, [buchung(2, "2026-12-05", -123.45, "Stadtwerke Musterstadt", "Rechnung 4711")])
    d = await ausgewertet(hass, kern, auswertung=NUR_ZAHLUNG)
    await hass.spaeter_ausloesen()
    # Stand wie vor 1.42.0: bezahlt gefunden, aber nicht abgeschlossen
    d.pop("zahlung_archiv")
    d["abgeschlossen"] = ""
    kern.daten["zahlungen"] = {}
    kern._zahlungen_nachziehen()
    assert d["abgeschlossen"] and d["zahlung_archiv"]["grund"] == "nachgezogen"
    assert kern.daten["zahlungen"]["archiv_v"] == 1 and kern.daten["zahlungen"]["nachgezogen"] == 1
    d["abgeschlossen"] = ""  # selbst wieder geöffnet
    kern._zahlungen_nachziehen()
    assert not d["abgeschlossen"]


@pytest.mark.asyncio
async def test_kontoauszug_suchen_fuer_claude(hass, paperless, webdav):
    await einrichten(hass, paperless, webdav)
    assert not (await dienst(hass, "kontoauszug_suchen", suche="x"))["ok"]  # Integration fehlt
    ka = FakeKontoauszuege(hass, [buchung(1, "2026-09-28", -30.0, "Musterkasse",
                                          "RE 12345678 IBAN DE89 3704 0044 0532 0130 00")])
    erg = await dienst(hass, "kontoauszug_suchen", suche="musterkasse", richtung="aus", min="30,00", max=30,
                       von="2026-09-01")
    assert erg["ok"] and erg["anzahl"] == 1 and "[IBAN]" in erg["buchungen"][0]["zweck"]
    assert ka.suchen[-1]["min"] == 30.0 and ka.suchen[-1]["von"] == "2026-09-01"


@pytest.mark.asyncio
async def test_claude_starten_fuer_andere_integration(hass, paperless, webdav):
    kern = await einrichten(hass, paperless, webdav)
    # ohne Token: nichts merken, nichts starten
    aus = await dienst(hass, "claude_starten", quelle="pebs_versicherungen", ids=["v1a2b3c4d5e"])
    assert aus["ok"] and aus["start"] == "aus" and not kern.daten["sofort"].get("fremd")
    status = await dienst(hass, "claude_status")
    assert status["aktiv"] is False and status["plan"] == ["06:33", "19:33"]
    assert status["naechster_lauf"].startswith("2026-12-07T19:33") and not status["laeuft"]
    assert not (await dienst(hass, "claude_starten", quelle="fremd"))["ok"]
    assert not (await dienst(hass, "claude_starten", quelle="pebs_assistent"))["ok"]

    await token_setzen(hass)
    offen = {"anzahl": 1}

    async def offene_auftraege(_call):
        return {"anzahl_offen": offen["anzahl"]}

    hass.services.async_register("pebs_versicherungen", "offene_auftraege", offene_auftraege)
    erg = await dienst(hass, "claude_starten", quelle="pebs_versicherungen", ids=["v1a2b3c4d5e", "X!"])
    assert erg["ok"] and erg["start"] == "geplant" and not erg["laeuft"]
    assert await hass.spaeter_ausloesen() >= 1
    aufruf = ha_attrappe.SITZUNG.aufrufe[-1]
    assert "versicherungen-auftraege ids=v1a2b3c4d5e" in aufruf["data"] and "X!" not in aufruf["data"]
    assert not kern.daten["sofort"].get("fremd")
    status = await dienst(hass, "claude_status")
    assert status["aktiv"] and status["laeuft"] and status["wartet"] == {} and status["starts_letzte_stunde"] == 1
    assert TOKEN not in str(status) and ROUTINE not in str(status)

    # während der Lauf unterwegs ist: danach starten – hat er die Rückfragen schon beantwortet, entfällt der Start
    await dienst(hass, "claude_starten", quelle="pebs_versicherungen", ids=["v2b3c4d5e6f"])
    await hass.spaeter_ausloesen()
    assert len(ha_attrappe.SITZUNG.aufrufe) == 1 and kern.daten["sofort"]["nachstarten"]
    assert (await dienst(hass, "claude_status"))["wartet"] == {"pebs_versicherungen": ["v2b3c4d5e6f"]}
    offen["anzahl"] = 0
    await dienst(hass, "lauf", text="1 Rückfrage beantwortet", anzahl=1, sofort=True)
    await hass.spaeter_ausloesen()
    assert len(ha_attrappe.SITZUNG.aufrufe) == 1 and not kern.daten["sofort"].get("fremd")

    # noch offen: nach der Meldung des letzten Laufs gleich starten
    offen["anzahl"] = 1
    await dienst(hass, "claude_starten", quelle="pebs_versicherungen", ids=["v3c4d5e6f7a"])
    await hass.spaeter_ausloesen()
    assert len(ha_attrappe.SITZUNG.aufrufe) == 2
    assert "versicherungen-auftraege ids=v3c4d5e6f7a" in ha_attrappe.SITZUNG.aufrufe[-1]["data"]

    # eine Bitte, die über zwei Stunden warten musste (hier: ein Lauf meldet sich nicht), übernimmt der geplante Lauf
    await dienst(hass, "lauf", text="fertig")
    await hass.spaeter_ausloesen()
    ha_attrappe.UHR.vor(minutes=1)
    kern.daten["sofort"]["letzter_start"] = ha_attrappe.UHR.now().isoformat()
    await dienst(hass, "claude_starten", quelle="pebs_versicherungen", ids=["v4d5e6f7a8b"])
    await hass.spaeter_ausloesen()
    assert kern.daten["sofort"]["fremd"] and len(ha_attrappe.SITZUNG.aufrufe) == 2
    ha_attrappe.UHR.vor(hours=2, minutes=1)
    await kern._takt()  # noqa: SLF001
    await hass.spaeter_ausloesen()
    assert len(ha_attrappe.SITZUNG.aufrufe) == 2 and not kern.daten["sofort"].get("fremd")


@pytest.mark.asyncio
async def test_frage_aus_anderer_karte(hass, paperless, webdav):
    """Knopf „Claude fragen“ in einer anderen peBs-Karte: Frage zu einem Eintrag (hier einer Buchung) – Claude bekommt
    den Eintrag wie ein Dokument, die Antwort steht für die Karte bereit; weitere Fragen kommen zum selben Eintrag."""
    kern = await einrichten(hass, paperless, webdav)
    neu = dict(herkunft="peBs Kontoauszüge", schluessel="w1abc", titel="Buchung: Musterladen −27,43 €",
               kontext="07.12.2026 · Musterladen · −27,43 €\nMUSTERLADEN FILIALE 12", text="Was ist das?",
               wann="lauf", pfad="/finanzen/kontoauszuege", reiter="pruefungen")
    for falsch, fehler in ((dict(neu, text=""), "Frage"), (dict(neu, schluessel="!"), "Schlüssel"),
                           (dict(neu, titel="", kontext=""), "Text"), (dict(neu, wann="mittag"), "vorbei")):
        antwort = await dienst(hass, "frage", **falsch)
        assert not antwort["ok"] and fehler in antwort["fehler"], antwort
    antwort = await dienst(hass, "frage", **neu)
    assert antwort["ok"] and antwort["frage"].startswith("f") and "nächsten geplanten Lauf" in antwort["hinweis"]
    kennung = antwort["auftrag"]
    f = kern.daten["fragen"][antwort["frage"]]
    assert f["pfad"] == "/finanzen/kontoauszuege" and f["auftraege"][0]["status"] == "faellig"
    assert (await dienst(hass, "offene_dokumente"))["auftraege_offen"] == 1
    assert kern.zaehler()["rueckfragen"] == 1
    # ab 1.95.0: zählt orange schon, solange Claude dran ist – gesamt, am Ort und am Eintrag (peBs Menü-Zahlen)
    z = kern.zaehler()
    assert (z["claude_offen"], z["claude_orte"], z["claude_schluessel"]) == (1, {"finanzen/kontoauszuege": 1}, {"w1abc": 1})
    # ab 1.97.0: auch je Reiter der Karte, an dem gefragt wurde
    assert f["reiter"] == "pruefungen" and z["claude_reiter"] == {"peBs Kontoauszüge": {"pruefungen": 1}}

    # die Claude-Aufgabe sieht den Eintrag wie ein Dokument (ohne Paperless)
    offen = await dienst(hass, "offene_auftraege")
    eintrag = offen["auftraege"][0]
    assert eintrag["auftrag"] == kennung and eintrag["dokument"]["art"] == "Frage aus peBs Kontoauszüge"
    assert "MUSTERLADEN FILIALE 12" in eintrag["dokument"]["text"] and eintrag["dokument"]["aufgaben"] == []
    assert eintrag["dokument"]["paperless_id"] is None and eintrag["frueher"] == []
    gut = await dienst(hass, "auftrag_speichern", auftrag=kennung, antwort="Ein Einkauf im Musterladen.")
    assert gut["ok"], gut
    assert kern.zaehler()["antworten_neu"] == 1
    assert kern.zaehler()["claude_offen"] == 1 and kern.zaehler()["claude_orte"] == {"finanzen/kontoauszuege": 1}

    # Folgefrage zum selben Eintrag: dieselbe Frage, frühere Antwort geht mit
    zwei = await dienst(hass, "frage", **dict(neu, text="Und wann genau?", wann="sofort", pfad="kaputt<", reiter="a b"))
    assert zwei["ok"] and zwei["frage"] == antwort["frage"] and len(f["auftraege"]) == 2
    assert f["pfad"] == "/finanzen/kontoauszuege"  # ungültige Seite ändert den Link zurück nicht
    assert f["reiter"] == "pruefungen"  # ungültiger Reiter ebenso
    assert kern.zaehler()["claude_reiter"] == {"peBs Kontoauszüge": {"pruefungen": 2}}
    offen = await dienst(hass, "offene_auftraege")
    assert offen["auftraege"][0]["frueher"][0]["antwort"] == "Ein Einkauf im Musterladen."

    # für die Karte, aus der gefragt wurde, und für die eigene Karte
    sicht = kern.fragen_fuer("peBs Kontoauszüge")
    assert [x["schluessel"] for x in sicht["fragen"]] == ["w1abc"] and len(sicht["fragen"][0]["auftraege"]) == 2
    assert kern.fragen_fuer("peBs Strom & Wasser")["fragen"] == []
    assert kern.ergebnis()["fragen"][0]["titel"] == "Buchung: Musterladen −27,43 €"

    # gelesen, entfernen – ohne Rückfragen verschwindet der Eintrag
    assert (await dienst(hass, "auftrag", auftrag=kennung, aktion="gelesen"))["ok"]
    assert kern.zaehler()["antworten_neu"] == 0
    z = kern.zaehler()  # die Folgefrage ist noch offen – die gelesene Antwort zählt nicht mehr
    assert (z["claude_offen"], z["claude_orte"], z["claude_schluessel"]) == (1, {"finanzen/kontoauszuege": 1}, {"w1abc": 1})
    for a in list(f["auftraege"]):
        assert (await dienst(hass, "auftrag", auftrag=a["id"], aktion="entfernen"))["ok"]
    assert kern.daten["fragen"] == {}
    assert (kern.zaehler()["claude_offen"], kern.zaehler()["claude_orte"]) == (0, {})


@pytest.mark.asyncio
async def test_frage_claude_hakt_eintrag_ab(hass, paperless, webdav):
    """Ab 1.68.0: Schickt die Karte „erledigen“ mit, darf Claude den Eintrag abhaken (auftrag_speichern mit erledigt):
    der Assistent ruft <domain>.eintrag_erledigt auf, das Ergebnis steht an der Rückfrage, und die Rückfrage gilt als
    gelesen. „Antworten“ unter einer Antwort schickt antwort_auf mit; „erledigt_zurueck“ nimmt das Abhaken zurück.
    Ohne „erledigen“, ohne den Dienst und bei einer Antwort, die abgelehnt würde, wird nichts abgehakt."""
    from custom_components.pebs_assistent import logik

    kern = await einrichten(hass, paperless, webdav)
    aufrufe = []

    async def eintrag_erledigt(call):
        aufrufe.append(dict(call.data))
        if call.data.get("rueckgaengig"):
            return {"ok": True, "text": "Hinweis „Teurer: Muster-Abo +20,0 %“ steht wieder offen.",
                    "ziele": call.data["ziele"]}
        return {"ok": True, "text": "Hinweis „Teurer: Muster-Abo +20,0 %“ als erledigt markiert (2×).",
                "ziele": ["hinweis:preis:1", "hinweis:preis:2"]}

    erledigen = {"domain": "pebs_kontoauszuege", "ziel": "hinweis:preis:1",
                 "was": "Hinweis „Teurer: Muster-Abo +20,0 %“"}
    neu = dict(herkunft="peBs Kontoauszüge", schluessel="w9xyz", titel="Prüfen: Teurer: Muster-Abo +20,0 %",
               kontext="Seit 05.12.2026 11,99 € statt 9,99 € je Zahlung", text="Was soll ich tun?", wann="lauf",
               erledigen=erledigen)
    erste = await dienst(hass, "frage", **neu)
    f = kern.daten["fragen"][erste["frage"]]
    assert f["erledigen"] == erledigen
    offen = await dienst(hass, "offene_auftraege")
    assert offen["auftraege"][0]["dokument"]["erledigen"] == {"was": "Hinweis „Teurer: Muster-Abo +20,0 %“"}
    assert "\"erledigt\": true" in offen["erledigt_anleitung"]
    anweisung = (Path(logik.__file__).parent / "anweisung" / "arbeitsanweisung.md").read_text(encoding="utf-8")
    assert "erledigt_anleitung" in anweisung  # die Ausnahme in „Für alle Rückfragen“

    # ohne den Dienst bei der Integration: Antwort gespeichert, nichts abgehakt, der Grund steht an der Rückfrage
    ohne = await dienst(hass, "auftrag_speichern", auftrag=erste["auftrag"], antwort="Vergleich die Angebote.",
                        erledigt=True)
    assert ohne["ok"] and not ohne["erledigt"]["ok"] and "selbst abhaken" in ohne["erledigt"]["text"]
    a1 = f["auftraege"][0]
    assert a1["erledigt"]["ok"] is False and not a1.get("gelesen")

    # „Antworten“ auf die Antwort: antwort_auf geht mit, Claude hakt ab
    hass.services.async_register("pebs_kontoauszuege", "eintrag_erledigt", eintrag_erledigt)
    zwei = await dienst(hass, "frage", **dict(neu, text="Hab ich gesehen, passt so.", antwort_auf=erste["auftrag"]))
    assert f["auftraege"][1]["antwort_auf"] == erste["auftrag"]
    offen = await dienst(hass, "offene_auftraege")
    assert offen["auftraege"][0]["antwort_auf"] == {"frage": "Was soll ich tun?", "antwort": "Vergleich die Angebote.",
                                                     "beantwortet": a1["beantwortet"]}
    leer = await dienst(hass, "auftrag_speichern", auftrag=zwei["auftrag"], antwort="", erledigt=True)
    assert not leer["ok"] and aufrufe == []  # abgelehnte Antwort: nichts abgehakt
    gut = await dienst(hass, "auftrag_speichern", auftrag=zwei["auftrag"],
                       antwort="Alles klar – dann ist das für dich in Ordnung.", erledigt=True)
    assert gut["ok"] and gut["erledigt"] == {"ok": True, "text": "Hinweis „Teurer: Muster-Abo +20,0 %“ als erledigt "
                                                                 "markiert (2×)."}
    assert aufrufe == [{"ziel": "hinweis:preis:1", "auftrag": zwei["auftrag"], "grund": "Hab ich gesehen, passt so.",
                        "antwort": "Alles klar – dann ist das für dich in Ordnung."}]
    a2 = f["auftraege"][1]
    assert a2["erledigt"]["ok"] and a2["erledigt"]["ziele"] == ["hinweis:preis:1", "hinweis:preis:2"]
    assert a2["gelesen"] and kern.zaehler()["antworten_neu"] == 1  # nur die erste Antwort ist noch ungelesen
    sicht = kern.fragen_fuer("peBs Kontoauszüge")["fragen"][0]["auftraege"][1]
    assert sicht["erledigt"]["text"].endswith("(2×).") and sicht["antwort_auf"] == erste["auftrag"]

    # zurücknehmen: mit den damals abgehakten Zielen, nur einmal
    zurueck = await dienst(hass, "auftrag", auftrag=zwei["auftrag"], aktion="erledigt_zurueck")
    assert zurueck["ok"] and "wieder offen" in zurueck["text"]
    assert aufrufe[-1] == {"ziel": "hinweis:preis:1", "auftrag": zwei["auftrag"], "rueckgaengig": True,
                           "ziele": ["hinweis:preis:1", "hinweis:preis:2"]}
    assert a2["erledigt"]["zurueck"] and "wieder offen" in a2["erledigt"]["zurueck_text"]
    assert not (await dienst(hass, "auftrag", auftrag=zwei["auftrag"], aktion="erledigt_zurueck"))["ok"]
    assert not (await dienst(hass, "auftrag", auftrag=erste["auftrag"], aktion="erledigt_zurueck"))["ok"]

    # ohne „erledigen“ (z. B. eine Buchung oder ein schon erledigter Hinweis): nicht übernommen, Hinweis an Claude
    drei = await dienst(hass, "frage", **dict(neu, text="Und jetzt?", erledigen=None))
    assert f["erledigen"] is None
    offen = await dienst(hass, "offene_auftraege")
    assert "erledigen" not in offen["auftraege"][0]["dokument"] and "erledigt_anleitung" not in offen
    nein = await dienst(hass, "auftrag_speichern", auftrag=drei["auftrag"], antwort="Nichts zu tun.", erledigt=True)
    assert nein["ok"] and "nicht übernommen" in nein["hinweise"][0] and "erledigt" not in f["auftraege"][2]
    assert len(aufrufe) == 2

    # fremde Domains und kaputte Angaben zählen nicht – dann darf Claude nichts abhaken
    for falsch in ({"domain": "homeassistant", "ziel": "x"}, {"domain": "pebs_kontoauszuege", "ziel": " "},
                   {"domain": "pebs_x.y", "ziel": "x"}, "kaputt", None):
        assert logik.erledigen_sauber(falsch) is None


@pytest.mark.asyncio
async def test_vergleich_vorher_nachher(hass, paperless, webdav):
    kern = await einrichten(hass, paperless, webdav)
    roh = {**AUSWERTUNG, "art": "Preiserhöhung", "vergleich": [
        {"name": "Abschlag", "alt": 100, "neu": 110, "einheit": "€/Monat", "ab": "2027-01-01"}]}
    d = await ausgewertet(hass, kern, auswertung=roh)
    eintrag = next(x for x in kern.ergebnis()["dokumente"] if x["id"] == d["id"])
    assert eintrag["vergleich"][0]["kurz"] == "+10,00 €/Monat" and eintrag["vergleich"][0]["farbe"] == "rot"
    assert any("Vorher → nachher:\n• Abschlag: 100,00 € → 110,00 €" in text for _nr, text in paperless.notizen)
    assert kern.aufgaben_liste()[0]["dok_vergleich"].startswith("Abschlag: 100,00 € → 110,00 € je Monat")
    beschreibung = hass.entitaeten["todo.pebs_assistent_zu_tun"].todo_items[0].description
    assert "\nAbschlag: 100,00 € → 110,00 € je Monat ab 01.01.2027 (+10,00 €" in beschreibung

    # Rückfrage: Claude sieht den Vergleich, und eine Antwort mit Vergleich ersetzt ihn
    kennung = (await dienst(hass, "auftrag", id=d["id"], text="Wie viel teurer wird es?", wann="lauf"))["auftrag"]
    fragen = await dienst(hass, "offene_auftraege")
    assert fragen["auftraege"][0]["dokument"]["vergleich"][0]["neu"] == 110
    gut = await dienst(hass, "auftrag_speichern", auftrag=kennung, antwort="15 € mehr im Monat.",
                       vergleich=[{"name": "Abschlag", "alt": "95,00 €", "neu": 110, "einheit": "€/Monat",
                                   "quelle": "Abbuchung 01.12.2026"}, {"name": "kaputt"}])
    assert gut["ok"] and any("kaputt" in h for h in gut["hinweise"]), gut
    assert d["auswertung"]["vergleich"][0]["alt"] == 95 and d["auswertung"]["vergleich_von"] == "rueckfrage"
    assert d["auftraege"][0]["vergleich"] == 1

    # neue Auswertung ohne Vergleich behält den aus der Rückfrage, eine mit Vergleich ersetzt ihn
    assert (await dienst(hass, "neu_auswerten", id=d["id"]))["ok"]
    offen = await dienst(hass, "offene_dokumente")
    assert offen["dokumente"][0]["bisher"]["vergleich"][0]["alt"] == 95
    assert (await dienst(hass, "auswertung_speichern", id=d["id"], auswertung=AUSWERTUNG))["ok"]
    assert d["auswertung"]["vergleich"][0]["alt"] == 95 and d["auswertung"]["vergleich_von"] == "rueckfrage"
    assert (await dienst(hass, "auswertung_speichern", id=d["id"], auswertung=roh))["ok"]
    assert d["auswertung"]["vergleich"][0]["alt"] == 100 and d["auswertung"]["vergleich_von"] == "auswertung"

    # von Hand setzen und mit leerer Liste entfernen
    falsch = await dienst(hass, "vergleich", id=d["id"], vergleich=[{"name": "x"}])
    assert not falsch["ok"] and "ohne lesbaren neuen Wert" in falsch["fehler"]
    assert not (await dienst(hass, "vergleich", id=d["id"]))["ok"]
    hand = await dienst(hass, "vergleich", id=d["id"], vergleich=[{"name": "Beitrag", "alt": 50, "neu": 45,
                                                                    "einheit": "€/Monat"}])
    assert hand["ok"] and hand["vergleich"][0]["farbe"] == "gruen" and d["auswertung"]["vergleich_von"] == "hand"
    assert (await dienst(hass, "vergleich", id=d["id"], vergleich=[]))["ok"]
    assert d["auswertung"]["vergleich"] == [] and d["auswertung"]["vergleich_von"] == ""
    assert not (await dienst(hass, "vergleich", id="dgibtsnicht1", vergleich=[]))["ok"]


@pytest.mark.asyncio
async def test_anweisung_abholen_und_lauf(hass, paperless, webdav):
    from custom_components.pebs_assistent.const import VERSION  # noqa: PLC0415

    kern = await einrichten(hass, paperless, webdav)
    # Lauf mit eingefügtem langem Text (ohne Abruf): keine Version
    await dienst(hass, "lauf", text="fertig")
    assert kern.daten["lauf"]["anweisung"] is None

    ohne = await dienst(hass, "anweisung")
    assert ohne["ok"] and ohne["version"] == VERSION and "<Name>" in ohne["text"] and "name" in ohne["hinweis"]
    antwort = await hass.services.async_call("pebs_assistent", "anweisung", {"name": "Max", "bundesland": "Bayern"},
                                             blocking=True, return_response=True)  # „name“ ist bei dienst() belegt
    assert "hinweis" not in antwort and "<Name>" not in antwort["text"] and "Feiertag in Bayern" in antwort["text"]
    assert antwort["text"].rstrip().endswith("Keine weiteren Nachrichten.")
    assert kern.daten["anweisung"]["name"] == "Max" and kern.daten["anweisung"]["version"] == VERSION

    await dienst(hass, "lauf", text="2 Dokumente ausgewertet")
    assert kern.daten["lauf"]["anweisung"] == VERSION
    assert kern.ergebnis()["lauf"]["anweisung"] == VERSION

    anzeige = await kern.anweisung_anzeige()
    assert anzeige["version"] == VERSION and anzeige["abgeholt_version"] == VERSION
    assert "Max" in anzeige["aufgabe"] and "<Name>" not in anzeige["aufgabe"]
    assert 'service="anweisung"' in anzeige["aufgabe"] and "Bayern" in anzeige["text"]

    ha_attrappe.UHR.vor(hours=3)  # später ein Lauf ohne neuen Abruf
    await dienst(hass, "lauf", text="fertig")
    assert kern.daten["lauf"]["anweisung"] is None


# ---------------------------------------------------------------- 1.43.0: Eingang je Aufgabe, Ansicht je Benutzer


class Verbindung:
    """Websocket-Verbindung eines Benutzers (nur, was die Befehle nutzen)."""

    def __init__(self, kennung, admin=True):
        import types  # noqa: PLC0415

        self.user = types.SimpleNamespace(id=kennung, name=kennung, is_admin=admin)
        self.ergebnisse = []
        self.fehler = []

    def send_result(self, nummer, daten=None):
        self.ergebnisse.append(daten)

    def send_error(self, nummer, code, text):
        self.fehler.append((code, text))


@pytest.mark.asyncio
async def test_zu_tun_eingang_und_ansicht_je_benutzer(hass, paperless, webdav):
    """Jede Aufgabe trägt ihren Eingang (erstellt) – alte bekommen beim Laden die Zeit der Auswertung. Standardansicht
    und „bis wann angesehen“ (Markierung „neu“) merkt sich der Assistent je Benutzer: Websocket daten und anzeige."""
    from custom_components import pebs_assistent as paket  # noqa: PLC0415

    hass.speicher["pebs_assistent.daten"] = {"dokumente": {"dalt": {
        "id": "dalt", "name": "Alt.pdf", "hochgeladen": "2026-11-30T09:00:00+01:00", "status": "ausgewertet",
        "auswertung": {"titel": "Alt", "stand": "2026-11-30T19:34:00+01:00"},
        "aufgaben": [{"id": "a1", "text": "Alte Aufgabe", "bis": None, "stufe": "sollte", "erledigt": None,
                      "geloescht": False}]}}}
    kern = await einrichten(hass, paperless, webdav)
    assert kern.daten["dokumente"]["dalt"]["aufgaben"][0]["erstellt"] == "2026-11-30T19:34:00+01:00"

    d = dok(kern, await hochladen(kern))
    ha_attrappe.UHR.vor(hours=1)
    assert (await dienst(hass, "auswertung_speichern", id=d["id"], auswertung=AUSWERTUNG))["ok"]
    eingang = ha_attrappe.UHR.now().isoformat(timespec="seconds")
    assert [a["erstellt"] for a in d["aufgaben"]] == [eingang, eingang]
    ha_attrappe.UHR.vor(hours=2)  # neu ausgewertet: gleiche Aufgaben behalten ihren Eingang, neue bekommen jetzt
    neu = {**AUSWERTUNG, "aufgaben": [*AUSWERTUNG["aufgaben"], {"text": "Abschlag anpassen", "stufe": "sollte"}]}
    assert (await dienst(hass, "auswertung_speichern", id=d["id"], auswertung=neu))["ok"]
    spaeter = ha_attrappe.UHR.now().isoformat(timespec="seconds")
    assert [a["erstellt"] for a in d["aufgaben"]] == [eingang, eingang, spaeter]
    karte = next(x for x in kern.ergebnis()["dokumente"] if x["id"] == d["id"])
    assert karte["aufgaben"][2]["erstellt"] == spaeter  # die Karte bekommt den Eingang

    pia, petra, kind = Verbindung("u-pia"), Verbindung("u-petra"), Verbindung("u-kind", admin=False)
    await paket.ws_daten(hass, pia, {"id": 1, "type": "pebs_assistent/daten"})
    assert pia.ergebnisse[-1]["anzeige"] == {"zu_tun": "frist", "gesehen": None}
    assert len(pia.ergebnisse[-1]["dokumente"]) == 2
    paket.ws_anzeige(hass, pia, {"id": 2, "type": "pebs_assistent/anzeige", "zu_tun": "eingang"})
    assert pia.ergebnisse[-1] == {"zu_tun": "eingang", "gesehen": None}
    paket.ws_anzeige(hass, pia, {"id": 3, "type": "pebs_assistent/anzeige", "gesehen": eingang})
    assert pia.ergebnisse[-1] == {"zu_tun": "eingang", "gesehen": eingang}
    paket.ws_anzeige(hass, pia, {"id": 4, "type": "pebs_assistent/anzeige", "gesehen": "2026-12-01T08:00:00+01:00"})
    assert pia.ergebnisse[-1]["gesehen"] == eingang  # rückt nur vor
    paket.ws_anzeige(hass, pia, {"id": 5, "type": "pebs_assistent/anzeige", "gesehen": "2027-03-01T08:00:00Z"})
    assert pia.ergebnisse[-1]["gesehen"] == spaeter  # nie über jetzt hinaus (und in Ortszeit)
    paket.ws_anzeige(hass, pia, {"id": 6, "type": "pebs_assistent/anzeige", "zu_tun": "alphabetisch"})
    paket.ws_anzeige(hass, pia, {"id": 7, "type": "pebs_assistent/anzeige", "gesehen": "gestern"})
    assert [f[0] for f in pia.fehler] == ["ungueltig", "ungueltig"]
    assert hass.speicher["pebs_assistent.daten"]["anzeige"]["u-pia"] == {"zu_tun": "eingang", "gesehen": spaeter}

    await paket.ws_daten(hass, petra, {"id": 8, "type": "pebs_assistent/daten"})  # jeder Benutzer für sich
    assert petra.ergebnisse[-1]["anzeige"] == {"zu_tun": "frist", "gesehen": None}
    paket.ws_anzeige(hass, kind, {"id": 9, "type": "pebs_assistent/anzeige", "zu_tun": "eingang"})
    assert kind.fehler and kind.fehler[0][0] == "unauthorized" and "u-kind" not in kern.daten["anzeige"]


@pytest.mark.asyncio
async def test_ueberall_loeschen(hass, paperless, webdav):
    """Ab 1.54.0: „Dokument überall löschen“ (Knopf in anderen peBs-Karten) – Paperless (Papierkorb), alle Einträge im
    Assistenten mit dieser Kennung samt ihrer Datei in Drive, offene Aufträge „Werte lesen“ dazu."""
    kern = await einrichten(hass, paperless, webdav)
    erg = await hochladen(kern)
    pfad = dok(kern, erg)["drive_pfad"]
    assert dok(kern, erg)["paperless_id"] == 101 and pfad in webdav.dateien
    assert (await dienst(hass, "werte_lesen", herkunft="pebs_test", schluessel="d101", titel="Scan", paperless_id=101,
                         felder=[{"key": "brutto", "name": "Brutto", "typ": "zahl"}], wann="lauf"))["ok"]
    gemeldet = []
    hass.bus.async_listen("pebs_assistent_paperless_geaendert", lambda e: gemeldet.append(e.data))

    # ohne Kennung, mit falscher oder widersprüchlicher Kennung: nichts passiert
    for daten in ({}, {"paperless_id": "abc"}, {"paperless_id": 101.5}, {"paperless_id": "inf"}, {"id": "dgibtsnicht"},
                  {"id": erg["id"], "paperless_id": 555}):
        assert not (await dienst(hass, "ueberall_loeschen", **daten))["ok"]
    assert paperless.geloescht == [] and kern.daten["dokumente"]

    antwort = await dienst(hass, "ueberall_loeschen", paperless_id=101.0, herkunft="pebs_test")
    assert antwort["ok"] and antwort["assistent"] == 1 and antwort["drive"] == 1 and antwort["abgebrochen"] == 1
    assert antwort["text"] == "Gelöscht in Paperless (Papierkorb), im Assistenten und in Synology Drive."
    assert paperless.geloescht == [101] and 101 in paperless.papierkorb and pfad not in webdav.dateien
    assert kern.daten["dokumente"] == {}
    auftrag = next(iter(kern.daten["fragen"].values()))["auftraege"][-1]
    assert auftrag["status"] == "abgebrochen"
    assert gemeldet == [{"herkunft": "pebs_test", "schluessel": "", "auftrag": "", "was": "loeschen", "anzahl": 1,
                         "paperless_id": 101}]

    # nur in Paperless (nie über den Assistenten gekommen)
    paperless.direkt(555, "Alte Abrechnung")
    antwort = await dienst(hass, "ueberall_loeschen", paperless_id=555)
    assert antwort["ok"] and antwort["assistent"] == 0 and antwort["text"] == "Gelöscht in Paperless (Papierkorb)."
    assert 555 in paperless.papierkorb


@pytest.mark.asyncio
async def test_ueberall_loeschen_fehler_und_rechte(hass, paperless, webdav):
    """Klappt Paperless nicht, bleibt alles; eine Datei in Drive, die sich nicht löschen lässt, nennt die Antwort.
    Auch mit der Karte für alle nur für Administratoren."""
    kern = await einrichten(hass, paperless, webdav, {"nur_admins": False})
    erg = await hochladen(kern)
    pfad = dok(kern, erg)["drive_pfad"]
    with pytest.raises(ha_attrappe.Unauthorized):
        await dienst(hass, "ueberall_loeschen", user_id="kind", paperless_id=101)
    assert paperless.geloescht == [] and kern.daten["dokumente"]

    echt = paperless.loeschen

    async def kaputt(_nr):
        raise paperless.quellen.QuellenFehler("Paperless antwortet nicht.")

    paperless.loeschen = kaputt
    antwort = await dienst(hass, "ueberall_loeschen", user_id="admin", id=erg["id"])
    assert not antwort["ok"] and "nichts gelöscht" in antwort["fehler"]
    assert kern.daten["dokumente"] and pfad in webdav.dateien
    paperless.loeschen = echt

    webdav.kaputt = True
    antwort = await dienst(hass, "ueberall_loeschen", user_id="admin", id=erg["id"])
    assert antwort["ok"] and antwort["drive"] == 0 and kern.daten["dokumente"] == {}
    assert pfad in antwort["text"] and "von Hand" in antwort["text"] and paperless.geloescht == [101]


@pytest.mark.asyncio
async def test_geburtsdaten_alter_fuer_claude_und_hat_sich_erledigt(hass, paperless, webdav):
    """Ab 1.70.0: Geburtsdaten je Person (Einstellungen › Haushalt) – Claude bekommt Alter und aufgaben_anleitung bei
    Auswertung und Rückfrage; schlägt Claude „hat sich erledigt“ vor, steht das Dokument nach „Übernehmen“ bei „nichts
    zu tun“ (Anlass: Aufgabe für ein Kind, das laut Schreiben selbst befreit war)."""
    kern = await einrichten(hass, paperless, webdav)  # Uhr: 07.12.2026 12:00
    erg = await dienst(hass, "einstellungen", geburtsdaten={"Pia": "15.03.1980"})
    assert erg == {"ok": True, "geaendert": True}
    assert "geburtsdaten" not in kern.entry.options  # nicht in den Optionen (Diagnose, kein Neuladen)
    assert kern.daten["haushalt"]["geburtsdaten"] == {"Pia": "1980-03-15"}
    fremd = await dienst(hass, "einstellungen", geburtsdaten={"Fremd": "1990-01-01"})
    assert fremd["ok"] is False and "keine Person" in fremd["fehler"]
    zukunft = await dienst(hass, "einstellungen", geburtsdaten={"Gast": "2099-01-01"})
    assert zukunft["ok"] is False and kern.daten["haushalt"]["geburtsdaten"] == {"Pia": "1980-03-15"}
    assert (await dienst(hass, "einstellungen", geburtsdaten={"Pia": "1980-03-15"}))["geaendert"] is False
    karte = kern.ergebnis()["einstellungen"]
    assert karte["geburtsdaten"] == {"Pia": "1980-03-15"}
    assert karte["personen"] == [{"name": "Pia", "geboren": "1980-03-15", "alter": 46}]

    erg = await hochladen(kern, "Brief.pdf", inhalt=PDF + b"Brief")
    offen = await dienst(hass, "offene_dokumente")
    assert offen["personen"] == [{"name": "Pia", "geboren": "1980-03-15", "alter": 46}]
    assert "hat_sich_erledigt" in offen["aufgaben_anleitung"] and "Nur falls" in offen["aufgaben_anleitung"]
    brief = {k: v for k, v in AUSWERTUNG.items() if k not in ("zahlung", "eckdaten")}
    brief.update(art="Brief", titel="Neue Regeln ab nächstem Jahr", fuer="Gast",
                 handlung={"stufe": "sollte", "text": "Befreiung prüfen."},
                 aufgaben=[{"text": "Befreiung bei der Krankenkasse prüfen", "stufe": "sollte"}])
    assert (await dienst(hass, "auswertung_speichern", id=erg["id"], auswertung=brief))["ok"]
    d = dok(kern, erg)
    assert logik_handlung(d) == "sollte"

    frage = await dienst(hass, "auftrag", id=d["id"], text="Muss das für das Kind überhaupt sein? Es ist 9.",
                         wann="lauf")
    fragen = await dienst(hass, "offene_auftraege")
    assert fragen["personen"][0]["name"] == "Pia" and "hat_sich_erledigt" in fragen["aufgaben_anleitung"]
    aufgabe = fragen["auftraege"][0]["dokument"]["aufgaben"][0]
    gut = await dienst(hass, "auftrag_speichern", auftrag=frage["auftrag"],
                       antwort="Nein – Kinder unter 18 sind laut Schreiben befreit.",
                       vorschlaege=[{"aufgabe": aufgabe["id"], "status": "hat_sich_erledigt",
                                     "notiz": "Kind unter 18 – befreit"}])
    assert gut["ok"], gut
    assert (await dienst(hass, "auftrag", auftrag=frage["auftrag"], aktion="uebernehmen", vorschlag=0))["ok"]
    a = d["aufgaben"][0]
    assert a["status"] == "hat_sich_erledigt" and a["erledigt"] and a["notiz"] == "Kind unter 18 – befreit"
    assert logik_handlung(d) == "nein"  # „Nichts mehr zu tun“ statt „Erledigt“
    eintrag = next(x for x in kern.ergebnis()["dokumente"] if x["id"] == d["id"])
    assert eintrag["nichts_grund"] == ""  # kommt bei „Alle mit „nichts zu tun“ abschließen“ mit


def logik_handlung(d):
    from custom_components.pebs_assistent import logik  # noqa: PLC0415

    return logik.handlung_gesamt(d)


@pytest.mark.asyncio
async def test_gemeinsame_zahlung_mit_zahlungsreferenz(hass, paperless, webdav):
    """Ab 1.79.0: Zwei Rechnungen einer Bestellung mit derselben Zahlungsreferenz, zusammen abgebucht – beide sind ohne
    Zutun bezahlt, auch wenn die zweite später kommt und die Texte erst nachgelesen werden."""
    ref = "7ABC2DEF9GHJ3KLM"
    kern = await einrichten(hass, paperless, webdav)
    paperless.text = f"Rechnung\n\nZahlungsreferenznummer {ref}\nVerkauft von Muster GmbH"
    ka = FakeKontoauszuege(hass, [
        buchung(1, "2026-12-04", -36.0, "Online-Shop", "Mktp DE 6XYZ1ABC2DEF3GHJ"),
        buchung(2, "2026-12-05", -30.5, "Online-Shop", f"Mktp DE {ref}EREF+ {ref} MREF+ x")])

    def aus(titel, nummer, betrag):
        return {**AUSWERTUNG, "titel": titel, "absender": "Online-Shop", "zusammenfassung": "Kauf.", "aufgaben": [],
                "handlung": {"noetig": "nein", "text": ""}, "eckdaten": [
                    {"name": "Betrag", "wert": betrag}, {"name": "Rechnungsnummer", "wert": nummer}]}

    d1 = await ausgewertet(hass, kern, name="Eins.pdf", auswertung=aus("Hemd", "RE-100001", "29,00 €"))
    assert d1["zahlungsreferenzen"] == [ref.lower()]
    del d1["zahlungsreferenzen"]  # vor 1.79.0 angekommen: der Abgleich liest den Text nach
    await hass.spaeter_ausloesen()
    assert d1["zahlungsreferenzen"] == [ref.lower()]
    assert d1["zahlung"]["buchung"] == "fg:2" and d1["zahlung"]["differenz"] == 1.5 and "gemeinsam" not in d1["zahlung"]

    d2 = await ausgewertet(hass, kern, name="Zwei.pdf", auswertung=aus("Naschen", "RE-100002", "1,50 €"))
    await hass.spaeter_ausloesen()
    for d, andere, betrag in ((d1, d2, 29.0), (d2, d1, 1.5)):
        z = d["zahlung"]
        assert (z["buchung"], z["gemeinsam"], z["rechnung"], z["differenz"]) == ("fg:2", [andere["id"]], betrag, 0.0)
        assert "2 Rechnungen ergeben zusammen genau 30,50 €" in z["grund"] and z["beleg"] and d["abgeschlossen"]
        st = _zahlung_von(kern, d)["rechnung"]
        assert st["stand"] == "bezahlt" and st["text"].endswith("zusammen mit 1 weiteren Rechnung abgebucht")
    assert {x["id"] for x in ka.belege_von("fg:2")} == {d1["id"], d2["id"]}
    # noch ein Abgleich ändert nichts; eine Zuordnung gelöst: die andere bleibt, nichts kommt von selbst zurück
    zeit, n = d1["zahlung"]["zeit"], len(ka.belege)
    await dienst(hass, "zahlungen_abgleichen")
    assert d1["zahlung"]["zeit"] == zeit and len(ka.belege) == n
    assert (await dienst(hass, "zahlung", aktion="loesen", id=d2["id"]))["ok"]
    await hass.spaeter_ausloesen()
    assert "zahlung" not in d2 and d1["zahlung"]["buchung"] == "fg:2"


@pytest.mark.asyncio
async def test_lastschriften_ohne_die_ohne_buchung(hass, paperless, webdav, monkeypatch):
    """Ab 1.99.0: „lastschriften“ zählt den Bereich „Lastschriften & Gutschriften“ – Erwartetes, das schon unter „Ohne
    Buchung“ steht, nicht noch einmal (sonst zählte es in peBs Menü-Zahlen doppelt)."""
    kern = await einrichten(hass, paperless, webdav)
    staende = [{"stand": "erwartet"}, {"stand": "erwartet", "ohne_buchung": True}, {"stand": "erledigt", "ohne_buchung": True},
               {"stand": "bezahlt"}, None]
    monkeypatch.setitem(kern.daten, "dokumente", {f"d{i}": {"id": f"d{i}", "nr": i} for i in range(len(staende))})
    monkeypatch.setattr(kern, "zahlung_status", lambda e, *_a: staende[e["nr"]])
    u = kern.zahlungen_uebersicht()
    assert (u["erwartet"], u["ohne_buchung"], u["lastschriften"]) == (2, 2, 1)


@pytest.mark.asyncio
async def test_abgleich_laesst_home_assistant_arbeiten(hass, paperless, webdav, monkeypatch):
    """Ab 1.103.2: Der Abgleich rechnet in Stücken; was dabei entfernt wird, fasst er nicht mehr an."""
    kern = await einrichten(hass, paperless, webdav)
    FakeKontoauszuege(hass, [buchung(i, "2026-12-05", -100.0 - i, f"Firma{i} Musterstadt", f"Rechnung RE{70000 + i}")
                             for i in range(1, 31)])
    d = await ausgewertet(hass, kern)
    for i in range(1, 31):
        aus = {**copy.deepcopy(d["auswertung"]), "titel": f"Rechnung {i}", "absender": f"Firma{i} Musterstadt",
               "zahlung": {"betrag": 100.0 + i, "empfaenger": f"Firma{i} Musterstadt", "art": "ueberweisung",
                           "referenz": f"RE{70000 + i}"},
               "eckdaten": [{"name": "Rechnungsnummer", "wert": f"RE{70000 + i}"}]}
        kern.daten["dokumente"][f"dtest{i}"] = {**copy.deepcopy(d), "id": f"dtest{i}", "auswertung": aus, "aufgaben": [],
                                                "zahlungsreferenzen": [], "paperless_id": 9000 + i}
        kern.daten["dokumente"][f"dtest{i}"].pop("zahlung", None)
    monkeypatch.setattr(kern_modul, "VORRECHNEN_S", 0.0)
    gestoppt = {}
    original = kern_modul.logik.zahlung_finden

    def finden(*args, **kwargs):
        if not gestoppt:  # während der ersten Suche entfernt jemand ein Dokument, sobald Luft ist
            gestoppt["weg"] = next(k for k in ("dtest30", "dtest1") if k != kwargs["dok_id"])
            gestoppt["dok"] = kern.daten["dokumente"][gestoppt["weg"]]
            asyncio.get_running_loop().call_soon(kern.daten["dokumente"].pop, gestoppt["weg"])
        return original(*args, **kwargs)

    monkeypatch.setattr(kern_modul.logik, "zahlung_finden", finden)
    erg = await kern._zahlungen_abgleichen()
    assert erg["ok"] and "zahlung" not in gestoppt["dok"]
    bezahlt = [k for k, x in kern.daten["dokumente"].items() if k.startswith("dtest") and x.get("zahlung")]
    assert len(bezahlt) == 29


async def test_anzeige_wird_in_stuecken_und_nur_einmal_gerechnet(hass, paperless, webdav, monkeypatch):
    """Ab 1.104.1: Alle Geräte, die gleichzeitig laden, teilen sich eine Rechnung; nach einer Änderung gibt es eine
    neue, und Home Assistant kommt zwischendurch zum Zug."""
    kern = await einrichten(hass, paperless, webdav)
    d = await ausgewertet(hass, kern)
    for i in range(20):
        kern.daten["dokumente"][f"dtest{i}"] = {**copy.deepcopy(d), "id": f"dtest{i}"}
    monkeypatch.setattr(kern_modul, "VORRECHNEN_S", 0.0)
    laeufe = []
    original = kern._ergebnis_rechnen

    async def rechnen():
        laeufe.append(1)
        return await original()

    monkeypatch.setattr(kern, "_ergebnis_rechnen", rechnen)
    a, b = await asyncio.gather(kern.ergebnis_geteilt(), kern.ergebnis_geteilt())
    assert a is b and len(laeufe) == 1 and a == kern.ergebnis()
    await kern.ergebnis_geteilt()
    assert len(laeufe) == 2  # nichts aufheben: später wird frisch gerechnet

    erster = asyncio.ensure_future(kern.ergebnis_geteilt())
    for _ in range(5):
        await asyncio.sleep(0)
    assert not erster.done()
    kern.daten["dokumente"].pop("dtest3")
    kern._speichern()  # meldet die Änderung
    zweiter = await kern.ergebnis_geteilt()
    assert len(laeufe) == 4 and "dtest3" not in [x["id"] for x in zweiter["dokumente"]]
    assert (await erster)["dokumente"]  # rechnet trotz der Änderung zu Ende
    abgebrochen = asyncio.ensure_future(kern.ergebnis_geteilt())
    await asyncio.sleep(0)
    kern._ergebnis_lauf.cancel()
    with pytest.raises(kern_modul.HomeAssistantError):
        await abgebrochen
    assert kern._ergebnis_lauf is None


async def test_abgleich_rechnet_im_hintergrund(hass, paperless, webdav, monkeypatch):
    """Ab 1.110.1: Die Suche nach der Zahlung läuft in einem eigenen Thread. Was in dieser Zeit entfernt oder verworfen
    wird, fasst der Abgleich nicht mehr an."""
    kern = await einrichten(hass, paperless, webdav)
    FakeKontoauszuege(hass, [buchung(i, "2026-12-05", -100.0 - i, f"Firma{i} Musterstadt", f"Rechnung RE{70000 + i}")
                             for i in range(1, 4)])
    d = await ausgewertet(hass, kern)
    for i in range(1, 4):
        aus = {**copy.deepcopy(d["auswertung"]), "titel": f"Rechnung {i}", "absender": f"Firma{i} Musterstadt",
               "zahlung": {"betrag": 100.0 + i, "empfaenger": f"Firma{i} Musterstadt", "art": "ueberweisung",
                           "referenz": f"RE{70000 + i}"},
               "eckdaten": [{"name": "Rechnungsnummer", "wert": f"RE{70000 + i}"}]}
        kern.daten["dokumente"][f"dtest{i}"] = {**copy.deepcopy(d), "id": f"dtest{i}", "auswertung": aus, "aufgaben": [],
                                                "zahlungsreferenzen": [], "paperless_id": 9000 + i}
        kern.daten["dokumente"][f"dtest{i}"].pop("zahlung", None)
    haupt, faeden = threading.get_ident(), {}
    original = kern_modul.logik.zahlung_finden

    def finden(*args, **kwargs):
        faeden[kwargs["dok_id"]] = threading.get_ident()
        return original(*args, **kwargs)

    async def im_thread(funktion, *args):
        erg = await asyncio.get_running_loop().run_in_executor(None, funktion, *args)
        if "dtest1" in faeden and "dtest1" in kern.daten["dokumente"]:
            entfernt.append(kern.daten["dokumente"].pop("dtest1"))
        if "dtest2" in faeden:  # inzwischen von Hand „Nein, das ist sie nicht“
            kern.daten["dokumente"]["dtest2"]["zahlung_abgelehnt"] = ["fg:2"]
        return erg

    entfernt = []
    monkeypatch.setattr(kern_modul.logik, "zahlung_finden", finden)
    monkeypatch.setattr(hass, "async_add_executor_job", im_thread)
    assert (await kern._zahlungen_abgleichen())["ok"]
    assert {"dtest1", "dtest2", "dtest3"} <= set(faeden) and haupt not in faeden.values()
    assert entfernt and "zahlung" not in entfernt[0]
    assert "zahlung" not in kern.daten["dokumente"]["dtest2"]
    assert kern.daten["dokumente"]["dtest3"]["zahlung"]["vollstaendig"]


@pytest.mark.asyncio
async def test_aufgabe_stimmt_nicht_und_eigene_antwort(hass, paperless, webdav):
    """Ab 1.117.0: „stimmt nicht“ schließt ohne Tun ab; eine eigene Antwort wird gedeutet und bleibt an der Aufgabe."""
    kern = await einrichten(hass, paperless, webdav)
    d = await ausgewertet(hass, kern, auswertung=NUR_ZAHLUNG)
    a = d["aufgaben"][0]
    assert (await dienst(hass, "aufgabe", id=d["id"], aufgabe=a["id"], status="falsch"))["ok"]
    assert a["status"] == "falsch" and a["erledigt"] and not kern_modul.logik.aufgabe_gemacht(a)
    assert kern_modul.logik.aufgabe_status(a) == "falsch" and kern_modul.logik.status_sauber("stimmt nicht") == "falsch"
    assert (await dienst(hass, "aufgabe", id=d["id"], aufgabe=a["id"], status="eigen:ist längst bezahlt"))["ok"]
    assert a["status"] == "erledigt" and a["eigen"] == "ist längst bezahlt" and a["erledigt"]
    assert (await dienst(hass, "aufgabe", id=d["id"], aufgabe=a["id"], status="eigen:Blaubeerkuchen"))["ok"]
    assert a["status"] == "zu_klaeren" and a["eigen"] == "Blaubeerkuchen" and not a["erledigt"]
    assert (await dienst(hass, "aufgabe", id=d["id"], aufgabe=a["id"], status="eigen:mache ich später"))["ok"]
    assert a["status"] == "offen" and a["spaeter"] and a["eigen"] == "mache ich später"
    assert (await dienst(hass, "aufgabe", id=d["id"], aufgabe=a["id"], status="offen"))["ok"] and "eigen" not in a


async def test_lernt_aus_aufgaben_und_fragt_nach(hass, paperless, webdav):
    """Ab 1.118.0: Antworten auf Aufgaben bleiben als Wissen, Claude bekommt sie mit; Unklares wird einmal gefragt."""
    kern = await einrichten(hass, paperless, webdav)
    d = await ausgewertet(hass, kern, auswertung=NUR_ZAHLUNG)
    a = d["aufgaben"][0]
    r = await dienst(hass, "aufgabe", id=d["id"], aufgabe=a["id"], status="eigen:Blaubeerkuchen")
    assert "kenne ich noch nicht" in r["text"] and a["status"] == "zu_klaeren"
    g = (await dienst(hass, "assistent_offen"))["gruppen"][-1]
    assert g["key"] == "antworten" and "Blaubeerkuchen" in g["eintraege"][0]["titel"]
    r = await dienst(hass, "assistent_entscheiden", gruppe="antworten", id=g["eintraege"][0]["id"], aktion="falsch")
    assert r["ok"] and a["status"] == "falsch" and a["eigen"] == "Blaubeerkuchen" and a["erledigt"]
    assert all(x["key"] != "antworten" for x in (await dienst(hass, "assistent_offen"))["gruppen"])
    # dieselbe Aufgabe desselben Absenders in einem anderen Dokument zeigt die frühere Antwort
    neu = {**d, "id": "d-anders", "aufgaben": [{**a, "id": "x", "erledigt": None, "status": "offen"}]}
    w = kern.aufgaben_gelernt(neu, [dict(neu["aufgaben"][0])])[0]["wissen"]
    assert "Blaubeerkuchen" in w["satz"]
    assert "wissen" not in kern.aufgaben_gelernt(d, [{**a, "erledigt": None}])[0]
    assert kern.lernen.fuer_claude()["eintraege"][0]["status"] == "falsch"
    assert (await dienst(hass, "aufgabe", id=d["id"], aufgabe=a["id"], status="offen"))["ok"]
    assert kern.daten["lernen"]["wissen"] == []  # zurückgenommen
    kern_modul.HW.GELERNT.clear()
