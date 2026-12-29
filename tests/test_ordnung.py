"""Paperless-Ordnung: fast gleiche Einträge finden und zusammenführen (ab 1.12.0) – mit erfundenen Beispielen."""

from __future__ import annotations

import asyncio
import importlib
import importlib.util
import sys
import types

import pytest
HEUTE = "2026-12-05"
from paperless_fake import FakePaperless, Sitzung

from custom_components.pebs_assistent import zusammenfuehren as aufraeumen, ordnung


def inventar():
    docs = [
        {"id": 1, "title": "Abschlag Strom", "created": "2025-05-01", "added": "2025-05-02", "correspondent": 1,
         "document_type": 1, "tags": [1], "original_file_name": "a.pdf"},
        {"id": 2, "title": "Jahresrechnung Strom", "created": "2025-06-01", "added": "2025-06-02", "correspondent": 1,
         "document_type": 1, "tags": [1], "original_file_name": "b.pdf"},
        {"id": 3, "title": "Zählerwechsel", "created": "2025-07-01", "added": "2025-07-02", "correspondent": 2,
         "document_type": 2, "tags": [2], "original_file_name": "c.pdf"},
    ]
    return {"url": "https://paperless.example", "dokumente": docs,
            "tags": [{"id": 1, "name": "Photovoltaik", "is_inbox_tag": False},
                     {"id": 2, "name": "PV", "is_inbox_tag": False}],
            "typen": [{"id": 1, "name": "Rechnung"}, {"id": 2, "name": "Rechnungen"}],
            "korrespondenten": [{"id": 1, "name": "Stadtwerke Musterstadt"}, {"id": 2, "name": "Stadtwerk Musterstadt"}],
            "felder": [], "speicherpfade": [], "ansichten": []}


def test_gruppen_haben_kennung_und_art():
    befunde = {b["id"]: b for b in ordnung.analysieren(inventar(), HEUTE)["befunde"]}
    tags = befunde["ordnung_aehnliche_tags"]["gruppen"]
    assert tags == [[{"name": "Photovoltaik", "anzahl": 2, "id": 1, "art": "tag"},
                     {"name": "PV", "anzahl": 1, "id": 2, "art": "tag"}]]
    namen = befunde["ordnung_aehnliche_namen"]
    assert namen["anzahl"] == 2
    arten = {g[0]["art"]: g for g in namen["gruppen"]}
    assert set(arten) == {"typ", "korrespondent"}
    assert [(x["id"], x["anzahl"]) for x in arten["korrespondent"]] == [(1, 2), (2, 1)]
    assert all(x["art"] == g[0]["art"] for g in namen["gruppen"] for x in g)


def test_objekt_finden():
    objekte = [{"id": 1, "name": "Stadtwerke Musterstadt"}, {"id": 2, "name": "stadtwerk musterstadt"},
               {"id": 3, "name": "2024"}, {"id": 2024, "name": "Anderes"}]
    assert ordnung.objekt_finden(objekte, "#2")["name"] == "stadtwerk musterstadt"
    assert ordnung.objekt_finden(objekte, "Stadtwerk Musterstadt")["id"] == 2  # ohne Groß-/Kleinschreibung
    assert ordnung.objekt_finden(objekte, "2024")["id"] == 3  # ohne # ist es ein Name, keine Kennung
    assert ordnung.objekt_finden(objekte, "#2024")["id"] == 2024
    with pytest.raises(ordnung.OrdnungsFehler, match="nicht \\(mehr\\)"):
        ordnung.objekt_finden(objekte, "Musterwerke")
    with pytest.raises(ordnung.OrdnungsFehler):
        ordnung.objekt_finden(objekte, "")
    doppelt = [{"id": 5, "name": "Bank"}, {"id": 6, "name": "Bank"}]
    with pytest.raises(ordnung.OrdnungsFehler, match="nicht eindeutig"):
        ordnung.objekt_finden(doppelt, "Bank")


def test_pruefen_schuetzt_posteingang_und_gleiche():
    a, b = {"id": 1, "name": "Posteingang", "is_inbox_tag": True}, {"id": 2, "name": "Eingang", "is_inbox_tag": False}
    with pytest.raises(ordnung.OrdnungsFehler, match="Posteingangs-Tag"):
        ordnung.zusammenfuehren_pruefen("tag", a, b)
    ordnung.zusammenfuehren_pruefen("tag", b, a)  # in den Posteingangs-Tag hinein ist erlaubt
    with pytest.raises(ordnung.OrdnungsFehler, match="soll bleiben"):
        ordnung.zusammenfuehren_pruefen("korrespondent", b, dict(b))
    with pytest.raises(ordnung.OrdnungsFehler, match="Unbekannte Art"):
        ordnung.zusammenfuehren_pruefen("speicherpfad", a, b)


def test_zusammenfassung():
    e = {"von": "Stadtwerk Musterstadt", "nach": "Stadtwerke Musterstadt"}
    assert ordnung.zusammenfassung("korrespondent", [{**e, "dokumente": 1, "geloescht": True}]) == (
        "1 Dokument hat jetzt den Korrespondenten „Stadtwerke Musterstadt“, „Stadtwerk Musterstadt“ ist gelöscht.")
    assert "3 Dokumente haben jetzt den Tag" in ordnung.zusammenfassung("tag", [{**e, "dokumente": 3, "geloescht": True}])
    assert "hatte keine Dokumente und ist gelöscht" in ordnung.zusammenfassung(
        "typ", [{**e, "dokumente": 0, "geloescht": True}])
    assert ordnung.zusammenfassung("typ", [{**e, "dokumente": 2}], probelauf=True).startswith(
        "Probelauf: 2 Dokumente würden den Dokumenttyp „Stadtwerke Musterstadt“ bekommen")
    assert "bleibt deshalb stehen" in ordnung.zusammenfassung("korrespondent", [{**e, "dokumente": 2, "rest": 1}])
    assert ordnung.zusammenfassung("tag", [{**e, "fehler": "Paperless antwortet mit Fehler 500."}]) == (
        "„Stadtwerk Musterstadt“: Paperless antwortet mit Fehler 500.")


# ---------------------------------------------------------------- Vorschläge erst, solange sie nicht erledigt sind (1.12.2)

def _vorschlaege(inv, wort):
    return [v for v in ordnung.analysieren(inv, HEUTE)["vorschlaege"] if wort in v]


def test_workflows_kurz():
    roh = [{"id": 7, "name": "Versorger", "enabled": False, "triggers": [{"type": 2}],
            "actions": [{"type": 1, "assign_document_type": 1, "assign_tags": [2, 1]}, {"type": 1, "assign_tags": [3]}]},
           {"id": 8, "name": None, "actions": None}]
    assert ordnung.workflows_kurz(roh) == [
        {"id": 7, "name": "Versorger", "aktiv": False, "typen": [1], "tags": [1, 2, 3]},
        {"id": 8, "name": "", "aktiv": True, "typen": [], "tags": []}]
    assert ordnung.workflows_kurz(None) == []


def test_vorschlag_workflows_nur_ohne_aktiven_rechnungs_workflow():
    inv = inventar()
    assert _vorschlaege(inv, "Workflows:")  # Workflows nicht gelesen (ältere Übersicht) → Vorschlag bleibt
    inv["workflows"] = []
    assert _vorschlaege(inv, "Workflows:")
    inv["workflows"] = ordnung.workflows_kurz([{"id": 7, "name": "Speicherpfad", "enabled": True,
                                               "actions": [{"type": 1, "assign_storage_path": 4}]}])
    assert _vorschlaege(inv, "Workflows:")  # setzt keinen Typ „Rechnung“
    inv["workflows"] = ordnung.workflows_kurz([{"id": 8, "name": "Stromrechnung", "enabled": True,
                                               "actions": [{"type": 1, "assign_document_type": 1}]}])
    assert not _vorschlaege(inv, "Workflows:")
    inv["workflows"][0]["aktiv"] = False
    assert _vorschlaege(inv, "Workflows:")


def test_vorschlag_grundsteuer_je_nach_stand():
    inv = inventar()
    assert [v[:22] for v in _vorschlaege(inv, "Grundsteuer")] == ["Dokumenttyp „Bescheid“"]
    inv["tags"].append({"id": 9, "name": "Grundsteuer", "is_inbox_tag": False})
    inv["typen"].append({"id": 9, "name": "Bescheid"})
    gs = _vorschlaege(inv, "Grundsteuer")
    assert len(gs) == 1 and "noch kein Bescheid" in gs[0]
    inv["dokumente"].append({"id": 4, "title": "Bescheid Musterdorf", "created": "2025-03-01", "added": "2025-03-02",
                             "correspondent": None, "document_type": 9, "tags": [9], "original_file_name": "d.pdf"})
    assert _vorschlaege(inv, "Grundsteuer") == []


def test_vorschlag_grundsteuer_erledigt_auch_ueber_typ():
    inv = inventar()
    inv["typen"].append({"id": 5, "name": "Grundsteuerbescheid"})
    inv["dokumente"].append({"id": 4, "title": "Messbescheid Musterstadt", "created": "2025-03-01",
                             "added": "2025-03-02", "correspondent": None, "document_type": 5, "tags": [],
                             "original_file_name": "e.pdf"})
    assert _vorschlaege(inv, "Grundsteuer") == []


def _befund(*ids, anzahl=None):
    return {"befunde": [{"id": "ordnung_posteingang", "anzahl": anzahl or len(ids), "dokumente": [{"id": i} for i in ids]}]}


def test_wieder_offen_mit_gemerkten_dokumenten():
    o = _befund(1, 2, 3)
    assert ordnung.gesehen(o, "ordnung_posteingang") == [1, 2, 3]
    assert ordnung.gesehen(o, "strom_x") is None and ordnung.gesehen(_befund(1, anzahl=5), "ordnung_posteingang") is None
    a = {"status": "erledigt", "zeit": "2026-01-10T09:00:00+01:00", "dokumente": [1, 2, 3], "notiz": "ok"}
    assert ordnung.wieder_offen(o, {}, {"ordnung_posteingang": a}, "Z") == {}
    neu = ordnung.wieder_offen(_befund(3, 4), {}, {"ordnung_posteingang": a}, "Z")
    assert neu == {"ordnung_posteingang": {"status": "offen", "zeit": "Z", "von": "neu", "neu_dazu": [4], "notiz": "ok"}}
    # schon wieder offen, ignoriert oder nicht beantwortet: nichts zu tun
    for b in (neu["ordnung_posteingang"], {**a, "status": "ignoriert"}, {**a, "status": "abgelehnt"}, None):
        assert ordnung.wieder_offen(_befund(3, 4), {}, {"ordnung_posteingang": b}, "Z") == {}


def test_wieder_offen_alte_antwort_nach_eingang():
    inv = {"dokumente": [{"id": 1, "added": "2026-01-10T07:00:00Z"}, {"id": 2, "added": "2026-01-10T09:30:00+01:00"},
                         {"id": 3}]}
    a = {"status": "erledigt", "zeit": "2026-01-10T09:00:00+01:00"}
    assert ordnung.wieder_offen(_befund(1, 2, 3), inv, {"ordnung_posteingang": a}, "Z")["ordnung_posteingang"][
        "neu_dazu"] == [2]
    assert ordnung.wieder_offen(_befund(1, 3), inv, {"ordnung_posteingang": a}, "Z") == {}


def test_posteingang_je_dokument_was_fehlt():
    """Ab 1.33.0: Fakten je Dokument – was gesetzt ist, was fehlt, welcher Tag passt und woran das gezählt ist."""
    tags = [{"id": 1, "name": "Einkauf"}, {"id": 2, "name": "HA-Import"}, {"id": 9, "name": "_neu", "is_inbox_tag": True}]
    docs = [{"id": i, "title": f"Bon {i}", "created": "2026-12-01", "correspondent": 1, "document_type": 1, "tags": t}
            for i, t in ((1, [1]), (2, [1, 2]), (3, [2]), (4, [9, 2]), (5, [9, 1]))]
    docs.append({"id": 6, "title": "Brief", "created": "2026-12-01", "correspondent": None, "document_type": None, "tags": [9]})
    inv = {"url": "https://paperless.example", "dokumente": docs, "tags": tags,
           "typen": [{"id": 1, "name": "Kassenbon"}], "korrespondenten": [{"id": 1, "name": "Laden Muster"}]}
    b = next(x for x in ordnung.analysieren(inv, "2026-12-28")["befunde"] if x["id"] == "ordnung_posteingang")
    d = {x["id"]: x for x in b["dokumente"]}
    assert b["anzahl"] == 3 and "Meist" not in b["text"]
    assert d[4]["fehlt"] == ["tag"] and d[4]["korrespondent"] == "Laden Muster" and d[4]["typ"] == "Kassenbon"
    assert d[4]["tag_auswahl"] == {"tags": [{"id": 1, "name": "Einkauf", "anzahl": 3}], "von": 3, "grund": "absender_typ"}
    assert d[5]["fehlt"] == [] and d[5]["tags"] == ["Einkauf"]
    assert d[6]["fehlt"] == ["korrespondent", "dokumenttyp", "tag"] and "tag_auswahl" not in d[6]
    assert "ein inhaltlicher Tag bei 2" in b["text"] and "Vollständig: 1." in b["text"]


def test_importe_neueste_zuerst():
    inv = {"typen": [{"id": 1, "name": "Kassenzettel"}], "korrespondenten": [{"id": 2, "name": "Muster Markt"}],
           "tags": [{"id": 3, "name": "Lebensmittel"}, {"id": 4, "name": "Posteingang", "is_inbox_tag": True}],
           "dokumente": [{"id": 10, "title": "Alt", "added": "2026-01-02T10:00:00+01:00"},
                         {"id": 12, "title": "Ohne Zeit"},
                         {"id": 11, "title": "Neu", "added": "2026-02-02T10:00:00Z", "created": "2026-02-01",
                          "document_type": 1, "correspondent": 2, "tags": [3, 4]}]}
    liste = ordnung.importe(inv)
    assert [x["id"] for x in liste] == [11, 10, 12] and ordnung.importe({}) == []
    assert (liste[0]["typ"], liste[0]["korrespondent"], liste[0]["tags"]) == ("Kassenzettel", "Muster Markt", ["Lebensmittel"])
