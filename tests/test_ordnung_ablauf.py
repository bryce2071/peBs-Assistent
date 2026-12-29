"""Paperless-Ordnung im Assistenten (ab 1.105.0): von selbst aufräumen, erst danach fragen. Beispiele frei erfunden."""

from __future__ import annotations

import pytest

from conftest import dienst, einrichten
from custom_components.pebs_assistent import ordnung, ordnung_ablauf as OA
from custom_components.pebs_assistent.ordnung_kern import ALT_HERKUNFT, HERKUNFT

INV = {
    "url": "http://paperless.test", "tags": [{"id": 1, "name": "_neu", "is_inbox_tag": True}, {"id": 2, "name": "Haus"}],
    "typen": [{"id": 5, "name": "Rechnung"}], "korrespondenten": [{"id": 3, "name": "Stadtwerke Musterstadt"}],
    "felder": [1], "speicherpfade": [1], "ansichten": [1] * 5, "workflows": [],
}


def _dok(nr, titel="", **mehr):
    return {"id": nr, "title": titel or f"Beleg Nummer {nr}", "created": "2026-12-01", "added": "2026-12-01T10:00:00+01:00", "correspondent": 3,
            "document_type": 5, "tags": [2], "original_file_name": f"{nr}.pdf", **mehr}


def _o(*doks):
    return ordnung.analysieren({**INV, "dokumente": list(doks)}, "2026-12-29")


def test_dokument_im_posteingang_steht_nur_dort():
    o = _o(_dok(1, "2026-12-29 18-53", tags=[1], correspondent=None, document_type=None), _dok(2, correspondent=None))
    b = {x["id"]: x for x in o["befunde"]}
    assert [d["id"] for d in b["ordnung_posteingang"]["dokumente"]] == [1]
    assert b["ordnung_posteingang"]["dokumente"][0]["fehlt"] == ["korrespondent", "dokumenttyp", "tag", "titel"]
    assert "ordnung_dateiname" not in b and "ordnung_ohne_typ" not in b
    assert [d["id"] for d in b["ordnung_ohne_korr"]["dokumente"]] == [2]


def test_erst_claude_dann_frage():
    o = _o(_dok(1, tags=[1]), _dok(2, correspondent=None), _dok(3, "Passwort Router"))
    faellig = OA.faellig(o["befunde"], {}, set(), set(), 100)
    assert {(x["was"], tuple(x["dokumente"])) for x in faellig} == {("posteingang", (1,)), ("korrespondent", (2,))}
    assert not OA.faellig(o["befunde"], {}, {1}, {2}, 100) and not OA.faellig(o["befunde"], {}, set(), set(), 0)
    fragen, arbeit = OA.teilen(o, {}, set())
    assert [b["id"] for b in fragen] == ["ordnung_sensibel"]
    assert {x["id"]: x["text"] for x in arbeit}[1] == "Fehlende Angaben werden ergänzt: Tag"
    auto = {"ordnung_posteingang": {"1": "2026-12-29T10:00:00"}, "ordnung_ohne_korr": {"2": "2026-12-29T10:00:00"}}
    assert not OA.faellig(o["befunde"], auto, set(), set(), 100)  # nie zweimal
    fragen, arbeit = OA.teilen(o, auto, {2})  # an 2 arbeitet Claude noch
    assert [b["id"] for b in fragen] == ["ordnung_sensibel", "ordnung_posteingang"] and [x["id"] for x in arbeit] == [2]
    OA.auto_kuerzen(auto, [], {2})
    assert auto == {"ordnung_ohne_korr": {"2": "2026-12-29T10:00:00"}}


def test_doppel_nur_ganze_gruppen():
    o = _o(_dok(1, "Gleich"), _dok(2, "Gleich"))
    x = OA.faellig(o["befunde"], {}, set(), set(), 100)
    assert x[0]["was"] == "doppel" and x[0]["gruppen"] == [[1, 2]]
    assert not OA.faellig(o["befunde"], {}, {1}, set(), 100)
    assert OA.teilen(o, {"ordnung_doppelt": {"1": "z"}}, set())[0] == []
    assert OA.teilen(o, {"ordnung_doppelt": {"1": "z", "2": "z"}}, set())[0][0]["doppel_gruppen"] == [[1, 2]]


@pytest.mark.asyncio
async def test_ablauf_von_selbst(hass, paperless, webdav, monkeypatch):
    kern = await einrichten(hass, paperless, webdav)
    od = kern.ordnung
    doks = [_dok(1, tags=[1]), _dok(2, correspondent=None), _dok(4, correspondent=None)]
    for d in doks:
        paperless.dokumente[d["id"]] = {**d, "content": "Text"}

    async def inventar(_pl):
        return {**INV, "dokumente": [dict(d) for d in doks]}

    monkeypatch.setattr(od, "_inventar", inventar)
    erg = await dienst(hass, "paperless_pruefen")
    assert erg["ok"] and erg["offen"] == 0 and erg["in_arbeit"] == 3, erg
    auftraege = {f["schluessel"]: f["auftraege"] for f in od._fragen()}
    assert set(auftraege) == {"pl-ordnung_posteingang", "pl-ordnung_ohne_korr"}
    assert all(a["auto"] and a["status"] == "faellig" for x in auftraege.values() for a in x)
    z = kern.zaehler()
    assert z["claude_offen"] == 0 and z["paperless_offen"] == 0  # solange Claude arbeitet, ist nichts zu tun
    sicht = await dienst(hass, "ordnung_daten")
    assert not sicht["ordnung"]["befunde"] and len(sicht["ordnung"]["arbeit"]) == 3
    await dienst(hass, "paperless_pruefen")
    assert all(len(f["auftraege"]) == 1 for f in od._fragen())  # kein zweiter Auftrag

    # Claude: 1 vollständig, 2 soll so bleiben, 4 bleibt offen
    doks[0]["tags"] = [2]
    for x in auftraege.values():
        x[0].update(status="beantwortet", paperless_stand="fertig", paperless_plan={"vorschlaege": [], "so_lassen": []})
    auftraege["pl-ordnung_ohne_korr"][0]["paperless_plan"]["so_lassen"] = [{"paperless_id": 2, "grund": "eigenes Foto"}]
    erg = await dienst(hass, "paperless_pruefen")
    assert erg["offen"] == 1 and erg["in_arbeit"] == 0 and od.daten["ausnahmen"] == {"ordnung_ohne_korr": [2]}
    assert all(x[0]["gelesen"] for x in auftraege.values())  # steht nur noch unter „Erledigt“
    sicht = await dienst(hass, "ordnung_daten")
    assert [d["id"] for d in sicht["ordnung"]["befunde"][0]["dokumente"]] == [4]
    assert kern.zaehler()["paperless_offen"] == 1

    # deine Antwort
    assert (await dienst(hass, "ordnung_beantworten", hinweis_id="ordnung_ohne_korr", antwort="ignoriert"))["ok"]
    assert kern.zaehler()["paperless_offen"] == 0
    assert not (await dienst(hass, "ordnung_beantworten", hinweis_id="strom_x", antwort="erledigt"))["ok"]
    erg = await dienst(hass, "paperless_aufraeumen", aktion="ausnehmen", befund="ordnung_ohne_korr", dokumente=[4])
    assert erg["ok"] and not od.sicht["fragen"]
    importe = (await dienst(hass, "ordnung_daten", bereich="importe"))["importe"]
    assert [x["id"] for x in importe] == [4, 2, 1] and importe[0]["typ"] == "Rechnung"


@pytest.mark.asyncio
async def test_vorschlag_bleibt_eine_frage(hass, paperless, webdav):
    kern = await einrichten(hass, paperless, webdav)
    kern.daten["fragen"]["f1"] = {"id": "f1", "herkunft": ALT_HERKUNFT, "schluessel": "pl-ordnung_ohne_tag", "auftraege": [
        {"id": "q1", "auto": True, "status": "beantwortet", "paperless": {"was": "tags", "dokumente": [1]},
         "paperless_plan": {"vorschlaege": [{"art": "tag", "name": "Muster", "dokumente": [1]}]}}]}
    await kern.ordnung.async_laden()
    assert kern.daten["fragen"]["f1"]["herkunft"] == HERKUNFT and kern.ordnung.offen == 1
    kern.ordnung._abschliessen()
    assert not kern.daten["fragen"]["f1"]["auftraege"][0].get("gelesen")
    kern.daten["fragen"]["f1"]["auftraege"][0]["paperless_plan"]["vorschlaege"][0]["verworfen"] = "ja"
    kern.ordnung._abschliessen()
    assert kern.daten["fragen"]["f1"]["auftraege"][0]["gelesen"] and kern.ordnung.offen == 0


@pytest.mark.asyncio
async def test_zusammenfuehren_ueber_den_dienst(hass, paperless, webdav, monkeypatch):
    from paperless_fake import FakePaperless
    from custom_components.pebs_assistent import zusammenfuehren

    kern = await einrichten(hass, paperless, webdav)
    monkeypatch.setattr(zusammenfuehren, "TAKT_S", 0.0)
    p = FakePaperless(verzoegerung=1)
    werke, werk = p.objekt("correspondents", "Stadtwerke Musterstadt"), p.objekt("correspondents", "Stadtwerk Musterstadt")
    p.dok(korr=werk)

    async def nichts(*_a):
        return None

    monkeypatch.setattr(kern.ordnung, "_anfrage", lambda: p)
    monkeypatch.setattr(kern.ordnung, "_pruefen_still", nichts)
    was = {"art": "korrespondent", "von": [f"#{werk}"], "nach": f"#{werke}"}
    erg = await dienst(hass, "paperless_zusammenfuehren", **was, probelauf=True)
    assert erg["ok"] and erg["schritte"] and not p.schreiben, erg
    erg = await dienst(hass, "paperless_zusammenfuehren", **was)
    assert erg["ok"] and werk not in p.korr and {d["correspondent"] for d in p.docs.values()} == {werke}
    erg = await dienst(hass, "paperless_zusammenfuehren", art="korrespondent", von=["Gibt es nicht"], nach=f"#{werke}")
    assert not erg["ok"] and "nicht (mehr)" in erg["fehler"]
