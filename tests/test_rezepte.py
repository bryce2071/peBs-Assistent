"""E-Rezepte: Rezeptliste aus Auswertung, Teilen-Menü der Home-Assistant-App und von Hand – Ablaufdatum, Zugangscode,
Abgleich mit den Aufgaben „Rezept einlösen“. Alle Beispiele sind erfunden (Rezept-ID und Zugangscode aus der
öffentlichen Beschreibung der gematik)."""

from datetime import date
from urllib.parse import quote

import pytest

from conftest import dienst, einrichten, fertig
from custom_components.pebs_assistent import logik
from custom_components.pebs_assistent import rezept_logik as RL

HEUTE = date(2026, 12, 7)
JETZT = "2026-12-07T12:00:00+01:00"
RID = "160.000.000.000.000.01"
CODE = "777bea0e13cc9c42ceec14aec3ddee2263325dc2c6c699db115f58fe423607ea"
PDF = b"%PDF-1.4\n% Testdokument\n"


# ---------------------------------------------------------------- reine Logik

def test_zugangscode_wird_entfernt_rezept_id_bleibt():
    link = f"https://erp.app.ti-dienste.de/Task/{RID}/$accept?ac={CODE}"
    s = RL.zugangscodes_entfernen(link)
    assert CODE not in s and RID in s and RL.ENTFERNT in s
    s = RL.zugangscodes_entfernen('[{"id":"%s","accessCode":"abc123","name":"Ibuprofen 600"}]' % RID)
    assert "abc123" not in s and "Ibuprofen 600" in s
    assert CODE not in RL.zugangscodes_entfernen(f"Code {CODE.upper()} bitte")
    assert RL.zugangscodes_entfernen("Placebo bei Glaskrankheit") == "Placebo bei Glaskrankheit"


def test_ablauf_kasse_privat_sonstige():
    assert RL.ablauf_berechnen("2026-12-07", "kasse") == "2027-01-04"  # 28 Tage
    assert RL.ablauf_berechnen("2026-11-30", "privat") == "2027-02-28"  # drei Monate, Monatsende
    assert RL.ablauf_berechnen("2026-12-07", "sonstige") == ""
    assert RL.ablauf_berechnen("", "kasse") == ""
    assert RL.privat_bis("2026-12-07") == "2027-03-07"
    assert RL.art_sauber("Privatrezept (blau)") == "privat"
    assert RL.art_sauber("Entlassrezept") == "sonstige"
    assert RL.art_sauber("grünes Rezept") == "sonstige"
    assert RL.art_sauber("") == "kasse"
    assert RL.status_sauber("eingelöst") == "eingeloest" and RL.status_sauber("offen") == "offen"


def test_rezepte_pruefen():
    roh = [
        {"medikament": "Ibuprofen 600 mg Filmtabletten", "menge": "N1, 20 Stück", "praxis": "Praxis Dr. Muster",
         "ausgestellt": "05.12.2026", "art": "Kassenrezept", "rezept_id": f"Rezept-ID {RID}", "status": "offen"},
        {"medikament": "", "rezept_id": ""},  # nichts Brauchbares
        {"medikament": "Salbe", "ausgestellt": "2027-01-10", "einloesbar_bis": "gestern"},
        {"medikament": "Tropfen", "ausgestellt": "2026-12-01", "einloesbar_bis": "2026-11-01"},
        {"medikament": f"Zugang {CODE}", "notiz": f"ac={CODE}"},
    ]
    aus, hinweise = RL.rezepte_pruefen(roh, HEUTE)
    assert [r["medikament"] for r in aus][:3] == ["Ibuprofen 600 mg Filmtabletten", "Salbe", "Tropfen"]
    erstes = aus[0]
    assert erstes["ausgestellt"] == "2026-12-05" and erstes["art"] == "kasse" and erstes["rezept_id"] == RID
    assert erstes["einloesbar_bis"] == ""  # stand nicht da – die Liste rechnet
    assert aus[1]["ausgestellt"] == "" and aus[1]["einloesbar_bis"] == ""  # Zukunft bzw. unlesbar
    assert aus[2]["einloesbar_bis"] == ""  # vor der Ausstellung
    assert CODE not in str(aus)
    assert any("ohne Medikament" in h for h in hinweise) and any("Zukunft" in h for h in hinweise)
    assert RL.rezepte_pruefen("Ibuprofen", HEUTE)[0] == []
    assert RL.rezepte_pruefen(None, HEUTE) == ([], [])


def test_uebernehmen_aus_auswertung_und_neu_auswerten():
    bestand: dict = {}
    neu, _ = RL.rezepte_pruefen([{"medikament": "Ibuprofen 600 mg", "ausgestellt": "2026-12-05"},
                                 {"medikament": "Salbe 2 %", "ausgestellt": "2026-12-05"}], HEUTE)
    erg = RL.rezepte_uebernehmen(bestand, neu, quelle="auswertung", jetzt=JETZT, dokument="d1")
    assert erg["neu"] == 2 and len(bestand) == 2
    ibu = next(r for r in bestand.values() if r["medikament"].startswith("Ibuprofen"))
    assert ibu["einloesbar_bis"] == "2027-01-02" and ibu["bis_berechnet"] and ibu["dokument"] == "d1"
    # neu ausgewertet: nur noch ein Rezept, jetzt mit „einlösbar bis“ aus dem Dokument
    neu, _ = RL.rezepte_pruefen([{"medikament": "Ibuprofen 600 mg", "ausgestellt": "2026-12-05",
                                  "einloesbar_bis": "2026-12-31"}], HEUTE)
    erg = RL.rezepte_uebernehmen(bestand, neu, quelle="auswertung", jetzt=JETZT, dokument="d1")
    assert erg == {"neu": 0, "ergaenzt": 1, "eingeloest": 0, "entfernt": 1, "ids": [ibu["id"]]}
    assert list(bestand) == [ibu["id"]] and ibu["einloesbar_bis"] == "2026-12-31" and not ibu["bis_berechnet"]
    # ein Screenshot zeigt es eingelöst: wird übernommen, aber nie zurückgenommen
    neu, _ = RL.rezepte_pruefen([{"medikament": "Ibuprofen 600 mg", "status": "eingelöst"}], HEUTE)
    RL.rezepte_uebernehmen(bestand, neu, quelle="auswertung", jetzt=JETZT, dokument="d2")
    assert ibu["status"] == "eingeloest" and len(bestand) == 1
    neu, _ = RL.rezepte_pruefen([{"medikament": "Ibuprofen 600 mg", "ausgestellt": "2026-12-05"}], HEUTE)
    RL.rezepte_uebernehmen(bestand, neu, quelle="auswertung", jetzt=JETZT, dokument="d1")
    assert ibu["status"] == "eingeloest"


def test_folgerezept_wird_nicht_zusammengefuehrt():
    bestand: dict = {}
    alt, _ = RL.rezepte_pruefen([{"medikament": "Tropfen", "ausgestellt": "2026-11-02", "status": "eingelöst"}], HEUTE)
    RL.rezepte_uebernehmen(bestand, alt, quelle="auswertung", jetzt=JETZT, dokument="d1")
    neu, _ = RL.rezepte_pruefen([{"medikament": "Tropfen"}], HEUTE)  # ohne Datum, das alte ist schon eingelöst
    erg = RL.rezepte_uebernehmen(bestand, neu, quelle="auswertung", jetzt=JETZT, dokument="d2")
    assert erg["neu"] == 1 and len(bestand) == 2


def test_geteiltes_und_von_hand_bleibt_bei_der_auswertung():
    bestand: dict = {}
    geteilt, _ = RL.rezepte_pruefen([{"rezept_id": RID}], HEUTE)
    RL.rezepte_uebernehmen(bestand, geteilt, quelle="geteilt", jetzt=JETZT)
    (r,) = bestand.values()
    assert r["quelle"] == "geteilt" and r["medikament"] == "" and r["einloesbar_bis"] == ""
    ok, fehler, _ = RL.rezept_aendern(r, {"fuer": "Peter", "einloesbar_bis": "2026-12-20"}, heute=HEUTE, jetzt=JETZT)
    assert ok and not fehler and r["hand"] and r["einloesbar_bis"] == "2026-12-20"
    aus_dok, _ = RL.rezepte_pruefen([{"medikament": "Ibuprofen 600 mg", "rezept_id": RID, "ausgestellt": "2026-12-05",
                                      "fuer": "Gast"}], HEUTE)
    erg = RL.rezepte_uebernehmen(bestand, aus_dok, quelle="auswertung", jetzt=JETZT, dokument="d1")
    assert erg["neu"] == 0 and len(bestand) == 1
    assert r["medikament"] == "Ibuprofen 600 mg" and r["dokument"] == "d1"  # Leeres ergänzt
    assert r["fuer"] == "Peter" and r["einloesbar_bis"] == "2026-12-20"  # von Hand Gesetztes bleibt
    # leeres „einlösbar bis“ von Hand: wieder berechnen
    RL.rezept_aendern(r, {"einloesbar_bis": ""}, heute=HEUTE, jetzt=JETZT)
    assert r["einloesbar_bis"] == "2027-01-02" and r["bis_berechnet"]
    assert RL.rezept_aendern(r, {"medikament": "", "rezept_id": ""}, heute=HEUTE, jetzt=JETZT)[0] is False


def test_anzeige_und_stand():
    def anzeige(**r):
        return RL.rezept_anzeige({"status": "offen", "art": "kasse", **r}, HEUTE)

    assert anzeige(einloesbar_bis="2026-12-20")["stand"] == "offen"
    bald = anzeige(einloesbar_bis="2026-12-10", medikament="Salbe")
    assert bald["stand"] == "bald" and bald["tage"] == 3 and bald["text"] == "noch 3 Tage – bis 10.12.2026"
    assert anzeige(einloesbar_bis="2026-12-07")["text"] == "heute letzter Tag"
    assert anzeige(einloesbar_bis="2026-12-08")["text"] == "noch bis morgen"
    ab = anzeige(einloesbar_bis="2026-12-01", ausgestellt="2026-11-03")
    assert ab["stand"] == "abgelaufen" and ab["privat_bis"] == "2027-02-03"
    assert "privat_bis" not in anzeige(einloesbar_bis="2026-12-01", ausgestellt="2026-09-01")
    assert anzeige()["stand"] == "unbekannt" and anzeige(rezept_id=RID)["titel"] == f"E-Rezept {RID}"
    fertig_ = RL.rezept_anzeige({"status": "eingeloest", "eingeloest": "2026-12-06T09:00:00+01:00"}, HEUTE)
    assert fertig_["stand"] == "eingeloest" and fertig_["text"] == "eingelöst am 06.12.2026"


def test_aufraeumen():
    bestand = {
        "r1": {"id": "r1", "status": "eingeloest", "eingeloest": "2026-07-01T10:00:00", "art": "kasse"},
        "r2": {"id": "r2", "status": "eingeloest", "eingeloest": "2026-11-30T10:00:00", "art": "kasse"},
        "r3": {"id": "r3", "status": "offen", "einloesbar_bis": "2026-03-31", "ausgestellt": "2026-03-03",
               "art": "kasse"},  # auch als Privatrezept (bis 03.06.) seit mehr als 120 Tagen vorbei
        "r4": {"id": "r4", "status": "offen", "einloesbar_bis": "", "art": "kasse"},
        "r5": {"id": "r5", "status": "offen", "einloesbar_bis": "2026-07-01", "ausgestellt": "2026-07-01",
               "art": "kasse"},  # als Privatrezept bis 01.10. – plus 120 Tage: bleibt
    }
    assert RL.aufraeumen(bestand, HEUTE, 120, 300) == 2
    assert set(bestand) == {"r2", "r4", "r5"}


def test_aufgaben_rezept_einloesen():
    assert RL.rezept_aufgabe("Rezept einlösen: Ibuprofen 600 mg")
    assert RL.rezept_aufgabe("Medikament mit dem Rezept in der Apotheke abholen")
    assert not RL.rezept_aufgabe("Folgerezept in der Praxis bestellen")
    assert not RL.rezept_aufgabe("123,45 € an Stadtwerke Musterstadt überweisen")
    a = {"id": "r1", "medikament": "Ibuprofen 600 mg"}
    b = {"id": "r2", "medikament": "Salbe 2 %"}
    assert RL.aufgabe_betrifft("Rezept einlösen: Ibuprofen", [a, b]) == [a]
    assert RL.aufgabe_betrifft("Rezepte einlösen", [a, b]) == [a, b]


def test_teilen_fremdes_bleibt_unberuehrt():
    assert RL.teilen_lesen({"caller": "android-app://com.google.android.youtube", "subject": "Ein Video",
                            "url": "https://www.youtube.com/watch?v=abc"}, HEUTE) is None
    assert RL.teilen_lesen(None, HEUTE) is None
    # Artikel über E-Rezepte: zum Nachsehen ja, aber kein Rezept daraus
    erg = RL.teilen_lesen({"caller": "android-app://com.android.chrome", "subject": "Das E-Rezept einfach erklärt",
                           "text": "Lies das mal\nLiebe Grüße"}, HEUTE)
    assert erg is not None and erg["rezepte"] == []


def test_teilen_aus_der_e_rezept_app_mit_link():
    daten = [{"id": RID, "accessCode": CODE, "name": "Ibuprofen 600 mg"},
             {"id": "160.000.000.000.000.02", "accessCode": CODE, "name": "Salbe 2 %"}]
    url = "https://das-e-rezept-fuer-deutschland.de/prescription/#" + quote(str(daten).replace("'", '"'))
    erg = RL.teilen_lesen({"caller": "android-app://de.gematik.ti.erezept", "subject": "E-Rezept teilen",
                           "url": url}, HEUTE)
    assert erg["app"] == "de.gematik.ti.erezept"
    assert [(r["medikament"], r["rezept_id"]) for r in erg["rezepte"]] == [
        ("Ibuprofen 600 mg", RID), ("Salbe 2 %", "160.000.000.000.000.02")]
    assert CODE not in erg["text"] and CODE not in str(erg["rezepte"]) and RL.ENTFERNT in erg["text"]


def test_teilen_mit_text_und_rezeptcode():
    erg = RL.teilen_lesen({"caller": "android-app://de.gematik.ti.erezept",
                           "text": f"Ibuprofen 600 mg\neinlösbar bis 04.01.2027\nTask/{RID}/$accept?ac={CODE}"}, HEUTE)
    (r,) = erg["rezepte"]
    assert r["medikament"] == "Ibuprofen 600 mg" and r["rezept_id"] == RID and r["einloesbar_bis"] == "2027-01-04"
    assert CODE not in erg["text"]
    # nur der Link mit Rezept-ID (z. B. aus einer anderen App): ein Rezept ohne Namen
    erg = RL.teilen_lesen({"url": f"https://erp.app.ti-dienste.de/Task/{RID}/$accept?ac={CODE}"}, HEUTE)
    assert [(r["medikament"], r["rezept_id"]) for r in erg["rezepte"]] == [("", RID)]


def test_notiz_fuer_paperless_nennt_rezepte():
    text = logik.notiz_text({"zusammenfassung": "E-Rezept für Ibuprofen.", "rezepte": [
        {"medikament": "Ibuprofen 600 mg", "menge": "N1", "einloesbar_bis": "2027-01-02", "status": "offen"}]},
        [], HEUTE)
    assert "Rezepte:" in text and "• Ibuprofen 600 mg (N1) – einlösbar bis 02.01.2027" in text


def test_anleitung_nutzt_keine_dienste():
    """rezept_anleitung braucht keinen neuen Dienst – sonst müsste der kurze Text neu in die Aufgaben."""
    assert "pebs_assistent." not in RL.REZEPT_ANLEITUNG and "_suchen" not in RL.REZEPT_ANLEITUNG
    assert "Zugangscode" in RL.REZEPT_ANLEITUNG and "Rezept einlösen" in RL.REZEPT_ANLEITUNG


# ---------------------------------------------------------------- mit Home Assistant (Attrappen)

REZEPT_AUSWERTUNG = {
    "art": "E-Rezept", "titel": "E-Rezept Ibuprofen 600 mg", "absender": "Praxis Dr. Muster", "datum": "2026-12-05",
    "fuer": "Peter", "zusammenfassung": "E-Rezept über Ibuprofen 600 mg, ausgestellt am 05.12.2026.",
    "handlung": {"stufe": "sollte", "text": "Rezept in der Apotheke einlösen."},
    "aufgaben": [{"text": "Rezept einlösen: Ibuprofen 600 mg", "stufe": "sollte"}],
    "rezepte": [{"medikament": "Ibuprofen 600 mg Filmtabletten", "menge": "N1", "praxis": "Praxis Dr. Muster",
                 "fuer": "Peter", "ausgestellt": "2026-12-05", "art": "kasse", "rezept_id": RID}],
    "sicherheit": "hoch",
}


async def _ausgewertet(hass, paperless, webdav, **optionen):
    kern = await einrichten(hass, paperless, webdav, optionen or None)
    erg = await kern.async_hochladen(PDF, "Rezept.pdf", von="Peter")
    await fertig(kern)
    offen = await dienst(hass, "offene_dokumente")
    assert "Zugangscode" in offen["rezept_anleitung"]
    antwort = await dienst(hass, "auswertung_speichern", id=erg["id"], auswertung=REZEPT_AUSWERTUNG)
    assert antwort["ok"], antwort
    assert antwort["rezepte"] == {"neu": 1, "ergaenzt": 0, "eingeloest": 0, "entfernt": 0}
    return kern, kern.daten["dokumente"][erg["id"]]


@pytest.mark.asyncio
async def test_rezept_aus_auswertung_und_aufgabe_ziehen_mit(hass, paperless, webdav):
    kern, d = await _ausgewertet(hass, paperless, webdav)
    (r,) = kern.daten["rezepte"].values()
    assert r["dokument"] == d["id"] and r["einloesbar_bis"] == "2027-01-02" and r["quelle"] == "auswertung"
    (a,) = d["aufgaben"]
    assert a["bis"] == "2027-01-02"  # Frist der Aufgabe aus dem berechneten Ablauf
    assert "Rezepte:" in paperless.notizen[-1][1] and "bis 02.01.2027: Rezept einlösen" in paperless.notizen[-1][1]
    assert hass.states.get("sensor.pebs_assistent_rezepte").state == "1"
    karte = kern.ergebnis()
    (e,) = karte["rezepte"]
    assert e["stand"] == "offen" and e["tage"] == 26 and e["aufgabe_offen"] and e["dok_titel"].startswith("E-Rezept")
    assert karte["zaehler"]["rezepte_offen"] == 1 and karte["einstellungen"]["rezepte_teilen"] is True

    # Aufgabe abgehakt (Karte oder To-do-Liste) → Rezept eingelöst; wieder geöffnet → Rezept wieder offen
    await dienst(hass, "aufgabe", id=d["id"], aufgabe=a["id"], erledigt=True)
    assert r["status"] == "eingeloest" and r["mit_aufgabe"]
    assert hass.states.get("sensor.pebs_assistent_rezepte").state == "0"
    await dienst(hass, "aufgabe", id=d["id"], aufgabe=a["id"], erledigt=False)
    assert r["status"] == "offen" and "mit_aufgabe" not in r

    # Rezept in der Rezeptliste eingelöst → Aufgabe abgehakt (mit Notiz); wieder offen → Aufgabe wieder offen
    antwort = await dienst(hass, "rezept", aktion="eingeloest", id=r["id"])
    assert antwort["ok"] and a["erledigt"] and a["mit_rezept"] and a["notiz"] == RL.NOTIZ_AUTOMATISCH
    antwort = await dienst(hass, "rezept", aktion="offen", id=r["id"])
    assert antwort["ok"] and not a["erledigt"] and not a.get("mit_rezept") and a["notiz"] == ""


@pytest.mark.asyncio
async def test_rezept_aufgabe_ohne_tun_abgeschlossen(hass, paperless, webdav):
    """Ab 1.59.0: „nein – mache ich nicht“ bzw. „ignoriert“ an „Rezept einlösen“ löst kein Rezept ein – es bleibt im
    Reiter „Rezepte“ offen, steht aber nicht mehr unter „Zu tun“ (aufgabe_zu)."""
    kern, d = await _ausgewertet(hass, paperless, webdav)
    (r,) = kern.daten["rezepte"].values()
    (a,) = d["aufgaben"]
    erg = await dienst(hass, "aufgabe", id=d["id"], aufgabe=a["id"], status="nein – mache ich nicht")
    assert erg["ok"] and erg["status"] == "abgelehnt" and a["erledigt"] and r["status"] == "offen"
    (e,) = kern.ergebnis()["rezepte"]
    assert not e["aufgabe_offen"] and e["aufgabe_zu"] == "nein – mache ich nicht"
    # erst eingelöst (abgehakt), dann umentschieden: nichts eingelöst
    await dienst(hass, "aufgabe", id=d["id"], aufgabe=a["id"], status="erledigt")
    assert r["status"] == "eingeloest" and r["mit_aufgabe"]
    await dienst(hass, "aufgabe", id=d["id"], aufgabe=a["id"], status="ignoriert")
    assert r["status"] == "offen" and "mit_aufgabe" not in r and logik.aufgabe_status(a) == "ignoriert"
    assert kern.ergebnis()["rezepte"][0]["aufgabe_zu"] == "ignoriert"
    # wieder offen: steht als Aufgabe unter „Zu tun“
    await dienst(hass, "aufgabe", id=d["id"], aufgabe=a["id"], status="offen")
    (e,) = kern.ergebnis()["rezepte"]
    assert e["aufgabe_offen"] and e["aufgabe_zu"] == ""


@pytest.mark.asyncio
async def test_rezept_von_hand_und_entfernen_mit_dokument(hass, paperless, webdav):
    kern, d = await _ausgewertet(hass, paperless, webdav)
    assert (await dienst(hass, "rezept", aktion="anlegen", medikament=""))["ok"] is False
    neu = await dienst(hass, "rezept", aktion="anlegen", medikament="Salbe 2 %", ausgestellt="2026-11-30",
                       art="privat", fuer="Gast")
    assert neu["ok"]
    s = kern.daten["rezepte"][neu["id"]]
    assert s["einloesbar_bis"] == "2027-02-28" and s["hand"] and s["quelle"] == "hand"
    geaendert = await dienst(hass, "rezept", aktion="aendern", id=neu["id"], einloesbar_bis="2026-12-24",
                             notiz="Nur bei Bedarf")
    assert geaendert["ok"] and s["einloesbar_bis"] == "2026-12-24" and s["notiz"] == "Nur bei Bedarf"
    assert (await dienst(hass, "rezept", aktion="umbenennen", id=neu["id"]))["ok"] is False
    assert (await dienst(hass, "rezept", aktion="eingeloest", id="r0000000000"))["ok"] is False
    # Dokument entfernt: Rezepte aus seiner Auswertung gehen mit, eigene bleiben
    await dienst(hass, "entfernen", id=d["id"])
    assert list(kern.daten["rezepte"]) == [neu["id"]]
    assert (await dienst(hass, "rezept", aktion="entfernen", id=neu["id"]))["ok"]
    assert kern.daten["rezepte"] == {}


@pytest.mark.asyncio
async def test_teilen_aus_der_app(hass, paperless, webdav):
    kern = await einrichten(hass, paperless, webdav)
    hass.bus.async_fire("mobile_app.share", {"caller": "android-app://com.google.android.youtube",
                                             "url": "https://www.youtube.com/watch?v=abc"})
    assert kern.daten["rezepte"] == {} and not kern.daten["rezepte_stand"].get("geteilt")
    hass.bus.async_fire("mobile_app.share", {"caller": "android-app://de.gematik.ti.erezept",
                                             "text": f"Ibuprofen 600 mg\nTask/{RID}/$accept?ac={CODE}"})
    (r,) = kern.daten["rezepte"].values()
    assert r["quelle"] == "geteilt" and r["rezept_id"] == RID and r["medikament"] == "Ibuprofen 600 mg"
    (g,) = kern.daten["rezepte_stand"]["geteilt"]
    assert g["neu"] == 1 and g["app"] == "de.gematik.ti.erezept" and CODE not in g["text"]
    assert CODE not in str(kern.daten) and CODE not in str(kern.ergebnis())
    # später kommt der Screenshot dazu: dasselbe Rezept (Rezept-ID), ergänzt um die Ausstellung
    erg = await kern.async_hochladen(PDF, "Screenshot.png", von="Peter")
    await fertig(kern)
    antwort = await dienst(hass, "auswertung_speichern", id=erg["id"], auswertung=REZEPT_AUSWERTUNG)
    assert antwort["rezepte"]["neu"] == 0 and antwort["rezepte"]["ergaenzt"] == 1
    assert len(kern.daten["rezepte"]) == 1 and r["ausgestellt"] == "2026-12-05" and r["dokument"] == erg["id"]
    assert r["medikament"] == "Ibuprofen 600 mg Filmtabletten"  # die Auswertung darf Geteiltes genauer machen
    assert r["quelle"] == "geteilt" and r["einloesbar_bis"] == "2027-01-02"


@pytest.mark.asyncio
async def test_teilen_abgeschaltet(hass, paperless, webdav):
    kern = await einrichten(hass, paperless, webdav, {"rezepte_teilen": False})
    hass.bus.async_fire("mobile_app.share", {"caller": "android-app://de.gematik.ti.erezept",
                                             "text": f"Task/{RID}/$accept?ac={CODE}"})
    assert kern.daten["rezepte"] == {}
    assert kern.ergebnis()["einstellungen"]["rezepte_teilen"] is False


@pytest.mark.asyncio
async def test_abschliessen_mit_aufgaben_loest_die_rezepte_ein(hass, paperless, webdav):
    kern, d = await _ausgewertet(hass, paperless, webdav)
    antwort = await dienst(hass, "abschliessen", id=d["id"], aufgaben_erledigen=True)
    assert antwort["aufgaben_erledigt"] == 1
    (r,) = kern.daten["rezepte"].values()
    assert r["status"] == "eingeloest" and r["mit_aufgabe"]
    assert kern.ergebnis()["zaehler"]["rezepte_offen"] == 0


# ---------------------------------------------------------------- peBs Medikamente (ab 1.40.0)

@pytest.mark.asyncio
async def test_eingeloest_bucht_in_pebs_medikamente(hass, paperless, webdav):
    """Wechsel auf „eingelöst“ bzw. zurück auf „offen“ gehen an pebs_medikamente.rezept; die Antwort steht am Rezept.
    Schon vorher eingelöste und als eingelöst angelegte Rezepte werden nicht gemeldet."""
    kern = await einrichten(hass, paperless, webdav)
    alt = await dienst(hass, "rezept", aktion="anlegen", medikament="Altes Mittel 1 mg", ausgestellt="2026-12-01")
    await dienst(hass, "rezept", aktion="eingeloest", id=alt["id"])  # vor peBs Medikamente: nichts zu melden
    aufrufe = []

    async def rezept(call):
        aufrufe.append(dict(call.data))
        if call.data["status"] == "offen":
            return {"ok": True, "gebucht": False, "text": "Zugang zurückgenommen: 100 Tabletten Beispielin 5 mg"}
        return {"ok": True, "gebucht": True, "text": "Im Bestand: +100 Tabletten Beispielin 5 mg (Max)"}

    hass.services.async_register("pebs_medikamente", "rezept", rezept)
    neu = await dienst(hass, "rezept", aktion="anlegen", medikament="Beispielin 5 mg Filmtabletten", menge="N3",
                       fuer="Max", ausgestellt="2026-12-05")
    await dienst(hass, "rezept", aktion="offen", id=alt["id"])
    await dienst(hass, "rezept", aktion="eingeloest", id=alt["id"])
    await fertig(kern)
    assert [a["status"] for a in aufrufe] == ["offen", "eingeloest"]  # nur echte Wechsel des alten
    aufrufe.clear()
    await dienst(hass, "rezept", aktion="eingeloest", id=neu["id"])
    await fertig(kern)
    assert aufrufe == [{"id": neu["id"], "status": "eingeloest", "medikament": "Beispielin 5 mg Filmtabletten",
                        "menge": "N3", "fuer": "Max", "art": "kasse", "dosierung": ""}]
    r = kern.daten["rezepte"][neu["id"]]
    assert r["bestand"]["text"].startswith("Im Bestand: +100") and r["bestand"]["gebucht"]
    anzeige = next(x for x in kern.ergebnis()["rezepte"] if x["id"] == neu["id"])
    assert anzeige["bestand"]["text"].startswith("Im Bestand")
    await dienst(hass, "rezept", aktion="offen", id=neu["id"])
    await fertig(kern)
    assert aufrufe[-1]["status"] == "offen" and r["bestand"]["text"].startswith("Zugang zurückgenommen")
    # gleich als eingelöst angelegt (z. B. Screenshot zeigt „eingelöst“): nichts buchen
    aufrufe.clear()
    schon = await dienst(hass, "rezept", aktion="anlegen", medikament="Salbe 2 %")
    kern.daten["rezepte"][schon["id"]].pop("med_status")
    kern.daten["rezepte"][schon["id"]]["status"] = "eingeloest"
    kern._speichern()  # noqa: SLF001
    await fertig(kern)
    assert aufrufe == []


@pytest.mark.asyncio
async def test_pebs_medikamente_fehler_steht_am_rezept(hass, paperless, webdav):
    kern = await einrichten(hass, paperless, webdav)

    async def kaputt(call):
        raise RuntimeError("Test")

    hass.services.async_register("pebs_medikamente", "rezept", kaputt)
    neu = await dienst(hass, "rezept", aktion="anlegen", medikament="Beispielin 5 mg")
    await dienst(hass, "rezept", aktion="eingeloest", id=neu["id"])
    await fertig(kern)
    b = kern.daten["rezepte"][neu["id"]]["bestand"]
    assert b["fehler"] and "peBs Medikamente" in b["text"]
