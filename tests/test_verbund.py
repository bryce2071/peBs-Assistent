"""peBs-Verbund (ab 1.68.0): Zentrale mit erfundenen Integrationen – Stand weitergeben, Zusammenhang, Fragen."""

import pytest

from conftest import dienst, einrichten

from custom_components.pebs_assistent import verbund_logik as VL


class Integration:
    """Eine erfundene peBs-Integration mit den Verbund-Diensten."""

    def __init__(self, hass, domain, name, eintraege, treffer=None):
        self.domain, self.name, self.eintraege, self.treffer = domain, name, eintraege, treffer or []
        self.status_aufrufe = []
        self.such_aufrufe = []
        hass.services.async_register(domain, "verbund_eintraege", self._eintraege)
        hass.services.async_register(domain, "verbund_status", self._status)
        hass.services.async_register(domain, "verbund_suchen", self._suchen)

    async def _eintraege(self, call):
        return {"ok": True, "name": self.name, "karte": f"custom:{self.domain}-karte", "eintraege": self.eintraege}

    async def _status(self, call):
        self.status_aufrufe.append(dict(call.data))
        for e in self.eintraege:
            if e["id"] == call.data["id"]:
                e["status"] = call.data["status"]
        return {"ok": True}

    async def _suchen(self, call):
        self.such_aufrufe.append(list(call.data["bezuege"]))
        return {"ok": True, "name": self.name, "treffer": [t for t in self.treffer
                                                           if t["bezug"] in call.data["bezuege"]]}


def test_bezuege_sauber_und_gleiche_sache():
    assert VL.bezuege_sauber(["Bestellnr: 302-111 ", "buchung:abc", "kaputt", "x:y z", "Haendler:AMAZON"]) == [
        "bestellnr:302-111", "buchung:abc", "haendler:amazon"]
    a = {"herkunft": "a", "id": "1", "thema": "erstattung", "bezuege": ["bestellnr:302-1"], "schluessel": "wa"}
    b = {"herkunft": "b", "id": "2", "thema": "erstattung", "bezuege": ["bestellnr:302-1", "haendler:x"]}
    c = {"herkunft": "b", "id": "3", "thema": "garantie", "bezuege": ["bestellnr:302-1"]}
    d = {"herkunft": "a", "id": "4", "thema": "erstattung", "bezuege": ["bestellnr:302-1"]}
    e = {"herkunft": "c", "id": "5", "thema": "aufgabe", "bezuege": ["eintrag:wa"]}
    assert VL.gleiche_sache(a, b) and not VL.gleiche_sache(a, c) and VL.verwandt(a, c)
    assert not VL.gleiche_sache(a, d)  # in derselben Integration nie
    assert VL.gleiche_sache(a, e)  # aus dem Eintrag entstanden
    assert VL.gleiche_sache(a, c, {frozenset(("a|1", "b|3"))})  # von Hand verknüpft
    assert VL.status_text("erledigt", "peBs Bestellliste", "2026-12-20T10:00:00") == \
        "erledigt in peBs Bestellliste am 20.12.2026"
    assert VL.kurz([{"name": "peBs Bestellliste", "treffer": [1, 2]}, {"name": "Claude-Fragen", "treffer": [1]},
                    {"name": "leer", "treffer": []}]) == "Bestellliste 2 · Claude-Fragen"


@pytest.mark.asyncio
async def test_erledigt_an_einer_stelle_ueberall(hass, paperless, webdav):
    kern = await einrichten(hass, paperless, webdav)
    konto = Integration(hass, "pebs_konto", "peBs Konto", [
        {"id": "h1", "thema": "erstattung", "titel": "Rückzahlung fehlt", "status": "offen",
         "bezuege": ["bestellnr:302-0000001-0000001", "buchung:b1"], "schluessel": "wkonto1"}])
    liste = Integration(hass, "pebs_liste", "peBs Liste", [
        {"id": "x9", "thema": "erstattung", "titel": "Erstattung offen", "status": "offen",
         "bezuege": ["bestellnr:302-0000001-0000001"]},
        {"id": "x8", "thema": "garantie", "titel": "Garantie läuft ab", "status": "offen",
         "bezuege": ["bestellnr:302-0000001-0000001"]}])
    # Claude-Frage und Aufgabe zum Eintrag
    kern.daten["fragen"]["f1"] = {"id": "f1", "frage": True, "herkunft": "peBs Konto", "schluessel": "wkonto1",
                                  "auftraege": [{"id": "q1", "text": "Was ist das?", "status": "faellig"},
                                                {"id": "q2", "text": "Und das?", "status": "beantwortet",
                                                 "antwort": "Eine Erstattung."}]}
    aufgaben = []

    async def fa_status(call):
        aufgaben.append(dict(call.data))
        return {"ok": True, "geaendert": 1}

    hass.services.async_register("familienaufgaben", "verbund_status", fa_status)
    await kern.verbund.holen("pebs_konto")
    await kern.verbund.holen("pebs_liste")

    erg = await dienst(hass, "verbund_status", herkunft="pebs_konto", id="h1", status="erledigt", schluessel="wkonto1")
    assert erg["ok"] and erg["weiter"] == ["pebs_liste:x9"] and erg["fragen"] == 2 and erg["aufgaben"] == 1
    # nur dieselbe Sache (gleiches Thema), nicht die Garantie
    assert [a["id"] for a in liste.status_aufrufe] == ["x9"]
    assert liste.status_aufrufe[0] == {"id": "x9", "status": "erledigt", "von": "pebs_konto", "von_name": "peBs Konto"}
    f = kern.daten["fragen"]["f1"]["auftraege"]
    assert f[0]["status"] == "abgebrochen" and f[1]["gelesen"]
    assert aufgaben == [{"verweis": "wkonto1", "status": "erledigt", "von": "pebs_konto", "von_name": "peBs Konto"}]
    assert kern.daten["verbund"]["log"][-1]["weiter"] == ["pebs_liste:x9"]
    # wieder offen: auch dort wieder offen
    erg = await dienst(hass, "verbund_status", herkunft="pebs_konto", id="h1", status="offen")
    assert erg["weiter"] == ["pebs_liste:x9"] and liste.eintraege[0]["status"] == "offen"
    assert not (await dienst(hass, "verbund_status", herkunft="x", id="", status="erledigt"))["ok"]


@pytest.mark.asyncio
async def test_zusammenhang_kurzzeile_und_alles(hass, paperless, webdav):
    kern = await einrichten(hass, paperless, webdav)
    Integration(hass, "pebs_konto", "peBs Konto", [
        {"id": "h1", "thema": "neu", "titel": "Neu erkannt", "status": "offen",
         "bezuege": ["bestellnr:302-0000001-0000001"], "schluessel": "wkonto1"}])
    liste = Integration(hass, "pebs_liste", "peBs Liste", [
        {"id": "x9", "thema": "neu", "titel": "Bestellung ohne Zahlung", "status": "erledigt",
         "bezuege": ["bestellnr:302-0000001-0000001"], "link": {"karte": "custom:pebs-liste-karte",
                                                                "parameter": {"pebs_eintrag": "x9"}}}],
        treffer=[{"bezug": "bestellnr:302-0000001-0000001", "art": "bestellung", "titel": "Muster Socken",
                  "text": "Bestellt am 16.11.2026", "link": {"karte": "custom:pebs-liste-karte",
                                                             "parameter": {"pebs_suche": "302"}}}])
    await kern.verbund.holen("pebs_konto")
    await kern.verbund.holen("pebs_liste")
    kern.verbund.orte = {"pebs-liste-karte": {"pfad": "/einkauf/liste", "titel": "Liste"}}
    kern.verbund._orte_zeit = 10 ** 12
    anfrage = [{"ref": "v1", "herkunft": "pebs_konto", "id": "h1", "schluessel": "wkonto1",
                "bezuege": ["bestellnr:302-0000001-0000001"]}]
    erg = await dienst(hass, "zusammenhang", eintraege=anfrage)
    e = erg["eintraege"]["v1"]
    assert e["anzahl"] == 2 and e["kurz"] == "Liste 2" and "gruppen" not in e
    # dieselbe Sache ist dort schon erledigt
    assert e["erledigt"]["text"].startswith("Erledigt in peBs Liste")
    voll = (await dienst(hass, "zusammenhang", eintraege=anfrage, voll=True))["eintraege"]["v1"]
    links = [t["link"]["pfad"] for g in voll["gruppen"] for t in g["treffer"]]
    assert all(p.startswith("/einkauf/liste?") for p in links)
    assert any("pebs_eintrag=x9" in p for p in links)
    # die Suche fragt die Integration, aus der der Eintrag kommt, nicht
    assert liste.such_aufrufe and all("bestellnr:302-0000001-0000001" in s for s in liste.such_aufrufe)


@pytest.mark.asyncio
async def test_weitergegeben_schliesst_auch_deren_fragen_und_aufgaben(hass, paperless, webdav):
    """ab 1.72.0: Geht „erledigt“ an dieselbe Sache in einer anderen Integration, schließen auch deren Claude-Fragen
    und Aufgaben (bisher nur die des Eintrags, an dem geantwortet wurde)."""
    kern = await einrichten(hass, paperless, webdav)
    Integration(hass, "pebs_konto", "peBs Konto", [
        {"id": "h1", "thema": "erstattung", "titel": "Rückzahlung fehlt", "status": "offen",
         "bezuege": ["bestellnr:302-0000001-0000001"], "schluessel": "wkonto1"}])
    Integration(hass, "pebs_liste", "peBs Liste", [
        {"id": "x9", "thema": "erstattung", "titel": "Erstattung offen", "status": "offen",
         "bezuege": ["bestellnr:302-0000001-0000001"], "schluessel": "wliste9"}])
    kern.daten["fragen"]["f9"] = {"id": "f9", "frage": True, "herkunft": "peBs Liste", "schluessel": "wliste9",
                                  "auftraege": [{"id": "q9", "text": "Kam das Geld?", "status": "geplant"}]}
    aufgaben = []

    async def fa_status(call):
        aufgaben.append(call.data["verweis"])
        return {"ok": True, "geaendert": 1}

    hass.services.async_register("familienaufgaben", "verbund_status", fa_status)
    await kern.verbund.holen("pebs_konto")
    await kern.verbund.holen("pebs_liste")
    erg = await dienst(hass, "verbund_status", herkunft="pebs_konto", id="h1", status="erledigt")
    assert erg["weiter"] == ["pebs_liste:x9"] and erg["fragen"] == 1 and erg["aufgaben"] == 2
    assert kern.daten["fragen"]["f9"]["auftraege"][0]["status"] == "abgebrochen"
    assert aufgaben == ["wkonto1", "wliste9"]


@pytest.mark.asyncio
async def test_zusammenhang_folgt_dem_ursprung_und_eigenen_dokumenten(hass, paperless, webdav):
    """ab 1.72.0: Eine Aufgabe aus einem Hinweis (Bezug „eintrag:<Schlüssel>“) zeigt, was zum Hinweis gehört; ein
    Eintrag ist auch nur über seinen Schlüssel zu finden; Dokumente des Assistenten bringen ihre Bezüge selbst mit."""
    kern = await einrichten(hass, paperless, webdav)
    Integration(hass, "pebs_konto", "peBs Konto", [
        {"id": "h1", "thema": "neu", "titel": "Neu erkannt", "status": "offen",
         "bezuege": ["bestellnr:302-0000001-0000001"], "schluessel": "wkonto1"}])
    liste = Integration(hass, "pebs_liste", "peBs Liste", [], treffer=[
        {"bezug": "bestellnr:302-0000001-0000001", "art": "bestellung", "titel": "Muster Socken"},
        {"bezug": "buchung:b77", "art": "buchung", "titel": "Abbuchung Stadtwerke Musterstadt"},
        {"bezug": "rechnungsnr:RE2026000123", "art": "buchung", "titel": "Zahlung mit Rechnungsnummer"}])
    kern.daten["fragen"]["f1"] = {"id": "f1", "frage": True, "herkunft": "peBs Konto", "schluessel": "wkonto1",
                                  "auftraege": [{"id": "q1", "text": "Was ist das?", "status": "beantwortet",
                                                 "antwort": "Ein Mitgliedsbeitrag."}]}
    await kern.verbund.holen("pebs_konto")
    await kern.verbund.holen("pebs_liste")
    # Aufgabe in Familienaufgaben, entstanden aus dem Hinweis
    anfrage = [{"ref": "a1", "herkunft": "familienaufgaben", "id": "t5", "bezuege": ["eintrag:wkonto1"]}]
    e = (await dienst(hass, "zusammenhang", eintraege=anfrage, voll=True))["eintraege"]["a1"]
    namen = {g["name"]: [t["titel"] for t in g["treffer"]] for g in e["gruppen"]}
    assert namen["peBs Liste"] == ["Muster Socken"]  # über die Bestellnummer des Hinweises
    assert namen["peBs Konto"] == ["Neu erkannt"]  # der Hinweis selbst
    assert namen["Claude-Fragen"] == ["Was ist das?"]  # die Frage zum Hinweis
    # nur über den Schlüssel
    e = (await dienst(hass, "zusammenhang", eintraege=[{"ref": "s1", "schluessel": "wkonto1"}]))["eintraege"]["s1"]
    assert e["anzahl"] >= 2
    # Dokument des Assistenten: Buchung der zugeordneten Zahlung und Rechnungsnummer aus der Auswertung
    kern.daten["dokumente"]["d1"] = {
        "id": "d1", "name": "rechnung.pdf", "status": "fertig", "paperless_id": 41,
        "zahlung": {"buchung": "b77", "betrag": 12.5},
        "auswertung": {"titel": "Rechnung Stadtwerke Musterstadt", "art": "Rechnung",
                       "zahlung": {"betrag": 12.5, "referenz": "RE2026000123", "empfaenger": "Stadtwerke Musterstadt"},
                       "eckdaten": []}}
    bez = kern.verbund._eigene_bezuege("d1")
    assert {"dokument:d1", "paperless:41", "buchung:b77", "rechnungsnr:RE2026000123"} <= set(bez)
    e = (await dienst(hass, "zusammenhang", eintraege=[{"ref": "d", "herkunft": "pebs_assistent", "id": "d1"}],
                      voll=True))["eintraege"]["d"]
    titel = [t["titel"] for g in e["gruppen"] for t in g["treffer"]]
    assert "Abbuchung Stadtwerke Musterstadt" in titel and "Zahlung mit Rechnungsnummer" in titel
    assert not any(g["name"] == "Dokumente und Mails" for g in e["gruppen"])  # nicht sich selbst
    assert liste.such_aufrufe


@pytest.mark.asyncio
async def test_aufgabe_aus_einem_dokument_zeigt_das_dokument(hass, paperless, webdav):
    """ab 1.72.2: Eine Aufgabe aus „Als Aufgabe“ an einem Dokument des Assistenten (Bezug „eintrag:<Schlüssel>“) zeigt
    das Dokument und sucht mit dessen Bezügen (z. B. der Buchung der Zahlung)."""
    kern = await einrichten(hass, paperless, webdav)
    konto = Integration(hass, "pebs_konto", "peBs Konto", [], treffer=[
        {"bezug": "buchung:b88", "art": "buchung", "titel": "Abbuchung Stadtwerke Musterstadt"}])
    await kern.verbund.holen("pebs_konto")
    assert VL.wg_schluessel("peBs Kontoauszüge", "hinweis:neu:777e94a5") == "w1hgpxyn"  # wie in den Karten
    kern.daten["dokumente"]["d7"] = {
        "id": "d7", "name": "abschlag.pdf", "status": "fertig", "zahlung": {"buchung": "b88"},
        "auswertung": {"titel": "Abschlag Stadtwerke Musterstadt", "art": "Rechnung", "eckdaten": []}}
    schl = VL.wg_schluessel("peBs Assistent", "dok:d7")
    anfrage = [{"ref": "a7", "herkunft": "familienaufgaben", "id": "t7", "bezuege": [f"eintrag:{schl}"]}]
    e = (await dienst(hass, "zusammenhang", eintraege=anfrage, voll=True))["eintraege"]["a7"]
    titel = [t["titel"] for g in e["gruppen"] for t in g["treffer"]]
    assert "Dokument: Abschlag Stadtwerke Musterstadt" in titel
    assert "Abbuchung Stadtwerke Musterstadt" in titel
    assert konto.such_aufrufe



def test_gleiche_sache_nur_zur_selben_zeit():
    """ab 1.72.3: Zwei Beitragserhöhungen desselben Vertrags in verschiedenen Jahren sind zwei Sachen."""
    a = {"herkunft": "a", "id": "1", "thema": "preiserhoehung", "bezuege": ["vertragsnr:4900000001"],
         "datum": "2026-04-28"}
    b = {"herkunft": "b", "id": "2", "thema": "preiserhoehung", "bezuege": ["vertragsnr:4900000001"],
         "datum": "2026-04-01"}
    assert VL.gleiche_sache(a, b)
    assert not VL.gleiche_sache(a, {**b, "datum": "2025-04-01"})
    assert VL.gleiche_sache(a, {**b, "datum": None})  # ohne Datum zählt es nicht


async def test_derselbe_treffer_ueber_mehrere_bezuege_nur_einmal(hass, paperless, webdav):
    kern = await einrichten(hass, paperless, webdav)
    Integration(hass, "pebs_kosten", "peBs Kosten", [], treffer=[
        {"bezug": "buchung:b6", "art": "kosten", "id": "dok:d1", "titel": "Kosten: Benziner · Reifen"},
        {"bezug": "paperless:101", "art": "kosten", "id": "dok:d1", "titel": "Kosten: Benziner · Reifen"},
        {"bezug": "paperless:101", "art": "kosten", "id": "dok:d9", "titel": "Kosten: Haus · Strom"}])
    anfrage = [{"ref": "v1", "herkunft": "pebs_konto", "id": "h1", "bezuege": ["buchung:b6", "paperless:101"]}]
    voll = (await dienst(hass, "zusammenhang", eintraege=anfrage, voll=True))["eintraege"]["v1"]
    kosten = [t["titel"] for g in voll["gruppen"] if g["domain"] == "pebs_kosten" for t in g["treffer"]]
    assert kosten == ["Kosten: Benziner · Reifen", "Kosten: Haus · Strom"]


def test_gleiche_treffer_als_eine_zeile():
    t = [{"art": "kosten", "titel": "Kosten: Haus · Versicherung", "datum": f"2026-{m:02d}-17", "betrag": -100.5,
          "text": f"Zahlung {m}", "link": {"pfad": f"/kosten?m={m}"}} for m in range(1, 13)]
    t.insert(1, {"art": "kosten", "titel": "Kosten: Benziner · Reifen", "datum": "2026-05-01", "betrag": -48.9})
    b = VL.buendeln(t)
    assert [x["titel"] for x in b] == ["Kosten: Haus · Versicherung", "Kosten: Benziner · Reifen"]
    assert b[0]["text"] == "12 Einträge vom 17.01.2026 bis 17.12.2026, zusammen 1.206,00 €"
    assert b[0]["anzahl"] == 12 and b[0]["link"] == {"pfad": "/kosten?m=12"} and b[0]["betrag"] == -1206.0
    assert VL.kurz([{"name": "peBs Kostenaufstellung", "treffer": b}]) == "Kostenaufstellung 13"
    assert VL.anzahl([{"treffer": b}]) == 13
    # unter drei gleichen bleibt jede Zeile
    assert len(VL.buendeln(t[:3])) == 3


def test_verteilung_regeln():
    domains = {"kasse": "pebs_kasse", "haus": "pebs_haus", "tanken": "tanken"}
    treffer = {"pebs_gehalt": {"name": "peBs Gehalt", "orte": [{"titel": "Bescheinigungen · 2025"}]},
               "pebs_haus": {"name": "peBs Haus", "orte": [{"titel": "Strom"}]}, "pebs_kasse": {"orte": []}}
    w = [{"ziel": "haus", "status": "ok", "text": "An peBs Haus übergeben – dort neu eingelesen."},
         {"ziel": "kasse", "status": "ok", "text": "An peBs Kasse übergeben – dort neu eingelesen.", "name": "peBs Kasse"},
         {"ziel": "tanken", "status": "ok", "text": "Tankung vorgeschlagen.", "name": "Tanken"}]
    aus = {z["domain"]: z for z in VL.verteilung(treffer, w, domains, {"pebs_kasse", "pebs_haus", "tanken"})}
    assert aus["pebs_gehalt"]["status"] == "ok" and aus["pebs_haus"]["text"] == ""
    assert aus["pebs_kasse"]["status"] == "hinweis" and aus["pebs_kasse"]["text"] == VL.NICHT_GEFUNDEN
    assert aus["tanken"]["status"] == "ok" and aus["tanken"]["text"] == "Tankung vorgeschlagen."
    # hat die Integration nicht geantwortet, wird nichts behauptet
    assert VL.verteilung({}, w[1:2], domains, set())[0]["status"] == "ok"
    # Fehler bleiben neben den Orten sichtbar
    w[0].update(status="fehler", text="antwortet nicht")
    haus = next(z for z in VL.verteilung(treffer, w, domains, set()) if z["domain"] == "pebs_haus")
    assert haus["status"] == "fehler" and haus["orte"]


@pytest.mark.asyncio
async def test_verteilung_zeigt_nur_genau_dieses_dokument(hass, paperless, webdav):
    kern = await einrichten(hass, paperless, webdav)
    kern.daten["dokumente"]["d1"] = {
        "id": "d1", "name": "a.pdf", "paperless_id": 77, "drive_pfad": "/Ablage/Arbeit/a.pdf", "status": "ausgewertet",
        "auswertung": {"titel": "Muster", "eckdaten": [{"name": "Rechnungsnummer", "wert": "R-4711-22"}]},
        "ablage": {"erledigt": True}, "weitergaben": [], "aufgaben": [],
        "packung_stand": {"ok": True, "text": "Vorgemerkt."}}
    liste = Integration(hass, "pebs_liste", "peBs Liste", [], treffer=[
        {"bezug": "paperless:77", "art": "posten", "id": "p1", "titel": "Posten A"},
        {"bezug": "dokument:d1", "art": "posten", "id": "p1", "titel": "Posten A"},
        {"bezug": "rechnungsnr:R-4711-22", "art": "posten", "id": "p2", "titel": "Nur verwandt"}])

    async def dokumente(call):
        assert set(call.data["bezuege"]) == {"dokument:d1", "paperless:77"}
        return {"ok": True, "name": "peBs Gehalt", "treffer": [
            {"bezug": "paperless:77", "art": "lstb", "id": "77", "titel": "Bescheinigungen · 2025"}]}

    async def kaputt(call):
        raise RuntimeError("Muster")

    hass.services.async_register("pebs_gehalt", "verbund_dokumente", dokumente)
    hass.services.async_register("pebs_kaputt", "verbund_dokumente", kaputt)
    r = await dienst(hass, "verteilung", id="d1")
    ziele = {z["name"]: z for z in r["ziele"]}
    assert [o["titel"] for o in ziele["peBs Liste"]["orte"]] == ["Posten A"]  # einmal, ohne Verwandtes
    assert ziele["peBs Gehalt"]["orte"][0]["titel"] == "Bescheinigungen · 2025"
    assert ziele["peBs Medikamente"]["status"] == "ok"
    assert r["drive"] == "/Ablage/Arbeit" and r["paperless"] == 77 and r["stumm"] == ["pebs_kaputt"]
    assert liste.such_aufrufe and not (await dienst(hass, "verteilung", id="gibtsnicht"))["ok"]
