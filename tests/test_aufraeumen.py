"""Paperless aufräumen lassen (ab 1.39.0): Knopf in peBs Paperless-Ordnung → Auftrag → Claude entscheidet →
die Integration trägt geprüft ein, Vorschläge, Rückgängig. Alle Daten frei erfunden."""

from datetime import date

import pytest

from conftest import dienst, einrichten, fertig
from custom_components.pebs_assistent import paperless_regeln as R

NAMEN = {"tags": {"Haus": 7, "Steuer": 8, "HA-Import": 9, "_neu": 10},
         "korrespondenten": {"Stadtwerke Musterstadt": 3, "Musterbank": 4},
         "dokumenttypen": {"Rechnung": 5, "Bescheid": 6}}
HEUTE = date(2026, 12, 7)


def _dok(nr, titel, **felder):
    return {"id": nr, "title": titel, "content": f"{titel}\nBriefkopf Musterstadt\nText", "tags": [],
            "correspondent": None, "document_type": None, "created": "2026-11-02", "page_count": 1, **felder}


# ---------------------------------------------------------------- reine Logik

def test_teile_und_texte():
    teile = R.teile_bilden("tags", list(range(1, 46)), [])
    assert [len(t["dokumente"]) for t in teile] == [20, 20, 5]
    assert R.auftrag_text(teile[0]) == "Tags vergeben – 20 Dokumente (Teil 1 von 3)"
    eins = R.teile_bilden("korrespondent", [5], [])
    assert R.auftrag_text(eins[0]) == "Korrespondenten zuordnen – 1 Dokument"
    gruppen = R.gruppen_sauber([[1, 2], [2, 3], [4], "x", [5, 6, 7]])
    assert gruppen == [[1, 2], [5, 6, 7]]  # 2 nur einmal, Einzelne fallen weg
    d = R.teile_bilden("doppel", [], gruppen)
    assert d[0]["dokumente"] == [1, 2, 5, 6, 7] and R.auftrag_text(d[0]) == "Mögliche Doppel prüfen – 2 Gruppen"
    assert "Tags vergeben:" in R.anleitung("tags") and "auftrag_speichern" in R.anleitung("doppel")
    assert R.ids_sauber("12, #13 13 x -4") == [12, 13]


def test_plan_pruefen_tags():
    roh = {"dokumente": {"1": {"tags": ["haus", "Gibtsnicht"]}, "2": {"tags": ["HA-Import"]},
                         "3": {"korrespondent": "Musterbank"}, "99": {"tags": ["Haus"]}}}
    plan, fehler = R.plan_pruefen(roh, "tags", [1, 2, 3], [], NAMEN, {9, 10}, HEUTE)
    text = " ".join(fehler)
    assert "„Gibtsnicht“ gibt es in Paperless nicht" in text and "HA-Import" in text and "99" in text
    assert "korrespondent gehört nicht zu diesem Auftrag" in text
    assert plan["dokumente"] == {"1": {"tags": [7], "tag_namen": ["Haus"]}}
    # neuer Tag als Vorschlag, so_lassen
    roh = {"dokumente": [{"paperless_id": 1, "tags": ["Haus", "Restaurant"]},
                         {"paperless_id": 2, "tags": "Restaurant"}],
           "neu": {"tags": [{"name": "Restaurant", "dokumente": [1, 77]}]},
           "so_lassen": [{"paperless_id": 3, "grund": "Eigenes Foto"}, {"paperless_id": 55}]}
    plan, fehler = R.plan_pruefen(roh, "tags", [1, 2, 3], [], NAMEN, {9, 10}, HEUTE)
    assert fehler == []
    assert plan["dokumente"] == {"1": {"tags": [7], "tag_namen": ["Haus"]}}
    assert plan["vorschlaege"] == [{"art": "tag", "name": "Restaurant", "dokumente": [1, 2]}]
    assert plan["so_lassen"] == [{"paperless_id": 3, "grund": "Eigenes Foto"}]
    assert R.plan_pruefen("kaputt", "tags", [1], [], NAMEN, set(), HEUTE)[1]
    assert R.plan_pruefen(None, "tags", [1], [], NAMEN, set(), HEUTE) == ({"dokumente": {}, "vorschlaege": [],
                                                                            "so_lassen": []}, [])


def test_plan_pruefen_korrespondent_titel_datum_posteingang():
    roh = {"dokumente": {"1": {"korrespondent": "stadtwerke musterstadt"}, "2": {"korrespondent": "Neuer Laden GmbH"},
                         "3": {"korrespondent": "Unbekannt AG"}},
           "neu": {"korrespondenten": ["Neuer Laden GmbH"]}}
    plan, fehler = R.plan_pruefen(roh, "korrespondent", [1, 2, 3], [], NAMEN, set(), HEUTE)
    assert plan["dokumente"]["1"] == {"korrespondent": 3, "korrespondent_name": "Stadtwerke Musterstadt"}
    assert plan["dokumente"]["2"] == {"korrespondent_neu": "Neuer Laden GmbH"}
    assert len(fehler) == 1 and "Unbekannt AG" in fehler[0] and "neu.korrespondenten" in fehler[0]
    roh = {"dokumente": {"1": {"titel": "Tankbeleg Musterstadt 2026"}, "2": {"titel": "x"}}}
    plan, fehler = R.plan_pruefen(roh, "titel", [1, 2], [], NAMEN, set(), HEUTE)
    assert plan["dokumente"]["1"]["titel"] == "Tankquittung Musterstadt 2026" and "zu kurz" in fehler[0]
    roh = {"dokumente": {"1": {"datum": "17.03.2024"}, "2": {"datum": "2031-01-01"}}}
    plan, fehler = R.plan_pruefen(roh, "datum", [1, 2], [], NAMEN, set(), HEUTE)
    assert plan["dokumente"] == {"1": {"datum": "2024-03-17"}} and "plausibles Datum" in fehler[0]
    roh = {"dokumente": {"1": {"korrespondent": "Musterbank", "dokumenttyp": "Rechnung", "tags": ["Steuer"],
                               "titel": "Musterbank – Kontoauszug 2026"}},
           "neu": {"dokumenttypen": [{"name": "Kontoauszug", "dokumente": [1]}]}}
    plan, fehler = R.plan_pruefen(roh, "posteingang", [1], [], NAMEN, set(), HEUTE)
    assert fehler == [] and plan["dokumente"]["1"]["dokumenttyp"] == 5 and plan["dokumente"]["1"]["tags"] == [8]
    assert plan["vorschlaege"] == [{"art": "dokumenttyp", "name": "Kontoauszug", "dokumente": [1]}]


def test_plan_pruefen_doppel():
    gruppen = [[1, 2], [3, 4, 5]]
    roh = {"doppel": [{"behalten": 1, "loeschen": [2], "grund": "gleicher Text"},
                      {"behalten": 3, "loeschen": [1]}, {"behalten": 4, "loeschen": [5, 4]}],
           "so_lassen": [3]}
    plan, fehler = R.plan_pruefen(roh, "doppel", [1, 2, 3, 4, 5], gruppen, NAMEN, set(), HEUTE)
    assert plan["vorschlaege"] == [{"art": "doppel", "behalten": 1, "loeschen": [2], "grund": "gleicher Text"},
                                   {"art": "doppel", "behalten": 4, "loeschen": [5], "grund": ""}]
    assert len(fehler) == 1 and "derselben Gruppe" in fehler[0]
    assert R.plan_pruefen({"doppel": [{"behalten": 1, "loeschen": [2]}]}, "tags", [1, 2], [], NAMEN, set(),
                          HEUTE)[1]


def test_aenderung_und_rueckgaengig():
    d = {"id": 1, "title": "IMG_0001", "tags": [8], "correspondent": None, "document_type": 6,
         "created": "2026-11-02"}
    a = {"tags": [7, 8], "tag_namen": ["Haus", "Steuer"], "korrespondent": 3, "korrespondent_name": "Stadtwerke "
         "Musterstadt", "dokumenttyp": 5, "titel": "Stadtwerke Musterstadt – Rechnung", "datum": "2026-10-30"}
    b = R.aenderung_berechnen(d, a)
    assert b["werte"] == {"tags": [8, 7], "correspondent": 3, "title": "Stadtwerke Musterstadt – Rechnung"}
    assert b["datum"] == "2026-10-30" and "hat schon einen anderen Dokumenttyp" in b["gruende"]
    assert R.aenderung_text(b["merken"]).startswith("Tags: Haus · Korrespondent: Stadtwerke Musterstadt")
    nachher = {**d, **b["werte"], "created": "2026-10-30"}
    z = R.rueckgaengig_berechnen(nachher, b["merken"])
    assert z["werte"] == {"tags": [8], "correspondent": None, "title": "IMG_0001"} and z["datum"] == "2026-11-02"
    # von Hand inzwischen geändert: bleibt
    z = R.rueckgaengig_berechnen({**nachher, "correspondent": 4, "title": "Eigener Titel"}, b["merken"])
    assert z["werte"] == {"tags": [8]} and len(z["gruende"]) == 2


def test_doppel_werte():
    behalten = {"id": 1, "tags": [7], "correspondent": None, "document_type": 5, "storage_path": None,
                "custom_fields": [{"field": 1, "value": "12,00"}]}
    weg = [{"id": 2, "tags": [8, 7], "correspondent": 3, "document_type": 6, "storage_path": 2,
            "custom_fields": [{"field": 1, "value": "99"}, {"field": 2, "value": "2026-12-01"}]}]
    assert R.doppel_werte(behalten, weg) == {"tags": [7, 8], "correspondent": 3, "storage_path": 2,
                                             "custom_fields": [{"field": 1, "value": "12,00"},
                                                               {"field": 2, "value": "2026-12-01"}]}


# ---------------------------------------------------------------- Ablauf in Home Assistant

NEU = dict(aktion="neu", herkunft="peBs Strom & Wasser", schluessel="pl-ordnung_ohne_tag",
           titel="Paperless aufräumen: Ohne Tag", kontext="Ohne Tag – Dokumente ganz ohne Tag.", wann="lauf",
           pfad="/pebs-assistent/paperless-ordnung")


@pytest.mark.asyncio
async def test_tags_vergeben_mit_vorschlag_und_rueckgaengig(hass, paperless, webdav):
    kern = await einrichten(hass, paperless, webdav)
    paperless.namen_daten["tags"].update({"HA-Import": 9, "_neu": 10, "Restaurant & Café": 11})  # ähnlich: fragen
    paperless.posteingang = {10}
    paperless.dokumente.update({501: _dok(501, "Stromrechnung November", correspondent=3),
                                502: _dok(502, "Restaurant Musterstadt Rechnung"),
                                503: _dok(503, "Stromrechnung Oktober", correspondent=3, tags=[7], document_type=5)})
    ereignisse = []
    hass.bus.async_listen("pebs_assistent_paperless_geaendert", ereignisse.append)

    for falsch, fehler in ((dict(NEU, was="quatsch", dokumente=[1]), "was:"), (dict(NEU, was="tags"), "Keine"),
                           (dict(NEU, was="tags", dokumente=[501], schluessel="!"), "Schlüssel")):
        antwort = await dienst(hass, "paperless_auftrag", **falsch)
        assert not antwort["ok"] and fehler in antwort["fehler"], antwort
    neu = await dienst(hass, "paperless_auftrag", **dict(NEU, was="tags", dokumente=[501, 502]))
    assert neu["ok"] and neu["teile"] == 1 and "nächsten geplanten Lauf" in neu["hinweis"]
    zweimal = await dienst(hass, "paperless_auftrag", **dict(NEU, was="tags", dokumente=[501]))
    assert not zweimal["ok"] and "schon beauftragt" in zweimal["fehler"]
    kennung = neu["auftraege"][0]
    f = kern.daten["fragen"][neu["frage"]]
    assert f["auftraege"][0]["text"] == "Tags vergeben – 2 Dokumente"

    offen = await dienst(hass, "offene_auftraege")
    pk = offen["auftraege"][0]["dokument"]["paperless_auftrag"]
    assert pk["was"] == "tags" and [d["paperless_id"] for d in pk["dokumente"]] == [501, 502]
    assert pk["vorbilder"] == {"Stadtwerke Musterstadt": {"anzahl": 1, "tags": {"Haus": 1},
                                                          "dokumenttypen": {"Rechnung": 1}}}
    assert set(pk["sonder_tags"]) == {"HA-Import", "_neu"} and "Tags vergeben:" in pk["anleitung"]
    assert "Musterstadt" in pk["dokumente"][0]["text"]

    # erster Versuch mit unbekanntem Tag: zurück an Claude, nichts gespeichert
    falsch = await dienst(hass, "auftrag_speichern", auftrag=kennung, antwort="Tags vergeben.",
                          paperless={"dokumente": {"501": {"tags": ["Haus", "Gibtsnicht"]}}})
    assert not falsch["ok"] and "Gibtsnicht" in falsch["fehler"]
    assert f["auftraege"][0]["status"] == "laeuft"
    gut = await dienst(hass, "auftrag_speichern", auftrag=kennung, antwort="501 bekommt Haus, für 502 neuer Tag.",
                       paperless={"dokumente": {"501": {"tags": ["Haus"]}, "502": {"tags": ["Restaurant"]}},
                                  "neu": {"tags": [{"name": "Restaurant", "dokumente": [502]}]}})
    assert gut["ok"] and gut["paperless"]["eintragen"] == 1 and gut["paperless"]["vorschlaege"] == 1, gut
    await fertig(kern)
    a = f["auftraege"][0]
    assert a["status"] == "beantwortet" and a["paperless_stand"] == "fertig"
    assert paperless.dokumente[501]["tags"] == [7] and paperless.dokumente[502]["tags"] == []
    assert a["paperless_ergebnis"]["geaendert"][0]["text"] == "Tags: Haus"
    assert ereignisse[-1].data == {"herkunft": "peBs Strom & Wasser", "schluessel": "pl-ordnung_ohne_tag",
                                   "auftrag": kennung, "was": "tags", "anzahl": 1}
    sicht = kern.fragen_fuer("peBs Strom & Wasser")["fragen"][0]["auftraege"][0]
    assert sicht["paperless_plan"]["vorschlaege"][0]["name"] == "Restaurant"

    # Vorschlag übernehmen: Tag anlegen (ohne Automatik) und vergeben
    erg = await dienst(hass, "paperless_auftrag", aktion="uebernehmen", auftrag=kennung, vorschlag="0")
    assert erg["ok"] and "„Restaurant“ angelegt" in erg["text"], erg
    assert ("tags", "Restaurant", False) in paperless.angelegt
    neu_tag = paperless.namen_daten["tags"]["Restaurant"]
    assert paperless.dokumente[502]["tags"] == [neu_tag]
    assert not (await dienst(hass, "paperless_auftrag", aktion="uebernehmen", auftrag=kennung, vorschlag="0"))["ok"]

    # alles zurück
    zurueck = await dienst(hass, "paperless_auftrag", aktion="rueckgaengig", auftrag=kennung)
    assert zurueck["ok"] and zurueck["anzahl"] == 2, zurueck
    assert paperless.dokumente[501]["tags"] == [] and paperless.dokumente[502]["tags"] == []
    assert not (await dienst(hass, "paperless_auftrag", aktion="rueckgaengig", auftrag=kennung))["ok"]


@pytest.mark.asyncio
async def test_korrespondent_zweiter_versuch_und_schon_erledigt(hass, paperless, webdav):
    kern = await einrichten(hass, paperless, webdav)
    paperless.namen_daten["correspondents"]["Musterbank"] = 4
    paperless.dokumente.update({601: _dok(601, "Brief Musterbank"), 602: _dok(602, "Neuer Laden Rechnung"),
                                603: _dok(603, "Unklarer Zettel"), 604: _dok(604, "Hat schon", correspondent=4)})
    neu = await dienst(hass, "paperless_auftrag", **dict(NEU, was="korrespondent", schluessel="pl-ordnung_ohne_korr",
                                                          dokumente=[601, 602, 603, 604]))
    kennung = neu["auftraege"][0]
    offen = await dienst(hass, "offene_auftraege")
    pk = offen["auftraege"][0]["dokument"]["paperless_auftrag"]
    assert [d["paperless_id"] for d in pk["dokumente"]] == [601, 602, 603] and pk["schon_erledigt"] == [604]
    entscheidung = {"dokumente": {"601": {"korrespondent": "musterbank"}, "602": {"korrespondent": "Neuer Laden"},
                                  "603": {"korrespondent": "Erfunden AG"}},
                    "neu": {"korrespondenten": ["Neuer Laden"]},
                    "so_lassen": [{"paperless_id": 603, "grund": "Notizzettel ohne Absender"}]}
    eins = await dienst(hass, "auftrag_speichern", auftrag=kennung, antwort="Zugeordnet.", paperless=entscheidung)
    assert not eins["ok"] and "Erfunden AG" in eins["fehler"]
    zwei = await dienst(hass, "auftrag_speichern", auftrag=kennung, antwort="Zugeordnet.", paperless=entscheidung)
    assert zwei["ok"] and zwei["paperless"]["nicht_uebernommen"] and zwei["paperless"]["so_lassen"] == 1
    await fertig(kern)
    a = kern._auftrag_finden(kennung)[0]  # noqa: SLF001
    assert paperless.dokumente[601]["correspondent"] == 4
    neu_nr = paperless.namen_daten["correspondents"]["Neuer Laden"]
    assert paperless.dokumente[602]["correspondent"] == neu_nr and ("correspondents", "Neuer Laden", True) in \
        paperless.angelegt
    assert a["paperless_ergebnis"]["angelegt"] == ["Neuer Laden"] and paperless.dokumente[603]["correspondent"] is None

    # nochmal beauftragt, alles schon erledigt → wird ohne Claude beantwortet
    paperless.dokumente[603]["correspondent"] = 3
    nochmal = await dienst(hass, "paperless_auftrag", **dict(NEU, was="korrespondent",
                                                             schluessel="pl-ordnung_ohne_korr", dokumente=[601, 603]))
    offen = await dienst(hass, "offene_auftraege")
    assert offen["auftraege"] == [] and offen["anzahl_offen"] == 0
    b = kern._auftrag_finden(nochmal["auftraege"][0])[0]  # noqa: SLF001
    assert b["status"] == "beantwortet" and b["antwort"].startswith("Schon erledigt")


@pytest.mark.asyncio
async def test_doppel_pruefen_und_loeschen(hass, paperless, webdav):
    kern = await einrichten(hass, paperless, webdav)
    paperless.dokumente.update({
        701: _dok(701, "Arztbrief", tags=[8], page_count=2, md5="abc"),
        702: _dok(702, "Arztbrief", tags=[7], correspondent=3, md5="abc"),
        703: _dok(703, "Rechnung", archive_serial_number=17),
        704: _dok(704, "Rechnung")})
    paperless.dokumente[703]["content"] = paperless.dokumente[704]["content"] = "Ganz anderer Text"
    paperless.notiz_texte[702] = ["Bezahlt am 03.12."]
    neu = await dienst(hass, "paperless_auftrag", **dict(NEU, was="doppel", schluessel="pl-ordnung_doppelt",
                                                          gruppen=[[701, 702], [704, 703]]))
    kennung = neu["auftraege"][0]
    offen = await dienst(hass, "offene_auftraege")
    gruppen = offen["auftraege"][0]["dokument"]["paperless_auftrag"]["gruppen"]
    assert gruppen[0]["gleiche_datei"] and gruppen[0]["gleicher_text"] and gruppen[0]["aehnlichkeit"] == 1.0
    assert gruppen[1]["dokumente"][1]["archivnummer"] == 17
    gut = await dienst(hass, "auftrag_speichern", auftrag=kennung, antwort="Eine Gruppe ist doppelt.",
                       paperless={"doppel": [{"behalten": 701, "loeschen": [702], "grund": "gleiche Datei"},
                                             {"behalten": 704, "loeschen": [703]}]})
    assert gut["ok"] and gut["paperless"]["vorschlaege"] == 2
    await fertig(kern)
    assert 702 in paperless.dokumente  # gelöscht wird erst nach Zustimmung in der Karte
    erg = await dienst(hass, "paperless_auftrag", aktion="uebernehmen", auftrag=kennung, vorschlag="alle")
    assert erg["ok"] and "Archivnummer" in erg["text"], erg
    assert paperless.geloescht == [702] and 703 in paperless.dokumente
    behalten = paperless.dokumente[701]
    assert behalten["tags"] == [8, 7] and behalten["correspondent"] == 3
    assert (701, "(aus #702) Bezahlt am 03.12.") in paperless.notizen
    # Rückgängig holt die Kopie aus dem Papierkorb
    zurueck = await dienst(hass, "paperless_auftrag", aktion="rueckgaengig", auftrag=kennung)
    assert zurueck["ok"] and 702 in paperless.dokumente


@pytest.mark.asyncio
async def test_teilauftraege_und_sofort_start(hass, paperless, webdav):
    kern = await einrichten(hass, paperless, webdav)
    neu = await dienst(hass, "paperless_auftrag", **dict(NEU, was="tags", dokumente=list(range(800, 845)),
                                                          wann="sofort"))
    assert neu["ok"] and neu["teile"] == 3
    f = kern.daten["fragen"][neu["frage"]]
    assert [a["text"] for a in f["auftraege"]] == ["Tags vergeben – 20 Dokumente (Teil 1 von 3)",
                                                   "Tags vergeben – 20 Dokumente (Teil 2 von 3)",
                                                   "Tags vergeben – 5 Dokumente (Teil 3 von 3)"]
    assert all(a["status"] == "faellig" for a in f["auftraege"])


# ---------------------------------------------------------------- Von Hand zuordnen (ab 1.43.0)

def test_von_hand_texte():
    assert R.hand_wahl("#12") == (12, "") and R.hand_wahl(" # 7 ") == (7, "")
    assert R.hand_wahl("Musterbank") == (None, "Musterbank") and R.hand_wahl(None) == (None, "")
    assert R.hand_text("korrespondent", "Musterbank", 1) == "Von Hand: Korrespondent „Musterbank“ – 1 Dokument"
    assert R.hand_text("dokumenttyp", "Rechnung", 3) == "Von Hand: Dokumenttyp „Rechnung“ – 3 Dokumente"
    erg = {"geaendert": [{}, {}], "uebersprungen": [{"grund": "hat schon einen anderen Korrespondenten"}],
           "fehler": [], "angelegt": ["Neu GmbH"]}
    assert R.hand_meldung("Neu GmbH", erg) == ("2 Dokumente → „Neu GmbH“ (neu angelegt), 1 übersprungen (hat schon "
                                               "einen anderen Korrespondenten).")
    nichts = {"geaendert": [], "uebersprungen": [{"grund": "korrespondent ist schon gesetzt"}] * 2, "fehler": [{}]}
    assert R.hand_meldung("X", nichts) == ("Nichts geändert, 2 übersprungen (korrespondent ist schon gesetzt), "
                                           "1 mit Fehler.")


HAND = dict(aktion="zuordnen", herkunft="peBs Strom & Wasser", schluessel="pl-ordnung_ohne_korr",
            titel="Paperless aufräumen: Ohne Korrespondent", kontext="Ohne Korrespondent – Absender fehlt.",
            pfad="/pebs-assistent/paperless-ordnung")


@pytest.mark.asyncio
async def test_von_hand_zuordnen_neu_anlegen_und_rueckgaengig(hass, paperless, webdav):
    kern = await einrichten(hass, paperless, webdav)
    paperless.namen_daten["correspondents"]["Musterbank"] = 4
    paperless.dokumente.update({901: _dok(901, "Typenschild Foto"), 902: _dok(902, "Seriennummern Foto"),
                                903: _dok(903, "Hat schon", correspondent=3), 904: _dok(904, "Kontobrief")})
    ereignisse = []
    hass.bus.async_listen("pebs_assistent_paperless_geaendert", ereignisse.append)
    for falsch, text in ((dict(HAND, korrespondent="Musterbank"), "Keine Dokumente"),
                         (dict(HAND, dokumente=[901]), "fehlt"),
                         (dict(HAND, dokumente=[901], korrespondent="#999"), "nicht mehr"),
                         (dict(HAND, dokumente=[901], korrespondent="Musterbank", was="tags"), "was:"),
                         (dict(HAND, dokumente=[901], korrespondent="Musterbank", schluessel="!"), "Schlüssel")):
        antwort = await dienst(hass, "paperless_auftrag", **falsch)
        assert not antwort["ok"] and text in antwort["fehler"], antwort
    unbekannt = await dienst(hass, "paperless_auftrag", **dict(HAND, dokumente=[901],
                                                                korrespondent="Musterbank AG"))
    assert not unbekannt["ok"] and "anlegen: true" in unbekannt["fehler"] and unbekannt["aehnlich"] == ["Musterbank"]
    assert paperless.angelegt == [] and not kern.daten["fragen"]

    # vorhandener aus der Liste (Kennung): 901 bekommt ihn, 903 hat schon einen anderen – bleibt
    erg = await dienst(hass, "paperless_auftrag", **dict(HAND, dokumente=[901, 903], korrespondent="#4"))
    assert erg["ok"] and erg["anzahl"] == 1 and erg["geaendert"] == [901] and erg["name"] == "Musterbank", erg
    assert erg["uebersprungen"] == [{"paperless_id": 903, "grund": "hat schon einen anderen Korrespondenten"}]
    assert erg["text"] == "1 Dokument → „Musterbank“, 1 übersprungen (hat schon einen anderen Korrespondenten)."
    assert paperless.dokumente[901]["correspondent"] == 4 and paperless.dokumente[903]["correspondent"] == 3
    a = kern._auftrag_finden(erg["auftrag"])[0]  # noqa: SLF001
    assert a["hand"] and a["status"] == "beantwortet" and a["gelesen"] and a["paperless"]["was"] == "korrespondent"
    assert a["text"] == "Von Hand: Korrespondent „Musterbank“ – 2 Dokumente"
    assert a["paperless_ergebnis"]["geaendert"][0]["text"] == "Korrespondent: Musterbank"
    assert ereignisse[-1].data == {"herkunft": "peBs Strom & Wasser", "schluessel": "pl-ordnung_ohne_korr",
                                   "auftrag": erg["auftrag"], "was": "korrespondent", "anzahl": 1}
    offen = await dienst(hass, "offene_auftraege")
    assert offen["auftraege"] == [] and offen["anzahl_offen"] == 0  # nichts für Claude
    sicht = kern.fragen_fuer("peBs Strom & Wasser")["fragen"][0]
    assert sicht["schluessel"] == "pl-ordnung_ohne_korr" and sicht["auftraege"][0]["hand"]

    # neuer Name: angelegt mit Zuweisung „Automatisch“; anders geschrieben vorhanden: kein zweiter
    neu = await dienst(hass, "paperless_auftrag", **dict(HAND, dokumente=[902], korrespondent="Neuer Hersteller",
                                                          anlegen=True))
    assert neu["ok"] and neu["angelegt"] == ["Neuer Hersteller"] and "(neu angelegt)" in neu["text"], neu
    assert ("correspondents", "Neuer Hersteller", True) in paperless.angelegt
    assert paperless.dokumente[902]["correspondent"] == paperless.namen_daten["correspondents"]["Neuer Hersteller"]
    gleich = await dienst(hass, "paperless_auftrag", **dict(HAND, dokumente=[904], korrespondent="musterbank",
                                                             anlegen="true"))
    assert gleich["ok"] and gleich["angelegt"] == [] and gleich["name"] == "Musterbank"
    assert paperless.dokumente[904]["correspondent"] == 4 and len(paperless.angelegt) == 1

    # nur Übersprungenes: nicht ok, kein neuer Eintrag
    f = kern.daten["fragen"][erg["frage"]]
    vorher = len(f["auftraege"])
    nichts = await dienst(hass, "paperless_auftrag", **dict(HAND, dokumente=[903], korrespondent="#4"))
    assert not nichts["ok"] and nichts["fehler"].startswith("Nichts geändert, 1 übersprungen")
    assert len(f["auftraege"]) == vorher == 3 and "auftrag" not in nichts

    # Rückgängig nimmt nur die eigene Zuordnung zurück
    zurueck = await dienst(hass, "paperless_auftrag", aktion="rueckgaengig", auftrag=erg["auftrag"])
    assert zurueck["ok"] and zurueck["anzahl"] == 1, zurueck
    assert paperless.dokumente[901]["correspondent"] is None and paperless.dokumente[904]["correspondent"] == 4


# ---------------------------------------------------------------- Doppel, die der Assistent führt (ab 1.100.2)

async def _doppel_auftrag(hass, kern, paare):
    neu = await dienst(hass, "paperless_auftrag", **dict(NEU, was="doppel", schluessel="pl-ordnung_doppelt",
                                                          gruppen=[list(p) for p in paare]))
    kennung = neu["auftraege"][0]
    await dienst(hass, "offene_auftraege")
    gut = await dienst(hass, "auftrag_speichern", auftrag=kennung, antwort="Doppelt.",
                       paperless={"doppel": [{"behalten": a, "loeschen": [b]} for a, b in paare]})
    assert gut["ok"], gut
    await fertig(kern)
    return kennung, kern._auftrag_finden(kennung)[0]["paperless_plan"]["vorschlaege"]  # noqa: SLF001


def _eintrag(kennung, nr, **mehr):
    return {"id": kennung, "name": f"{kennung}.pdf", "von": "Pia", "hochgeladen": "2026-12-01T10:00:00+01:00",
            "status": "ausgewertet", "paperless_id": nr, "aufgaben": [], "schritte": {}, "auftraege": [],
            "auswertung": {"titel": "Beleg", "stand": "2026-12-01T10:05:00+01:00"}, **mehr}


@pytest.mark.asyncio
async def test_doppel_die_der_assistent_fuehrt(hass, paperless, webdav):
    kern = await einrichten(hass, paperless, webdav)
    paperless.dokumente.update({901: _dok(901, "Beleg"), 902: _dok(902, "Beleg", tags=[7])})
    pfad = "/home/Drive/Ablage/Beleg.pdf"
    kern.daten["dokumente"].update({"da": _eintrag("da", 901),
                                    "db": _eintrag("db", 902, drive_pfad=pfad, schritte={"drive": {"ok": True}})})
    kennung, vs = await _doppel_auftrag(hass, kern, [(901, 902)])
    # bis 1.100.1 als übernommen gezählt, obwohl nichts gelöscht wurde: beim Laden wieder offen
    vs[0].update(erledigt="2026-12-02T10:00:00+01:00", geloescht=[],
                 ergebnis="#902 führt der peBs Assistent – nicht gelöscht")
    kern.aufraeumen.fehlgeschlagene_oeffnen()
    assert "erledigt" not in vs[0] and "ergebnis" not in vs[0]

    erg = await dienst(hass, "paperless_auftrag", aktion="uebernehmen", auftrag=kennung, vorschlag="0")
    assert erg["ok"] and erg["anzahl"] == 1 and "Synology Drive bleibt" in erg["text"], erg
    assert 902 not in paperless.dokumente and paperless.dokumente[901]["tags"] == [7]
    assert "db" not in kern.daten["dokumente"] and "da" in kern.daten["dokumente"]
    assert vs[0]["erledigt"] and vs[0]["geloescht"] == [902]

    zurueck = await dienst(hass, "paperless_auftrag", aktion="rueckgaengig", auftrag=kennung)
    assert zurueck["ok"] and 902 in paperless.dokumente
    assert kern.daten["dokumente"]["db"]["drive_pfad"] == pfad and not kern.daten["doppel_entfernt"]


@pytest.mark.asyncio
async def test_doppel_bleibt_offen(hass, paperless, webdav):
    kern = await einrichten(hass, paperless, webdav)
    paperless.dokumente.update({n: _dok(n, "Beleg") for n in (911, 912, 913, 914)})
    kern.daten["dokumente"].update({
        "da": _eintrag("da", 911),
        "db": _eintrag("db", 912, aufgaben=[{"id": "a1", "text": "Anrufen", "erledigt": None}]),
        "dd": _eintrag("dd", 914, auswertung=None)})
    kennung, vs = await _doppel_auftrag(hass, kern, [(911, 912), (913, 914)])
    erg = await dienst(hass, "paperless_auftrag", aktion="uebernehmen", auftrag=kennung, vorschlag="alle")
    assert not erg["ok"] and "offene Aufgaben" in erg["fehler"] and "noch verarbeitet" in erg["fehler"], erg
    assert not paperless.geloescht and all(v["fehler"] and not v.get("erledigt") for v in vs)
    # Aufgabe abgehakt: derselbe Knopf klappt
    kern.daten["dokumente"]["db"]["aufgaben"][0]["erledigt"] = "2026-12-02T10:00:00+01:00"
    erg = await dienst(hass, "paperless_auftrag", aktion="uebernehmen", auftrag=kennung, vorschlag="0")
    assert erg["ok"] and vs[0]["erledigt"] and "fehler" not in vs[0] and paperless.geloescht == [912]


@pytest.mark.asyncio
async def test_neuer_tag_wird_von_selbst_angelegt(hass, paperless, webdav):
    """Ab 1.104.0: Bon mit Bier und Lotto – „Lotto“ gibt es noch nicht und nichts Ähnliches: anlegen und setzen."""
    kern = await einrichten(hass, paperless, webdav)
    paperless.dokumente[701] = _dok(701, "Kassenbon Tankstelle Musterstadt", correspondent=3, document_type=5)
    neu = await dienst(hass, "paperless_auftrag", **dict(NEU, was="posteingang", dokumente=[701]))
    kennung = neu["auftraege"][0]
    offen = await dienst(hass, "offene_auftraege")
    regeln = offen["auftraege"][0]["dokument"]["paperless_auftrag"]["anleitung"]
    assert "sofort angelegt" in regeln and "zu jedem Dokument einen Satz" in regeln
    gut = await dienst(hass, "auftrag_speichern", auftrag=kennung, antwort="Bier und Lotto.",
                       paperless={"dokumente": {"701": {"tags": ["Haus"]}},
                                  "neu": {"tags": [{"name": "Lotto", "dokumente": [701]}]}})
    assert gut["ok"], gut
    await fertig(kern)
    lotto = paperless.namen_daten["tags"]["Lotto"]
    assert paperless.dokumente[701]["tags"] == [7, lotto] and ("tags", "Lotto", False) in paperless.angelegt
    a = kern.daten["fragen"][neu["frage"]]["auftraege"][0]
    assert a["paperless_ergebnis"]["angelegt"] == ["Lotto"]
    v = a["paperless_plan"]["vorschlaege"][0]
    assert v["erledigt"] and v["von_selbst"] and "von selbst angelegt" in v["ergebnis"]
    zurueck = await dienst(hass, "paperless_auftrag", aktion="rueckgaengig", auftrag=kennung)
    assert zurueck["ok"] and paperless.dokumente[701]["tags"] == []


@pytest.mark.asyncio
async def test_doppel_eintrag_zieht_um_und_wahl(hass, paperless, webdav):
    """Ab 1.120.0: Kopie im Assistenten, behaltenes Dokument nur in Paperless – der Eintrag zieht mit Aufgaben um.
    „Dieses behalten“ darf auch das andere wählen; Rückgängig öffnet nur dieses Doppel wieder."""
    kern = await einrichten(hass, paperless, webdav)
    paperless.dokumente.update({n: _dok(n, "Beleg") for n in (921, 922, 923, 924)})
    offen = [{"id": "a1", "text": "Anrufen", "erledigt": None}]
    kern.daten["dokumente"].update({"db": _eintrag("db", 922, aufgaben=offen)})
    kennung, vs = await _doppel_auftrag(hass, kern, [(921, 922), (923, 924)])
    erg = await dienst(hass, "paperless_auftrag", aktion="uebernehmen", auftrag=kennung, vorschlag="0")
    assert erg["ok"] and paperless.geloescht == [922], erg
    assert kern.daten["dokumente"]["db"]["paperless_id"] == 921 and not kern.daten["doppel_entfernt"]
    zurueck = await dienst(hass, "paperless_auftrag", aktion="rueckgaengig", auftrag=kennung, vorschlag="0")
    assert zurueck["ok"] and 922 in paperless.dokumente and kern.daten["dokumente"]["db"]["paperless_id"] == 922
    assert not vs[0].get("erledigt") and "geloescht" not in vs[0]
    # das andere behalten
    falsch = await dienst(hass, "paperless_auftrag", aktion="uebernehmen", auftrag=kennung, vorschlag="1", behalten="921")
    assert not falsch["ok"]
    erg = await dienst(hass, "paperless_auftrag", aktion="uebernehmen", auftrag=kennung, vorschlag="1", behalten="924")
    assert erg["ok"] and 923 not in paperless.dokumente and vs[1]["behalten"] == 924
    await dienst(hass, "paperless_auftrag", aktion="rueckgaengig", auftrag=kennung, vorschlag="1")
    assert vs[1]["behalten"] == 923 and vs[1]["loeschen"] == [924] and 923 in paperless.dokumente


@pytest.mark.asyncio
async def test_doppel_ohne_vorschlag(hass, paperless, webdav):
    await einrichten(hass, paperless, webdav)
    paperless.dokumente.update({n: _dok(n, "Beleg") for n in (931, 932)})
    werte = dict(NEU, aktion="doppel", was="doppel", schluessel="pl-ordnung_doppelt", gruppen=[[931, 932]])
    assert not (await dienst(hass, "paperless_auftrag", **werte, behalten="77"))["ok"]
    erg = await dienst(hass, "paperless_auftrag", **werte, behalten="932")
    assert erg["ok"] and 931 not in paperless.dokumente, erg
    zurueck = await dienst(hass, "paperless_auftrag", aktion="rueckgaengig", auftrag=erg["auftrag"])
    assert zurueck["ok"] and 931 in paperless.dokumente
