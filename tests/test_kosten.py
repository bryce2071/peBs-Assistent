"""peBs Kostenaufstellung (ab 1.45.0): Feld „kosten“ der Auswertung, Gruppen für Claude, Dienst kosten_belege."""

from datetime import date

import pytest

from conftest import AUSWERTUNG, dienst, einrichten, fertig
from custom_components.pebs_assistent import logik

HEUTE = date(2026, 12, 7)
PDF = b"%PDF-1.4\n% Testdokument\n"


def test_kosten_pruefen():
    k, h = logik.kosten_pruefen({"gruppe": "Benziner", "kategorie": "reifen", "was": "Radwechsel mit Wuchten",
                                 "km_stand": "81.650", "zeitraum": {"von": "2027-01-01", "bis": "2027-12-31"},
                                 "nur_info": True, "betrag": "48,90 €"}, HEUTE)
    assert k == {"gruppe": "Benziner", "kategorie": "reifen", "was": "Radwechsel mit Wuchten", "km_stand": 81650,
                 "betrag": 48.9, "zeitraum": {"von": "2027-01-01", "bis": "2027-12-31"}, "nur_info": True}
    assert h == []
    assert logik.kosten_pruefen({"keine": True, "gruppe": "x"}, HEUTE) == ({"keine": True}, [])
    assert logik.kosten_pruefen(None, HEUTE) == (None, [])
    k, h = logik.kosten_pruefen({"kategorie": "reifen"}, HEUTE)
    assert k is None and "ohne Gruppe" in h[0]
    k, h = logik.kosten_pruefen({"gruppe": "Haus", "km_stand": "viel", "zeitraum": {"von": "gestern"}}, HEUTE)
    assert k == {"gruppe": "Haus"} and len(h) == 2
    assert logik.kosten_pruefen("Haus", HEUTE)[0] is None


def test_auswertung_behaelt_kosten():
    roh = dict(AUSWERTUNG, kosten={"gruppe": "Haus", "kategorie": "handwerker"})
    aus, fehler, _ = logik.auswertung_pruefen(roh, heute=HEUTE, endung_datei=".pdf", einsortieren="aus")
    assert not fehler and aus["kosten"] == {"gruppe": "Haus", "kategorie": "handwerker"}
    aus, _, _ = logik.auswertung_pruefen(dict(AUSWERTUNG), heute=HEUTE, endung_datei=".pdf", einsortieren="aus")
    assert "kosten" not in aus  # ohne Angabe bleibt das Feld weg (ältere Auswertungen ebenso)


def test_kosten_beleg():
    dok = {"id": "dabc123def", "paperless_id": 7, "hochgeladen": "2026-12-01T10:00:00",
           "auswertung": {"art": "Rechnung", "titel": "Rechnung Radwechsel", "absender": "Reifen Muster",
                          "datum": "2026-12-01", "zusammenfassung": "Radwechsel.", "zahlung": {"betrag": 48.9,
                                                                                              "art": "lastschrift"},
                          "eckdaten": [{"name": "Fahrzeug", "wert": "Benziner"}],
                          "kosten": {"gruppe": "Benziner", "kategorie": "reifen"}},
           "zahlung": {"buchung": "fg:1", "buchungen": ["fg:1"], "datum": "2026-12-02"},
           "aufgaben": [{"id": "a1", "text": "Radmuttern nachziehen", "erledigt": "2026-12-03T08:00:00"},
                        {"id": "a2", "text": "offen", "erledigt": None},
                        # ab 1.59.0: ohne Tun abgeschlossen – keine erledigte Aufgabe
                        {"id": "a3", "text": "Reifen einlagern", "erledigt": "2026-12-03T09:00:00",
                         "status": "abgelehnt"}]}
    b = logik.kosten_beleg(dok, {"stand": "bezahlt"})
    assert b["betrag"] == 48.9 and b["buchungen"] == ["fg:1"] and b["bezahlt_am"] == "2026-12-02"
    assert b["fahrzeug"] == "Benziner" and b["kosten"]["gruppe"] == "Benziner" and b["status"] == "bezahlt"
    assert b["aufgaben"] == [{"text": "Radmuttern nachziehen", "erledigt": "2026-12-03"}]
    # ohne Geld und ohne Zuordnung: nichts
    assert logik.kosten_beleg({"id": "d2", "auswertung": {"art": "Information", "titel": "Info"}}, None) is None


@pytest.mark.asyncio
async def test_gruppen_fuer_claude_und_kosten_belege(hass, paperless, webdav):
    kern = await einrichten(hass, paperless, webdav)
    erg = await kern.async_hochladen(PDF, "Rechnung.pdf", von="Pia")
    await fertig(kern)
    # ohne Kostenaufstellung: keine Gruppen, keine Anleitung
    offen = await dienst(hass, "offene_dokumente")
    assert "kosten_gruppen" not in offen and "kosten_anleitung" not in offen
    # mit Kostenaufstellung: Gruppen und Regeln kommen mit
    async def gruppen(_call):
        return {"ok": True, "gruppen": [{"id": "g_haus", "name": "Haus", "art": "Haus & Wohnen"}],
                "kategorien": [{"id": "handwerker", "name": "Handwerker", "fuer": ["Haus & Wohnen"]}]}

    hass.services.async_register("pebs_kostenaufstellung", "gruppen", gruppen)
    offen = await dienst(hass, "offene_dokumente")
    assert offen["kosten_gruppen"]["gruppen"][0]["name"] == "Haus"
    assert "nur_info" in offen["kosten_anleitung"] and "keine" in offen["kosten_anleitung"]
    antwort = await dienst(hass, "auswertung_speichern", id=erg["id"],
                           auswertung=dict(AUSWERTUNG, kosten={"gruppe": "Haus", "kategorie": "handwerker"}))
    assert antwort["ok"], antwort
    belege = await dienst(hass, "kosten_belege", ab="2026-01-01")
    assert belege["ok"] and belege["anzahl"] == 1
    b = belege["dokumente"][0]
    assert b["id"] == erg["id"] and b["kosten"] == {"gruppe": "Haus", "kategorie": "handwerker"}
    assert b["betrag"] == 123.45 and b["titel"] == "Stromrechnung Dezember 2026"
    assert (await dienst(hass, "kosten_belege", ab="2027-01-01"))["anzahl"] == 0


# ---------------------------------------------------------------- Person eines Dokuments (ab 1.47.0)

def test_person_von_und_im_kostenbeleg():
    dok = {"id": "dp1", "auswertung": {"art": "Rechnung", "titel": "Zahnarztrechnung", "fuer": "Anna",
                                       "zahlung": {"betrag": 89.59, "art": "ueberweisung"}}}
    assert logik.person_von(dok) == {"name": "Anna", "von": "claude"}
    assert logik.kosten_beleg(dok, None)["person"] == "Anna"
    assert logik.kosten_beleg(dok, None)["person_von"] == "claude"
    dok["fuer_hand"] = "Ben"
    assert logik.person_von(dok) == {"name": "Ben", "von": "hand"}
    dok["fuer_hand"] = ""  # niemand Bestimmtes
    b = logik.kosten_beleg(dok, None)
    assert (b["person"], b["person_von"]) == ("", "hand")
    assert logik.person_von({"id": "dp2", "auswertung": {"titel": "Info"}}) == {"name": "", "von": ""}
    # Claude kennt die Gruppen der Personen
    assert "Art Person" in logik.KOSTEN_ANLEITUNG and "nicht bloß Empfänger" in logik.KOSTEN_ANLEITUNG


@pytest.mark.asyncio
async def test_person_von_hand(hass, paperless, webdav):
    kern = await einrichten(hass, paperless, webdav)
    erg = await kern.async_hochladen(PDF, "Rechnung.pdf", von="Anna")
    await fertig(kern)
    antwort = await dienst(hass, "auswertung_speichern", id=erg["id"], auswertung=dict(AUSWERTUNG, fuer="Anna"))
    assert antwort["ok"], antwort
    assert kern.ergebnis()["dokumente"][0]["person"] == {"name": "Anna", "von": "claude"}
    r = await dienst(hass, "person", id=erg["id"], person="Ben")
    assert r["ok"] and r["person"] == {"name": "Ben", "von": "hand"} and r["text"] == "Für Ben."
    # bleibt beim neuen Auswerten
    antwort = await dienst(hass, "auswertung_speichern", id=erg["id"], auswertung=dict(AUSWERTUNG, fuer="Anna"))
    assert antwort["ok"], antwort
    belege = await dienst(hass, "kosten_belege")
    assert (belege["dokumente"][0]["person"], belege["dokumente"][0]["person_von"]) == ("Ben", "hand")
    r = await dienst(hass, "person", id=erg["id"], person="")
    assert r["ok"] and r["person"] == {"name": "", "von": "hand"} and r["text"] == "Für niemand Bestimmtes."
    r = await dienst(hass, "person", id=erg["id"], automatisch=True)
    assert r["ok"] and r["person"] == {"name": "Anna", "von": "claude"}
    assert "fuer_hand" not in kern._dok(erg["id"])
    # Fehler
    assert not (await dienst(hass, "person", id="dgibtsnicht", person="Ben"))["ok"]
    assert not (await dienst(hass, "person", id=erg["id"]))["ok"]


def test_fuer_wen_gesundheits_dokumente():
    """Ab 1.116.0: „Für wen ist das Dokument?“ – nur Gesundheits-Dokumente ohne Person, ab dem festen Stichtag."""
    def dok(i, art, **mehr):
        return {"id": f"d{i}", "hochgeladen": "2026-12-20T10:00:00+01:00",
                "auswertung": {"art": art, "titel": f"Titel {i}", "absender": "Praxis Muster", "datum": "2026-12-19"},
                **mehr}

    doks = [dok(1, "Arztrechnung"), dok(2, "Rechnung"), dok(3, "Zahnzusatzversicherung Beitragsanpassung"),
            dok(4, "Rezept", fuer_hand=""), dok(5, "Befund", hochgeladen="2026-08-01T10:00:00+02:00"),
            dok(6, "Tierarztrechnung"), dok(7, "Verordnung")]
    doks[6]["auswertung"]["fuer"] = "Anna"
    doks.append(dok(8, "Laborbefund"))
    doks[-1]["auswertung"]["labor"] = {"werte": []}
    doks.append(dok(9, "Physiotherapie-Rechnung"))
    doks[-1]["auswertung"]["ziel"] = ["krankenkasse"]
    e = logik.person_frage_eintraege(doks, ["Anna", "Ben"], {"krankenkasse"}, labor_da=True)
    assert [x["id"] for x in e] == ["d1"]
    assert [o["wert"] for o in e[0]["felder"][0]["optionen"]] == ["", "Anna", "Ben"] and e[0]["dokument"] == "d1"
    # ohne die anderen Integrationen fragt der Assistent auch danach
    assert {x["id"] for x in logik.person_frage_eintraege(doks, ["Anna"])} == {"d1", "d8", "d9"}
    assert logik.person_frage_eintraege(doks, []) == []
    assert logik.person_frage_gruppe(e)["key"] == "person"


@pytest.mark.asyncio
async def test_fuer_wen_im_assistenten(hass, paperless, webdav):
    kern = await einrichten(hass, paperless, webdav)
    erg = await kern.async_hochladen(PDF, "Rechnung.pdf", von="Anna")
    await fertig(kern)
    aw = dict(AUSWERTUNG, art="Arztrechnung", fuer="")
    assert (await dienst(hass, "auswertung_speichern", id=erg["id"], auswertung=aw))["ok"]
    g = (await dienst(hass, "assistent_offen"))["gruppen"][0]
    assert g["key"] == "person" and [e["id"] for e in g["eintraege"]] == [erg["id"]]
    assert not (await dienst(hass, "assistent_entscheiden", gruppe="person", id=erg["id"], aktion="person", werte={}))["ok"]
    assert not (await dienst(hass, "assistent_entscheiden", gruppe="person", id=erg["id"], aktion="person",
                             werte={"person": "Fremder"}))["ok"]
    r = await dienst(hass, "assistent_entscheiden", gruppe="person", id=erg["id"], aktion="person", werte={"person": "Pia"})
    assert r["ok"] and r["text"] == "Für Pia."
    assert (await dienst(hass, "assistent_offen"))["gruppen"][0]["eintraege"] == []
    assert (await dienst(hass, "person", id=erg["id"], automatisch=True))["ok"]
    r = await dienst(hass, "assistent_entscheiden", gruppe="person", id=erg["id"], aktion="niemand")
    assert r["ok"] and (await dienst(hass, "assistent_offen"))["gruppen"][0]["eintraege"] == []


def test_fuer_wen_nicht_bei_kochrezept_und_packungsfoto():
    """Ab 1.118.1: Ein Kochrezept ist kein Gesundheits-Dokument; nach Packungsfotos fragt peBs Medikamente."""
    def dok(i, art, **aus):
        return {"id": f"d{i}", "hochgeladen": "2026-12-20T10:00:00+01:00", "auswertung": {"art": art, "titel": "T", **aus}}

    doks = [dok(1, "Kochrezept"), dok(2, "Foto einer Medikamentenpackung"), dok(3, "Foto Medikament", packung={"name": "X"}),
            dok(4, "Rezept"), dok(5, "Backrezept")]
    assert [e["id"] for e in logik.person_frage_eintraege(doks, ["Anna"])] == ["d4"]


def test_fuer_wen_bleibt_bis_zur_antwort():
    """Ab 1.118.2: Es zählt das Hochladen, nicht das Datum auf dem Dokument; unbeantwortet verfällt nichts."""
    def dok(i, hochgeladen):
        return {"id": i, "hochgeladen": hochgeladen, "auswertung": {"art": "Arztrechnung", "titel": "T", "datum": "2000-05-01"}}

    doks = [dok("alt", "2026-10-02T23:00:00+02:00"), dok("stichtag", "2026-10-03T08:00:00+02:00"),
            dok("neu", "2027-01-01T20:00:00+01:00")]
    assert {e["id"] for e in logik.person_frage_eintraege(doks, ["Anna"])} == {"stichtag", "neu"}
    assert "03.10.2026" in logik.person_frage_gruppe([])["text"]
    doks[2]["fuer_hand"] = ""  # beantwortet: für niemand Bestimmtes
    assert [e["id"] for e in logik.person_frage_eintraege(doks, ["Anna"])] == ["stichtag"]
