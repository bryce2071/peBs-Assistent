"""Reine Logik: Auswertung prüfen, Namen und Pfade, Aufgaben, Paperless-Hilfen, Sofort-Start."""

from datetime import date, datetime, timedelta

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
