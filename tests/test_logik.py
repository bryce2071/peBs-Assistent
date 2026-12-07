"""Reine Logik: Auswertung prüfen, Namen und Pfade, Aufgaben, Paperless-Hilfen, Sofort-Start."""

from datetime import date, datetime, timedelta, timezone

from conftest import AUSWERTUNG
from custom_components.pebs_assistent import logik

HEUTE = date(2026, 12, 7)


def pruefen(roh, einsortieren="automatisch", endung=".pdf"):
    return logik.auswertung_pruefen(roh, heute=HEUTE, endung_datei=endung, einsortieren=einsortieren,
                                    import_rel="HA Dokumentenimport")


def test_auswertung_vollstaendig():
    aus, fehler, hinweise = pruefen(AUSWERTUNG)
    assert fehler == []
    assert aus["titel"] == "Stromrechnung Dezember 2026"
    assert aus["handlung"]["stufe"] == "muss"
    assert [a["stufe"] for a in aus["aufgaben"]] == ["muss", "sollte"]
    assert aus["aufgaben"][0]["bis"] == "2026-12-20" and aus["aufgaben"][1]["bis"] is None
    # IBAN fliegt raus, Betrag und Rechnungsnummer bleiben
    assert [e["name"] for e in aus["eckdaten"]] == ["Betrag", "Rechnungsnummer"]
    assert any("weggelassen" in h for h in hinweise)
    assert aus["ablage"] == {"ordner": "Haus/Strom", "neu": True,
                             "dateiname": "2026-12-01 Stadtwerke Musterstadt – Stromrechnung.pdf",
                             "grund": "Unterordner Strom neben Haus"}
    assert aus["paperless"]["tags"] == ["Haus", "Gibtsnicht"]


def test_auswertung_pflichtfelder_und_ablage_aus():
    aus, fehler, _ = pruefen({"zusammenfassung": ""})
    assert len(fehler) == 2
    aus, fehler, _ = pruefen(AUSWERTUNG, einsortieren="aus")
    assert fehler == [] and aus["ablage"] == {}
    _aus, fehler, _ = pruefen({**AUSWERTUNG, "ablage": {"ordner": "../etc"}})
    assert fehler and "ablage.ordner" in fehler[0]
    _aus, fehler, _ = pruefen({**AUSWERTUNG, "ablage": {"ordner": "HA Dokumentenimport/x"}})
    assert fehler and "Import-Ordner" in fehler[0]
    assert pruefen("kein Objekt")[1]


def test_stufe_aus_aufgaben_und_umgekehrt():
    roh = {**AUSWERTUNG, "handlung": {"stufe": "nein"}}
    aus, _f, hinweise = pruefen(roh)
    assert aus["handlung"]["stufe"] == "muss" and hinweise
    roh = {**AUSWERTUNG, "handlung": {"stufe": "sollte", "text": "Bescheid prüfen"}, "aufgaben": []}
    aus, _f, _h = pruefen(roh)
    assert aus["aufgaben"] == [{"text": "Bescheid prüfen", "bis": None, "stufe": "sollte"}]
    roh = {**AUSWERTUNG, "handlung": {}, "aufgaben": []}
    aus, _f, _h = pruefen(roh)
    assert aus["handlung"]["stufe"] == "nein" and aus["handlung"]["text"] == "Nichts zu tun."


def test_iban_im_text_wird_unkenntlich():
    roh = {**AUSWERTUNG, "zusammenfassung": "Bitte auf DE89 3704 0044 0532 0130 00 überweisen."}
    aus, _f, _h = pruefen(roh)
    assert "DE89" not in aus["zusammenfassung"] and "[IBAN]" in aus["zusammenfassung"]


def test_datum():
    assert logik.datum_sauber("2026-12-20", HEUTE) == "2026-12-20"
    assert logik.datum_sauber("20.12.2026", HEUTE) == "2026-12-20"
    assert logik.datum_sauber("2026-12-20T10:00:00+01:00", HEUTE) == "2026-12-20"
    assert logik.datum_sauber("31.02.2026", HEUTE) == ""
    assert logik.datum_sauber("1890-01-01", HEUTE) == ""
    assert logik.datum_sauber("morgen", HEUTE) == ""


def test_dateinamen():
    assert logik.dateiname_sauber("a/b:c?.pdf") == "b c.pdf"
    assert logik.dateiname_sauber("Rechnung 2026.12", ".pdf") == "Rechnung 2026.12.pdf"
    assert logik.dateiname_sauber("scan.JPG", ".pdf") == "scan.pdf"
    assert logik.dateiname_sauber("  .. ", ".pdf") == "Dokument.pdf"
    assert len(logik.dateiname_sauber("x" * 400, ".pdf")) == 140
    assert logik.frei_name("a.pdf", {"A.pdf", "a (2).pdf"}) == "a (3).pdf"
    assert logik.frei_name("b.pdf", {"a.pdf"}) == "b.pdf"


def test_pfade():
    assert logik.rel_pfad_sauber("/Versicherungen//Auto/") == "Versicherungen/Auto"
    assert logik.rel_pfad_sauber("a/../b") is None
    assert logik.rel_pfad_sauber("#recycle/x") is None
    assert logik.abs_pfad("/home/Drive", "Haus") == "/home/Drive/Haus"
    assert logik.abs_pfad("home/Drive/") == "/home/Drive"
    assert logik.wurzel_sauber(" /home/Drive/ ") == "/home/Drive"
    assert logik.wurzel_sauber("/home/../etc") is None
    assert logik.ist_unter("/home/Drive/Haus/x", "/home/Drive/Haus")
    assert not logik.ist_unter("/home/Drive/Hausrat", "/home/Drive/Haus")
    ordner = logik.ordner_filtern(["/home/Drive/Haus", "/home/Drive/HA Dokumentenimport", "/home/Drive/#recycle",
                                   "/home/Drive/Haus/@eaDir", "/home/Drive", "/home/Fotos"], "/home/Drive",
                                  ["/home/Drive/HA Dokumentenimport"])
    assert ordner == ["Haus"]


def test_aufgaben_zusammenfuehren():
    alt = [{"id": "a1", "text": "Rechnung überweisen", "bis": "2026-12-20", "stufe": "muss",
            "erledigt": "2026-12-08T10:00:00+01:00", "geloescht": False},
           {"id": "a2", "text": "Zählerstand melden", "bis": "2027-01-10", "stufe": "sollte", "erledigt": None,
            "geloescht": False, "bis_geaendert": True}]
    neu = [{"text": "Rechnung überweisen!", "bis": "2026-12-21", "stufe": "muss"},
           {"text": "Zählerstand melden", "bis": "2027-01-31", "stufe": "sollte"},
           {"text": "Neu", "bis": None, "stufe": "sollte"}]
    aus = logik.aufgaben_zusammenfuehren(alt, neu)
    assert aus[0]["id"] == "a1" and aus[0]["erledigt"] and aus[0]["bis"] == "2026-12-21"
    assert aus[1]["id"] == "a2" and aus[1]["bis"] == "2027-01-10"  # eigene Frist bleibt
    assert aus[2]["id"].startswith("a") and aus[2]["erledigt"] is None
    dok = {"auswertung": {"x": 1}, "aufgaben": aus}
    assert logik.handlung_gesamt(dok) == "sollte"
    assert logik.naechste_frist(dok) == "2027-01-10"
    for a in aus:
        a["erledigt"] = "x"
    assert logik.handlung_gesamt(dok) == "erledigt"
    assert logik.handlung_gesamt({"auswertung": None}) == ""
    assert logik.handlung_gesamt({"auswertung": {"x": 1}, "aufgaben": []}) == "nein"
    assert logik.tage_bis("2026-12-10", HEUTE) == 3


def test_paperless_hilfen():
    assert logik.duplikat_id("Not consuming x.pdf: It is a duplicate of Rechnung (#123).") == 123
    assert logik.ist_duplikat("It is a duplicate of …") and not logik.ist_duplikat("kaputt")
    assert logik.duplikat_id("kaputt") is None
    text, gekuerzt = logik.text_kuerzen("a" * 100, 50, 20)
    assert not gekuerzt
    text, gekuerzt = logik.text_kuerzen("A" * 1000 + "Z" * 1000, 300, 100)
    assert gekuerzt and text.startswith("A" * 300) and text.endswith("Z" * 100) and "gekürzt" in text
    aus, _f, _h = pruefen(AUSWERTUNG)
    aufgaben = logik.aufgaben_zusammenfuehren([], aus["aufgaben"])
    notiz = logik.notiz_text(aus, aufgaben, HEUTE)
    assert notiz.startswith("peBs Dokumentenimport – Auswertung vom 07.12.2026") or notiz.startswith("peBs")
    assert "bis 20.12.2026: 123,45 €" in notiz and "Betrag: 123,45 €" in notiz and "DE89" not in notiz
    assert logik.name_finden({"Stadtwerke Musterstadt": 3}, "stadtwerke  musterstadt") == 3
    assert logik.name_finden({"A": 1}, "") is None


def test_paperless_verarbeitung():
    """Antworten von /api/tasks/ aus Paperless 2 (groß, related_document, result) und 3 (klein, …_ids, result_data)."""
    assert logik.verarbeitung_stand({"status": "pending"}) == "wartet"
    assert logik.verarbeitung_stand({"status": "PENDING"}) == "wartet"
    assert logik.verarbeitung_stand({"status": "started"}) == "liest"
    assert logik.verarbeitung_stand({"status": "success"}) == "fertig"
    assert logik.verarbeitung_stand({"status": "REVOKED"}) == "fehler"
    assert logik.verarbeitung_stand(None) == ""
    assert logik.verarbeitung_dokument({"related_document_ids": [487], "result_data": {"document_id": 487}}) == 487
    assert logik.verarbeitung_dokument({"related_document_ids": [], "result_data": {"document_id": "12"}}) == 12
    assert logik.verarbeitung_dokument({"related_document": "33"}) == 33
    assert logik.verarbeitung_dokument({"related_document": None, "result": "Success. New document id 44 created"}) == 44
    assert logik.verarbeitung_dokument({"related_document_ids": [], "result_data": None}) is None
    assert logik.verarbeitung_meldung({"result": "Kaputte Datei"}) == "Kaputte Datei"
    assert logik.verarbeitung_meldung({"result_data": {"error": "Datei defekt"}}) == "Datei defekt"
    assert logik.verarbeitung_meldung({"result_data": None}) == ""

    jetzt = datetime(2026, 12, 7, 15, 0, tzinfo=timezone.utc)
    grenzen = {"ohne_nachricht_s": 45 * 60, "lesen_s": 2 * 3600, "schlange_s": 12 * 3600}

    def vor(**dauer):
        return (jetzt - timedelta(**dauer)).isoformat()

    frisch = vor(seconds=30)
    # Warteschlange: nach 3 Stunden kein Fehler, nach 13 Stunden schon
    assert logik.paperless_abgelaufen({"stand": "wartet", "gesendet": vor(hours=3), "gesehen": frisch}, jetzt,
                                      **grenzen) == ""
    assert "12 Stunden" in logik.paperless_abgelaufen({"stand": "wartet", "gesendet": vor(hours=13), "gesehen": frisch},
                                                      jetzt, **grenzen)
    # Lesen: gemessen ab Beginn der Texterkennung, nicht ab dem Senden
    assert logik.paperless_abgelaufen({"stand": "liest", "gesendet": vor(hours=5), "begonnen": vor(minutes=50),
                                       "gesehen": frisch}, jetzt, **grenzen) == ""
    assert "2 Stunden" in logik.paperless_abgelaufen({"stand": "liest", "gesendet": vor(hours=5), "begonnen":
                                                      vor(hours=3), "gesehen": frisch}, jetzt, **grenzen)
    # keine Nachricht von Paperless
    assert "45 Minuten" in logik.paperless_abgelaufen({"gesendet": vor(hours=1)}, jetzt, **grenzen)
    assert "45 Minuten" in logik.paperless_abgelaufen({"stand": "wartet", "gesendet": vor(hours=2),
                                                       "gesehen": vor(hours=1)}, jetzt, **grenzen)
    assert logik.paperless_abgelaufen({"gesendet": vor(minutes=10)}, jetzt, **grenzen) == ""
    assert logik.paperless_status_text("wartet", 3) == "Wartet in Paperless (3 davor)"
    assert logik.paperless_status_text("wartet", 0) == "Wartet in Paperless"
    assert logik.paperless_status_text("liest", 0) == logik.paperless_status_text("", 2) == "Paperless liest den Text"


def test_sofort_hilfen():
    assert logik.routine_url("trig_01AbcdEfgh12") == "https://api.anthropic.com/v1/claude_code/routines/trig_01AbcdEfgh12/fire"
    assert logik.routine_eingabe("https://claude.ai/code/routines/trig_01AbcdEfgh12") == logik.routine_url(
        "trig_01AbcdEfgh12")
    assert logik.routine_eingabe("") == "" and logik.routine_eingabe("quatsch") is None
    assert logik.token_sauber("sk-ant-" + "x" * 30) and not logik.token_sauber("abc")
    assert logik.plan_liste("19:33, 6:33") == ["06:33", "19:33"] and logik.plan_liste("25:00") is None
    kennung, block = logik.neuer_schluessel(64)
    import base64
    token = "sk-ant-" + "Q" * 30
    wert = base64.b64encode(bytes(a ^ b for a, b in zip(token.encode(), base64.b64decode(block)))).decode()
    assert logik.entschluesseln(wert, block) == token and kennung
    jetzt = datetime(2026, 12, 7, 12, 0)
    starts = [(jetzt - timedelta(minutes=m)).isoformat() for m in (10, 50, 70)]
    assert len(logik.starts_stunde(starts, jetzt)) == 2
    assert "Token" in logik.sofort_fehlertext({"status": 401})
    assert logik.ids_sauber("d1234567890, x, D1234567890") == ["d1234567890"]
    assert logik.ids_sauber(None) is None


def test_aufgaben_zustaende_und_zeitpunkte():
    assert logik.status_sauber("zu prüfen") == "zu_pruefen" and logik.status_sauber("Zu-Klären") == "zu_klaeren"
    assert logik.status_sauber("wartet auf Antwort") == "wartet" and logik.status_sauber("vielleicht") is None
    assert logik.aufgabe_status({"erledigt": "2026-12-07"}) == "erledigt"
    assert logik.aufgabe_status({"status": "wartet"}) == "wartet" and logik.aufgabe_status({}) == "offen"
    assert logik.aufgabe_status({"status": "erledigt"}) == "offen"  # ohne Zeitpunkt nicht erledigt

    tz = timezone(timedelta(hours=1))
    jetzt = datetime(2026, 12, 7, 17, 30, tzinfo=tz)
    assert logik.naechster_lauf("06:33, 19:33", jetzt) == datetime(2026, 12, 7, 19, 33, tzinfo=tz)
    assert logik.naechster_lauf("06:33", jetzt) == datetime(2026, 12, 8, 6, 33, tzinfo=tz)
    assert logik.naechster_lauf("", jetzt) is None
    uhr = {"mittag": "12:00", "abend": "18:00", "morgen": "07:00"}
    assert logik.auftrag_faellig("sofort", None, jetzt, uhr) == ("sofort", jetzt, "")
    assert logik.auftrag_faellig("lauf", None, jetzt, uhr) == ("lauf", None, "")
    assert logik.auftrag_faellig("stunden", "2", jetzt, uhr)[1] == jetzt + timedelta(hours=2)
    assert logik.auftrag_faellig("stunden", 0, jetzt, uhr)[2] and logik.auftrag_faellig("quatsch", 1, jetzt, uhr)[2]
    assert "vorbei" in logik.auftrag_faellig("mittag", None, jetzt, uhr)[2]
    assert logik.auftrag_faellig("abend", None, jetzt, uhr)[1] == datetime(2026, 12, 7, 18, 0, tzinfo=tz)
    assert logik.auftrag_faellig("morgen", None, jetzt, uhr)[1] == datetime(2026, 12, 8, 7, 0, tzinfo=tz)
    nachts = datetime(2026, 12, 8, 1, 0, tzinfo=tz)
    assert logik.auftrag_faellig("morgen", None, nachts, uhr)[1] == datetime(2026, 12, 8, 7, 0, tzinfo=tz)
    assert logik.zeit_text(datetime(2026, 12, 8, 7, 0, tzinfo=tz), jetzt) == "morgen 07:00"
    assert logik.zeit_text(datetime(2026, 12, 9, 7, 0, tzinfo=tz), jetzt) == "09.12. 07:00"


def test_antwort_auf_rueckfrage_pruefen():
    aufgaben = {"a1": "123,45 € überweisen"}
    aus, fehler = logik.auftrag_antwort_pruefen({
        "antwort": "Bezahlt, siehe DE89 3704 0044 0532 0130 00.",
        "vorschlaege": [{"aufgabe": "a1", "status": "Erledigt", "notiz": "gefunden"}, "quatsch"],
        "quellen": [{"paperless_id": "512", "titel": "Kontoauszug"}, {"paperless_id": "x"}],
    }, aufgaben)
    assert fehler == [] and "[IBAN]" in aus["antwort"]
    assert aus["vorschlaege"] == [{"aufgabe": "a1", "aufgabe_text": "123,45 € überweisen", "status": "erledigt",
                                   "notiz": "gefunden", "uebernommen": None}]
    assert aus["quellen"] == [{"paperless_id": 512, "titel": "Kontoauszug"}]
    _aus, fehler = logik.auftrag_antwort_pruefen({"vorschlaege": [{"aufgabe": "a9", "status": "erledigt"},
                                                                  {"aufgabe": "a1", "status": "egal"}]}, aufgaben)
    assert len(fehler) == 3 and fehler[0] == "antwort fehlt."


def test_suchbegriffe_und_auszuege():
    assert logik.suchbegriffe('"Stadtwerke Musterstadt" 4711 OR type:Kontoauszug ab') == [
        "Stadtwerke Musterstadt", "4711", "Kontoauszug"]
    text = "Kopf\n" + "x" * 400 + "\n28.09.2026 Stadtwerke Musterstadt RE 98-765 -123,45 DE89 3704 0044 0532 0130 00\n" + \
           "y" * 400
    stellen = logik.auszuege(text, ["98-765"], breite=40)
    assert len(stellen) == 1 and "RE 98-765" in stellen[0] and stellen[0].startswith("… ") and "DE89" not in stellen[0]
    teile = logik.auszuege(text, ["Musterstadt-98"], breite=20)
    assert teile and "Musterstadt" in teile[0]
    assert logik.auszuege(text, ["gibtsnicht"], breite=10)[0].startswith("Kopf")
    assert logik.auszuege("", ["x"]) == []
    # gleicher Absatz auf zwei Seiten → nur einmal
    seite = "Hinweis: keine Gewähr für die Hochrechnung."
    doppelt = logik.auszuege(f"{seite}\n{'a' * 500}\n{seite}", ["Gewähr"], breite=10)
    assert len(doppelt) == 1


def test_paperless_suchtext():
    # Paperless zerlegt „4711-0815“ sonst in „4711“ ODER „0815“
    assert logik.paperless_suchtext("Rechnung 4711-0815") == 'Rechnung "4711-0815"'
    assert logik.paperless_suchtext("123,45 Stadtwerke 12/2026") == '"123,45" Stadtwerke "12/2026"'
    assert logik.paperless_suchtext('"schon in-Anführungszeichen" 4711') == '"schon in-Anführungszeichen" 4711'
    for unveraendert in ("Stadtwerke AND Musterstadt", "title:Strom-Rechnung", "z.B.", "4711."):
        assert logik.paperless_suchtext(unveraendert) == unveraendert
    assert logik.paperless_suchtext("  Kfz-Versicherung  ") == '"Kfz-Versicherung"'
    assert logik.paperless_suchtext("") == "" and logik.paperless_suchtext(None) == ""


def test_betraege_und_zahlungsabgleich():
    assert logik.betrag_zahl("30,00 €") == 30.0 and logik.betrag_zahl("1.234,56 EUR") == 1234.56
    assert logik.betrag_zahl("123.45") == 123.45 and logik.betrag_zahl("1.234 €") == 1234.0
    assert logik.betrag_zahl(-12.5) == 12.5 and logik.betrag_zahl("kein Betrag") is None and logik.betrag_zahl(True) is None
    assert logik.zahlungs_aufgabe("102,44 € an die Praxis überweisen")
    assert logik.zahlungs_aufgabe("Prüfen, ob die Rechnung bezahlt ist")
    assert not logik.zahlungs_aufgabe("Zuzahlung als Krankheitskosten vormerken")

    dok = {"hochgeladen": "2026-12-07T15:00:00+01:00",
           "auswertung": {"absender": "Stadtwerke Musterstadt", "datum": "2026-11-20",
                          "eckdaten": [{"name": "Betrag", "wert": "123,45 €"}, {"name": "Rechnungsnummer", "wert": "RE-2026-4711"},
                                       {"name": "Abrechnungsjahr", "wert": "2026"}]},
           "aufgaben": [{"id": "a1", "text": "123,45 € überweisen"}, {"id": "a2", "text": "Zählerstand melden"},
                        {"id": "a3", "text": "Bezahlt? Prüfen", "erledigt": "2026-12-01"}]}
    z = logik.zahlung_aus_dokument(dok)
    assert z["betrag"] == 123.45 and z["aufgaben"] == ["a1"] and "re20264711" in z["referenzen"]
    assert "2026" not in z["referenzen"] and z["empfaenger"] == ["Stadtwerke Musterstadt"] and z["datum"] == "2026-11-20"
    assert logik.zahlung_aus_dokument({**dok, "aufgaben": [{"id": "a2", "text": "Zählerstand melden"}]}) is None
    mit_zahlung = {**dok, "auswertung": {**dok["auswertung"], "zahlung": {"betrag": 99.0, "empfaenger": "Muster AG",
                                                                         "referenz": "K-778899"}}}
    z2 = logik.zahlung_aus_dokument(mit_zahlung)
    assert z2["betrag"] == 99.0 and z2["referenzen"][0] == "k778899" and z2["empfaenger"][0] == "Muster AG"

    def b(nr, datum, betrag, gegen, zweck, **x):
        return {"id": f"fg:{nr}", "datum": datum, "betrag": betrag, "gegenpartei": gegen, "zweck": zweck, **x}

    passend = b(1, "2026-11-28", -123.45, "Stadtwerke Musterstadt", "RE-2026-4711")
    nur_name = b(2, "2026-11-29", -123.45, "Stadtwerke Musterstadt GmbH", "Abschlag")
    fremd = b(3, "2026-11-30", -123.45, "Elektromarkt", "Kartenzahlung")
    assert logik.zahlung_waehlen(z, [fremd, passend, nur_name], set())[0] is passend
    assert logik.zahlung_waehlen(z, [fremd, nur_name], set())[0] is nur_name
    assert logik.zahlung_waehlen(z, [nur_name, b(4, "2026-11-30", -123.45, "Stadtwerke Musterstadt", "x")],
                                 set())[2] == "mehrdeutig"
    assert logik.zahlung_waehlen(z, [fremd], set())[2] == "unsicher"
    assert logik.zahlung_waehlen(z, [passend], {"fg:1"})[2] == "keine"
    assert logik.zahlung_waehlen(z, [b(5, "2026-11-01", -123.45, "Stadtwerke Musterstadt", "RE-2026-4711")],
                                 set())[2] == "keine"  # mehr als zehn Tage vor der Rechnung
    assert logik.zahlung_waehlen(z, [b(6, "2026-11-28", 123.45, "Stadtwerke Musterstadt", "RE-2026-4711")],
                                 set())[2] == "keine"  # Gutschrift
    assert logik.zahlung_waehlen(z, [{**passend, "umbuchung": True}], set())[2] == "keine"


def test_auswertung_mit_zahlung():
    aus, fehler, _h = pruefen({**AUSWERTUNG, "zahlung": {"betrag": "123,45 €", "referenz": "4711", "art": "Überweisung",
                                                         "faellig": "20.12.2026"}})
    assert fehler == [] and aus["zahlung"] == {"betrag": 123.45, "empfaenger": "Stadtwerke Musterstadt",
                                              "referenz": "4711", "faellig": "2026-12-20", "art": "ueberweisung"}
    aus, _f, _h = pruefen({**AUSWERTUNG, "zahlung": {"betrag": 5, "referenz": "DE89 3704 0044 0532 0130 00"}})
    assert aus["zahlung"]["referenz"] == ""
    assert pruefen(AUSWERTUNG)[0]["zahlung"] == {}
