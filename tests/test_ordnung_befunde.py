"""Befunde der Paperless-Ordnung (aus peBs Strom & Wasser übernommen) – erfundene Daten."""

from custom_components.pebs_assistent import ordnung

HEUTE = "2026-12-05"


# ---------------------------------------------------------------- Ordnung

def inventar():
    docs = [
        {"id": 1, "title": "Stromrechnung 2025", "created": "2025-05-01", "added": "2025-05-02", "correspondent": 1,
         "document_type": 1, "tags": [1], "original_file_name": "rechnung.pdf"},
        {"id": 2, "title": "Stromrechnung 2025", "created": "2025-05-01", "added": "2025-05-03", "correspondent": 1,
         "document_type": 1, "tags": [1], "original_file_name": "rechnung (1).pdf"},
        {"id": 3, "title": "2026-03-26 22-17", "created": "2026-03-26", "added": "2026-03-26", "correspondent": None,
         "document_type": None, "tags": [], "original_file_name": "2026-03-26 22-17.pdf"},
        {"id": 4, "title": "Router PIN und PUK", "created": "2026-01-10", "added": "2026-01-10", "correspondent": None,
         "document_type": None, "tags": [9], "original_file_name": "scan.pdf"},
        {"id": 5, "title": "Alte Urkunde", "created": "1971-01-01", "added": "2026-02-01", "correspondent": 1,
         "document_type": 1, "tags": [1], "original_file_name": "urkunde.pdf"},
    ]
    return {"url": "https://paperless.example", "dokumente": docs,
            "tags": [{"id": 1, "name": "Photovoltaik", "is_inbox_tag": False, "document_count": 3},
                     {"id": 2, "name": "Photovoltaikanlage", "is_inbox_tag": False, "document_count": 0},
                     {"id": 9, "name": "Posteingang", "is_inbox_tag": True, "document_count": 1}],
            "typen": [{"id": 1, "name": "Rechnung", "document_count": 3}],
            "korrespondenten": [{"id": 1, "name": "Stadtwerke Musterstadt", "document_count": 3}],
            "felder": [], "speicherpfade": [], "ansichten": []}


def test_ordnung_findet_doppel_zugangsdaten_und_posteingang():
    o = ordnung.analysieren(inventar(), HEUTE)
    befunde = {b["id"]: b for b in o["befunde"]}
    assert o["anzahl"] == 5
    assert befunde["ordnung_sensibel"]["anzahl"] == 1 and befunde["ordnung_sensibel"]["schwere"] == "hoch"
    assert befunde["ordnung_posteingang"]["anzahl"] == 1
    assert befunde["ordnung_doppelt"]["anzahl"] >= 1
    assert befunde["ordnung_dateiname"]["anzahl"] == 1
    assert befunde["ordnung_unplausibel"]["anzahl"] == 1
    assert 0 <= o["ordnungsgrad"] <= 100
    assert {x["name"] for x in o["je_typ"]} >= {"Rechnung", "ohne Typ"}


def test_ordnung_liefert_alle_dokumente_je_befund():
    """Ab 1.13.0: neben 8 Beispielen alle Dokumente eines Befunds (für die Karte zum Aufklappen und für Claude)."""
    inv = inventar()
    namen = ["PXL_20260101_1000{:02d}".format(i) for i in range(12)] + ["Screenshot_20260322_1247", "IMG_4711",
                                                                        "Scan 3", "123456789012", "Brief.pdf"]
    for i, titel in enumerate(namen):
        inv["dokumente"].append({"id": 100 + i, "title": titel, "created": "2026-01-01", "added": "2026-01-02",
                                 "correspondent": 1, "document_type": 1, "tags": [1],
                                 "original_file_name": f"{titel}.jpg"})
    inv["dokumente"].append({"id": 200, "title": "Stromrechnung Dezember 2026", "created": "2026-12-01",
                             "correspondent": 1, "document_type": 1, "tags": [1], "original_file_name": "PXL_1.jpg"})
    b = {x["id"]: x for x in ordnung.analysieren(inv, HEUTE)["befunde"]}["ordnung_dateiname"]
    assert b["anzahl"] == len(namen) + 1  # dazu „2026-03-26 22-17“ aus dem Grundbestand
    assert len(b["beispiele"]) == 8 and len(b["dokumente"]) == b["anzahl"]
    assert {d["id"] for d in b["dokumente"]} == {3} | {100 + i for i in range(len(namen))}  # 200 ist sprechend
    assert b["dokumente"][0]["url"] == "https://paperless.example/documents/3/details"
    viele = inventar()
    viele["dokumente"] += [{"id": 1000 + i, "title": f"IMG_{i}", "created": "2026-01-01"} for i in range(250)]
    b = {x["id"]: x for x in ordnung.analysieren(viele, HEUTE)["befunde"]}["ordnung_dateiname"]
    assert b["anzahl"] == 251 and len(b["dokumente"]) == ordnung.DOKUMENTE_MAX
