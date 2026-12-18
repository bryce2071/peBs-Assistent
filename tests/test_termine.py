"""Termine im Kalender für Rückfragen (ab 1.60.0): Wunsch erkennen, Zeiten rechnen, suchen, verschieben, Rückgängig."""

from datetime import date, datetime, timedelta
import re
from zoneinfo import ZoneInfo

import pytest

from conftest import AUSWERTUNG, PAKET, dienst, einrichten
from test_kern import ausgewertet

from custom_components.pebs_assistent import termin_logik as TL

TZ = ZoneInfo("Europe/Berlin")
HEUTE = date(2026, 12, 7)


def ereignis(nr, start, ende, titel="Videotermin Praxis Muster", **mehr):
    """Termin wie von der Google Calendar API (start/ende: datetime mit Zeitzone oder date)."""
    if isinstance(start, datetime):
        zeit = {"start": {"dateTime": start.isoformat(), "timeZone": "Europe/Berlin"},
                "end": {"dateTime": ende.isoformat(), "timeZone": "Europe/Berlin"}}
    else:
        zeit = {"start": {"date": start.isoformat()}, "end": {"date": ende.isoformat()}}
    return {"id": nr, "summary": titel, "status": "confirmed", "eventType": "default",
            "organizer": {"email": "kalender@example.invalid", "self": True},
            "htmlLink": f"https://www.google.com/calendar/event?eid={nr}", **zeit, **mehr}


class FakeKalender:
    """Google Calendar API zum Testen: Termine je Kalender, Änderungen werden mitgeschrieben."""

    def __init__(self):
        self.termine_je = {"arzt@group": [], "familie@group": []}
        self.geaendert = []
        self.suchen = []

    async def zugriffe(self):
        return {"arzt@group": "owner", "familie@group": "reader"}

    async def termine(self, kalender, von, bis, text, maximal):
        self.suchen.append((kalender, von, bis, text))
        aus = []
        for ev in self.termine_je[kalender]:
            t = TL.aus_google(ev)
            s = TL.sortier_schluessel(t, TZ)
            if von <= s < bis and (not text or text.lower() in ev["summary"].lower()):
                aus.append(ev)
        return aus[:maximal]

    async def termin(self, kalender, nr):
        from custom_components.pebs_assistent.termine import KalenderFehler  # noqa: PLC0415

        for ev in self.termine_je[kalender]:
            if ev["id"] == nr:
                return ev
        raise KalenderFehler("Termin oder Kalender nicht gefunden")

    async def verschieben(self, kalender, nr, start, ende):
        ev = await self.termin(kalender, nr)
        self.geaendert.append((kalender, nr, start, ende))
        ev["start"], ev["end"] = start, ende
        return ev


def kalender_einrichten(kern):
    api = FakeKalender()
    kern.termine.kalender_quelle = lambda: [
        {"entity_id": "calendar.arzt", "name": "Gesundheit", "calendar_id": "arzt@group", "entry_id": "g1"},
        {"entity_id": "calendar.familie", "name": "Familie", "calendar_id": "familie@group", "entry_id": "g1"},
    ]
    kern.termine.api_quelle = lambda _entry_id: api
    return api


# ---------------------------------------------------------------- Logik

def test_wunsch_in_der_frage():
    assert TL.wunsch_erkannt("Prüfe es bitte in meinem Kalender und verschiebe den Termin auf das geänderte Datum")
    assert TL.wunsch_erkannt("Kannst du den Termin auf 10 Uhr ändern?")
    assert TL.wunsch_erkannt("Trag den Termin bitte auf Freitag um.")
    assert TL.wunsch_erkannt("Bitte im Kalender verlegen")
    assert not TL.wunsch_erkannt("Ist der verlegte Termin schon im Kalender?")
    assert not TL.wunsch_erkannt("Wann ist mein nächster Termin?")
    assert not TL.wunsch_erkannt("Verschieb die Datei in den Ordner Steuer")
    assert not TL.wunsch_erkannt("Der geänderte Termin steht im Brief")


def test_termin_aus_google_und_grund():
    s = datetime(2027, 2, 16, 16, 30, tzinfo=TZ)
    t = TL.aus_google(ereignis("e1", s, s + timedelta(hours=1), description='<b>Start:</b> https://video.example.'
                                                                         'invalid/x?code=1 <a href="https://x.invalid">'
                                                                         'hier</a> Zugriffscode: ab-12'))
    assert t["start"] == s and not t["ganztags"] and t["organisator_selbst"] and t["gaeste"] == 0
    assert "https" not in t["beschreibung"] and "ab-12" not in t["beschreibung"] and "[Link]" in t["beschreibung"]
    assert TL.aendern_grund(t, "owner") == ""
    assert "nur zum Lesen" in TL.aendern_grund(t, "reader")
    assert "unbekannt" in TL.aendern_grund(t, "")
    serie = TL.aus_google(ereignis("e2", s, s + timedelta(hours=1), recurringEventId="e"))
    assert "Serientermin" in TL.aendern_grund(serie, "owner")
    fremd = TL.aus_google(ereignis("e3", s, s + timedelta(hours=1), organizer={"email": "x@example.invalid"}))
    assert "Einladung" in TL.aendern_grund(fremd, "writer")
    gaeste = TL.aus_google(ereignis("e4", s, s + timedelta(hours=1), attendees=[
        {"email": "ich@example.invalid", "self": True}, {"email": "gast@example.invalid"}]))
    assert gaeste["gaeste"] == 1 and "Gästen" in TL.aendern_grund(gaeste, "owner")
    geburtstag = TL.aus_google(ereignis("e5", date(2027, 3, 1), date(2027, 3, 2), eventType="birthday"))
    assert geburtstag["ganztags"] and "besondere" in TL.aendern_grund(geburtstag, "owner")
    assert TL.aus_google({"id": "x", "start": {}}) is None


def test_neue_zeiten_und_texte():
    s = datetime(2027, 2, 16, 16, 30, tzinfo=TZ)
    t = TL.aus_google(ereignis("e1", s, s + timedelta(hours=1)))
    neu_s, neu_e, f = TL.neue_zeiten(t, datetime(2027, 2, 23, 16, 30), None, TZ, HEUTE)
    assert not f and neu_e - neu_s == timedelta(hours=1) and neu_s.tzinfo is not None  # Dauer bleibt
    assert TL.zeiten_text(neu_s, neu_e, TZ) == "Di 23.02.2027, 16:30–17:30"
    _s, _e, f = TL.neue_zeiten(t, datetime(2027, 2, 23, 16, 30), datetime(2027, 2, 23, 16, 0), TZ, HEUTE)
    assert "nicht nach start" in f
    assert "Uhrzeit" in TL.neue_zeiten(t, date(2027, 2, 23), None, TZ, HEUTE)[2]
    assert "zu weit" in TL.neue_zeiten(t, datetime(2031, 1, 1, 9, 0), None, TZ, HEUTE)[2]
    ganz = TL.aus_google(ereignis("e2", date(2027, 3, 1), date(2027, 3, 3)))  # zwei Tage
    neu_s, neu_e, f = TL.neue_zeiten(ganz, date(2027, 3, 8), None, TZ, HEUTE)
    assert not f and (neu_s, neu_e) == (date(2027, 3, 8), date(2027, 3, 10))
    assert TL.zeiten_text(neu_s, neu_e, TZ) == "Mo 08.03.–Di 09.03.2027 (ganztägig)"
    assert TL.neue_zeiten(ganz, date(2027, 3, 8), date(2027, 3, 8), TZ, HEUTE)[1] == date(2027, 3, 9)
    assert "ohne Uhrzeit" in TL.neue_zeiten(ganz, datetime(2027, 3, 8, 9, 0), None, TZ, HEUTE)[2]
    # zum Speichern und zurück; Vergleich über Zeitzonen hinweg
    z = TL.zeiten_iso(neu_s, neu_e, TZ)
    assert TL.zeiten_aus_iso(z) == (neu_s, neu_e)
    utc = datetime(2027, 2, 16, 15, 30, tzinfo=ZoneInfo("UTC"))
    assert TL.gleiche_zeiten(s, s + timedelta(hours=1), utc, utc + timedelta(hours=1))
    assert not TL.gleiche_zeiten(s, s + timedelta(hours=1), date(2027, 2, 16), date(2027, 2, 17))
    assert TL.google_zeit(datetime(2027, 2, 23, 16, 30), TZ, "Europe/Berlin") == {
        "dateTime": "2027-02-23T16:30:00+01:00", "timeZone": "Europe/Berlin"}
    assert TL.google_zeit(date(2027, 3, 8), TZ, "Europe/Berlin") == {"date": "2027-03-08"}


def test_suche_und_aenderungen_pruefen():
    suche, fehler = TL.suche_pruefen({}, HEUTE)
    assert not fehler and suche["von"] == HEUTE - timedelta(days=7) and suche["bis"] == HEUTE + timedelta(days=365)
    suche, fehler = TL.suche_pruefen({"text": "Zahnarzt", "von": "2027-02-01", "bis": "2027-02-28",
                                      "kalender": "calendar.arzt"}, HEUTE)
    assert not fehler and suche["text"] == "Zahnarzt" and suche["kalender"] == ["calendar.arzt"]
    assert TL.suche_pruefen({"von": "2027-03-01", "bis": "2027-02-01"}, HEUTE)[1]
    assert TL.suche_pruefen({"von": "morgen"}, HEUTE)[1]
    assert TL.suche_pruefen({"von": "2027-01-01", "bis": "2030-01-01"}, HEUTE)[0]["hinweis"]

    liste, fehler = TL.aenderungen_pruefen([{"kalender": "calendar.arzt", "termin": "abc123",
                                             "start": "2027-02-23T16:30", "aufgabe": "a1"}])
    assert not fehler and liste[0]["start"] == datetime(2027, 2, 23, 16, 30) and liste[0]["ende"] is None
    _liste, fehler = TL.aenderungen_pruefen([{"kalender": "Arzt", "termin": "x y", "start": "23.02.2027"}])
    assert "kalender" in fehler[0] and "termin" in fehler[0] and "start" in fehler[0]
    assert "beide" in TL.aenderungen_pruefen([{"kalender": "calendar.a", "termin": "abcd", "start": "2027-02-23",
                                               "ende": "2027-02-23T10:00"}])[1][0]
    assert TL.aenderungen_pruefen([{"kalender": "calendar.a", "termin": "abcd", "start": "2027-02-23"}] * 4)[1]


def test_ergebnisse_merken_behaelt_die_erste_aenderung():
    erst = {"kalender": "calendar.arzt", "termin": "e1", "status": "verschoben", "vorher": {"start": "A"},
            "nachher": {"start": "B"}, "nachher_text": "B", "zeit": "1", "aufgabe": ""}
    dann = {**erst, "status": "schon_so", "vorher": {"start": "B"}, "nachher": {"start": "B"}, "zeit": "2",
            "aufgabe": "a1"}
    liste = TL.ergebnisse_merken(TL.ergebnisse_merken([], [erst]), [dann])
    assert len(liste) == 1 and liste[0]["status"] == "verschoben" and liste[0]["vorher"] == {"start": "A"}
    assert liste[0]["aufgabe"] == "a1"


def test_anleitung_nutzt_nur_erlaubte_dienste():
    kurz = (PAKET / "anweisung" / "aufgabe.md").read_text(encoding="utf-8")
    voll = (PAKET / "anweisung" / "arbeitsanweisung.md").read_text(encoding="utf-8")
    zeile = re.search(r"In Home Assistant nur diese Dienste – (.+?)\. Keine anderen", kurz, re.S).group(1)
    erlaubt = {n.strip() for n in zeile.split(";")[0].partition(":")[2].split(",")}
    genutzt = set(re.findall(r"\b(?:pebs_assistent\.)?(offene_auftraege|auftrag_speichern|kontoauszug_suchen|"
                             r"paperless_suchen|auswertung_speichern)\b", TL.TERMINE_ANLEITUNG))
    assert genutzt == {"offene_auftraege", "auftrag_speichern"} and genutzt <= erlaubt
    assert "termine_anleitung" in voll


# ---------------------------------------------------------------- Ablauf mit Attrappen

async def rueckfrage(hass, d, text):
    antwort = await dienst(hass, "auftrag", id=d["id"], text=text, wann="lauf")
    assert antwort["ok"], antwort
    return antwort["auftrag"]


@pytest.mark.asyncio
async def test_suchen_verschieben_abhaken_und_rueckgaengig(hass, paperless, webdav):
    kern = await einrichten(hass, paperless, webdav)
    api = kalender_einrichten(kern)
    alt = datetime(2027, 2, 16, 16, 30, tzinfo=TZ)
    api.termine_je["arzt@group"].append(ereignis("e1", alt, alt + timedelta(hours=1)))
    api.termine_je["familie@group"].append(ereignis("f1", alt, alt + timedelta(hours=2), titel="Elternabend"))
    d = await ausgewertet(hass, kern)
    aufgabe = d["aufgaben"][1]
    kennung = await rueckfrage(hass, d, "Prüf bitte im Kalender und verschieb den Termin auf den 23.02.2027.")

    offen = await dienst(hass, "offene_auftraege")
    assert offen["anzahl_offen"] == 1 and "auftrag_speichern" in offen["termine_anleitung"]
    assert offen["termine_kalender"] == [{"kalender": "calendar.familie", "name": "Familie"},
                                         {"kalender": "calendar.arzt", "name": "Gesundheit"}]

    # Suchen holt keine Rückfragen ab und nennt, was sich ändern lässt
    treffer = await dienst(hass, "offene_auftraege", termine={"von": "2027-02-16", "bis": "2027-02-16"})
    assert treffer["ok"] and treffer["anzahl"] == 2 and "auftraege" not in treffer
    arzt = next(t for t in treffer["termine"] if t["kalender"] == "calendar.arzt")
    assert arzt["aendern"] and arzt["zeit"] == "Di 16.02.2027, 16:30–17:30" and arzt["start"] == "2027-02-16T16:30"
    familie = next(t for t in treffer["termine"] if t["kalender"] == "calendar.familie")
    assert not familie["aendern"] and "nur zum Lesen" in familie["grund"]
    assert (await dienst(hass, "offene_auftraege", termine={"text": "praxis"}))["anzahl"] == 1
    assert offen["termine_kalender"] and (await dienst(hass, "offene_auftraege",
                                                       termine={"von": "Montag"}))["ok"] is False

    # Nur lesbarer Kalender: einmal zurück an Claude, nichts geändert
    nein = await dienst(hass, "auftrag_speichern", auftrag=kennung, antwort="Verschoben.",
                        termine=[{"kalender": "calendar.familie", "termin": "f1", "start": "2027-02-23T16:30"}])
    assert not nein["ok"] and "nur zum Lesen" in nein["fehler"] and api.geaendert == []

    gut = await dienst(hass, "auftrag_speichern", auftrag=kennung, antwort="Termin auf Di 23.02. 16:30 verschoben.",
                       termine=[{"kalender": "calendar.arzt", "termin": "e1", "start": "2027-02-23T16:30",
                                 "aufgabe": aufgabe["id"]}])
    assert gut["ok"], gut
    assert gut["termine"] == {"verschoben": 1, "schon_so": 0, "abgehakt": ["Zählerstand im Januar melden"]}
    kal, nr, start, ende = api.geaendert[-1]
    assert (kal, nr) == ("arzt@group", "e1") and start == {"dateTime": "2027-02-23T16:30:00+01:00",
                                                           "timeZone": "Europe/Berlin"}
    assert ende["dateTime"] == "2027-02-23T17:30:00+01:00"
    a = d["auftraege"][0]
    e = a["termine"][0]
    assert e["status"] == "verschoben" and e["vorher_text"] == "Di 16.02.2027, 16:30–17:30"
    assert e["nachher_text"] == "Di 23.02.2027, 16:30–17:30" and e["abgehakt"]
    assert aufgabe["erledigt"] and aufgabe["mit_termin"] == kennung and "Im Kalender verschoben" in aufgabe["notiz"]

    # Rückgängig: Termin wieder auf die alte Zeit, Aufgabe wieder offen
    zurueck = await dienst(hass, "auftrag", auftrag=kennung, aktion="termin_zurueck", nr=0)
    assert zurueck["ok"] and "wieder offen" in zurueck["text"]
    assert api.geaendert[-1][2]["dateTime"] == "2027-02-16T16:30:00+01:00" and e["zurueck"]
    assert not aufgabe["erledigt"] and "mit_termin" not in aufgabe and aufgabe["notiz"] == ""
    assert not (await dienst(hass, "auftrag", auftrag=kennung, aktion="termin_zurueck", nr=0))["ok"]


@pytest.mark.asyncio
async def test_ohne_wunsch_nichts_aendern_und_schon_richtig(hass, paperless, webdav):
    kern = await einrichten(hass, paperless, webdav)
    api = kalender_einrichten(kern)
    neu = datetime(2027, 2, 23, 16, 30, tzinfo=TZ)
    api.termine_je["arzt@group"].append(ereignis("e1", neu, neu + timedelta(hours=1)))
    d = await ausgewertet(hass, kern)
    aufgabe = d["aufgaben"][1]

    # Nur nachsehen: kein Wunsch zu ändern – termine wird einmal abgelehnt, beim zweiten Mal ohne Änderung gespeichert
    nur = await rueckfrage(hass, d, "Steht der verlegte Termin schon im Kalender?")
    await dienst(hass, "offene_auftraege")
    eintrag = [{"kalender": "calendar.arzt", "termin": "e1", "start": "2027-02-23T16:30"}]
    erst = await dienst(hass, "auftrag_speichern", auftrag=nur, antwort="Ja.", termine=eintrag)
    assert not erst["ok"] and "nicht darum" in erst["fehler"]
    zweit = await dienst(hass, "auftrag_speichern", auftrag=nur, antwort="Ja, steht schon so.", termine=eintrag)
    assert zweit["ok"] and zweit["termine"]["nicht_eingetragen"] and api.geaendert == []

    # Wunsch, aber der Termin steht schon richtig: nichts ändern, Aufgabe abhaken
    kennung = await rueckfrage(hass, d, "Prüfe es bitte in meinem Kalender und verschiebe den Termin.")
    await dienst(hass, "offene_auftraege")
    gut = await dienst(hass, "auftrag_speichern", auftrag=kennung, antwort="Steht schon auf dem 23.02.",
                       termine=[{**eintrag[0], "ende": "2027-02-23T17:30", "aufgabe": aufgabe["id"]}])
    assert gut["ok"] and gut["termine"]["schon_so"] == 1 and api.geaendert == []
    assert aufgabe["erledigt"] and "Steht im Kalender schon auf" in aufgabe["notiz"]
    a = next(x for x in d["auftraege"] if x["id"] == kennung)
    assert a["termine"][0]["status"] == "schon_so"
    assert not (await dienst(hass, "auftrag", auftrag=kennung, aktion="termin_zurueck", nr=0))["ok"]


@pytest.mark.asyncio
async def test_ausgeschaltet_und_abgewaehlt(hass, paperless, webdav):
    kern = await einrichten(hass, paperless, webdav)
    kalender_einrichten(kern)
    d = await ausgewertet(hass, kern, auswertung=AUSWERTUNG)
    await rueckfrage(hass, d, "Verschieb den Termin bitte auf Freitag.")
    assert (await dienst(hass, "einstellungen", termine_aus=["calendar.familie", "kein kalender"]))["geaendert"]
    assert hass.config_entries.aktualisiert[-1]["termine_aus"] == ["calendar.familie"]
    kern.opt.update(hass.config_entries.aktualisiert[-1])  # Home Assistant lädt den Eintrag dafür neu
    assert [k["entity_id"] for k in kern.termine.freie_kalender()] == ["calendar.arzt"]
    status = kern.ergebnis()["termine"]
    assert status["an"] and [k["frei"] for k in status["kalender"]] == [False, True]
    assert (await dienst(hass, "einstellungen", termine=False))["geaendert"]
    kern.opt.update(hass.config_entries.aktualisiert[-1])
    offen = await dienst(hass, "offene_auftraege")
    assert offen["anzahl_offen"] == 1 and "termine_anleitung" not in offen
    aus = await dienst(hass, "offene_auftraege", termine={"text": "x"})
    assert not aus["ok"] and "ausgeschaltet" in aus["fehler"][0]
