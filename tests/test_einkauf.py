"""peBs Einkäufe (ab 1.51.0): Feld „einkauf“ eines Kassenbons, Dienst einkauf_belege, Kassenzettel lesen lassen und
ältere aus Paperless nachholen. Alle Läden, Produkte und Beträge frei erfunden (Musterstadt)."""

from datetime import date

import pytest

from conftest import AUSWERTUNG, dienst, einrichten, fertig
from custom_components.pebs_assistent import logik

HEUTE = date(2026, 12, 17)
PDF = b"%PDF-1.4\n% Testdokument\n"
EINKAUF = {
    "haendler": "Muster Markt", "filiale": "Musterstadt", "datum": "2026-12-16", "uhrzeit": "18:05", "summe": 6.73,
    "zahlung": [{"art": "karte", "betrag": "6,73"}],
    "positionen": [{"text": "H-MILCH 3,5%", "name": "Muster H-Milch 3,5 %", "sorte": "H-Milch 3,5 %", "menge": 2,
                    "inhalt": 1, "inhalt_einheit": "l", "preis": 1.98, "kategorie": "milch"},
                   {"text": "BANANE", "menge": "0,532", "einheit": "kg", "preis": "1,05", "kategorie": "obst_gemuese"},
                   {"text": "PFAND", "preis": 1.5, "typ": "pfand"},
                   {"text": "SHAMPOO", "preis": 2.45, "konto": "Drogerie/Haarshampoo", "fuer": "Pia"},
                   {"text": "COUPON", "preis": "-0,25", "typ": "rabatt"},
                   {"text": "", "preis": None}],
    "sicherheit": "hoch",
}
BON = dict(AUSWERTUNG, art="Kassenbon", titel="Kassenbon Muster Markt 16.12.2026", aufgaben=[],
           handlung={"stufe": "nein", "text": "Nur ein Einkaufsbeleg."}, zahlung=None, einkauf=EINKAUF,
           paperless=dict(AUSWERTUNG["paperless"], dokumenttyp="Kassenzettel"))


def _kategorien_anmelden(hass):
    async def kategorien(_call):
        return {"ok": True, "kategorien": [{"id": "milch", "name": "Milch, Käse & Eier", "beispiele": "Milch",
                                            "konto": "Lebensmittel/Milch, Käse & Eier"}],
                "konto": ["Drogerie/Haarshampoo"]}

    hass.services.async_register("pebs_einkaeufe", "kategorien", kategorien)


def test_einkauf_regeln_mengen_und_keine_erfundenen_zeilen():
    """Ab 1.53.1: Mengenzeilen („0,99 x 3“) sind eine Position mit der Zeilensumme; fehlt Geld zur Summe, erfindet Claude
    keine Zeile („nicht lesbar“), sondern lässt die Differenz stehen – peBs Einkäufe lässt dann mit Bildern neu lesen."""
    regel = logik.EINKAUF_ANLEITUNG
    assert "„0,99 x 3“" in regel and "menge 3 und preis 2.97" in regel
    assert "Erfinde nie eine Position, damit die Summe stimmt" in regel and "lass die Differenz stehen" in regel


def test_einkauf_pruefen():
    e, h, p = logik.einkauf_pruefen(EINKAUF, HEUTE)
    assert not h and p == {"positionen": 6.73, "summe": 6.73, "differenz": 0.0, "stimmt": True}
    assert len(e["positionen"]) == 5  # die Zeile ohne Text fällt weg
    banane = e["positionen"][1]
    assert banane["menge"] == 0.532 and banane["preis"] == 1.05 and banane["einheit"] == "kg"
    assert e["positionen"][4]["preis"] == -0.25 and e["zahlung"] == [{"art": "karte", "betrag": 6.73}]
    # Nummern werden maskiert, die Summe wird geprüft
    roh = dict(EINKAUF, positionen=[{"text": "KARTE 1234567890123456", "preis": 6.0}])
    e, h, p = logik.einkauf_pruefen(roh, HEUTE)
    assert "1234567890123456" not in e["positionen"][0]["text"] and not p["stimmt"] and p["differenz"] == 0.73
    assert logik.einkauf_pruefen(None, HEUTE) == (None, [], {})
    assert logik.einkauf_pruefen({"positionen": []}, HEUTE)[0] is None


@pytest.mark.asyncio
async def test_kassenbon_auswerten_und_belege(hass, paperless, webdav):
    kern = await einrichten(hass, paperless, webdav)
    erg = await kern.async_hochladen(PDF, "Bon.pdf", von="Pia")
    await fertig(kern)
    offen = await dienst(hass, "offene_dokumente")
    assert "einkauf_anleitung" not in offen  # ohne peBs Einkäufe kein Kassenbon-Auslesen
    _kategorien_anmelden(hass)
    offen = await dienst(hass, "offene_dokumente")
    assert offen["einkauf_kategorien"][0]["id"] == "milch" and offen["einkauf_konto"] == ["Drogerie/Haarshampoo"]
    assert "Kassenzettel" in offen["einkauf_anleitung"]
    # Summe stimmt nicht: einmal zurück an Claude, beim zweiten Mal übernommen
    falsch = dict(BON, einkauf=dict(EINKAUF, summe=7.73))
    antwort = await dienst(hass, "auswertung_speichern", id=erg["id"], auswertung=falsch)
    assert not antwort["ok"] and "Differenz" in antwort["fehler"]
    antwort = await dienst(hass, "auswertung_speichern", id=erg["id"], auswertung=falsch)
    assert antwort["ok"] and any("Summe stimmt nicht" in h for h in antwort["hinweise"])
    antwort = await dienst(hass, "auswertung_speichern", id=erg["id"], auswertung=BON)
    assert antwort["ok"], antwort
    belege = await dienst(hass, "einkauf_belege")
    assert belege["ok"] and belege["anzahl"] == 1
    b = belege["dokumente"][0]
    assert b["id"] == erg["id"] and b["einkauf"]["haendler"] == "Muster Markt" and b["person"] == "Pia"
    assert len(b["einkauf"]["positionen"]) == 5 and b["stand"]
    # ohne Feld zahlung bleibt ein Kassenbon ein Beleg (vor Ort bezahlt) – nichts zu überweisen
    r = logik.rechnung_aus_dokument(dict(kern.daten["dokumente"][erg["id"]], aufgaben=[]))
    assert r is None or r["art"] == "beleg"


@pytest.mark.asyncio
async def test_kassenzettel_lesen_und_nachholen(hass, paperless, webdav):
    kern = await einrichten(hass, paperless, webdav)
    _kategorien_anmelden(hass)
    paperless.namen_daten["document_types"]["Kassenzettel"] = 9
    for nr in (301, 302, 303):
        paperless.dokumente[nr] = {"id": nr, "title": f"Bon {nr}", "content": "MUSTER MARKT\nMILCH 1,98",
                                   "document_type": 9, "created": "2026-11-30", "page_count": 1}
    paperless.dokumente[304] = {"id": 304, "title": "Rechnung", "content": "x", "document_type": 5}
    ereignisse = []
    hass.bus.async_listen("pebs_assistent_werte_gelesen", lambda e: ereignisse.append(e.data))
    erg = await dienst(hass, "einkauf_nachholen", herkunft="pebs_einkaeufe", bekannte=[302], max=5)
    assert erg["ok"] and erg["gefunden"] == 3 and erg["neu"] == [301, 303] and erg["rest"] == 0
    assert (await dienst(hass, "einkauf_nachholen", herkunft="pebs_einkaeufe", bekannte=[302]))["neu"] == []
    assert kern.zaehler()["rueckfragen"] == 0  # stehen nicht unter „Rückfragen an Claude“
    offen = await dienst(hass, "offene_auftraege")
    wl = offen["auftraege"][0]["dokument"]["werte_lesen"]
    assert wl["anleitung"] == logik.EINKAUF_LESEN_ANLEITUNG and "felder" not in wl
    assert wl["einkauf_kategorien"][0]["id"] == "milch" and "Pia" in wl["haushalt"]
    kennung = offen["auftraege"][0]["auftrag"]
    falsch = await dienst(hass, "auftrag_speichern", auftrag=kennung, antwort="Gelesen.",
                          einkauf=dict(EINKAUF, summe=9.99))
    assert not falsch["ok"] and "einkauf" in falsch["fehler"]
    # versehentlich unter werte – wird trotzdem genommen
    gut = await dienst(hass, "auftrag_speichern", auftrag=kennung, antwort="Muster Markt, 5 Positionen, Summe stimmt.",
                       werte=EINKAUF)
    assert gut["ok"] and gut["positionen"] == 5, gut
    assert ereignisse and ereignisse[-1]["herkunft"] == "pebs_einkaeufe" and ereignisse[-1]["anzahl"] == 5
    stand = await dienst(hass, "werte_lesen", aktion="stand", herkunft="pebs_einkaeufe")
    e = next(x for x in stand["eintraege"] if x["auftrag"] == kennung)
    assert e["art"] == "einkauf" and e["einkauf"]["haendler"] == "Muster Markt" and e["einkauf_pruefung"]["stimmt"]
    # ein Bon neu lesen lassen (Summe stimmte nicht): ohne felder, mit art einkauf
    neu = await dienst(hass, "werte_lesen", aktion="neu", art="einkauf", herkunft="pebs_einkaeufe", schluessel="d1",
                       paperless_id=302, titel="Kassenzettel", hinweis="Summe stimmt nicht.")
    assert neu["ok"]
    assert not (await dienst(hass, "werte_lesen", aktion="neu", art="bild", herkunft="x", schluessel="d2",
                             paperless_id=302))["ok"]
    # liegt der Kassenzettel auch als Dokument im Assistenten, nennt der Stand dessen Kennung (ab 1.51.1)
    stand = await dienst(hass, "werte_lesen", aktion="stand", herkunft="pebs_einkaeufe")
    assert all(x["dok"] == "" for x in stand["eintraege"])
    erg = await kern.async_hochladen(PDF, "Bon.pdf", von="Pia")
    await fertig(kern)
    pid = kern.daten["dokumente"][erg["id"]]["paperless_id"]
    assert isinstance(pid, int)
    assert (await dienst(hass, "werte_lesen", aktion="neu", art="einkauf", herkunft="pebs_einkaeufe",
                         schluessel=f"p{pid}", paperless_id=pid, titel="Kassenzettel"))["ok"]
    stand = await dienst(hass, "werte_lesen", aktion="stand", herkunft="pebs_einkaeufe")
    assert next(x for x in stand["eintraege"] if x["schluessel"] == f"p{pid}")["dok"] == erg["id"]


def test_jede_zeile_bleibt_an_ihrem_platz():
    """Ab 1.109.0 (Wunsch des Nutzers vom 29.12.2026): Jede Zeile des Belegs ist eine Position an ihrer Stelle – auch
    wenn nur der Text oder nur der Preis zu lesen war. Text und Preis verschiedener Zeilen kommen nie zusammen."""
    roh = {"haendler": "Muster Markt", "datum": "2026-06-01", "summe": 20,
           "positionen": [{"text": "NT SPIEL SET"}, {"preis": "10,00"}, {"text": "MUSTER KETCHUP", "preis": 5.19},
                          {"text": "", "preis": None}, "x"]}
    e, _h, p = logik.einkauf_pruefen(roh, date(2026, 12, 29))
    assert [(x["text"], x["preis"], x.get("preis_fehlt", False)) for x in e["positionen"]] == [
        ("NT SPIEL SET", 0.0, True), ("(nicht lesbar)", 10.0, False), ("MUSTER KETCHUP", 5.19, False)]
    assert not p["stimmt"] and p["differenz"] == 4.81
    regel = logik.EINKAUF_ANLEITUNG
    assert "aus derselben Zeile" in regel and "preis weglassen" in regel.replace("\n", " ") and "Dateiname" in regel
