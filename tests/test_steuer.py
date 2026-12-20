"""Steuerliste (ab 1.66.0): Feld „steuer“ prüfen, Steuerjahr, Aufgaben „… vormerken“, Jahre mit fehlenden
Bescheinigungen, Paperless (Tag „Steuer“, Feld „Steuerjahr“), Dienste, Rückfragen. Alle Beispieldaten sind erfunden."""

from datetime import date, datetime, timedelta

import pytest

import ha_attrappe
from conftest import AUSWERTUNG, dienst, einrichten, fertig
from custom_components.pebs_assistent import steuer_logik as SL

HEUTE = date(2026, 12, 7)
PDF = b"%PDF-1.4\n% Steuertest\n"

UNFALL = {**AUSWERTUNG, "art": "Beitragsrechnung", "titel": "Muster Versicherung Unfallversicherung 2026/27",
          "absender": "Muster Versicherung", "datum": "2026-03-01",
          "aufgaben": [{"text": "Beitrag 100,01 € für die Steuererklärung 2026 vormerken", "stufe": "sollte"}],
          "handlung": {"stufe": "sollte", "text": "Wird abgebucht."},
          "eckdaten": [{"name": "Beitrag", "wert": "100,01 €"}],
          "zahlung": {"betrag": 100.01, "empfaenger": "Muster Versicherung", "faellig": "2026-04-01",
                      "art": "lastschrift"},
          "steuer": {"relevant": True, "jahr": 2026, "art": "beleg", "posten": [
              {"bereich": "werbungskosten", "betrag": 50.01, "hinweis": "50 % beruflicher Anteil", "anteil": 50},
              {"bereich": "vorsorge", "betrag": 50.00, "hinweis": "50 % privat", "anteil": 50}]}}


async def hochladen(kern, name):
    erg = await kern.async_hochladen(PDF + name.encode(), name, von="Peter")
    await fertig(kern)
    return erg["id"]


async def ausgewertet(hass, kern, auswertung, name="Beleg.pdf"):
    kennung = await hochladen(kern, name)
    antwort = await dienst(hass, "auswertung_speichern", id=kennung, auswertung=auswertung)
    assert antwort["ok"], antwort
    await fertig(kern)
    return kern.daten["dokumente"][kennung], antwort


# ---------------------------------------------------------------- reine Logik


def test_steuer_pruefen_formen():
    assert SL.steuer_pruefen(None, HEUTE) == (None, [])
    assert SL.steuer_pruefen({"relevant": False}, HEUTE)[0] == {"relevant": False}
    assert SL.steuer_pruefen(False, HEUTE)[0] == {"relevant": False}
    s, h = SL.steuer_pruefen({"bereich": "Haushaltsnahe Dienstleistungen", "betrag": "240,00 €"}, HEUTE)
    assert s == {"relevant": True, "art": "beleg", "posten": [{"bereich": "handwerker", "betrag": 240.0}]} and not h
    s, _h = SL.steuer_pruefen({"relevant": "true", "jahr": "2026", "jaehrlich": True, "art": "Bescheinigung",
                               "posten": [{"bereich": "Einkünfte"}], "hinweis": "Werte in Anlage N"}, HEUTE)
    assert s["art"] == "bescheinigung" and s["jahr"] == 2026 and s["jaehrlich"] and s["posten"] == [
        {"bereich": "einkuenfte"}]
    s, _h = SL.steuer_pruefen({"relevant": True, "posten": [{"bereich": "krankheit", "betrag": -12.5}]}, HEUTE)
    assert s["posten"][0]["betrag"] == -12.5  # Erstattung
    s, h = SL.steuer_pruefen({"relevant": True, "art": "quittung", "jahr": 1990,
                              "posten": [{"bereich": "irgendwas", "betrag": "viel"}] * 5}, HEUTE)
    assert s["art"] == "beleg" and "jahr" not in s and len(s["posten"]) == SL.MAX_POSTEN
    assert all(p == {"bereich": "sonstiges"} for p in s["posten"])
    assert any("Höchstzahl" in x for x in h) and any("unbekannt" in x for x in h) and any("Jahr" in x for x in h)
    s, h = SL.steuer_pruefen({"relevant": True}, HEUTE)
    assert s["posten"] == [{"bereich": "sonstiges"}] and h
    assert SL.steuer_pruefen("ja", HEUTE)[0] is None


def test_vormerk_aufgaben_erkennen():
    rein = "Beitrag 100,01 € für die Steuererklärung 2026 vormerken"
    mehr = "Zahnreinigung (80,00 €) bei der Krankenkasse einreichen bzw. als Krankheitskosten für die Steuer vormerken"
    abgleich = "Lohnsteuerbescheinigung 2025 für die Steuererklärung 2025 vormerken und Werte abgleichen"
    assert SL.nur_vormerken(rein) and not SL.nur_vormerken(mehr) and not SL.nur_vormerken(abgleich)
    assert not SL.vormerk_aufgabe("123,45 € an Stadtwerke Musterstadt überweisen")
    assert SL.aus_aufgabe(rein, HEUTE) == {
        "relevant": True, "art": "beleg", "posten": [{"bereich": "vorsorge", "betrag": 100.01}], "jahr": 2026,
        "hinweis": f"Aus der Aufgabe „{rein}“ übernommen – bitte prüfen."}
    assert SL.aus_aufgabe(mehr, HEUTE)["posten"] == [{"bereich": "krankheit", "betrag": 80.0}]
    lst = SL.aus_aufgabe(abgleich, HEUTE)
    assert lst["art"] == "bescheinigung" and lst["jahr"] == 2025 and lst["jaehrlich"] and "betrag" not in lst[
        "posten"][0]
    monat = SL.aus_aufgabe("Beitragsrechnung Unfallversicherung (10,00 €/Monat) für die Steuererklärung vormerken",
                           HEUTE)
    assert monat["posten"][0]["betrag"] == 120.0 and "12 ×" in monat["posten"][0]["hinweis"]


def test_steuerjahr_nach_zahlung_und_zehn_tage_regel():
    s = {"relevant": True, "art": "beleg", "jahr": 2026, "posten": [{"bereich": "vorsorge", "betrag": 10}]}
    assert SL.steuerjahr(s, "auswertung", bezahlt="2026-04-01")[:2] == (2026, "zahlung")
    assert SL.steuerjahr(s, "auswertung", bezahlt="2027-01-04")[:2] == (2026, "zehn_tage")  # Beitrag am Jahreswechsel
    assert SL.steuerjahr(s, "auswertung", bezahlt="2027-01-20")[:2] == (2027, "zahlung")
    krank = {**s, "posten": [{"bereich": "krankheit", "betrag": 10}]}
    assert SL.steuerjahr(krank, "auswertung", bezahlt="2027-01-04")[:2] == (2027, "zahlung")  # kein Beitrag
    assert SL.steuerjahr({**s, "jahr": 2025}, "hand", bezahlt="2026-04-01")[:2] == (2025, "hand")
    beschein = {"relevant": True, "art": "bescheinigung", "jahr": 2025, "posten": [{"bereich": "einkuenfte"}]}
    assert SL.steuerjahr(beschein, "auswertung", bezahlt="2026-02-01")[:2] == (2025, "claude")
    ohne = {"relevant": True, "art": "beleg", "posten": [{"bereich": "spenden"}]}
    assert SL.steuerjahr(ohne, "auswertung", faellig="2026-12-30", datum="2026-11-01")[:2] == (2026, "datum")
    assert SL.steuerjahr(ohne, "auswertung") == (None, "", "")


def test_jahre_summen_und_fehlende_bescheinigungen():
    def e(kennung, jahr, posten, art="beleg", jaehrlich=False, absender="", titel=""):
        s = {"relevant": True, "art": art, "jahr": jahr, "posten": posten, **({"jaehrlich": True} if jaehrlich
                                                                                else {})}
        return SL.eintrag_bauen(s, "auswertung", kennung=kennung, titel=titel, absender=absender)

    liste = [
        e("d1", 2025, [{"bereich": "einkuenfte"}], "bescheinigung", True, "Muster GmbH", "Lohnsteuerbescheinigung 2025"),
        e("d2", 2025, [{"bereich": "einkuenfte"}], "bescheinigung", True, "Musterbank", "Jahressteuerbescheinigung 2025"),
        e("d3", 2026, [{"bereich": "werbungskosten", "betrag": 50.01}, {"bereich": "vorsorge", "betrag": 50.0}]),
        e("d4", 2026, [{"bereich": "krankheit", "betrag": 30.0}]),
        e("d5", 2026, [{"bereich": "krankheit", "betrag": 12.5}]),
        e("d6", 2026, [{"bereich": "einkuenfte"}], "bescheinigung", True, "Musterbank", "Jahressteuerbescheinigung 2026"),
        {**e("d7", 2026, [{"bereich": "spenden", "betrag": 99.0}]), "relevant": False},
    ]
    jahre = SL.jahre(liste, HEUTE)
    assert [j["jahr"] for j in jahre] == [2026, 2025]
    j26 = jahre[0]
    assert j26["anzahl"] == 4
    assert [(b["bereich"], b["summe"], b["anzahl"]) for b in j26["bereiche"]] == [
        ("einkuenfte", 0, 1), ("werbungskosten", 50.01, 1), ("vorsorge", 50.0, 1), ("krankheit", 42.5, 2)]
    assert j26["bereiche"][0]["ohne_betrag"] == 1
    assert [f["titel"] for f in j26["fehlend"]] == ["Lohnsteuerbescheinigung 2025"]  # die der Bank ist schon da
    kurz = SL.uebersicht(jahre)
    assert kurz[0]["bereiche"]["Krankheitskosten"] == {"summe": 42.5, "anzahl": 2}
    assert kurz[0]["fehlende_bescheinigungen"] == ["Lohnsteuerbescheinigung 2025 (Muster GmbH)"]
    # nur Bescheinigungen fürs Vorjahr: das laufende Jahr steht trotzdem da und zeigt, was fehlt
    nur = SL.jahre(liste[:1], HEUTE)
    assert [j["jahr"] for j in nur] == [2026, 2025] and nur[0]["fehlend"][0]["vorjahr_id"] == "d1"


def test_behalten_bis_die_erklaerung_durch_ist():
    dok = {"auswertung": {"datum": "2024-05-01", "steuer": {"relevant": True, "jahr": 2024, "posten": []}}}
    assert SL.behalten(dok, HEUTE)  # 2024 ≥ 2026 − 2
    assert not SL.behalten(dok, date(2027, 1, 2))
    assert not SL.behalten({"auswertung": {"steuer": {"relevant": False}}}, HEUTE)
    alt = {"auswertung": {"datum": "2026-02-01"}, "aufgaben": [
        {"text": "Spende 20,00 € für die Steuererklärung vormerken", "erledigt": "2026-02-02"}]}
    assert SL.behalten(alt, HEUTE)  # auch abgeleitet aus einer (abgehakten) Aufgabe


# ---------------------------------------------------------------- mit Home Assistant


@pytest.mark.asyncio
async def test_auswertung_mit_steuer_schliesst_vormerken_und_traegt_in_paperless_ein(hass, paperless, webdav):
    kern = await einrichten(hass, paperless, webdav)
    d, antwort = await ausgewertet(hass, kern, UNFALL)
    assert d["auswertung"]["steuer"]["posten"][0] == {"bereich": "werbungskosten", "betrag": 50.01, "anteil": 50,
                                                      "hinweis": "50 % beruflicher Anteil"}
    assert d["auswertung"]["steuer_von"] == "auswertung" and "steuer fehlt" not in " ".join(antwort["hinweise"])
    a = d["aufgaben"][0]
    assert a["status"] == "hat_sich_erledigt" and a["erledigt"] and a["mit_steuer"] and "Steuerliste" in a["notiz"]
    # Paperless: Tag „Steuer“ (Kennung 8) und das neu angelegte Feld „Steuerjahr“ mit dem Jahr
    feld = paperless.felder_daten["Steuerjahr"]
    assert feld["data_type"] == "integer" and ("custom_fields", "Steuerjahr", False) in paperless.angelegt
    pl = paperless.dokumente[d["paperless_id"]]
    assert 8 in pl["tags"] and pl["custom_fields"] == [{"field": feld["id"], "value": 2026}]
    assert d["steuer_paperless"]["tag"] and d["steuer_paperless"]["jahr"] == 2026 and not d["steuer_paperless"][
        "tag_vorher"]
    erg = kern.ergebnis()
    e = erg["dokumente"][0]["steuer"]
    assert e["jahr"] == 2026 and e["jahr_von"] == "claude" and e["summe"] == 100.01 and e["posten"][1]["name"] == (
        "Versicherungen & Vorsorge")
    j = erg["steuer"]["jahre"][0]
    assert j["jahr"] == 2026 and {b["bereich"]: b["summe"] for b in j["bereiche"]} == {"werbungskosten": 50.01,
                                                                                       "vorsorge": 50.0}
    assert erg["steuer"]["paperless"]["offen"] == 0 and erg["steuer"]["eintraege"][0]["id"] == d["id"]
    # Die Zahlung wird gefunden – im Januar: das Jahr folgt dem Abbuchungstag, Paperless zieht nach
    d["zahlung"] = {"datum": "2027-01-20", "betrag": 100.01, "vollstaendig": True, "buchung": "fg:1"}
    assert kern._steuer_offen(d, HEUTE)  # noqa: SLF001
    kern._steuer_planen()  # noqa: SLF001 – wie im Takt
    await fertig(kern)
    assert paperless.dokumente[d["paperless_id"]]["custom_fields"] == [{"field": feld["id"], "value": 2027}]
    assert kern.ergebnis()["dokumente"][0]["steuer"]["jahr_text"] == "bezahlt am 20.01.2027"


@pytest.mark.asyncio
async def test_von_hand_nicht_relevant_nimmt_nur_eigenes_zurueck(hass, paperless, webdav):
    kern = await einrichten(hass, paperless, webdav)
    d, _ = await ausgewertet(hass, kern, UNFALL)
    nr = d["paperless_id"]
    paperless.dokumente[nr]["custom_fields"].insert(0, {"field": 999, "value": "bleibt"})  # fremdes Feld
    erg = await dienst(hass, "steuer", aktion="setzen", id=d["id"], relevant=False)
    assert erg["ok"] and erg["text"] == "Nicht steuerrelevant." and d["steuer_hand"] == {"relevant": False}
    await fertig(kern)
    assert 8 not in paperless.dokumente[nr]["tags"]
    assert paperless.dokumente[nr]["custom_fields"] == [{"field": 999, "value": "bleibt"}]
    assert kern.ergebnis()["steuer"]["eintraege"] == [] and kern.ergebnis()["steuer"]["nicht_relevant"] == 1
    # wieder automatisch: Claudes Eintrag gilt
    assert (await dienst(hass, "steuer", aktion="automatisch", id=d["id"]))["steuer"]["relevant"]
    await fertig(kern)
    assert 8 in paperless.dokumente[nr]["tags"]
    # von Hand: eigener Betrag und Jahr – bleibt beim neuen Auswerten
    erg = await dienst(hass, "steuer", aktion="setzen", id=d["id"], jahr=2025,
                       posten=[{"bereich": "vorsorge", "betrag": "100,01"}], hinweis="nur privat")
    assert erg["ok"] and erg["steuer"]["jahr"] == 2025 and erg["steuer"]["jahr_von"] == "hand"
    assert erg["text"] == "Steuer 2025: Versicherungen & Vorsorge 100,01 €."
    assert not (await dienst(hass, "steuer", aktion="setzen", id=d["id"], jahr="irgendwann"))["ok"]
    assert not (await dienst(hass, "steuer", aktion="setzen", id="d0000000000"))["ok"]
    assert not (await dienst(hass, "steuer", aktion="quatsch", id=d["id"]))["ok"]
    await fertig(kern)
    assert paperless.dokumente[nr]["custom_fields"][-1]["value"] == 2025
    liste = await dienst(hass, "steuer", aktion="liste")
    assert liste["ok"] and liste["jahre"][0]["jahr"] == 2025


@pytest.mark.asyncio
async def test_tag_von_vorher_bleibt(hass, paperless, webdav):
    kern = await einrichten(hass, paperless, webdav)
    d, _ = await ausgewertet(hass, kern, {**UNFALL, "steuer": {"relevant": False}})
    nr = d["paperless_id"]
    assert 8 not in paperless.dokumente[nr]["tags"] and not d.get("steuer_paperless")
    paperless.dokumente[nr]["tags"].append(8)  # der Nutzer hatte den Tag schon selbst gesetzt
    await dienst(hass, "steuer", aktion="setzen", id=d["id"], posten=[{"bereich": "sonstiges"}])
    await fertig(kern)
    assert d["steuer_paperless"]["tag_vorher"]
    await dienst(hass, "steuer", aktion="setzen", id=d["id"], relevant=False)
    await fertig(kern)
    assert 8 in paperless.dokumente[nr]["tags"]  # nicht vom Assistenten – bleibt


@pytest.mark.asyncio
async def test_ohne_steuer_ungeprueft_und_frueherer_eintrag_bleibt(hass, paperless, webdav):
    kern = await einrichten(hass, paperless, webdav)
    d, antwort = await ausgewertet(hass, kern, AUSWERTUNG)
    assert "steuer fehlt" in " ".join(antwort["hinweise"]) and "steuer" not in d["auswertung"]
    anzeige = kern.ergebnis()["steuer"]
    assert anzeige["ungeprueft"] == {"2026": [d["id"]]} and kern.ergebnis()["dokumente"][0]["steuer"] is None
    # nachgetragen, dann neu ausgewertet ohne steuer: der Nachtrag bleibt
    erg = await dienst(hass, "steuer_nachtragen", eintraege=[
        {"id": d["id"], "steuer": {"relevant": True, "posten": [{"bereich": "handwerker", "betrag": 80}]}},
        {"id": "d0000000000", "steuer": {"relevant": False}},
        {"id": d["id"], "steuer": "kaputt"}])
    assert erg["ok"] and erg["gesetzt"] == 1 and len(erg["fehler"]) == 2
    assert d["auswertung"]["steuer_von"] == "nachtrag"
    wieder = await dienst(hass, "steuer_nachtragen", eintraege=[{"id": d["id"], "steuer": {"relevant": False}}])
    assert wieder["gesetzt"] == 0 and wieder["uebersprungen"][0]["grund"] == "hat schon einen Eintrag"
    assert (await dienst(hass, "auswertung_speichern", id=d["id"], auswertung=AUSWERTUNG))["ok"]
    assert d["auswertung"]["steuer"]["posten"] == [{"bereich": "handwerker", "betrag": 80.0}]
    assert kern.ergebnis()["steuer"]["ungeprueft"] == {}
    assert not (await dienst(hass, "steuer_nachtragen", eintraege=[]))["ok"]


@pytest.mark.asyncio
async def test_umstellung_schliesst_alte_vormerk_aufgaben_einmal(hass, paperless, webdav):
    kern = await einrichten(hass, paperless, webdav)
    alt = {**AUSWERTUNG, "aufgaben": [
        {"text": "Zuzahlung 10,00 € als Krankheitskosten für die Steuererklärung 2026 vormerken", "stufe": "sollte"},
        {"text": "Rechnung bei der Krankenkasse einreichen bzw. für die Steuererklärung vormerken", "stufe": "sollte"},
        {"text": "123,45 € an Stadtwerke Musterstadt überweisen", "bis": "2026-12-20", "stufe": "muss"}]}
    d, _ = await ausgewertet(hass, kern, alt)
    # wie vor 1.66.0: die Aufgabe ist offen (die Auswertung schließt sie sofort – hier zurückgesetzt)
    d["aufgaben"][0].update(erledigt=None, status="offen")
    d["aufgaben"][0].pop("mit_steuer")
    kern.daten["steuer"] = {}
    kern._steuer_umstellen()  # noqa: SLF001
    erste, zweite, dritte = d["aufgaben"]
    assert erste["status"] == "hat_sich_erledigt" and not zweite["erledigt"] and not dritte["erledigt"]
    assert kern.daten["steuer"]["umstellung"] == 1 and kern.daten["steuer"]["aufgaben"] == 1
    e = kern.ergebnis()["dokumente"][0]["steuer"]
    assert e["von"] == "aufgabe" and e["posten"][0]["bereich"] == "krankheit" and e["posten"][0]["betrag"] == 10.0
    erste.update(erledigt=None, status="offen")
    kern._steuer_umstellen()  # noqa: SLF001 – nur einmal
    assert not erste["erledigt"]


@pytest.mark.asyncio
async def test_anleitung_und_rueckfrage_mit_steuer(hass, paperless, webdav):
    kern = await einrichten(hass, paperless, webdav)
    kennung = await hochladen(kern, "Spende.pdf")
    offen = await dienst(hass, "offene_dokumente")
    assert offen["anzahl_offen"] == 1 and "Unfallversicherung" in offen["steuer_anleitung"]
    assert (await dienst(hass, "auswertung_speichern", id=kennung, auswertung={
        **AUSWERTUNG, "steuer": {"relevant": False}}))["ok"]
    assert "steuer_anleitung" not in await dienst(hass, "offene_dokumente")  # nichts offen
    d = kern.daten["dokumente"][kennung]
    auftrag = (await dienst(hass, "auftrag", id=kennung, text="Ist das nicht eine Spende? Bitte eintragen.",
                            wann="lauf"))["auftrag"]
    d["auftraege"][0]["status"] = "faellig"
    fragen = await dienst(hass, "offene_auftraege")
    assert "steuer_anleitung" in fragen and fragen["steuer_uebersicht"] == []
    assert fragen["auftraege"][0]["dokument"]["steuer"]["relevant"] is False
    gut = await dienst(hass, "auftrag_speichern", auftrag=auftrag, antwort="Ja – als Spende eingetragen.",
                       steuer={"relevant": True, "jahr": 2026, "posten": [{"bereich": "spenden", "betrag": 25}]})
    assert gut["ok"], gut
    assert d["auswertung"]["steuer_von"] == "rueckfrage" and d["auftraege"][0]["steuer"]
    await fertig(kern)
    assert 8 in paperless.dokumente[d["paperless_id"]]["tags"]
    uebersicht = SL.uebersicht(kern.steuer_jahre())
    assert uebersicht[0]["bereiche"]["Spenden & Mitgliedsbeiträge"]["summe"] == 25.0


@pytest.mark.asyncio
async def test_mails_in_der_steuerliste(hass, paperless, webdav):
    kern = await einrichten(hass, paperless, webdav)
    steuer = {"relevant": True, "jahr": 2026, "posten": [{"bereich": "spenden", "betrag": 20}]}
    for kennung, extra in (("m1a2b3c4d5e6f7081", {}), ("m1a2b3c4d5e6f7082", {"dokumente": [{"id": "d1"}]}),
                           ("m1a2b3c4d5e6f7083", {"spam": True})):
        kern.mail.daten["mails"][kennung] = {
            "id": kennung, "mail": True, "datum": "2026-11-02T10:00:00+01:00", "betreff": "Danke für Ihre Spende",
            "aufgaben": [], "auftraege": [], **{k: v for k, v in extra.items() if k == "dokumente"},
            "auswertung": {"titel": "Spendenquittung", "absender": "Musterverein", "datum": "2026-11-02",
                           "steuer": steuer, "steuer_von": "auswertung", "spam": bool(extra.get("spam"))}}
    liste = kern.steuer_liste()
    assert [e["id"] for e in liste] == ["m1a2b3c4d5e6f7081"] and liste[0]["mail"]
    assert kern.mail.behalten(kern.mail.daten["mails"]["m1a2b3c4d5e6f7081"],
                              datetime(2026, 12, 7, tzinfo=ha_attrappe.ZEITZONE) + timedelta(days=200))


@pytest.mark.asyncio
async def test_paperless_fehler_nach_fuenf_versuchen_ruhe(hass, paperless, webdav):
    """Ab 1.66.1: Der Takt versucht ein Dokument höchstens fünfmal; erst eine Änderung setzt die Versuche zurück."""
    kern = await einrichten(hass, paperless, webdav)
    d, _ = await ausgewertet(hass, kern, {**UNFALL, "steuer": {"relevant": False}})
    paperless.nicht_erreichbar = True
    assert (await dienst(hass, "steuer", aktion="setzen", id=d["id"], posten=[{"bereich": "sonstiges"}]))["ok"]
    await fertig(kern)
    assert d["steuer_paperless"]["fehler"] and d["steuer_paperless"]["versuche"] == 1
    for _ in range(8):  # wie der Takt alle 5 Minuten
        kern._steuer_planen()  # noqa: SLF001
        await fertig(kern)
    assert d["steuer_paperless"]["versuche"] == 5 and not kern._steuer_offen(d, HEUTE)  # noqa: SLF001
    paperless.nicht_erreichbar = False
    kern._steuer_planen([d["id"]])  # noqa: SLF001 – nach einer Änderung
    await fertig(kern)
    assert not d["steuer_paperless"]["fehler"] and d["steuer_paperless"]["tag"]
