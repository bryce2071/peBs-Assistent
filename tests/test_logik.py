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


def test_aufgaben_eingang_erstellt():
    """Ab 1.43.0: seit wann eine Aufgabe unter „Zu tun“ steht – gleiche behalten ihn, neue bekommen jetzt, gleich
    lautende aus einer Mail ihren früheren Eingang; alte Aufgaben bekommen einmal die Zeit der Auswertung."""
    alt = [{"id": "a1", "text": "Zählerstand melden", "erstellt": "2026-12-01T06:40:00+01:00"}]
    neu = [{"text": "Zählerstand melden", "stufe": "sollte"}, {"text": "Rechnung überweisen", "stufe": "muss"},
           {"text": "Neu dazu", "stufe": "sollte"}]
    frueher = logik.aufgaben_eingang([
        {"text": "Rechnung überweisen!", "erstellt": "2026-12-05T10:10:00+01:00"},
        {"text": "Neu dazu", "erstellt": "2026-12-05T10:10:00+01:00", "geloescht": True},  # ausgeblendet: zählt nicht
        {"text": "Erledigtes", "erstellt": "2026-12-04T08:00:00+01:00", "erledigt": "2026-12-04T09:00:00+01:00"}])
    assert frueher == {"rechnung überweisen": "2026-12-05T10:10:00+01:00"}
    aus = logik.aufgaben_zusammenfuehren(alt, neu, jetzt="2026-12-07T19:35:00+01:00", frueher=frueher)
    assert [a["erstellt"] for a in aus] == ["2026-12-01T06:40:00+01:00", "2026-12-05T10:10:00+01:00",
                                            "2026-12-07T19:35:00+01:00"]
    assert logik.aufgaben_zusammenfuehren([], neu[:1])[0]["erstellt"] is None  # ohne jetzt: unbekannt

    dok = {"hochgeladen": "2026-11-30T09:00:00+01:00", "auswertung": {"stand": "2026-11-30T19:34:00+01:00"},
           "aufgaben": [{"id": "a1", "text": "x"}, {"id": "a2", "text": "y", "erstellt": "2026-12-02T06:35:00+01:00"}]}
    assert logik.erstellt_nachtragen(dok) == 1 and logik.erstellt_nachtragen(dok) == 0
    assert [a["erstellt"] for a in dok["aufgaben"]] == ["2026-11-30T19:34:00+01:00", "2026-12-02T06:35:00+01:00"]
    mail = {"geholt": "2026-12-03T08:00:00+01:00", "auswertung": None, "aufgaben": [{"id": "a3", "text": "z"}]}
    assert logik.erstellt_nachtragen(mail) == 1 and mail["aufgaben"][0]["erstellt"] == "2026-12-03T08:00:00+01:00"
    assert logik.erstellt_nachtragen({"aufgaben": [{"id": "a4"}]}) == 0  # nichts bekannt: bleibt leer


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

    # ab 1.59.0: abschließen, ohne es zu tun – auch so, wie man es sagt
    assert logik.status_sauber("nein – mache ich nicht") == logik.status_sauber("Nein, nicht erledigt") == "abgelehnt"
    assert logik.status_sauber("ignorieren") == logik.status_sauber("Ignoriert.") == "ignoriert"
    assert logik.status_sauber("hat sich erledigt") == logik.status_sauber("nicht nötig") == "hat_sich_erledigt"
    # ab 1.72.1 heißt er in der Anzeige „nichts zu tun“ – das geht auch als Eingabe
    assert logik.status_sauber("nichts zu tun") == logik.status_sauber("Nichts mehr zu tun") == "hat_sich_erledigt"
    assert logik.AUFGABE_STATUS_TEXT["hat_sich_erledigt"] == "nichts zu tun"
    assert logik.status_sauber("nicht erledigt") is None  # offen oder nein? – nicht raten
    zu = {"erledigt": "2026-12-18T23:30:00+01:00", "status": "ignoriert"}
    assert logik.aufgabe_status(zu) == "ignoriert" and not logik.aufgabe_gemacht(zu)
    assert logik.aufgabe_status({"status": "abgelehnt"}) == "offen"  # ohne Zeitpunkt nicht abgeschlossen
    assert logik.aufgabe_gemacht({"erledigt": "2026-12-07", "status": "erledigt"})
    assert logik.aufgabe_gemacht({"erledigt": "2026-12-07"}) and not logik.aufgabe_gemacht({"status": "erledigt"})
    assert set(logik.AUFGABE_STATUS) == set(logik.AUFGABE_STATUS_TEXT)
    dok = {"auswertung": {"x": 1}, "aufgaben": [{**zu, "id": "a1"}, {"id": "a2", "erledigt": "x", "status": "abgelehnt"}]}
    assert logik.handlung_gesamt(dok) == "nein"  # „Nichts mehr zu tun“ statt „Erledigt“
    dok["aufgaben"].append({"id": "a3", "erledigt": "x", "status": "erledigt"})
    assert logik.handlung_gesamt(dok) == "erledigt"
    assert logik.offene_aufgaben(dok) == []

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


def test_nichts_zu_tun_grund():
    """Ab 1.65.0 – „Alle mit „nichts zu tun“ abschließen“: Wer kommt mit (""), wer trägt gar nicht „nichts zu tun“
    (None), und warum bleibt der Rest in der Liste?"""
    dok = {"id": "d1", "status": "ausgewertet", "auswertung": {"titel": "Info"}, "aufgaben": []}
    assert logik.nichts_zu_tun_grund(dok) == ""
    # nicht „nichts zu tun“: offene oder erledigte Aufgabe, nicht ausgewertet, schon abgeschlossen, eine Mail
    assert logik.nichts_zu_tun_grund({**dok, "aufgaben": [{"id": "a1", "text": "Zahlen", "stufe": "muss"}]}) is None
    gemacht = {"id": "a1", "text": "Zahlen", "erledigt": "2026-12-07T10:00:00+01:00", "status": "erledigt"}
    assert logik.nichts_zu_tun_grund({**dok, "aufgaben": [gemacht]}) is None  # „erledigt“, nicht „nichts zu tun“
    zurueck = {"id": "a1", "text": "Zahlen", "spaeter": "2027-01-15"}  # zurückgestellt ist weiter offen
    assert logik.nichts_zu_tun_grund({**dok, "aufgaben": [zurueck]}) is None
    assert logik.nichts_zu_tun_grund({**dok, "auswertung": None}) is None
    assert logik.nichts_zu_tun_grund({**dok, "abgeschlossen": "2026-12-07T10:00:00+01:00"}) is None
    assert logik.nichts_zu_tun_grund({**dok, "mail": True}) is None
    # alle Aufgaben ohne Tun abgeschlossen („hat sich erledigt“): auch das ist „nichts zu tun“
    ohne_tun = {**dok, "aufgaben": [{**gemacht, "status": "hat_sich_erledigt"}]}
    assert logik.handlung_gesamt(ohne_tun) == "nein" and logik.nichts_zu_tun_grund(ohne_tun) == ""
    # braucht noch einen Blick
    assert logik.nichts_zu_tun_grund({**dok, "status": "wartet", "warte_auf_neu": True}) == "arbeit"
    assert logik.nichts_zu_tun_grund({**dok, "status": "paperless"}) == "arbeit"
    assert logik.nichts_zu_tun_grund({**dok, "status": "fehler"}) == "problem"
    assert logik.nichts_zu_tun_grund({**dok, "warnung": "Weitergabe fehlgeschlagen"}) == "problem"
    assert logik.nichts_zu_tun_grund({**dok, "ablage": {"fehler": "Ordner fehlt"}}) == "problem"
    assert logik.nichts_zu_tun_grund({**dok, "auftraege": [{"id": "x1", "status": "laeuft"}]}) == "rueckfrage"
    assert logik.nichts_zu_tun_grund({**dok, "auftraege": [{"id": "x1", "status": "beantwortet"}]}) == "rueckfrage"
    gelesen = {"id": "x1", "status": "beantwortet", "gelesen": "2026-12-08T08:00:00+01:00"}
    assert logik.nichts_zu_tun_grund({**dok, "auftraege": [gelesen]}) == ""
    for stand in logik.ZAHLUNG_NOCH_OFFEN:  # zu überweisen, zu bestätigen, Buchung fehlt
        assert logik.nichts_zu_tun_grund(dok, stand) == "zahlung", stand
    for stand in ("erwartet", "bezahlt", "markiert", "erledigt", "vermutlich", "keine", "doppelt", "beleg", ""):
        assert logik.nichts_zu_tun_grund(dok, stand) == "", stand  # erwartete Lastschriften kommen mit
    assert logik.nichts_zu_tun_grund(dok, "", einsortieren=True) == "einsortieren"
    assert set(logik.ZAHLUNG_NOCH_OFFEN) == {"vorschlag", "fehlt", "ueberfaellig", "teilweise", "offen"}
    assert set(logik.NICHTS_ZU_TUN_GRUENDE) == {"arbeit", "problem", "rueckfrage", "zahlung", "einsortieren", "beleg"}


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
    # Abschließen ohne Tun (ab 1.59.0) entscheidet nur der Nutzer – nicht als Vorschlag der Claude-Aufgabe
    aus, fehler = logik.auftrag_antwort_pruefen({"antwort": "…", "vorschlaege": [{"aufgabe": "a1",
                                                                                 "status": "ignoriert"}]}, aufgaben)
    assert aus["vorschlaege"] == [] and "unbekannter status „ignoriert“" in fehler[0]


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


def test_betraege_und_zahlungsaufgaben():
    assert logik.betrag_zahl("30,00 €") == 30.0 and logik.betrag_zahl("1.234,56 EUR") == 1234.56
    assert logik.betrag_zahl("123.45") == 123.45 and logik.betrag_zahl("1.234 €") == 1234.0
    assert logik.betrag_zahl(-12.5) == 12.5 and logik.betrag_zahl("kein Betrag") is None and logik.betrag_zahl(True) is None
    assert logik.zahlungs_aufgabe("87,63 € an die Praxis überweisen")
    assert logik.zahlungs_aufgabe("Prüfen, ob die Rechnung bezahlt ist")
    assert not logik.zahlungs_aufgabe("Zuzahlung als Krankheitskosten vormerken")
    assert not logik.zahlungs_aufgabe("Zahlung als Handwerkerleistung für die Steuererklärung vormerken")
    assert not logik.zahlungs_aufgabe("Lastschrift-Beleg bei der Krankenkasse einreichen")
    assert logik.euro_text(1234.5) == "1.234,50 €" and logik.euro_text("x") == ""
    assert logik.differenz_text(3.5) == "3,50 € mehr als die Rechnung (z. B. Mahngebühr)"
    assert logik.differenz_text(-0.9) == "0,90 € weniger als die Rechnung (z. B. Skonto)"
    assert logik.differenz_text(0.001) == "" and logik.differenz_text(2, "ein") == "2,00 € mehr als erwartet"


def rechnung(**auswertung):
    aufgaben = auswertung.pop("aufgaben", [])
    return {"id": "d0000000001", "hochgeladen": "2026-12-07T15:00:00+01:00", "aufgaben": aufgaben,
            "auswertung": {"art": "Rechnung", "absender": "Stadtwerke Musterstadt", "datum": "2026-11-20",
                           "eckdaten": [], **auswertung}}


def test_rechnung_aus_dokument():
    dok = rechnung(eckdaten=[{"name": "Betrag", "wert": "123,45 €"}, {"name": "Rechnungsnummer", "wert": "RE-2026-4711"},
                             {"name": "Kundennummer", "wert": "K 998877"}, {"name": "Abrechnungsjahr", "wert": "2026"},
                             {"name": "Zahlbar bis", "wert": "05.12.2026"}],
                   aufgaben=[{"id": "a1", "text": "123,45 € überweisen"}, {"id": "a2", "text": "Zählerstand melden"},
                             {"id": "a3", "text": "Bezahlt? Prüfen", "erledigt": "2026-12-01"}])
    r = logik.rechnung_aus_dokument(dok)
    assert r["betrag"] == 123.45 and r["richtung"] == "aus" and r["art"] == "ueberweisung"
    assert r["aufgaben"] == ["a1"] and r["zahlungsaufgaben"] == ["a1", "a3"] and r["faellig"] == "2026-12-05"
    assert r["referenzen"] == [{"wert": "re20264711", "fest": True}, {"wert": "k998877", "fest": False}]
    assert r["empfaenger"] == ["Stadtwerke Musterstadt"] and r["datum"] == "2026-11-20"
    assert logik.zahlung_aus_dokument(dok)["aufgaben"] == ["a1"]
    # auch ohne Zahlungsaufgabe: jede Rechnung – nur ohne Betrag nicht
    assert logik.rechnung_aus_dokument({**dok, "aufgaben": []})["zahlungsaufgaben"] == []
    assert logik.zahlung_aus_dokument({**dok, "aufgaben": []}) is None
    assert logik.rechnung_aus_dokument(rechnung()) is None
    # Angaben der Auswertung („zahlung“) gehen vor
    mit = rechnung(zahlung={"betrag": 99.0, "empfaenger": "Muster AG", "referenz": "K-778899", "art": "lastschrift",
                            "faellig": "2026-12-15"})
    r2 = logik.rechnung_aus_dokument(mit)
    assert (r2["betrag"], r2["art"], r2["faellig"], r2["empfaenger"][0]) == (99.0, "lastschrift", "2026-12-15", "Muster AG")
    assert r2["referenzen"][0] == {"wert": "k778899", "fest": True}
    # keine Rechnungen: Preiserhöhung, Information, Tankbeleg, Lohnabrechnung
    for art in ("Preiserhöhung", "Information", "Tankquittung", "Gehaltsabrechnung", "Vertrag"):
        assert logik.rechnung_aus_dokument(rechnung(art=art, eckdaten=[{"name": "Betrag", "wert": "86,61 €"}])) is None, art
    # Beitragsrechnung per Lastschrift: Beitrag als Betrag, Fälligkeit aus dem Text, Vertragsnummer wiederkehrend
    beitrag = logik.rechnung_aus_dokument(rechnung(
        art="Beitragsrechnung", absender="Muster Versicherung", datum="",
        handlung={"text": "Der Beitrag wird automatisch abgebucht."},
        eckdaten=[{"name": "Vertragsnummer", "wert": "1234567-8"}, {"name": "Beitrag", "wert": "19,87 € monatlich"},
                  {"name": "Fälligkeit", "wert": "11.12.2026 (Lastschrift)"}],
        aufgaben=[{"id": "s1", "text": "Beitrag (19,87 €) für die Steuererklärung vormerken"}]))
    assert (beitrag["betrag"], beitrag["art"], beitrag["faellig"]) == (19.87, "lastschrift", "2026-12-11")
    assert beitrag["referenzen"] == [{"wert": "12345678", "fest": False}] and beitrag["aufgaben"] == []
    # Abrechnung: Nachzahlung bzw. Guthaben, nicht die Jahreskosten
    nach = logik.rechnung_aus_dokument(rechnung(art="Jahresabrechnung", eckdaten=[
        {"name": "Gesamtbetrag", "wert": "1.234,00 €"}, {"name": "Nachzahlung", "wert": "56,78 €"}]))
    assert (nach["betrag"], nach["richtung"]) == (56.78, "aus")
    gut = logik.rechnung_aus_dokument(rechnung(art="Jahresabrechnung", eckdaten=[
        {"name": "Gesamtbetrag", "wert": "1.234,00 €"}, {"name": "Guthaben", "wert": "40,10 €"}]))
    assert (gut["betrag"], gut["richtung"], gut["art"]) == (40.1, "ein", "gutschrift")
    assert logik.rechnung_aus_dokument(rechnung(art="Jahresabrechnung", eckdaten=[
        {"name": "Gesamtbetrag", "wert": "1.234,00 €"}])) is None
    erst = logik.rechnung_aus_dokument(rechnung(art="Erstattung", absender="Musterkasse",
                                                eckdaten=[{"name": "Erstattung", "wert": "45,60 €"}]))
    assert (erst["betrag"], erst["richtung"]) == (45.6, "ein")
    beleg = logik.rechnung_aus_dokument(rechnung(art="Kaufbeleg", eckdaten=[{"name": "Summe", "wert": "19,99 €"}]))
    assert beleg["art"] == "beleg"


def b(nr, datum, betrag, gegen, zweck="", **x):
    return logik.buchung_vorbereiten({"id": f"fg:{nr}", "datum": datum, "betrag": betrag, "gegenpartei": gegen,
                                      "zweck": zweck, "konto": "Girokonto", **x})


def finden(r, buchungen, **x):
    vor = {"vergeben": set(), "abgelehnt": set(), "haeufig": set(), "fremde_nummern": set(),
           "heute": date(2026, 12, 9), **x}
    return logik.zahlung_finden(r, [y for y in buchungen if y], **vor)


def ids(erg):
    return [y["id"] for y in erg.get("buchungen") or []] or [v["buchung"]["id"] for v in erg.get("vorschlaege") or []]


def test_zahlung_finden_sicher():
    r = logik.rechnung_aus_dokument(rechnung(
        eckdaten=[{"name": "Betrag", "wert": "123,45 €"}, {"name": "Rechnungsnummer", "wert": "RE-2026-4711"}],
        aufgaben=[{"id": "a1", "text": "123,45 € überweisen"}]))
    passend = b(1, "2026-11-28", -123.45, "Stadtwerke Musterstadt", "RE-2026-4711")
    nur_name = b(2, "2026-11-29", -123.45, "Stadtwerke Musterstadt GmbH", "Abschlag")
    fremd = b(3, "2026-11-30", -123.45, "Elektromarkt", "Kartenzahlung")
    erg = finden(r, [fremd, passend, nur_name])
    assert erg["stand"] == "bezahlt" and ids(erg) == ["fg:1"] and "Rechnungsnummer" in erg["grund"]
    assert ids(finden(r, [fremd, nur_name])) == ["fg:2"]
    assert finden(r, [passend], vergeben={"fg:1"})["stand"] == "keine"
    assert finden(r, [passend], abgelehnt={"fg:1"})["stand"] == "keine"
    assert finden(r, [b(5, "2026-11-01", -123.45, "Stadtwerke Musterstadt", "RE-2026-4711")])["stand"] == "keine"
    assert finden(r, [b(6, "2026-11-28", 123.45, "Stadtwerke Musterstadt", "RE-2026-4711")])["stand"] == "keine"
    assert finden(r, [{**passend, "umbuchung": True}])["stand"] == "keine"
    # schon einer anderen Rechnung des Assistenten zugeordnet bzw. die Nummer einer anderen Rechnung im Text
    belegt = {**passend, "belege": [{"quelle": "pebs_assistent", "id": "d0000000002"}]}
    assert finden(r, [belegt], dok_id="d0000000001")["stand"] == "keine"
    assert finden(r, [{**passend, "belege": [{"quelle": "pebs_assistent", "id": "d0000000001"}]}],
                  dok_id="d0000000001")["stand"] == "bezahlt"
    andere = b(7, "2026-11-28", -123.45, "Stadtwerke Musterstadt", "RE-2026-5555")
    assert finden(r, [andere], fremde_nummern={"re20265555"})["stand"] == "keine"
    # Mahngebühr: Rechnungsnummer und Empfänger, 5 € mehr; Skonto: 2 % weniger
    mahnung = b(8, "2026-12-03", -128.45, "Stadtwerke Musterstadt", "Mahnung RE-2026-4711")
    erg = finden(r, [mahnung])
    assert erg["stand"] == "bezahlt" and ids(erg) == ["fg:8"] and "Betrag auf den Cent" not in erg["grund"]
    assert finden(r, [b(9, "2026-11-25", -120.98, "Stadtwerke Musterstadt", "RE-2026-4711 Skonto")])["stand"] == "bezahlt"
    # kurze Nummern nur als eigene Zahl, nicht mitten in einer langen
    kurz = logik.rechnung_aus_dokument(rechnung(absender="Praxis Muster", eckdaten=[
        {"name": "Betrag", "wert": "80,00 €"}, {"name": "Rechnungsnummer", "wert": "4711"}]))
    assert finden(kurz, [b(10, "2026-11-25", -80.0, "Irgendwer", "Ref 9947112233")])["stand"] == "keine"
    assert finden(kurz, [b(11, "2026-11-25", -80.0, "Irgendwer", "Rg. 4711")])["stand"] == "bezahlt"
    # die Rechnungsnummer schlägt den genauen Betrag mit Empfänger (z. B. Mahnung bezahlt, Abschlag zufällig gleich)
    erg = finden(r, [b(13, "2026-11-30", -123.45, "Stadtwerke Musterstadt", "Abschlag"), mahnung])
    assert ids(erg) == ["fg:8"]
    # zweimal dieselbe Rechnungsnummer: die erste zählt, Hinweis auf doppelte Zahlung
    doppelt = finden(r, [passend, b(12, "2026-12-02", -123.45, "Stadtwerke Musterstadt", "RE-2026-4711")])
    assert ids(doppelt) == ["fg:1"] and "doppelt" in doppelt["hinweis"]


def test_zahlung_finden_teilzahlungen():
    r = logik.rechnung_aus_dokument(rechnung(absender="Autohaus Muster", eckdaten=[
        {"name": "Rechnungsbetrag", "wert": "300,00 €"}, {"name": "Rechnungsnummer", "wert": "R-77001"}]))
    erste = b(1, "2026-11-25", -100.0, "Autohaus Muster", "Rate 1 R-77001")
    zweite = b(2, "2026-12-01", -100.0, "Autohaus Muster", "Rate 2 R-77001")
    erg = finden(r, [erste, zweite])
    assert erg["stand"] == "teilweise" and erg["summe"] == 200.0 and ids(erg) == ["fg:1", "fg:2"]
    erg = finden(r, [erste, zweite, b(3, "2026-12-05", -100.0, "Autohaus Muster", "Rate 3 R-77001")])
    assert erg["stand"] == "bezahlt" and len(erg["buchungen"]) == 3 and "3 Zahlungen" in erg["grund"]
    # ganz anderer Betrag mit der Nummer: nur Vorschlag
    erg = finden(r, [b(4, "2026-11-25", -950.0, "Autohaus Muster", "R-77001")])
    assert erg["stand"] == "vorschlag" and "ganz anderer Betrag" in erg["vorschlaege"][0]["grund"]


def test_datum_und_betrag_sind_keine_nummer():
    """Ab 1.62.1: „Bestelldatum 12.03.2026“ ist keine Rechnungsnummer – sonst stand sie im Buchungstext jeder
    Kartenzahlung dieses Tages, und die fand der Abgleich als „Rechnungsnummer im Verwendungszweck“."""
    dok = rechnung(absender="Musterverlag GmbH", datum="2026-03-12", eckdaten=[
        {"name": "Bestelldatum", "wert": "12.03.2026"}, {"name": "Rechnungsbetrag", "wert": "66,98 €"},
        {"name": "Bestellnummer", "wert": "BN-55443"}, {"name": "Auftrag vom", "wert": "2026-03-12"}],
        aufgaben=[{"id": "a1", "text": "Rechnung vom 12/03/2026 über 66,98 € bezahlen"}])
    r = logik.rechnung_aus_dokument(dok)
    assert r["referenzen"] == [{"wert": "bn55443", "fest": True}]
    assert logik.verwendungszweck(dok) == ("Bestellnummer", "BN-55443")
    # nur ein Datum: kein Verwendungszweck, keine Nummer
    nur_datum = rechnung(absender="Musterverlag GmbH", datum="2026-03-12", eckdaten=[
        {"name": "Bestelldatum", "wert": "12.03.2026"}, {"name": "Betrag", "wert": "66,98 €"}],
        zahlung={"betrag": 66.98, "referenz": "12.03.2026"})
    r2 = logik.rechnung_aus_dokument(nur_datum)
    assert r2["referenzen"] == [] and logik.verwendungszweck(nur_datum) == ("", "")
    # Kartenzahlung im Supermarkt am selben Tag mit anderem Betrag: kein Vorschlag mehr
    karte = b(1, "2026-03-13", -161.48, "Supermarkt Muster",
              "12.03.2026 08.15.02 986033 EUR 161,48 Kartenzahlung girocard")
    assert finden(r2, [karte], heute=date(2026, 3, 25))["stand"] == "keine"
    # … und mit einem Betrag in der Toleranz nicht als „bezahlt“ zugeordnet
    nah = b(2, "2026-03-13", -70.00, "Supermarkt Muster", "12.03.2026 10.12.33 EUR 70,00 Kartenzahlung")
    assert finden(r2, [nah], heute=date(2026, 3, 25))["stand"] == "keine"
    # die Nummer einer anderen Rechnung sperrt die Kartenzahlungen dieses Tages nicht mehr
    assert finden(r, [b(3, "2026-03-14", -66.98, "Musterverlag GmbH", "Bestellung BN-55443")],
                  heute=date(2026, 3, 25))["stand"] == "bezahlt"


def test_zahlung_finden_kartenzahlung_und_vorschlaege():
    praxis = logik.rechnung_aus_dokument(rechnung(absender="Zahnarztpraxis Erika Muster", datum="2026-11-24",
                                                  eckdaten=[{"name": "Betrag", "wert": "87,63 €"},
                                                            {"name": "Rechnungsnummer", "wert": "40815"}]))
    karte = b(1, "2026-11-24", -87.63, "Zahnpraxis", "Kartenterminal")
    erg = finden(praxis, [karte])
    assert erg["stand"] == "bezahlt" and "am selben Tag" in erg["grund"]
    # Betrag mit Cent, aber Wochen später und anderer Name: nur Vorschlag
    spaeter = b(2, "2026-12-08", -87.63, "Online-Shop", "Bestellung")
    assert finden(praxis, [spaeter])["stand"] == "vorschlag"
    assert finden(praxis, [{**spaeter, "vertrag": "v1"}])["stand"] == "keine"  # Teil eines Vertrags
    # runder Betrag ohne Namen oder Nummer: nichts (z. B. ein Sparplan über 25 €)
    rund = logik.rechnung_aus_dokument(rechnung(absender="Musterzentrale", eckdaten=[{"name": "Betrag", "wert": "25,00 €"}]))
    assert finden(rund, [b(3, "2026-12-01", -25.0, "Musterbank Oberdorf", "Sparplan")])["stand"] == "keine"
    # mehrere gleich gute Abbuchungen weit weg von der Fälligkeit: Vorschläge
    strom = logik.rechnung_aus_dokument(rechnung(eckdaten=[{"name": "Betrag", "wert": "50,00 €"}]))
    zwei = finden(strom, [b(4, "2026-11-25", -50.0, "Stadtwerke Musterstadt", "A"),
                          b(5, "2026-11-26", -50.0, "Stadtwerke Musterstadt", "B")])
    assert zwei["stand"] == "vorschlag" and ids(zwei) == ["fg:4", "fg:5"]
    # Empfänger passt, anderer Betrag ohne Nummer: Vorschlag
    anders = finden(strom, [b(6, "2026-11-30", -55.0, "Stadtwerke Musterstadt", "Mahnung")])
    assert anders["stand"] == "vorschlag" and "Betrag 55,00 € statt 50,00 €" in anders["vorschlaege"][0]["grund"]


def test_zahlung_finden_wiederkehrend():
    """Monatliche Lastschrift: nur die Abbuchung zur Fälligkeit, nicht die des Vormonats."""
    r = logik.rechnung_aus_dokument(rechnung(art="Beitragsrechnung", absender="Muster Versicherung", datum="",
                                             eckdaten=[{"name": "Vertragsnummer", "wert": "1234567-8"},
                                                       {"name": "Beitrag", "wert": "19,87 €"},
                                                       {"name": "Fälligkeit", "wert": "11.12.2026 (Lastschrift)"}]))
    monate = [b(m, f"2026-{m:02d}-11", -19.87, "Muster Versicherung AG", "Vertrag 1234567-8", vertrag="v1")
              for m in (9, 10, 11)]
    assert finden(r, monate)["stand"] == "keine"
    erg = finden(r, monate + [b(12, "2026-12-11", -19.87, "Muster Versicherung AG", "Vertrag 1234567-8", vertrag="v1")])
    assert erg["stand"] == "bezahlt" and ids(erg) == ["fg:12"]
    assert logik.haeufige_nummern([r], monate) == {"12345678"}


def _zuzahlung_rechnung():
    """Frei erfundene Zuzahlungsrechnung über 30 € – derselbe Empfänger bekommt jedes Quartal 30 €."""
    return logik.rechnung_aus_dokument(rechnung(
        absender="Musterkasse Abrechnungsstelle", datum="2026-03-05",
        eckdaten=[{"name": "Rechnungsbetrag", "wert": "30,00 €"}, {"name": "Rechnungsnummer", "wert": "55501-123456"},
                  {"name": "Zahlbar bis", "wert": "26.03.2026"}],
        aufgaben=[{"id": "a1", "text": "30,00 € an Musterkasse überweisen (Rechnung 55501-123456)"}]))


def test_haeufige_nummern_buendel():
    """Ab 1.67.0: Zahlung nach der Mahnung, dieselbe Rechnung noch einmal bezahlt, die Rückzahlung – die Nummer in drei
    Buchungen binnen weniger Wochen ist eine Rechnungsnummer, keine Kundennummer."""
    r = {"referenzen": [{"wert": "55501123456", "fest": True}]}
    buendel = [b(1, "2026-04-15", -35.0, "Musterkasse", "55501-123456 Mahnung"),
               b(2, "2026-04-28", -30.0, "Musterkasse", "55501-123456"),
               b(3, "2026-05-08", 30.0, "Musterkasse", "55501-123456 Rueckzahlung")]
    assert logik.haeufige_nummern([r], buendel) == set()
    # mehr als vier in wenigen Wochen bzw. über mehr als 45 Tage verteilt: häufig wie bisher
    fuenf = buendel + [b(4, "2026-05-10", -30.0, "Musterkasse", "55501-123456"),
                       b(5, "2026-05-12", -30.0, "Musterkasse", "55501-123456")]
    assert logik.haeufige_nummern([r], fuenf) == {"55501123456"}
    weit = buendel[:2] + [b(6, "2026-07-01", -30.0, "Musterkasse", "55501-123456")]
    assert logik.haeufige_nummern([r], weit) == {"55501123456"}
    assert logik.haeufige_nummern([r], buendel[:2]) == set()


def test_zahlung_finden_mahnung_doppelt_und_rueckzahlung():
    """Ab 1.67.0 (Anlass: eine Zuzahlungsrechnung, deren Zahlung der Abgleich nie fand): erst nach der Mahnung mit
    Gebühr bezahlt, dann noch einmal den Rechnungsbetrag, der zurückkam – und jedes Quartal 30 € an denselben
    Empfänger. Bis 1.66 galt die Nummer in diesen drei Buchungen als Kundennummer, und wegen der wiederkehrenden 30 €
    zählte nur eine Zahlung nahe der Fälligkeit – also keine."""
    r = _zuzahlung_rechnung()
    quartale = [b(10, "2025-12-29", -30.0, "Musterkasse Abrechnungsstelle", "55501-100001"),
                b(11, "2026-07-10", -35.0, "Musterkasse Abrechnungsstelle", "MA4711 / 55501-200002"),
                b(12, "2026-10-19", -30.0, "Musterkasse Abrechnungsstelle", "55501-300003")]
    mahnung = b(1, "2026-04-15", -35.0, "Musterkasse Abrechnungsstelle", "MA0815 / 55501-123456 / 01.04.2026")
    nochmal = b(2, "2026-04-28", -30.0, "Musterkasse Abrechnungsstelle", "55501-123456 TAN")
    zurueck = b(3, "2026-05-08", 30.0, "Musterkasse Abrechnungsstelle", "55501-123456 Rueckzahlung Doppelzahlung")
    alle = quartale + [mahnung, nochmal, zurueck]
    heute = date(2026, 12, 20)
    assert logik.haeufige_nummern([r], alle) == set()
    assert finden(r, alle, haeufig={"55501123456"}, heute=heute)["stand"] == "keine"  # so war es bis 1.66
    erg = finden(r, alle, heute=heute)
    # genau der Rechnungsbetrag kam zurück – es zählt die Zahlung nach der Mahnung (mit Gebühr)
    assert erg["stand"] == "bezahlt" and ids(erg) == ["fg:1"] and "Betrag auf den Cent" not in erg["grund"]
    assert erg["hinweis"] == ("Mit derselben Rechnungsnummer gibt es noch 30,00 € am 28.04.2026 – vielleicht doppelt "
                              "bezahlt; zurückgezahlt: 30,00 € am 08.05.2026.")
    # ohne Rückzahlung bleibt es beim genauen Betrag, der Hinweis nennt die Zahlung nach der Mahnung
    erg = finden(r, quartale + [mahnung, nochmal], heute=heute)
    assert ids(erg) == ["fg:2"] and erg["hinweis"] == (
        "Mit derselben Rechnungsnummer gibt es noch 35,00 € am 15.04.2026 – vielleicht doppelt bezahlt.")
    # nur die Zahlung nach der Mahnung: Mahngebühr wie bisher, kein Hinweis
    erg = finden(r, quartale + [mahnung], heute=heute)
    assert ids(erg) == ["fg:1"] and erg["hinweis"] == ""
    # genauer Betrag mit Nummer und eine Rückzahlung, aber keine andere Zahlung: es bleibt die genaue
    erg = finden(r, quartale + [nochmal, zurueck], heute=heute)
    assert ids(erg) == ["fg:2"] and erg["hinweis"] == "Mit derselben Rechnungsnummer kamen 30,00 € am 08.05.2026 zurück."


def test_zahlung_suchen():
    """„Nochmals suchen“ (ab 1.67.0): weiter gefasst als zahlung_finden – nur zum Bestätigen."""
    r = _zuzahlung_rechnung()
    heute = date(2026, 12, 20)
    nummer = b(1, "2026-04-15", -950.0, "Irgendwer", "55501-123456")  # eigene Nummer, ganz anderer Betrag
    spaet = b(2, "2026-09-30", -30.0, "Musterkasse Abrechnungsstelle", "Zuzahlung")  # Monate nach der Fälligkeit
    gebuehr = b(3, "2026-04-20", -35.0, "Musterkasse", "Zahlung")  # Mahngebühr ohne Nummer
    quartal = b(4, "2026-07-10", -30.0, "Musterkasse Abrechnungsstelle", "55501-200002")  # andere Rechnung, gleicher Aufbau
    fremd = b(5, "2026-04-02", -30.0, "Musterkasse Abrechnungsstelle", "RE 777888999")  # Nummer einer anderen Rechnung
    vorher = b(6, "2026-01-10", -30.0, "Musterkasse Abrechnungsstelle", "55501-123456")  # vor dem Rechnungsdatum
    gutschrift = b(7, "2026-05-08", 30.0, "Musterkasse Abrechnungsstelle", "55501-123456")  # andere Richtung
    genau = b(8, "2026-03-20", -30.0, "Musterkasse Abrechnungsstelle", "55501-123456")  # eigene Nummer, genau
    alle = [nummer, spaet, gebuehr, quartal, fremd, vorher, gutschrift]
    weiter = {"vergeben": set(), "abgelehnt": set(), "haeufig": set(), "fremde_nummern": {"777888999"}, "heute": heute}

    def suche(buchungen, **x):
        return [(v["buchung"]["id"], v["grund"]) for v in logik.zahlung_suchen(r, buchungen, **{**weiter, **x})]

    assert suche(alle) == [("fg:1", "Rechnungsnummer im Verwendungszweck, Betrag 950,00 € statt 30,00 €"),
                           ("fg:2", "Betrag auf den Cent, Empfänger passt"),
                           ("fg:3", "Empfänger passt, Betrag 35,00 € statt 30,00 €")]
    assert suche(alle + [genau])[0] == ("fg:8", "Rechnungsnummer im Verwendungszweck, Betrag auf den Cent")
    assert [i for i, _g in suche(alle + [genau], maximal=2)] == ["fg:8", "fg:1"]
    # vergeben, verworfen und schon vorgeschlagen fallen weg; ebenso einer anderen Rechnung zugeordnete Buchungen
    assert suche(alle, vergeben={"fg:1"}, abgelehnt={"fg:2"}, ohne={"fg:3"}) == []
    belegt = {**spaet, "belege": [{"quelle": "pebs_assistent", "id": "d0000000009"}]}
    assert [i for i, _g in suche([belegt], dok_id="d0000000001")] == []
    assert [i for i, _g in suche([belegt], dok_id="d0000000009")] == ["fg:2"]
    # Kunden- bzw. Vertragsnummer statt Empfänger; krummer Betrag auch ohne Namen, runder nicht
    kunde = logik.rechnung_aus_dokument(rechnung(absender="Musterverlag", datum="2026-03-05", eckdaten=[
        {"name": "Betrag", "wert": "87,63 €"}, {"name": "Kundennummer", "wert": "K-90817"}]))
    assert [g for _i, g in [(v["buchung"]["id"], v["grund"]) for v in logik.zahlung_suchen(
        kunde, [b(9, "2026-06-01", -87.63, "Lastschrift Einzug", "K-90817")], **weiter)]] == [
        "Betrag auf den Cent, Kunden- bzw. Vertragsnummer im Text"]
    assert [v["grund"] for v in logik.zahlung_suchen(
        kunde, [b(10, "2026-06-01", -87.63, "Online-Shop", "Bestellung")], **weiter)] == ["Betrag auf den Cent"]
    assert logik.zahlung_suchen(r, [b(11, "2026-06-01", -30.0, "Online-Shop", "Bestellung")], **weiter) == []
    # ohne Nummer: höchstens 10 € bzw. 20 % mehr und nicht aus einem Vertrag; aus einem Vertrag (jeden Monat derselbe
    # Betrag) nur die Buchung nächst der Fälligkeit
    assert [i for i, _g in suche([b(13, "2026-04-01", -45.0, "Musterkasse", "x"), b(14, "2026-04-02", -38.0, "Musterkasse", "y"),
                                 b(15, "2026-04-03", -38.0, "Musterkasse", "z", vertrag="v7")])] == ["fg:14"]
    monatlich = [b(20 + m, f"2026-{m:02d}-02", -30.0, "Musterkasse Abrechnungsstelle", "Beitrag", vertrag="v9")
                 for m in (3, 4, 5, 6)]
    assert [i for i, _g in suche(monatlich)] == ["fg:24"]  # der 02.04. liegt der Fälligkeit (26.03.) am nächsten
    # ein Datum im Text ist keine „Nummer gleichen Aufbaus“ (Rechnungsnummern mit Jahr vorne werden nie so geprüft)
    jahr = logik.rechnung_aus_dokument(rechnung(absender="Musterkasse", datum="2026-03-05", eckdaten=[
        {"name": "Betrag", "wert": "30,00 €"}, {"name": "Rechnungsnummer", "wert": "20260815"}]))
    assert [v["buchung"]["id"] for v in logik.zahlung_suchen(
        jahr, [b(12, "2026-04-01", -30.0, "Musterkasse", "20260401 Zahlung")], **weiter)] == ["fg:12"]


def test_rechnung_status_trotzdem_erledigt():
    """Ab 1.67.0: „Keine Zahlung gefunden – trotzdem erledigt“ – erledigt, ohne Hinweis auf eine fehlende Buchung."""
    dok = rechnung(eckdaten=[{"name": "Betrag", "wert": "42,50 €"}, {"name": "Zahlbar bis", "wert": "03.10.2026"}],
                   aufgaben=[{"id": "a1", "text": "42,50 € überweisen", "erledigt": "2026-12-20T10:00:00+01:00"}])
    dok["zahlung_hand"] = {"zeit": "2026-12-20T10:00:00+01:00", "datum": "2026-12-20", "art": "ueberwiesen",
                           "aufgaben": ["a1"], "notizen": {}, "bestaetigt": "2026-12-20", "grund": "nicht_gefunden"}
    r = logik.rechnung_aus_dokument(dok)
    for bis in ("2026-12-18", "2027-01-10"):
        st = logik.rechnung_status(dok, r, date(2026, 12, 20), bis)
        assert st["stand"] == "erledigt" and st["text"] == \
            "Keine Zahlung gefunden – von dir am 20.12.2026 als erledigt bestätigt"
    assert logik.markierung(dok, r)["grund"] == "nicht_gefunden"


def test_rechnung_status():
    heute = date(2026, 12, 9)
    dok = rechnung(eckdaten=[{"name": "Betrag", "wert": "42,50 €"}, {"name": "Zahlbar bis", "wert": "03.10.2026"}],
                   aufgaben=[{"id": "a1", "text": "42,50 € überweisen"}])
    r = logik.rechnung_aus_dokument(dok)
    assert logik.rechnung_status(dok, r, heute, "2026-12-07")["text"] == \
        "Offen – fällig seit 03.10.2026 (Kontoauszüge bis 07.12.2026)"
    st = logik.rechnung_status({**dok, "zahlung": {"datum": "2026-10-22", "betrag": 46.0, "differenz": 3.5,
                                                   "buchungen": ["fg:1"]}}, r, heute)
    assert st["stand"] == "bezahlt" and st["text"] == \
        "Bezahlt am 22.10.2026 · 46,00 € · 3,50 € mehr als die Rechnung (z. B. Mahngebühr)"
    st = logik.rechnung_status({**dok, "zahlung": {"datum": "2026-10-22", "betrag": 15.0, "vollstaendig": False}}, r, heute)
    assert st["stand"] == "teilweise" and st["text"] == "Teilweise bezahlt: 15,00 € von 42,50 €"
    assert logik.rechnung_status({**dok, "zahlung_vorschlaege": [{"buchung": "fg:1"}]}, r, heute)["stand"] == "vorschlag"
    # abgehakt: der Abgleich sucht weiter; reichen die Kontoauszüge eine Woche weiter ohne Buchung, gibt es einen Hinweis
    erledigt = {**dok, "aufgaben": [{"id": "a1", "text": "42,50 € überweisen", "erledigt": "2026-12-01"}]}
    r_e = logik.rechnung_aus_dokument(erledigt)
    st = logik.rechnung_status(erledigt, r_e, heute)
    assert st["stand"] == "markiert" and st["markiert"] == "2026-12-01" and not st["von_hand"]
    assert st["text"] == "Abgehakt am 01.12.2026 – die Buchung wird in den Kontoauszügen gesucht"
    assert logik.rechnung_status(erledigt, r_e, heute, "2026-12-07")["stand"] == "markiert"  # erst 6 Tage weiter
    st = logik.rechnung_status(erledigt, r_e, heute, "2026-12-08")
    assert st["stand"] == "fehlt" and st["text"] == \
        "Abgehakt am 01.12.2026 – bis 08.12.2026 keine Buchung in den Kontoauszügen"
    st = logik.rechnung_status(erledigt, r_e, date(2027, 2, 15), "2027-02-14")  # länger als 60 Tage her: kein Hinweis
    assert st["stand"] == "erledigt" and st["text"] == "Abgehakt am 01.12.2026 – keine Buchung gefunden"
    spaeter = rechnung(eckdaten=[{"name": "Betrag", "wert": "42,50 €"}, {"name": "Zahlbar bis", "wert": "28.12.2026"}])
    assert logik.rechnung_status(spaeter, logik.rechnung_aus_dokument(spaeter), heute)["text"] == \
        "Offen – fällig am 28.12.2026"
    lastschrift = rechnung(art="Beitragsrechnung", eckdaten=[{"name": "Beitrag", "wert": "19,87 €"},
                                                             {"name": "Fälligkeit", "wert": "11.12.2026 (Lastschrift)"}])
    st = logik.rechnung_status(lastschrift, logik.rechnung_aus_dokument(lastschrift), heute, "2026-12-07")
    assert st["stand"] == "erwartet" and st["text"] == "Lastschrift am 11.12.2026 erwartet"
    assert logik.rechnung_status(rechnung(art="Information"), None, heute) is None



def _zuzahlung(kennung, **mehr):
    """Eine Zuzahlungsrechnung (frei erfunden) – Grundlage für die Doppel-Tests."""
    auswertung = {"art": "Rechnung", "absender": "Musterkasse", "datum": "2026-12-04", "titel": "Zuzahlung Quartal",
                  "zahlung": {"betrag": 30.0, "referenz": "77123-445566", "empfaenger": "Musterkasse Abrechnungsstelle",
                              "faellig": "2026-12-28"},
                  "eckdaten": [{"name": "Betrag", "wert": "30,00 €"}, {"name": "Rechnungsnummer", "wert": "77123-445566"}]}
    aufgaben = [{"id": f"a{kennung}", "text": "30,00 € an Musterkasse überweisen (Rechnung 77123-445566)"}]
    dok = {"id": kennung, "hochgeladen": "2026-12-07T15:00:00+01:00", "aufgaben": aufgaben, "auswertung": auswertung}
    for k, v in mehr.items():
        if k in ("datum", "absender", "titel", "eckdaten", "art"):
            auswertung[k] = v
        elif k == "zahlung":
            auswertung["zahlung"] = {**auswertung["zahlung"], **v}
        else:
            dok[k] = v
    return dok


def _doppel(*doks, staende=None):
    heute = date(2026, 12, 20)
    eintraege = []
    for d in doks:
        r = logik.rechnung_aus_dokument(d)
        st = {"stand": (staende or {}).get(d["id"])} if staende and d["id"] in staende else \
            logik.rechnung_status(d, r, heute)
        eintraege.append((d, r, st))
    return logik.doppelte_rechnungen(eintraege)


def test_doppelte_rechnungen():
    """Ab 1.63.0: dieselbe Rechnung zweimal – etwa direkt in Paperless und noch einmal über den Assistenten. Die
    zweite wird aussortiert; behalten wird die bezahlte bzw. markierte, sonst die zuerst angekommene."""
    erst = _zuzahlung("d1")
    alt = _zuzahlung("d2", hochgeladen="2026-12-18T20:21:11+01:00", altbestand=True,
                     zahlung={"empfaenger": "Musterkasse GmbH"})
    assert _doppel(erst, alt) == {"d2": {"von": "d1", "grund": "gleiche Nummer, gleicher Betrag, gleiches Rechnungsdatum"}}
    assert _doppel(alt, erst) == _doppel(erst, alt)  # unabhängig von der Reihenfolge
    # die schon bezahlte bleibt – auch wenn sie später kam; eine nur von Hand markierte wird mit aussortiert
    assert _doppel(erst, alt, staende={"d2": "bezahlt"}) == {"d1": {"von": "d2", "grund": _doppel(erst, alt)["d2"]["grund"]}}
    assert _doppel(erst, alt, staende={"d1": "bezahlt", "d2": "markiert"})["d2"]["von"] == "d1"
    assert _doppel(erst, alt, staende={"d1": "markiert", "d2": "offen"})["d2"]["von"] == "d1"
    # „Keine Zahlung nötig“ bei einer: wer das schon so erledigt hat, bleibt dabei – nichts wird aussortiert
    assert _doppel(erst, alt, staende={"d1": "keine"}) == {} and _doppel(erst, alt, staende={"d2": "keine"}) == {}
    # bezahlt oder bestätigt wird nie aussortiert (beide bezahlt: nichts zu tun)
    assert _doppel(erst, alt, staende={"d1": "bezahlt", "d2": "bezahlt"}) == {}
    assert _doppel(erst, alt, staende={"d1": "bezahlt", "d2": "erledigt"}) == {}
    # von Hand „nicht doppelt“ (in beide Richtungen) und schon aussortierte zählen nicht
    assert _doppel(erst, {**alt, "doppelt_nein": ["d1"]}) == {}
    assert _doppel({**erst, "doppelt_nein": ["d2"]}, alt) == {}
    assert _doppel(erst, {**alt, "zahlung_doppelt": {"von": "d9"}}) == {}
    # mit einer (Teil-)Zahlung aus den Kontoauszügen bleibt es eine eigene Rechnung
    teil = {**alt, "zahlung": {"vollstaendig": False, "betrag": 10.0, "buchungen": ["fg:1"]}}
    assert _doppel(erst, teil, staende={"d1": "markiert", "d2": "markiert"}) == {}
    # Rechnung und Bestellbestätigung derselben Bestellung einen Tag auseinander: eine Zahlung
    best = _zuzahlung("d3", datum="2026-12-03", art="Bestellbestätigung", eckdaten=[{"name": "Bestellnummer",
                                                                                   "wert": "77123-445566"}])
    assert _doppel(erst, best)["d3"]["grund"] == "gleiche Nummer, gleicher Betrag, Rechnungsdatum 1 Tag auseinander"


def test_doppelte_rechnungen_nur_wenn_sicher():
    """Kein Doppel: anderer Betrag, andere Richtung, Datum zu weit auseinander, ganz andere Empfänger, keine gemeinsame
    feste Nummer (Kundennummer zählt nicht) oder jede mit eigener Rechnungsnummer – und ohne Datum zu unsicher."""
    erst = _zuzahlung("d1")
    assert _doppel(erst, _zuzahlung("d2", zahlung={"betrag": 30.5}, eckdaten=[{"name": "Betrag", "wert": "30,50 €"},
                                                                           {"name": "Rechnungsnummer",
                                                                            "wert": "77123-445566"}])) == {}
    assert _doppel(erst, _zuzahlung("d2", zahlung={"art": "Gutschrift"})) == {}
    assert _doppel(erst, _zuzahlung("d2", datum="2026-12-08")) == {}  # 4 Tage: z. B. die nächste Rechnung
    assert _doppel(erst, _zuzahlung("d2", absender="Elektro Beispiel",
                                    zahlung={"empfaenger": "Elektro Beispiel KG"})) == {}
    # jede hat ihre eigene Rechnungsnummer – die gemeinsame Kundennummer als Verwendungszweck macht sie nicht gleich
    kunde = [{"name": "Betrag", "wert": "30,00 €"}, {"name": "Kundennummer", "wert": "K-998877"}]
    eins = _zuzahlung("d5", zahlung={"referenz": "K-998877"}, eckdaten=[*kunde, {"name": "Rechnungsnummer",
                                                                                 "wert": "R-1001-26"}])
    zwei = _zuzahlung("d6", zahlung={"referenz": "K-998877"}, eckdaten=[*kunde, {"name": "Rechnungsnummer",
                                                                                 "wert": "R-1002-26"}])
    for d in (eins, zwei):
        d["aufgaben"] = [{"id": f"a{d['id']}", "text": "30,00 € an Musterkasse überweisen"}]
    assert _doppel(eins, zwei) == {}
    ohne = [_zuzahlung(k, datum="", zahlung={"faellig": ""}) for k in ("d7", "d8")]
    assert _doppel(*ohne) == {}  # ohne Datum und Fälligkeit nur von Hand
    gleiche_frist = [_zuzahlung(k, datum="") for k in ("d7", "d8")]
    assert _doppel(*gleiche_frist)["d8"]["grund"] == "gleiche Nummer, gleicher Betrag, gleiche Fälligkeit"


def test_doppelt_im_stand():
    """Ein aussortiertes Doppel steht auf „doppelt“ – vor Vorschlägen und Markierungen, nach einer gefundenen Zahlung."""
    heute = date(2026, 12, 20)
    d = _zuzahlung("d2", zahlung_doppelt={"von": "d1", "hand": False, "grund": "gleiche Nummer", "zeit":
                                          "2026-12-20T10:00:00+01:00", "titel": "Zuzahlung Quartal",
                                          "empfaenger": "Musterkasse Abrechnungsstelle", "betrag": 30.0},
                  zahlung_vorschlaege=[{"buchung": "fg:1"}], zahlung_hand={"art": "ueberwiesen", "datum": "2026-12-10"})
    st = logik.rechnung_status(d, logik.rechnung_aus_dokument(d), heute)
    assert st["stand"] == "doppelt" and st["doppelt_von"] == "d1" and st["doppelt_zeit"] == "2026-12-20"
    assert st["text"] == ("Doppelt – dieselbe Zahlung wie „Zuzahlung Quartal“ (Musterkasse Abrechnungsstelle, "
                          "30,00 €), automatisch aussortiert")
    assert not logik.zu_ueberweisen(st) and logik.offener_betrag(st) == 30.0
    d["zahlung_doppelt"]["hand"] = True
    assert logik.rechnung_status(d, logik.rechnung_aus_dokument(d), heute)["text"].endswith("von dir aussortiert")
    bezahlt = {**d, "zahlung": {"datum": "2026-12-15", "betrag": 30.0, "buchungen": ["fg:2"]}}
    assert logik.rechnung_status(bezahlt, logik.rechnung_aus_dokument(bezahlt), heute)["stand"] == "bezahlt"

def test_zahlung_von_hand_und_ohne_betrag():
    heute = date(2026, 12, 16)
    dok = rechnung(eckdaten=[{"name": "Betrag", "wert": "42,50 €"}, {"name": "Kundennummer", "wert": "K 4455667"},
                             {"name": "Rechnungsnummer", "wert": "RE-2026-0815"}, {"name": "Zahlbar bis", "wert": "20.12.2026"}],
                   aufgaben=[{"id": "a1", "text": "42,50 € überweisen"}, {"id": "a2", "text": "Zählerstand melden"}])
    r = logik.rechnung_aus_dokument(dok)
    st = logik.rechnung_status(dok, r, heute)
    assert st["stand"] == "offen" and logik.zu_ueberweisen(st) and logik.offener_betrag(st) == 42.5
    # Verwendungszweck: Rechnungsnummer vor Kundennummer, die Referenz der Auswertung vor beidem
    assert (st["zweck_name"], st["zweck"]) == ("Rechnungsnummer", "RE-2026-0815")
    assert st["empfaenger"] == "Stadtwerke Musterstadt"
    mit_referenz = {**dok, "auswertung": {**dok["auswertung"], "zahlung": {"betrag": 42.5, "referenz": "RE 0815 K 44"}}}
    assert logik.verwendungszweck(mit_referenz) == ("Verwendungszweck", "RE 0815 K 44")
    assert logik.verwendungszweck(rechnung()) == ("", "")

    # von Hand als bezahlt markiert (Tag der Überweisung): die Buchung wird gesucht, eine Woche weiter ohne: Hinweis
    hand = {**dok, "zahlung_hand": {"zeit": "2026-12-16T09:00:00+01:00", "datum": "2026-12-15", "art": "ueberwiesen"}}
    st = logik.rechnung_status(hand, r, heute, "2026-12-14")
    assert st["stand"] == "markiert" and st["von_hand"] and st["markiert"] == "2026-12-15"
    assert st["text"] == "Als bezahlt markiert am 15.12.2026 – die Buchung wird in den Kontoauszügen gesucht " \
                         "(bisher bis 14.12.2026)"
    assert not logik.zu_ueberweisen(st)
    assert logik.rechnung_status(hand, r, heute, "2026-12-22")["stand"] == "fehlt"
    bestaetigt = {**hand, "zahlung_hand": {**hand["zahlung_hand"], "bestaetigt": "2026-12-23"}}
    st = logik.rechnung_status(bestaetigt, r, heute, "2026-12-22")
    assert st["stand"] == "erledigt" and st["text"] == \
        "Von dir als bezahlt bestätigt am 23.12.2026 – ohne Buchung in den Kontoauszügen"
    keine = {**dok, "zahlung_hand": {"datum": "2026-12-16", "art": "keine"}}
    st = logik.rechnung_status(keine, r, heute, "2026-12-30")
    assert st["stand"] == "keine" and st["text"] == "Keine Zahlung nötig – von dir am 16.12.2026 markiert"
    # gefunden und Vorschläge gehen vor
    assert logik.rechnung_status({**hand, "zahlung": {"datum": "2026-12-15", "betrag": 42.5}}, r, heute)["stand"] == \
        "bezahlt"
    assert logik.rechnung_status({**hand, "zahlung_vorschlaege": [{"buchung": "fg:1"}]}, r, heute)["stand"] == \
        "vorschlag"
    # teilweise bezahlt: der Rest ist noch zu überweisen
    st = logik.rechnung_status({**dok, "zahlung": {"datum": "2026-12-10", "betrag": 15.0, "vollstaendig": False}}, r,
                               heute)
    assert st["stand"] == "teilweise" and st["rest"] == 27.5 and logik.offener_betrag(st) == 27.5
    assert logik.zu_ueberweisen(st)
    # den Rest von Hand als bezahlt markiert: nicht mehr zu überweisen, die Buchung wird gesucht
    st = logik.rechnung_status({**hand, "zahlung": {"datum": "2026-12-10", "betrag": 15.0, "vollstaendig": False}}, r,
                               heute, "2026-12-14")
    assert st["stand"] == "markiert" and not logik.zu_ueberweisen(st)

    # von dir abgeschlossen ohne offene Zahlungsaufgabe: nicht mehr zu überweisen; mit offener weiter
    zu = {**dok, "aufgaben": [{"id": "a2", "text": "Zählerstand melden"}], "abgeschlossen": "2026-12-12T08:00:00+01:00"}
    st = logik.rechnung_status(zu, logik.rechnung_aus_dokument(zu), heute, "2026-12-14")
    assert st["stand"] == "erledigt" and st["text"] == "Abgeschlossen am 12.12.2026 – keine Buchung gefunden"
    assert not logik.zu_ueberweisen(st)
    assert logik.rechnung_status({**dok, "abgeschlossen": "2026-12-12T08:00:00+01:00"}, r, heute)["stand"] == "offen"

    # Zahlungsaufgabe ohne erkennbaren Betrag: steht trotzdem im Reiter Zahlungen (abgeglichen wird nicht)
    ohne = rechnung(art="Brief", aufgaben=[{"id": "a1", "text": "Mitgliedsbeitrag überweisen", "bis": "2026-12-31"},
                                           {"id": "a2", "text": "Termin eintragen"}])
    assert logik.rechnung_aus_dokument(ohne) is None
    r0 = logik.rechnung_oder_aufgabe(ohne)
    assert r0["betrag"] is None and r0["faellig"] == "2026-12-31" and r0["aufgaben"] == ["a1"] and \
        r0["art"] == "ueberweisung" and r0["empfaenger"] == ["Stadtwerke Musterstadt"]
    st = logik.rechnung_status(ohne, r0, heute)
    assert st["stand"] == "offen" and st["text"] == "Offen – fällig am 31.12.2026" and logik.offener_betrag(st) == 0
    assert logik.rechnung_oder_aufgabe(rechnung(art="Information", aufgaben=[
        {"id": "a1", "text": "Prüfen, ob bezahlt", "erledigt": "2026-12-01"}])) is None
    assert logik.rechnung_oder_aufgabe(rechnung(aufgaben=[{"id": "a1", "text": "Termin eintragen"}])) is None
    assert logik.rechnung_oder_aufgabe({"aufgaben": [{"id": "a1", "text": "überweisen"}]}) is None  # nicht ausgewertet

    # Tag der Überweisung: nicht in der Zukunft, höchstens ein Jahr zurück
    assert logik.hand_datum("2026-12-12", heute) == "2026-12-12"
    assert logik.hand_datum("12.12.2026", heute) == "2026-12-12"
    assert logik.hand_datum("2026-12-20", heute) == "2026-12-16"
    assert logik.hand_datum("2020-01-01", heute) == "2026-12-16"
    assert logik.hand_datum("", heute) == logik.hand_datum("Quatsch", heute) == "2026-12-16"


def test_spaeter_zurueckstellen():
    """Ab 1.61.0: „später“ – Tag ab morgen, höchstens etwa zwei Jahre; zurückgestellt ist nur, was offen ist und dessen
    Tag noch kommt; neu auswerten behält „später“ und den Eingang davor."""
    heute = date(2026, 12, 19)
    assert logik.spaeter_sauber("2026-12-20", heute) == ("2026-12-20", "")
    assert logik.spaeter_sauber("26.12.2026", heute) == ("2026-12-26", "")
    assert logik.spaeter_sauber("", heute) == logik.spaeter_sauber(None, heute) == ("", "")
    assert logik.spaeter_sauber("2026-12-19", heute)[1] == "später: frühestens morgen."
    assert logik.spaeter_sauber("2029-01-01", heute)[1] and logik.spaeter_sauber("bald", heute)[1]
    a = {"spaeter": "2026-12-26"}
    assert logik.aufgabe_spaeter(a, heute) and not logik.aufgabe_spaeter(a, date(2026, 12, 26))
    assert not logik.aufgabe_spaeter({**a, "erledigt": "x"}, heute) and not logik.aufgabe_spaeter({}, heute)
    alt = [{"id": "a1", "text": "Zählerstand melden", "spaeter": "2026-12-26", "erstellt": "2026-12-26T00:00:00+01:00",
            "erstellt_vorher": "2026-12-01T10:00:00+01:00"}]
    (b,) = logik.aufgaben_zusammenfuehren(alt, [{"text": "Zählerstand melden", "stufe": "sollte"}],
                                          jetzt="2026-12-19T00:00:00+01:00")
    assert (b["spaeter"], b["erstellt"], b["erstellt_vorher"]) == (
        "2026-12-26", "2026-12-26T00:00:00+01:00", "2026-12-01T10:00:00+01:00")


def test_zahlungsaufgabe_ohne_tun_abgeschlossen():
    """Ab 1.59.0: alle Zahlungsaufgaben mit „hat sich erledigt“, „nein – mache ich nicht“ oder „ignoriert“
    abgeschlossen – keine Zahlung: keine Buchung erwartet, kein „fehlt“, nicht zu überweisen. Gefundenes geht vor."""
    heute = date(2026, 12, 9)
    dok = rechnung(eckdaten=[{"name": "Betrag", "wert": "42,50 €"}, {"name": "Zahlbar bis", "wert": "03.10.2026"}],
                   aufgaben=[{"id": "a1", "text": "42,50 € überweisen", "erledigt": "2026-12-01T10:00:00+01:00",
                              "status": "ignoriert"}])
    r = logik.rechnung_aus_dokument(dok)
    mark = logik.markierung(dok, r)
    assert mark["art"] == "keine" and not mark["hand"] and mark["wie"] == "ignoriert"
    st = logik.rechnung_status(dok, r, heute, "2026-12-30")
    assert st["stand"] == "keine" and not logik.zu_ueberweisen(st)
    assert st["text"] == "Keine Zahlung – Zahlungsaufgabe am 01.12.2026 als „ignoriert“ abgeschlossen"
    # zwei Zahlungsaufgaben, verschieden ohne Tun abgeschlossen
    zwei = {**dok, "aufgaben": [*dok["aufgaben"], {"id": "a2", "text": "Prüfen, ob die Rechnung bezahlt ist",
                                                   "erledigt": "2026-12-02T10:00:00+01:00", "status": "abgelehnt"}]}
    st = logik.rechnung_status(zwei, logik.rechnung_aus_dokument(zwei), heute)
    assert st["text"] == "Keine Zahlung – Zahlungsaufgaben am 02.12.2026 ohne Zahlung abgeschlossen"
    # eine davon erledigt: abgehakt wie bisher – die Buchung wird gesucht
    mit_erledigt = {**zwei, "aufgaben": [zwei["aufgaben"][0], {**zwei["aufgaben"][1], "status": "erledigt"}]}
    st = logik.rechnung_status(mit_erledigt, logik.rechnung_aus_dokument(mit_erledigt), heute, "2026-12-30")
    assert st["stand"] == "fehlt"
    # auch eine Lastschrift wird dann nicht mehr erwartet; eine gefundene Zahlung geht vor
    lastschrift = rechnung(art="Beitragsrechnung", eckdaten=[{"name": "Beitrag", "wert": "19,87 €"},
                                                             {"name": "Fälligkeit", "wert": "11.12.2026 (Lastschrift)"}],
                           aufgaben=[{"id": "a1", "text": "Lastschrift über 19,87 € prüfen, ob abgebucht",
                                      "erledigt": "2026-12-08", "status": "hat_sich_erledigt"}])
    r_l = logik.rechnung_aus_dokument(lastschrift)
    assert r_l["zahlungsaufgaben"] == ["a1"]
    assert logik.rechnung_status(lastschrift, r_l, heute, "2026-12-07")["stand"] == "keine"
    assert logik.rechnung_status({**dok, "zahlung": {"datum": "2026-10-22", "betrag": 42.5}}, r, heute)["stand"] == \
        "bezahlt"


def test_rechnung_vor_den_kontoauszuegen():
    """Ab 1.64.0: Rechnungen vor der ersten Buchung in peBs Kontoauszüge (ab) gelten ohne gefundene Zahlung als
    vermutlich erledigt – nicht zu überweisen, keine Lastschrift erwartet, kein „fehlt“. Gefunden, Vorschläge und
    „keine Zahlung nötig“ gehen vor; markiert, abgehakt oder abgeschlossen ist sie erledigt."""
    heute = date(2026, 12, 20)
    ab = "2022-05-24"
    alt = rechnung(datum="2022-03-01", eckdaten=[{"name": "Betrag", "wert": "42,50 €"},
                                                 {"name": "Zahlbar bis", "wert": "15.03.2022"}],
                   aufgaben=[{"id": "a1", "text": "42,50 € überweisen"}])
    r = logik.rechnung_aus_dokument(alt)
    assert logik.vor_kontoauszuegen(r, ab) and not logik.vor_kontoauszuegen(r, "")
    assert not logik.vor_kontoauszuegen(None, ab) and not logik.vor_kontoauszuegen(r, "2022-03-01")  # derselbe Tag
    st = logik.rechnung_status(alt, r, heute, "2026-12-18", ab)
    assert st["stand"] == "vermutlich" and st["ab"] == ab and not logik.zu_ueberweisen(st)
    assert st["text"] == ("Vermutlich erledigt – Zahlungsdatensätze erst nach dem Rechnungsdatum vorhanden "
                          "(Kontoauszüge ab 24.05.2022)")
    assert "vermutlich" in logik.ZAHLUNG_FERTIG
    # ohne ab (noch kein Abgleich) und für Rechnungen nach der ersten Buchung wie bisher
    assert logik.rechnung_status(alt, r, heute, "2026-12-18")["stand"] == "ueberfaellig"
    assert logik.rechnung_status(alt, r, heute, "2026-12-18", "2022-02-01")["stand"] == "ueberfaellig"
    # gefunden, unsichere Vorschläge und „keine Zahlung nötig“ gehen vor
    assert logik.rechnung_status({**alt, "zahlung": {"datum": "2022-06-01", "betrag": 42.5}}, r, heute, "", ab)[
        "stand"] == "bezahlt"
    assert logik.rechnung_status({**alt, "zahlung_vorschlaege": [{"buchung": "fg:1"}]}, r, heute, "", ab)["stand"] == \
        "vorschlag"
    keine = {**alt, "zahlung_hand": {"datum": "2026-12-20", "art": "keine"}}
    assert logik.rechnung_status(keine, r, heute, "", ab)["stand"] == "keine"
    # von Hand als bezahlt markiert: erledigt – keine Suche, kein „fehlt“, auch wenn die Kontoauszüge weiter reichen
    hand = {**alt, "zahlung_hand": {"zeit": "2026-12-20T10:00:00+01:00", "datum": "2026-12-20", "art": "ueberwiesen"}}
    st = logik.rechnung_status(hand, r, date(2027, 1, 20), "2027-01-15", ab)
    assert st["stand"] == "erledigt" and st["text"] == \
        "Als bezahlt markiert am 20.12.2026 – Zahlungsdatensätze erst nach dem Rechnungsdatum vorhanden"
    bestaetigt = {**hand, "zahlung_hand": {**hand["zahlung_hand"], "bestaetigt": "2026-12-21"}}
    assert logik.rechnung_status(bestaetigt, r, heute, "", ab)["text"].startswith(
        "Von dir als bezahlt bestätigt am 21.12.2026 – Zahlungsdatensätze")
    abgehakt = {**alt, "aufgaben": [{"id": "a1", "text": "42,50 € überweisen", "erledigt": "2026-12-19T08:00:00+01:00"}]}
    st = logik.rechnung_status(abgehakt, logik.rechnung_aus_dokument(abgehakt), heute, "2026-12-30", ab)
    assert st["stand"] == "erledigt" and st["text"].startswith("Abgehakt am 19.12.2026 – Zahlungsdatensätze")
    # selbst abgeschlossen (ohne offene Zahlungsaufgabe) bzw. laut Beleg bezahlt
    zu = {**alt, "aufgaben": [], "abgeschlossen": "2026-12-18T09:00:00+01:00"}
    st = logik.rechnung_status(zu, logik.rechnung_aus_dokument(zu), heute, "", ab)
    assert st["stand"] == "erledigt" and st["text"].startswith("Abgeschlossen am 18.12.2026 – Zahlungsdatensätze")
    beleg = rechnung(art="Kaufbeleg", datum="2021-07-03", eckdaten=[{"name": "Summe", "wert": "9,99 €"}])
    st = logik.rechnung_status(beleg, logik.rechnung_aus_dokument(beleg), heute, "", ab)
    assert st["stand"] == "beleg" and st["text"].startswith("Laut Beleg bezahlt – Zahlungsdatensätze")
    # Lastschrift und Gutschrift: nicht mehr „erwartet“
    lastschrift = rechnung(art="Beitragsrechnung", datum="2022-01-10",
                           eckdaten=[{"name": "Beitrag", "wert": "19,87 €"},
                                     {"name": "Fälligkeit", "wert": "11.06.2022 (Lastschrift)"}])
    r_l = logik.rechnung_aus_dokument(lastschrift)
    assert r_l["art"] == "lastschrift"
    assert logik.rechnung_status(lastschrift, r_l, heute, "2026-12-18", ab)["stand"] == "vermutlich"
    gutschrift = rechnung(art="Gutschrift", datum="2022-02-02", eckdaten=[{"name": "Erstattung", "wert": "12,00 €"}])
    r_g = logik.rechnung_aus_dokument(gutschrift)
    assert r_g["richtung"] == "ein" and logik.rechnung_status(gutschrift, r_g, heute, "", ab)["stand"] == "vermutlich"
    # ohne Rechnungsdatum zählt die Fälligkeit, ohne beide der Eingang (bei Mails der Tag der Mail)
    ohne_datum = {**alt, "auswertung": {**alt["auswertung"], "datum": ""}}
    r_o = logik.rechnung_aus_dokument(ohne_datum)
    assert r_o["datum"] == "" and r_o["faellig"] == "2022-03-15" and logik.vor_kontoauszuegen(r_o, ab)
    mail = {"id": "m1", "mail": True, "datum": "2021-11-30T08:00:00+01:00",
            "aufgaben": [{"id": "a1", "text": "Mitgliedsbeitrag überweisen"}],
            "auswertung": {"art": "Brief", "absender": "Musterverein", "datum": ""}}
    r_m = logik.rechnung_oder_aufgabe(mail)
    assert r_m["betrag"] is None and r_m["hochgeladen"] == "2021-11-30"
    assert logik.rechnung_status(mail, r_m, heute, "", ab)["stand"] == "vermutlich"
    neu_dok = {**ohne_datum, "auswertung": {**ohne_datum["auswertung"], "eckdaten": [
        {"name": "Betrag", "wert": "42,50 €"}]}}  # ohne Datum und Fälligkeit: hochgeladen im Dezember 2026
    assert not logik.vor_kontoauszuegen(logik.rechnung_aus_dokument(neu_dok), ab)


def test_zahlung_finden_prueft_nur_was_noetig_ist(monkeypatch):
    """Ab 1.64.0: Bei alten Rechnungen kommen alle Buchungen in Frage – Empfänger (Ähnlichkeit der Namen) und fremde
    Nummern prüft zahlung_finden nur noch bei Buchungen, die sonst passen könnten. Das Ergebnis bleibt gleich."""
    aufrufe = []
    echt = logik._empfaenger_passt

    def zaehlen(namen, b):
        aufrufe.append(b["id"])
        return echt(namen, b)

    monkeypatch.setattr(logik, "_empfaenger_passt", zaehlen)
    buchungen = [logik.buchung_vorbereiten({
        "id": f"fg:{i}", "datum": f"2025-{1 + i % 12:02d}-{1 + i % 28:02d}", "betrag": -(10 + i * 0.37),
        "gegenpartei": f"Musterladen Nummer {i}", "zweck": f"Einkauf {100000 + i}"}) for i in range(400)]
    buchungen.append(logik.buchung_vorbereiten({"id": "fg:treffer", "datum": "2025-03-04", "betrag": -77.77,
                                                "gegenpartei": "Stadtwerke Musterstadt", "zweck": "RE 2025-0815"}))
    r = {"betrag": 77.77, "richtung": "aus", "art": "ueberweisung", "empfaenger": ["Stadtwerke Musterstadt"],
         "referenzen": [{"wert": "20250815", "fest": True}], "datum": "2021-02-01", "faellig": "2021-02-15",
         "hochgeladen": "2026-12-07", "aufgaben": [], "zahlungsaufgaben": []}
    erg = logik.zahlung_finden(r, buchungen, vergeben=set(), abgelehnt=set(), haeufig=set(),
                               fremde_nummern={f"{100000 + i}" for i in range(400)}, heute=date(2026, 12, 20))
    assert erg["stand"] == "bezahlt" and [b["id"] for b in erg["buchungen"]] == ["fg:treffer"]
    assert aufrufe == ["fg:treffer"]  # nur die Buchung mit der Rechnungsnummer
    aufrufe.clear()
    ohne = {**r, "referenzen": [], "betrag": 55.55}
    assert logik.zahlung_finden(ohne, buchungen, vergeben=set(), abgelehnt=set(), haeufig=set(), fremde_nummern=set(),
                                heute=date(2026, 12, 20))["stand"] == "keine"
    assert len(aufrufe) < 20  # nur Buchungen mit ähnlichem Betrag (Mahngebühr, Skonto), nicht alle 401


def test_auswertung_mit_zahlung():
    aus, fehler, _h = pruefen({**AUSWERTUNG, "zahlung": {"betrag": "123,45 €", "referenz": "4711", "art": "Überweisung",
                                                         "faellig": "20.12.2026"}})
    assert fehler == [] and aus["zahlung"] == {"betrag": 123.45, "empfaenger": "Stadtwerke Musterstadt",
                                              "referenz": "4711", "faellig": "2026-12-20", "art": "ueberweisung"}
    aus, _f, _h = pruefen({**AUSWERTUNG, "zahlung": {"betrag": 5, "referenz": "DE89 3704 0044 0532 0130 00"}})
    assert aus["zahlung"]["referenz"] == ""
    assert pruefen(AUSWERTUNG)[0]["zahlung"] == {}


def _bar_beleg(**auswertung):
    """Eine bar bezahlte Restaurantrechnung (frei erfunden) – ohne Zahlungsaufgabe, ohne Feld „zahlung“."""
    eckdaten = auswertung.pop("eckdaten", [{"name": "Betrag", "wert": "18,60 €"},
                                           {"name": "Rechnungsnummer", "wert": "77412"},
                                           {"name": "Zahlart", "wert": "bar"}])
    felder = {"art": "Restaurantrechnung", "absender": "Pizzeria Muster", "datum": "2026-06-12", "eckdaten": eckdaten,
              "zusammenfassung": "Rechnung über 18,60 € für zwei Pizzen.",
              "handlung": {"stufe": "nein", "text": "Nichts zu tun."}}
    return rechnung(**{**felder, **auswertung})


def test_bar_bezahlt_erkannt():
    """Ab 1.71.0: Sagt die Auswertung, dass bar bezahlt wurde, gibt es keine Buchung – Stand „bar“ statt offen bzw.
    „Buchung wird gesucht“, auch nach „Als bezahlt markieren“ und für Rechnungen vor den Kontoauszügen."""
    heute = date(2026, 12, 20)
    dok = _bar_beleg()
    r = logik.rechnung_aus_dokument(dok)
    assert r["art"] == "bar" and r["betrag"] == 18.6
    st = logik.rechnung_status(dok, r, heute, "2026-12-18")
    assert st["stand"] == "bar" and st["bar"] == "beleg" and not logik.zu_ueberweisen(st)
    assert st["text"] == "Laut Beleg bar bezahlt – keine Buchung zu erwarten"
    assert "bar" in logik.ZAHLUNG_FERTIG and "bar" not in logik.ZAHLUNG_NOCH_OFFEN
    # schon als bezahlt markiert (überwiesen): keine Suche, auch Wochen später kein „fehlt“
    hand = {**dok, "zahlung_hand": {"zeit": "2026-12-20T15:00:00+01:00", "datum": "2026-12-20", "art": "ueberwiesen"}}
    for tag, bis in ((heute, "2026-12-18"), (date(2027, 1, 20), "2027-01-15")):
        st = logik.rechnung_status(hand, r, tag, bis)
        assert st["stand"] == "bar" and st["markiert"] == "2026-12-20", st
    # älter als die Kontoauszüge: ebenfalls bar, nicht „vermutlich“; gefunden geht vor
    assert logik.rechnung_status(dok, r, heute, "2026-12-18", "2026-07-01")["stand"] == "bar"
    assert logik.rechnung_status({**dok, "zahlung": {"datum": "2026-06-12", "betrag": 18.6}}, r, heute)["stand"] == \
        "bezahlt"
    # Teilzahlung im Konto, der Rest laut Beleg bar
    st = logik.rechnung_status({**dok, "zahlung": {"datum": "2026-06-12", "betrag": 10.0, "vollstaendig": False}}, r,
                               heute)
    assert st["stand"] == "bar" and st["rest"] == 8.6 and not logik.zu_ueberweisen(st)
    assert st["text"] == "10,00 € überwiesen, den Rest von 8,60 € laut Beleg bar bezahlt"
    # Sätze in Zusammenfassung oder Handlung, Claudes zahlung.art „bar“ und Kassenzettel ohne bar
    ohne = [{"name": "Betrag", "wert": "18,60 €"}, {"name": "Rechnungsnummer", "wert": "77412"}]
    for felder in ({"zusammenfassung": "Rechnung über 18,60 €. Bar bezahlt."},
                   {"handlung": {"stufe": "nein", "text": "Bar bezahlter Beleg – nichts zu tun."}},
                   {"zusammenfassung": "Quittung: Betrag dankend bar erhalten."},
                   {"zusammenfassung": "Zwei Pizzen, Barzahlung."},
                   {"zusammenfassung": "Rechnung über 18,60 €, bezahlt in bar."},
                   {"zahlung": {"betrag": 18.6, "art": "bar"}},
                   {"zahlung": {"betrag": 18.6, "art": "ueberweisung"}, "zusammenfassung": "Bar gezahlt."}):
        assert logik.rechnung_aus_dokument(_bar_beleg(eckdaten=ohne, **felder))["art"] == "bar", felder
    for wert in ("Bar", "bar (EUR)", "Bargeld", "Barzahlung"):
        eck = [*ohne, {"name": "Zahlungsart", "wert": wert}]
        assert logik.rechnung_aus_dokument(_bar_beleg(eckdaten=eck))["art"] == "bar", wert
    kassenzettel = _bar_beleg(eckdaten=ohne, paperless={"dokumenttyp": "Kassenzettel"})
    assert logik.rechnung_aus_dokument(kassenzettel)["art"] == "beleg"
    assert logik.bar_bezahlt({"eckdaten": [{"name": "Bezahlt", "wert": "bar"}]})


def test_bar_bezahlt_nicht_erkannt():
    """Ab 1.71.0: Kein „bar“ bei Verneinung, anderer Zahlart, offener Zahlungsaufgabe, späterer Fälligkeit,
    Lastschrift, Gutschrift oder „Doch nicht bar bezahlt“ (bar_nein)."""
    ohne = [{"name": "Betrag", "wert": "18,60 €"}, {"name": "Rechnungsnummer", "wert": "77412"}]
    for felder in ({"zusammenfassung": "Nicht bar bezahlt – bitte überweisen."},
                   {"zusammenfassung": "Bei Barzahlung 2 % Skonto."},
                   {"zusammenfassung": "Keine Barzahlung möglich."},
                   {"zusammenfassung": "Rechnung der Tapas Bar über 18,60 €."},
                   {"zusammenfassung": "Restzahlung bar bezahlbar."}):
        assert logik.rechnung_aus_dokument(_bar_beleg(eckdaten=ohne, **felder))["art"] != "bar", felder
    for wert in ("EC-Karte", "bar oder Überweisung", "Girocard", "auf Rechnung"):
        eck = [*ohne, {"name": "Zahlart", "wert": wert}]
        dok = _bar_beleg(eckdaten=eck, zusammenfassung="Bar bezahlt.")
        assert logik.rechnung_aus_dokument(dok)["art"] != "bar", wert
    # offene Zahlungsaufgabe (Anzahlung bar, Rest überweisen) bzw. spätere Fälligkeit: da ist noch etwas offen
    rest = _bar_beleg(zusammenfassung="Anzahlung bar bezahlt, Rest überweisen.",
                      aufgaben=[{"id": "a1", "text": "12,00 € an Pizzeria Muster überweisen"}])
    r = logik.rechnung_aus_dokument(rest)
    assert r["art"] == "ueberweisung"
    assert logik.rechnung_status(rest, r, date(2026, 12, 20))["stand"] in ("offen", "ueberfaellig")
    frist = _bar_beleg(eckdaten=[*ohne, {"name": "Zahlart", "wert": "bar"}, {"name": "Zahlbar bis", "wert": "30.06.2026"}])
    assert logik.rechnung_aus_dokument(frist)["art"] != "bar"
    sofort = _bar_beleg(eckdaten=[*ohne, {"name": "Zahlart", "wert": "bar"}, {"name": "Fällig", "wert": "12.06.2026"}])
    assert logik.rechnung_aus_dokument(sofort)["art"] == "bar"  # fällig am Rechnungstag: bar geht
    assert logik.rechnung_aus_dokument(_bar_beleg(zahlung={"betrag": 18.6, "art": "lastschrift"}))["art"] == \
        "lastschrift"
    assert logik.rechnung_aus_dokument(_bar_beleg(zahlung={"betrag": 18.6, "art": "gutschrift"}))["art"] == \
        "gutschrift"
    # „Doch nicht bar bezahlt“: dann eine Rechnung wie jede andere
    nein = {**_bar_beleg(), "bar_nein": True}
    r = logik.rechnung_aus_dokument(nein)
    assert r["art"] == "" and logik.rechnung_status(nein, r, date(2026, 12, 20))["stand"] == "offen"


def test_bar_bezahlt_von_hand():
    """Ab 1.71.0: „Bar bezahlt“ (zahlung_hand.art bar) – Stand „bar“ ohne Suche, auch für den Rest einer Teilzahlung;
    ohne Betrag (nur Zahlungsaufgaben) erkennt rechnung_oder_aufgabe bar genauso."""
    heute = date(2026, 12, 20)
    dok = rechnung(eckdaten=[{"name": "Betrag", "wert": "42,50 €"}, {"name": "Rechnungsnummer", "wert": "RE-2026-0815"},
                             {"name": "Zahlbar bis", "wert": "20.12.2026"}],
                   aufgaben=[{"id": "a1", "text": "42,50 € überweisen", "erledigt": "2026-12-20T10:00:00+01:00"}])
    dok["zahlung_hand"] = {"zeit": "2026-12-20T10:00:00+01:00", "datum": "2026-12-20", "art": "bar",
                           "aufgaben": ["a1"]}
    r = logik.rechnung_aus_dokument(dok)
    for tag, bis in ((heute, "2026-12-18"), (date(2027, 1, 20), "2027-01-15")):
        st = logik.rechnung_status(dok, r, tag, bis)
        assert st["stand"] == "bar" and st["bar"] == "hand" and st["von_hand"]
        assert st["text"] == "Bar bezahlt – von dir am 20.12.2026 markiert"
    assert logik.markierung(dok, r)["art"] == "bar" and "bar" in logik.HAND_ARTEN
    st = logik.rechnung_status({**dok, "zahlung": {"datum": "2026-12-10", "betrag": 15.0, "vollstaendig": False}}, r,
                               heute)
    assert st["stand"] == "bar" and st["text"] == "Rest von 27,50 € bar bezahlt – von dir am 20.12.2026 markiert"
    # „Keine Zahlung nötig“ und gefunden gehen vor
    assert logik.rechnung_status({**dok, "zahlung_hand": {**dok["zahlung_hand"], "art": "keine"}}, r, heute)[
        "stand"] == "keine"
    assert logik.rechnung_status({**dok, "zahlung": {"datum": "2026-12-15", "betrag": 42.5}}, r, heute)["stand"] == \
        "bezahlt"
    ohne_betrag = {"id": "d2", "hochgeladen": "2026-12-07T15:00:00+01:00",
                   "aufgaben": [{"id": "a1", "text": "Rechnung bezahlen", "erledigt": "2026-12-08T09:00:00+01:00"}],
                   "auswertung": {"art": "Brief", "absender": "Musterverein", "datum": "2026-12-07",
                                  "zusammenfassung": "Mitgliedsbeitrag, bar bezahlt."}}
    assert logik.rechnung_oder_aufgabe(ohne_betrag)["art"] == "bar"
    assert logik.rechnung_status(ohne_betrag, logik.rechnung_oder_aufgabe(ohne_betrag), heute)["stand"] == "bar"


def test_auswertung_zahlung_bar():
    """Ab 1.71.0: zahlung.art „bar“ bleibt („Barzahlung“ wird „bar“), Unbekanntes wird weiter „ueberweisung“."""
    assert pruefen({**AUSWERTUNG, "zahlung": {"betrag": 18.6, "art": "bar"}})[0]["zahlung"]["art"] == "bar"
    assert pruefen({**AUSWERTUNG, "zahlung": {"betrag": 18.6, "art": "Barzahlung"}})[0]["zahlung"]["art"] == "bar"
    assert pruefen({**AUSWERTUNG, "zahlung": {"betrag": 18.6, "art": "Scheck"}})[0]["zahlung"]["art"] == "ueberweisung"


# ---------------------------------------------------------------- Vergleich vorher → nachher

def test_zahl_lesen():
    assert logik.zahl_lesen(86.5) == 86.5 and logik.zahl_lesen("86,50 €") == 86.5
    assert logik.zahl_lesen("1.234,56") == 1234.56 and logik.zahl_lesen("1.234") == 1234
    assert logik.zahl_lesen("0.123") == 0.123 and logik.zahl_lesen("12.5") == 12.5
    assert logik.zahl_lesen("−3,5 %") == -3.5 and logik.zahl_lesen("32,451 ct") == 32.451
    assert logik.zahl_lesen("abc") is None and logik.zahl_lesen(True) is None and logik.zahl_lesen(None) is None
    assert logik.zahl_lesen(float("nan")) is None


def test_einheit_sauber():
    erwartet = {
        "€/Monat": "€/Monat", "EUR monatlich": "€/Monat", "€/Mon.": "€/Monat", "monatlich": "€/Monat",
        "€ halbjährlich": "€/Halbjahr", "vierteljährlich €": "€/Quartal", "€ p.a.": "€/Jahr", "Euro im Jahr": "€/Jahr",
        "Cent pro kWh": "ct/kWh", "ct/kWh": "ct/kWh", "€/m3": "€/m³", "% p.a.": "%", "": "€", "kWh": "kWh",
        "kWh pro Monat": "kWh pro Monat", "86,50 € mtl.": "€/Monat",
    }
    assert {e: logik.einheit_sauber(e) for e in erwartet} == erwartet


def test_vergleich_pruefen():
    posten, hinweise = logik.vergleich_pruefen([
        {"name": "Monatsbeitrag", "alt": "80,00 €", "neu": 86.5, "einheit": "€ mtl.", "ab": "01.01.2027",
         "quelle": "Abbuchung 01.12.2026 (DE89 3704 0044 0532 0130 00)"},
        {"name": "ohne neu", "alt": 5},
        {"name": "Abschlag", "neu": "45 €/Monat", "ab": "irgendwann"},
        "Unsinn",
    ], HEUTE)
    assert posten[0] == {"name": "Monatsbeitrag", "alt": 80.0, "neu": 86.5, "einheit": "€/Monat", "ab": "2027-01-01",
                         "quelle": "Abbuchung 01.12.2026 ([IBAN])", "hinweis": "", "einnahme": False}
    assert posten[1]["name"] == "Abschlag" and posten[1]["alt"] is None and posten[1]["einheit"] == "€/Monat"
    assert posten[1]["ab"] is None and len(posten) == 2
    assert any("„ohne neu“ ohne lesbaren neuen Wert" in h for h in hinweise)
    assert any("„irgendwann“ nicht lesbar" in h for h in hinweise)
    assert logik.vergleich_pruefen("Text", HEUTE) == ([], ["„vergleich“ ist keine Liste – weggelassen."])
    assert logik.vergleich_pruefen(None, HEUTE) == ([], []) and logik.vergleich_pruefen([], HEUTE) == ([], [])
    assert logik.vergleich_pruefen({"neu": 5}, HEUTE)[0][0]["name"] == "Betrag"  # einzelnes Objekt geht auch
    viele, hinweise = logik.vergleich_pruefen([{"neu": i + 1} for i in range(6)], HEUTE)
    assert len(viele) == logik.MAX_VERGLEICH and any("übrigen weggelassen" in h for h in hinweise)


def test_vergleich_anzeige_farben_und_texte():
    posten, _ = logik.vergleich_pruefen([
        {"name": "Monatsbeitrag", "alt": 80, "neu": 86.5, "einheit": "€/Monat", "ab": "2027-01-01",
         "quelle": "Abbuchung 01.12.2026"},
        {"name": "Arbeitspreis", "alt": "32,45 ct", "neu": "35,10 ct/kWh"},
        {"name": "Grundpreis", "alt": 14.9, "neu": 12.5, "einheit": "€/Monat"},
        {"name": "Rente", "alt": 1000, "neu": 1042.5, "einheit": "€/Monat", "einnahme": True},
    ], HEUTE)
    beitrag, arbeit, grund, rente = logik.vergleich_anzeige(posten)
    assert (beitrag["farbe"], beitrag["wort"], beitrag["kurz"]) == ("rot", "teurer", "+6,50 €/Monat")
    assert (beitrag["alt_text"], beitrag["neu_text"], beitrag["diff_text"], beitrag["prozent_text"],
            beitrag["jahr_text"]) == ("80,00 €", "86,50 €", "+6,50 €", "+8,1 %", "+78,00 € im Jahr")
    assert beitrag["zeile"] == ("Monatsbeitrag: 80,00 € → 86,50 € je Monat ab 01.01.2027 (+6,50 €, +8,1 %, "
                                "+78,00 € im Jahr) – vorher: Abbuchung 01.12.2026")
    assert (arbeit["kurz"], arbeit["neu_text"], arbeit["jahr_text"]) == ("+2,65 ct/kWh", "35,10 ct", "")
    assert (grund["farbe"], grund["wort"], grund["kurz"]) == ("gruen", "günstiger", "−2,40 €/Monat")
    assert (rente["farbe"], rente["wort"]) == ("gruen", "mehr")  # Einnahme: mehr ist gut

    zins, gleich, offen = logik.vergleich_anzeige([
        {"name": "Zins", "alt": 3, "neu": 2.5, "einheit": "%", "einnahme": True},
        {"name": "Miete", "alt": 900, "neu": 900}, {"name": "Abschlag", "neu": 45, "einheit": "€/Monat"}])
    assert (zins["farbe"], zins["diff_text"], zins["prozent_text"], zins["kurz"]) == (
        "rot", "−0,5 Prozentpunkte", "", "−0,5 %-Punkte")
    assert gleich["farbe"] == "grau" and gleich["kurz"] == "" and gleich["zeile"] == "Miete: 900,00 € → 900,00 € (unverändert)"
    assert offen["farbe"] == "offen" and offen["kurz"] == "" and offen["zeile"] == "Abschlag: 45,00 € je Monat (vorher unbekannt)"
    assert logik.vergleich_anzeige(None) == [] and logik.vergleich_anzeige([{"name": "kaputt"}]) == []


def test_auswertung_mit_vergleich_und_notiz():
    roh = {**AUSWERTUNG, "vergleich": [{"name": "Abschlag", "alt": 100, "neu": 110, "einheit": "€/Monat",
                                        "ab": "2027-01-01"}]}
    aus, fehler, _ = pruefen(roh)
    assert fehler == [] and aus["vergleich_von"] == "auswertung" and aus["vergleich"][0]["neu"] == 110
    notiz = logik.notiz_text(aus, [], HEUTE)
    assert ("Vorher → nachher:\n• Abschlag: 100,00 € → 110,00 € je Monat ab 01.01.2027 (+10,00 €, +10,0 %, "
            "+120,00 € im Jahr)") in notiz
    ohne, _, _ = pruefen(AUSWERTUNG)
    assert ohne["vergleich"] == [] and ohne["vergleich_von"] == "" and "Vorher" not in logik.notiz_text(ohne, [], HEUTE)


def test_anweisung_einsetzen_und_lauf():
    text = "Dokumente von <Name> – Feiertage in <Bundesland>."
    assert logik.anweisung_einsetzen(text, "Max", "Bayern") == "Dokumente von Max – Feiertage in Bayern."
    assert logik.anweisung_einsetzen(text) == text  # ohne Angaben bleiben die Platzhalter
    jetzt = datetime(2026, 12, 7, 20, 0, tzinfo=timezone.utc)
    assert logik.anweisung_im_lauf("2026-12-07T19:30:00+00:00", jetzt)
    assert not logik.anweisung_im_lauf("2026-12-07T17:00:00+00:00", jetzt)  # zu lange her
    assert not logik.anweisung_im_lauf("2026-12-07T20:30:00+00:00", jetzt)  # nach der Meldung
    assert not logik.anweisung_im_lauf(None, jetzt) and not logik.anweisung_im_lauf("quatsch", jetzt)


def test_ablage_ordner_in_weiteren_bereichen():
    from custom_components.pebs_assistent.logik import ablage_ordner_sauber

    weitere = ["/Familie", "/Team/Haushalt/"]
    assert ablage_ordner_sauber("Versicherungen/Auto", weitere) == "Versicherungen/Auto"
    assert ablage_ordner_sauber("/Familie/02 Versicherungen", weitere) == "/Familie/02 Versicherungen"
    assert ablage_ordner_sauber("/Team/Haushalt/Strom", weitere) == "/Team/Haushalt/Strom"
    assert ablage_ordner_sauber("/Familie", weitere) is None  # nicht direkt in die Wurzel
    assert ablage_ordner_sauber("/Woanders/Haus", weitere) is None
    assert ablage_ordner_sauber("/Familie/../home", weitere) is None
    assert ablage_ordner_sauber("/Familie/@eaDir", weitere) is None
    assert ablage_ordner_sauber("/Familie/Haus", []) is None  # ohne weitere Bereiche keine vollständigen Pfade
    assert ablage_ordner_sauber("\\Familie\\Haus", weitere) == "/Familie/Haus"


def test_ablage_anleitung_alles_in_den_gemeinsamen_bereich():
    """Ab 1.32.0: alles in den gemeinsamen Bereich, die eigene Ablage nur ohne passenden Ordner dort."""
    from custom_components.pebs_assistent.logik import ABLAGE_ANLEITUNG

    regel = ABLAGE_ANLEITUNG.split("Welcher Bereich:", 1)[1].split("Passt kein Ordner", 1)[0]
    assert regel.strip().startswith("Alles gehört in den gemeinsamen Bereich (gemeinsam: true)")
    gemeinsam, eigene = regel.split("In die eigene Ablage", 1)
    for thema in ("Finanzen", "Gesundheit", "Arbeit und Beruf", "Fotos und Medien", "Technik", "Wissen", "Hobbys"):
        assert thema in gemeinsam
    assert "im gemeinsamen Bereich keinen" in eigene
    assert "keinen gemeinsamen Bereich" in eigene


def test_auswertung_mit_ordner_im_gemeinsamen_bereich():
    from custom_components.pebs_assistent.logik import auswertung_pruefen

    roh = {"art": "Rechnung", "titel": "Test", "zusammenfassung": "x", "handlung": {"stufe": "nein", "text": "-"},
           "paperless": {"titel": "Test"}, "ablage": {"ordner": "/Familie/Haus", "neu": False, "grund": "Haushalt"}}
    aus, fehler, _ = auswertung_pruefen(roh, heute=date(2026, 12, 12), endung_datei=".pdf", einsortieren="vorschlag",
                                        weitere_wurzeln=["/Familie"])
    assert not fehler and aus["ablage"]["ordner"] == "/Familie/Haus"
    _, fehler, _ = auswertung_pruefen(roh, heute=date(2026, 12, 12), endung_datei=".pdf", einsortieren="vorschlag")
    assert fehler and "ablage.weitere" in fehler[0]


def test_aufraeum_hilfen():
    namen = {"Versicherung Muster AG": 1, "Volksbank Musterstadt eG": 2, "Stadtwerke Musterstadt": 3, "VB": 4}
    assert logik.aehnliche_namen(namen, "Volksbank") == ["Volksbank Musterstadt eG"]
    assert logik.aehnliche_namen(namen, "Stadtwerk Musterstadt")[0] == "Stadtwerke Musterstadt"
    assert logik.aehnliche_namen(namen, "Muster")[:3] == ["Stadtwerke Musterstadt", "Versicherung Muster AG",
                                                       "Volksbank Musterstadt eG"]
    assert logik.aehnliche_namen(namen, "") == [] and logik.aehnliche_namen(namen, "Zahnarzt") == []
    assert logik.zahlen_sauber("12, 13 #14 12 x") == [12, 13, 14] and logik.zahlen_sauber([5, "6", 5, -1]) == [5, 6]
    assert logik.zahlen_sauber(None) is None and logik.zahlen_sauber("1 2 3", maximal=2) == [1, 2]
    assert logik.auswahl_sauber("korrespondent, tags, quatsch", ("korrespondent", "tags")) == ["korrespondent", "tags"]
    assert logik.auswahl_sauber(["TAGS", "tags"], ("tags",)) == ["tags"] and logik.auswahl_sauber(None, ("tags",)) == []
    assert logik.textanfang("Stadtwerke   Musterstadt\n\nRechnung Nr 1 vom heute", 30) == "Stadtwerke Musterstadt …"
    assert logik.textanfang(" kurz \n", 30) == "kurz" and logik.textanfang(None, 10) == ""


def test_zahlung_angaben_mit_empfaenger_und_paypal():
    """Ab 1.52.0: Mögliche Zahlungen mit allen Angaben – bei Abbuchungen durch PayPal ist der Empfänger das PayPal-Konto
    (erfundene Buchungen)."""
    from custom_components.pebs_assistent import logik as L
    bank = {"id": "fg:1", "datum": "2026-03-09", "konto": "Musterbank Giro", "betrag": -19.99,
            "gegenpartei": "Musterhosting", "zweck": "1040/PP.1111.PP/. Musterhosting UG, Ihr Einkauf bei Musterhosting UG",
            "umsatzart": "SEPA-Lastschrift", "kategorie": "Freizeit", "unterkategorie": "Software", "paar": None,
            "empfaenger": "PayPal (PayPal Muster)", "paypal_fuer": "Musterhosting UG"}
    v = L.zahlung_angaben(L.buchung_vorbereiten(bank), "Betrag auf den Cent")
    assert v["empfaenger"] == "PayPal (PayPal Muster)" and v["fuer"] == "Musterhosting UG"
    assert v["zweck"].endswith("Ihr Einkauf bei Musterhosting UG") and v["umsatzart"] == "SEPA-Lastschrift"
    assert v["kategorie"] == "Freizeit/Software" and "Lastschrift von PayPal" in v["paypal"] and v["betrag"] == 19.99
    # ältere peBs Kontoauszüge ohne Feld empfaenger: am Text erkannt
    alt = {k: x for k, x in bank.items() if k not in ("empfaenger", "paypal_fuer")}
    v = L.zahlung_angaben(L.buchung_vorbereiten(alt), "")
    assert v["empfaenger"] == "PayPal" and v["fuer"] == "Musterhosting"
    # die Zahlung im PayPal-Konto: Empfänger ist der Händler, die Abbuchung dazu ist eine Umbuchung
    pp = {"id": "fg:2", "datum": "2026-03-12", "konto": "PayPal Muster", "betrag": -19.99, "gegenpartei": "Musterhosting",
          "zweck": "", "paar": {"rolle": "zahlung", "konto": "Musterbank Giro", "datum": "2026-03-16"}}
    v = L.zahlung_angaben(L.buchung_vorbereiten(pp), "")
    assert v["empfaenger"] == "Musterhosting" and v["fuer"] == ""
    assert "16.03.2026" in v["paypal"] and "Umbuchung" in v["paypal"]
    # gewöhnliche Überweisung: Empfänger = Gegenpartei, IBAN unkenntlich
    ue = {"id": "fg:3", "datum": "2026-03-01", "konto": "Musterbank Giro", "betrag": -50.0,
          "gegenpartei": "Stadtwerke Musterstadt", "zweck": "Abschlag DE89370400440532013000"}
    v = L.zahlung_angaben(L.buchung_vorbereiten(ue), "")
    assert v["empfaenger"] == "Stadtwerke Musterstadt" and v["paypal"] == "" and "[IBAN]" in v["zweck"]


def test_beleg_suchbegriffe():
    """Ab 1.53.0: Schreibweisen des Betrags und Nummern aus dem Buchungstext für „Beleg suchen“ (erfundene Texte)."""
    from custom_components.pebs_assistent import logik as L
    assert L.beleg_betraege(-547.82) == ["547,82", "547.82"]
    assert L.beleg_betraege(1894.91) == ["1.894,91", "1894,91", "1894.91"]
    assert L.beleg_betraege(2.5) == [] and L.beleg_betraege("x") == []
    assert L.beleg_nummern("Erstatt.12345/67890 Eink.st 2025 547,82 Eur", L.beleg_betraege(547.82)) == ["12345/67890"]
    assert L.beleg_nummern("Rechnung 4711-0815 vom 20251209 Kd-Nr 123456 DE89370400440532013000") == [
        "4711-0815", "123456"]
    assert L.beleg_nummern("Summe 1.894,91 EUR", L.beleg_betraege(1894.91)) == []


def test_geburtsdaten_und_alter():
    """Ab 1.70.0: Geburtsdaten aus der Karte prüfen, Alter in vollen Jahren, Personen für Claude."""
    heute = date(2026, 12, 20)
    assert logik.geburtsdatum_sauber("2014-05-02", heute) == "2014-05-02"
    assert logik.geburtsdatum_sauber("2.5.2014", heute) == "2014-05-02"
    assert logik.geburtsdatum_sauber(" ", heute) == ""  # leer = entfernen
    assert logik.geburtsdatum_sauber("2027-01-01", heute) is None  # in der Zukunft
    assert logik.geburtsdatum_sauber("1890-01-01", heute) is None  # Tippfehler
    assert logik.geburtsdatum_sauber("2014-02-30", heute) is None
    assert logik.geburtsdatum_sauber("Mai 2014", heute) is None
    assert logik.alter_in_jahren("2014-12-20", heute) == 12  # Geburtstag heute
    assert logik.alter_in_jahren("2014-12-21", heute) == 11
    assert logik.alter_in_jahren("2008-02-29", date(2026, 2, 28)) == 17
    assert logik.alter_in_jahren("2008-02-29", date(2026, 3, 1)) == 18
    assert logik.alter_in_jahren("kaputt", heute) is None
    personen = logik.personen_fuer_claude(
        ["Anna", "Ben", "Gast"], {"Ben": "2017-03-01", "Anna": "kaputt", "Fremd": "1980-01-01"}, heute)
    assert personen == [{"name": "Ben", "geboren": "2017-03-01", "alter": 9}]  # nur gültige, nur aus dem Haushalt
    assert logik.personen_fuer_claude(["Ben"], None, heute) == []


def test_claude_darf_hat_sich_erledigt_vorschlagen():
    """Ab 1.70.0: Ist eine Aufgabe laut Rückfrage nicht nötig, schlägt Claude „hat sich erledigt“ vor – „nein – mache
    ich nicht“ und „ignoriert“ bleiben dem Nutzer vorbehalten."""
    aufgaben = {"a1": "Befreiung bei der Krankenkasse prüfen"}
    erg, fehler = logik.auftrag_antwort_pruefen(
        {"antwort": "Nicht nötig – Kinder sind befreit.",
         "vorschlaege": [{"aufgabe": "a1", "status": "hat_sich_erledigt", "notiz": "Kind unter 18"}]}, aufgaben)
    assert not fehler and erg["vorschlaege"][0]["status"] == "hat_sich_erledigt"
    erg, _ = logik.auftrag_antwort_pruefen(
        {"antwort": "x", "vorschlaege": [{"aufgabe": "a1", "status": "nicht nötig"}]}, aufgaben)
    assert erg["vorschlaege"][0]["status"] == "hat_sich_erledigt"
    for status in ("abgelehnt", "ignoriert"):
        erg, fehler = logik.auftrag_antwort_pruefen(
            {"antwort": "x", "vorschlaege": [{"aufgabe": "a1", "status": status}]}, aufgaben)
        assert fehler and not erg["vorschlaege"]
    for wort in ("personen", "hat_sich_erledigt", "Nur falls", "handlung „nein“"):
        assert wort in logik.AUFGABEN_ANLEITUNG


REF = "7ABC2DEF9GHJ3KLM"  # erfunden


def test_zahlungsreferenzen_aus_dem_text():
    f = logik.zahlungsreferenzen
    assert f(f"Rechnung\n\nZahlungsreferenznummer {REF}\nVerkauft von Muster GmbH") == [REF.lower()]
    assert f(f"Zahlungsreferenz: {REF}\nZahlungsreferenz: {REF}") == [REF.lower()]
    assert f("Payment reference number Ab1cdEfGhijKlmNo") == ["ab1cdefghijklmno"]
    # keine Kennung: nächstes Wort, reine Zahl (oft Kundennummer), IBAN, zu kurz
    for text in ("Zahlungsreferenznummer\nVerkauftvonMuster", "Zahlungsreferenz 123456789012",
                 "Zahlungsreferenz DE00123456780000000000", "Zahlungsreferenz AB12", "", None):
        assert f(text) == [], text


def test_zahlungsreferenz_findet_die_abbuchung():
    dok = {**rechnung(absender="Musterversand", eckdaten=[{"name": "Betrag", "wert": "29,00 €"}]),
           "zahlungsreferenzen": [REF.lower()]}
    r = logik.rechnung_aus_dokument(dok)
    andere = [b(1, "2026-11-21", -36.0, "Musterversand", "Mktp DE 6XYZ1ABC2DEF3GHJ"),
              b(2, "2026-11-23", -30.5, "Musterversand", f"Mktp DE {REF}EREF+ {REF} MREF+ x")]
    erg = finden(r, andere)
    assert erg["stand"] == "bezahlt" and ids(erg) == ["fg:2"] and "Zahlungsreferenz" in erg["grund"]
    assert finden(r, andere[:1])["stand"] == "keine"  # andere Bestellung: kein Vorschlag mehr
    ohne = logik.rechnung_aus_dokument({**dok, "zahlungsreferenzen": []})
    assert finden(ohne, andere)["stand"] == "vorschlag"
    # ganz anderer Betrag (weitere Rechnungen fehlen): nur ein Vorschlag
    assert finden(r, [b(3, "2026-11-23", -300.0, "Musterversand", REF)])["stand"] == "vorschlag"


def test_gemeinsame_zahlung():
    def paar(nr, betrag, **x):
        d = {**rechnung(absender="Musterversand", eckdaten=[{"name": "Betrag", "wert": betrag}]), "id": nr,
             "zahlungsreferenzen": [REF.lower()], **x}
        return d, logik.rechnung_aus_dokument(d)

    zusammen = b(1, "2026-11-23", -30.5, "Musterversand", f"Mktp DE {REF}EREF+ {REF}")
    eins, zwei = paar("d1", "29,00 €"), paar("d2", "1,50 €")
    g = logik.gemeinsame_zahlungen([eins, zwei], [zusammen, b(2, "2026-11-23", -30.5, "Musterversand", "anders")])
    assert len(g) == 1 and g[0]["summe"] == 30.5 and [x["id"] for x in g[0]["buchungen"]] == ["fg:1"]
    assert [d["id"] for d, _r in g[0]["rechnungen"]] == ["d1", "d2"]
    leer = logik.gemeinsame_zahlungen
    assert leer([eins], [zusammen]) == [] and leer([eins, zwei], []) == []
    assert leer([eins, paar("d2", "1,60 €")], [zusammen]) == []  # Summe passt nicht
    assert leer([eins, paar("d2", "1,50 €", zahlung_abgelehnt=["fg:1"])], [zusammen]) == []
    assert leer([eins, paar("d2", "1,50 €", zahlung={"buchung": "fg:9"})], [zusammen]) == []
    fremd = {**zusammen, "belege": [{"quelle": "pebs_assistent", "id": "d9"}]}
    assert leer([eins, zwei], [fremd]) == []
    # gleicher Betrag, gleiche Referenz: trotzdem keine doppelte Rechnung
    x = [paar("d1", "5,00 €"), paar("d2", "5,00 €")]
    assert not logik.gleiche_rechnung(*(logik.doppelt_merkmale(d, r) for d, r in x))


def test_orte_zeigen_keinen_empfaenger():
    """Ab 1.79.1: Ein Länder- oder Städtename im Namen des Empfängers reicht nicht – er steht in jeder Kartenzahlung dort."""
    def r(name):
        return logik.rechnung_aus_dokument(rechnung(absender=name, eckdaten=[{"name": "Betrag", "wert": "5,50 €"}]))

    laden = b(1, "2026-11-22", -12.3, "Modeladen", "MODELADEN/BADEN-BADEN/DE 21.11.2026 um 10:00")
    assert finden(r("Talerbank Baden-Württemberg"), [laden])["stand"] == "keine"
    entgelt = b(2, "2026-11-30", -5.5, "Talerbank", "Entgelt")
    assert ids(finden(r("Talerbank Baden-Württemberg"), [laden, entgelt])) == ["fg:2"]
    # hat der Name sonst kein besonderes Wort, zählt der Ort weiter
    assert ids(finden(r("Stadt Baden-Baden"), [b(3, "2026-11-25", -5.5, "Stadt Baden-Baden", "Gebuehr")])) == ["fg:3"]


def test_ziele_aufteilen_sicher_automatisch_unsicher_fragen():
    f = logik.ziele_aufteilen
    assert f(["versicherungen"], [], "hoch", None) == (["versicherungen"], [])
    assert f(["versicherungen"], ["krankenkasse"], "mittel", {}) == (["versicherungen"], ["krankenkasse"])
    assert f(["versicherungen", "fahrtenbuch"], [], "niedrig", {}, ("fahrtenbuch",)) == (["fahrtenbuch"], ["versicherungen"])
    # die Antwort geht vor, auch nach „Neu auswerten“
    assert f(["versicherungen"], [], "niedrig", {"versicherungen": "ja"}) == (["versicherungen"], [])
    assert f(["versicherungen"], [], "hoch", {"versicherungen": "nein"}) == ([], [])
    assert f([], [], "hoch", {"strom_wasser": "ja"}) == (["strom_wasser"], [])


def test_ohne_buchung():
    """Ab 1.90.0: Buchung überfällig und nicht gefunden – auch abgeschlossen; nie älter als die Kontoauszüge, bestätigt
    oder ohne Betrag."""
    heute = date(2026, 12, 24)

    def st(r, dok=None, bis="2026-12-23", ab="2022-01-01"):
        r = {"betrag": 10.0, "richtung": "aus", "art": "lastschrift", "datum": "2026-12-01", "faellig": "", "empfaenger": [],
             "aufgaben": [], "zahlungsaufgaben": [], **r}
        return logik.rechnung_status({"auswertung": {}, **(dok or {})}, r, heute, bis, ab)

    assert st({"faellig": "2026-12-10"})["ohne_buchung"] and st({"faellig": "2026-12-10"})["stand"] == "erwartet"
    assert "erwartet" not in st({"faellig": "2026-12-10"})["text"]  # ab 1.94.0
    assert "ohne_buchung" not in st({"faellig": "2026-12-20"})  # noch keine Woche
    assert "ohne_buchung" not in st({}) and st({"datum": "2026-11-01"})["ohne_buchung"]  # ohne Termin 30 Tage
    assert st({"art": "beleg"})["ohne_buchung"] and "ohne_buchung" not in st({"art": "beleg", "datum": "2026-12-20"})
    zu = {"abgeschlossen": "2026-12-05T10:00:00+01:00"}
    assert st({"art": ""}, zu)["ohne_buchung"] and st({"art": ""}, zu)["stand"] == "erledigt"
    assert "ohne_buchung" not in st({"art": "", "betrag": None}, zu)
    assert "ohne_buchung" not in st({"faellig": "2026-12-10"}, bis="")
    assert "ohne_buchung" not in st({"art": "beleg", "datum": "2021-12-01"})
    for hand in ({"art": "bar"}, {"art": "keine"}, {"art": "ueberwiesen", "bestaetigt": "2026-12-20", "grund": "nicht_gefunden"}):
        assert "ohne_buchung" not in st({"faellig": "2026-12-10"}, {"zahlung_hand": {"datum": "2026-12-20", **hand}})


def test_reiter_sauber():
    """Ab 1.97.0: Reiter der Karte, an dem gefragt wurde – kurz und ohne störende Zeichen."""
    assert logik.reiter_sauber("pruefungen") == "pruefungen" and logik.reiter_sauber(" jahre ") == "jahre"
    assert logik.reiter_sauber("Prüfungen") == "Prüfungen" and logik.reiter_sauber("a:b_c-1") == "a:b_c-1"
    for falsch in ("", None, "a b", "x<y", "a/b", "q?x", "x" * 41, 7.5):
        assert logik.reiter_sauber(falsch) == ("7.5" if falsch == 7.5 else ""), falsch


def test_rueckfrage_zaehlt_und_ort():
    """Ab 1.95.0: Fragen an Claude zählen orange vom Absenden, bis die Antwort gesehen ist; der Ort einer Frage aus einer
    anderen Karte ist „Dashboard/Tab“ ihrer Adresse."""
    z = logik.rueckfrage_zaehlt
    assert all(z({"status": st}) for st in ("geplant", "faellig", "laeuft"))
    assert z({"status": "beantwortet"}) and not z({"status": "beantwortet", "gelesen": "2026-12-27T10:00:00+01:00"})
    assert not z({"status": "abgebrochen"}) and not z({"status": "laeuft", "lesen": True})
    assert not z({"status": "beantwortet", "hand": True})
    fehler = {"status": "fehler", "erstellt": "2026-12-20T10:00:00+01:00"}
    assert z(fehler, "2026-12-01") and not z(fehler, "2026-12-21") and not z(fehler, "2026-12-01", fehler=False)
    assert not z({**fehler, "gelesen": "2026-12-27"}, "2026-12-01")
    o = logik.ort_schluessel
    assert o("/dashboard-finanzen/kontoauszuege?pebs_suche=x#oben") == "dashboard-finanzen/kontoauszuege"
    assert o("/pebs-news") == "pebs-news/" and o("lovelace/1/mehr") == "lovelace/1" and o("") == "" and o(None) == ""


def test_aehnlich_vorpruefung_aendert_nichts():
    """Ab 1.110.1: Die schnelle Vorprüfung sortiert nur aus, was auch der volle Vergleich ablehnt."""
    from difflib import SequenceMatcher
    worte = ["stadtwerke", "stadtwerk", "stadwerke", "musterstadt", "musterstaedter", "wasserwerke", "bau", "bauer", "baeuer",
             "energie", "energien", "genergie", "eiregne", "technik", "technika", "versicherung", "versicherungen"]
    for a in worte:
        for b in worte:
            for grenze in (0.8, 0.88):
                voll = a == b or (len(a) >= 5 and len(b) >= 5 and SequenceMatcher(None, a, b).ratio() >= grenze)
                assert logik._aehnlich(a, b, grenze) is voll, (a, b, grenze)


def test_fragen_ohne_belege():
    g = [{"key": "a", "eintraege": [{"id": "1", "paperless_id": 5}, {"id": "2", "hinweis": "nur Text"},
                                    {"id": "3", "details": []}, {"id": "4", "quellen": [{"url": "https://example.org"}]}]}]
    assert logik.fragen_ohne_belege(g) == {"fragen": 4, "ohne": ["a|2", "a|3"]}
    assert logik.fragen_ohne_belege(None) == {"fragen": 0, "ohne": []}
