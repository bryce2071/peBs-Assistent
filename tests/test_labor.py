"""peBs Laborwerte (ab 1.74.0): Feld „labor“ eines Laborbefunds, Dienst labor_belege, Laborbefunde lesen lassen und
ältere nachholen. Alle Namen, Labore und Werte frei erfunden (Musterstadt)."""

from datetime import date

import pytest

from conftest import AUSWERTUNG, dienst, einrichten, fertig
from custom_components.pebs_assistent import logik

HEUTE = date(2026, 12, 17)
PDF = b"%PDF-1.4\n% Testdokument\n"
LABOR = {
    "datum": "15.12.2026", "labor": "Labor Musterstadt GmbH", "sicherheit": "hoch",
    "werte": [{"name": "HbA1c", "wert": "6,8", "einheit": "%", "referenz": "4,0–6,0", "markierung": "hoch"},
              {"name": "TSH", "wert": "2,1", "einheit": "mU/l", "referenz": "0,27–4,2", "markierung": "egal"},
              {"name": "Glukose nüchtern", "wert": "101", "einheit": "mg/dl", "datum": "2026-12-14"},
              {"name": "", "wert": "3"}, {"name": "Ohne Wert", "wert": ""}, "kaputt"],
}
BEFUND = dict(AUSWERTUNG, art="Laborbefund", titel="Laborbefund Labor Musterstadt 15.12.2026", aufgaben=[],
              handlung={"stufe": "nein", "text": "Nur Laborwerte."}, zahlung=None, labor=LABOR,
              paperless=dict(AUSWERTUNG["paperless"], dokumenttyp="Laborbefund"))


def _namen_anmelden(hass):
    async def namen(_call):
        return {"ok": True, "namen": [{"name": "HbA1c", "einheit": "%"}, {"name": "Glukose nüchtern",
                                                                         "einheit": "mg/dl"}]}

    hass.services.async_register("pebs_laborwerte", "namen", namen)


def test_labor_regeln():
    regel = logik.LABOR_ANLEITUNG
    assert "labor_namen" in regel and "nie umrechnen" in regel and "Probenentnahme" in regel
    assert "Arzt- oder Entlassbrief" in regel and "keine Aufgabe nur für Werte außerhalb der Referenz" in regel
    assert "labor.fuer" in logik.LABOR_LESEN_ANLEITUNG and "ha_get_camera_image" in logik.LABOR_LESEN_ANLEITUNG


def test_labor_pruefen():
    lab, h = logik.labor_pruefen(LABOR, HEUTE)
    assert lab["datum"] == "2026-12-15" and lab["sicherheit"] == "hoch"
    assert [w["name"] for w in lab["werte"]] == ["HbA1c", "TSH", "Glukose nüchtern"]
    assert lab["werte"][0] == {"name": "HbA1c", "wert": "6,8", "einheit": "%", "referenz": "4,0–6,0",
                               "markierung": "hoch"}
    assert "markierung" not in lab["werte"][1]  # nur hoch oder niedrig
    assert lab["werte"][2]["datum"] == "2026-12-14" and not h
    # lange Nummern im Namen werden maskiert, ohne Datum ein Hinweis, Person aus „Werte lesen“
    lab, h = logik.labor_pruefen({"werte": [{"name": "Probe 1234567890123456", "wert": "1"}], "fuer": "Peter"}, HEUTE)
    assert "1234567890123456" not in lab["werte"][0]["name"] and lab["fuer"] == "Peter" and h
    assert logik.labor_pruefen(None, HEUTE) == (None, [])
    assert logik.labor_pruefen({"werte": [{"name": "X", "wert": ""}]}, HEUTE)[0] is None
    assert logik.labor_pruefen("text", HEUTE)[0] is None


def test_labor_kandidat():
    dok = {"id": "d1234567890", "paperless_id": 12, "auswertung": {"art": "Laborbefund", "titel": "Befund"}}
    assert logik.labor_kandidat(dok)
    assert logik.labor_kandidat({**dok, "auswertung": {"art": "Arztbrief", "zusammenfassung": "HbA1c 6,8 %"}})
    assert not logik.labor_kandidat({**dok, "auswertung": {"art": "Rechnung", "titel": "Stromrechnung"}})
    assert not logik.labor_kandidat({**dok, "auswertung": {"art": "Laborbefund", "labor": {"werte": []}}})
    assert not logik.labor_kandidat({**dok, "paperless_id": None})
    assert not logik.labor_kandidat({**dok, "auswertung": {}})


@pytest.mark.asyncio
async def test_laborbefund_auswerten_und_belege(hass, paperless, webdav):
    kern = await einrichten(hass, paperless, webdav)
    erg = await kern.async_hochladen(PDF, "Labor.pdf", von="Peter")
    await fertig(kern)
    offen = await dienst(hass, "offene_dokumente")
    assert "labor_anleitung" not in offen  # ohne peBs Laborwerte keine Laborwerte
    _namen_anmelden(hass)
    offen = await dienst(hass, "offene_dokumente")
    assert offen["labor_anleitung"] == logik.LABOR_ANLEITUNG and offen["labor_namen"][0]["name"] == "HbA1c"
    antwort = await dienst(hass, "auswertung_speichern", id=erg["id"], auswertung=BEFUND)
    assert antwort["ok"], antwort
    belege = await dienst(hass, "labor_belege")
    assert belege["ok"] and belege["anzahl"] == 1
    b = belege["dokumente"][0]
    assert b["id"] == erg["id"] and b["person"] == "Peter" and b["datum"] == "2026-12-15" and b["stand"]
    assert b["labor"]["labor"] == "Labor Musterstadt GmbH" and len(b["labor"]["werte"]) == 3
    # die Karte des Assistenten bekommt nur die Kurzform (die Werte zeigt peBs Laborwerte)
    karte = next(d for d in kern.ergebnis()["dokumente"] if d["id"] == erg["id"])
    assert karte["auswertung"]["labor"] == {"labor": "Labor Musterstadt GmbH", "datum": "2026-12-15", "anzahl": 3}
    # ein Befund ohne lesbare Werte: das Feld fehlt, die Auswertung geht trotzdem
    antwort = await dienst(hass, "auswertung_speichern", id=erg["id"],
                           auswertung=dict(BEFUND, labor={"werte": [{"name": "X"}]}))
    assert antwort["ok"] and any("labor" in h for h in antwort["hinweise"])
    assert (await dienst(hass, "labor_belege"))["anzahl"] == 0


@pytest.mark.asyncio
async def test_laborbefund_lesen_und_nachholen(hass, paperless, webdav):
    kern = await einrichten(hass, paperless, webdav)
    _namen_anmelden(hass)
    # ein Dokument, das vor 1.74.0 als Laborbefund ausgewertet wurde (ohne Werte)
    erg = await kern.async_hochladen(PDF, "Alt.pdf", von="Peter")
    await fertig(kern)
    alt = dict(BEFUND)
    alt.pop("labor")
    assert (await dienst(hass, "auswertung_speichern", id=erg["id"], auswertung=alt))["ok"]
    pid = kern.daten["dokumente"][erg["id"]]["paperless_id"]
    # dazu Befunde nur in Paperless (Dokumenttyp „Laborbefund“) und eine Rechnung
    paperless.namen_daten["document_types"]["Laborbefund"] = 11
    for nr in (401, 402):
        paperless.dokumente[nr] = {"id": nr, "title": f"Befund {nr}", "content": "HbA1c 6,1 %", "document_type": 11,
                                   "created": "2025-03-01", "page_count": 1}
    paperless.dokumente[403] = {"id": 403, "title": "Rechnung", "content": "x", "document_type": 5}
    ereignisse = []
    hass.bus.async_listen("pebs_assistent_werte_gelesen", lambda e: ereignisse.append(e.data))
    nh = await dienst(hass, "labor_nachholen", herkunft="pebs_laborwerte", bekannte=[402], max=5)
    assert nh["ok"] and nh["neu"] == [pid, 401] and nh["rest"] == 0, nh
    assert [a["schluessel"] for a in nh["neu_auftraege"]] == [erg["id"], "p401"]
    nochmal = await dienst(hass, "labor_nachholen", herkunft="pebs_laborwerte", bekannte=[402])
    assert nochmal["neu"] == [] and nochmal["hinweis"]
    assert kern.zaehler()["rueckfragen"] == 0  # stehen nicht unter „Rückfragen an Claude“
    offen = await dienst(hass, "offene_auftraege")
    lesen = [a for a in offen["auftraege"] if a["dokument"].get("werte_lesen")]
    assert len(lesen) == 2  # beide Aufträge kommen mit einem Abruf (danach gelten sie als in Arbeit)
    auftrag = lesen[0]
    wl = auftrag["dokument"]["werte_lesen"]
    assert wl["anleitung"] == logik.LABOR_LESEN_ANLEITUNG and "felder" not in wl
    assert wl["labor_anleitung"] == logik.LABOR_ANLEITUNG and wl["labor_namen"][0]["name"] == "HbA1c"
    assert "Peter" in wl["haushalt"]
    gut = await dienst(hass, "auftrag_speichern", auftrag=auftrag["auftrag"], antwort="Labor Musterstadt, 3 Werte.",
                       labor=dict(LABOR, fuer="Peter"))
    assert gut["ok"] and gut["laborwerte"] == 3, gut
    assert ereignisse and ereignisse[-1]["herkunft"] == "pebs_laborwerte" and ereignisse[-1]["anzahl"] == 3
    stand = await dienst(hass, "werte_lesen", aktion="stand", herkunft="pebs_laborwerte")
    e = next(x for x in stand["eintraege"] if x["auftrag"] == auftrag["auftrag"])
    assert e["art"] == "labor" and len(e["labor"]["werte"]) == 3 and e["labor"]["fuer"] == "Peter"
    assert e["schluessel"] == erg["id"] and e["dok"] == erg["id"] and e["person"] == "Peter"
    # ab 1.74.1: die Werte stehen jetzt auch in der Auswertung des Dokuments – labor_belege liefert es, die Karte
    # zeigt den Chip, und es ist kein Kandidat fürs Nachholen mehr
    belege = (await dienst(hass, "labor_belege"))["dokumente"]
    assert [b["id"] for b in belege] == [erg["id"]] and len(belege[0]["labor"]["werte"]) == 3
    assert belege[0]["labor"]["fuer"] == "Peter" and belege[0]["person"] == "Peter"
    assert not logik.labor_kandidat(kern.daten["dokumente"][erg["id"]])
    # kein Laborbefund: ohne labor, nur die Antwort
    leer = await dienst(hass, "auftrag_speichern", auftrag=lesen[1]["auftrag"], antwort="Kein Laborbefund.")
    assert leer["ok"] and leer["laborwerte"] == 0
    assert (await dienst(hass, "labor_belege"))["anzahl"] == 1  # nur der Befund, der hier als Dokument liegt
    # einen Befund neu lesen lassen: ohne felder, mit art labor
    neu = await dienst(hass, "werte_lesen", aktion="neu", art="labor", herkunft="pebs_laborwerte",
                       schluessel=erg["id"], paperless_id=pid, titel="Laborbefund", hinweis="Wert prüfen.")
    assert neu["ok"]


def test_labor_nachtragen():
    """Ab 1.74.2: unter 1.74.0 gelesene Laborwerte kommen beim Laden an ihr Dokument – nicht, wenn es schon welche
    trägt, seit dem Lesen neu ausgewertet wurde oder ein anderes Paperless-Dokument ist."""
    lab = logik.labor_pruefen(LABOR, HEUTE)[0]

    def welt(stand="2026-12-01T08:00:00+01:00", pid=12, labor=None, status="beantwortet"):
        dokumente = {"d1234567890": {"id": "d1234567890", "paperless_id": 12,
                                     "auswertung": {"art": "Laborbefund", "stand": stand,
                                                    **({"labor": labor} if labor else {})}}}
        fragen = [{"schluessel": "d1234567890", "herkunft": "pebs_laborwerte", "auftraege": [
            {"status": "beantwortet", "beantwortet": "2026-12-10T07:00:00+01:00", "labor": {"werte": []},
             "lesen": {"art": "labor", "paperless_id": pid}},
            {"status": status, "beantwortet": "2026-12-20T22:39:00+01:00", "labor": lab,
             "lesen": {"art": "labor", "paperless_id": pid}}]},
            {"schluessel": "p401", "auftraege": [{"status": "beantwortet", "labor": lab,
                                                  "lesen": {"art": "labor", "paperless_id": 401}}]}]
        return dokumente, fragen

    dokumente, fragen = welt()
    assert logik.labor_nachtragen(dokumente, fragen) == 1
    assert dokumente["d1234567890"]["auswertung"]["labor"] is lab
    assert logik.labor_nachtragen(dokumente, fragen) == 0  # trägt schon Werte
    for anders in (welt(stand="2026-12-21T09:00:00+01:00"), welt(pid=13), welt(labor={"werte": [1]})):
        vorher = dict(anders[0]["d1234567890"]["auswertung"])
        assert logik.labor_nachtragen(*anders) == 0 and anders[0]["d1234567890"]["auswertung"] == vorher
    # der neueste Auftrag ist noch offen: der ältere beantwortete zählt
    dokumente, fragen = welt(status="faellig")
    assert logik.labor_nachtragen(dokumente, fragen) == 1
    assert dokumente["d1234567890"]["auswertung"]["labor"] == {"werte": []}

