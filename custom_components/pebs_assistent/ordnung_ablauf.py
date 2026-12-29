"""Paperless-Ordnung (ab 1.105.0): was von selbst läuft und was eine Frage an dich ist – reine Logik ohne Home Assistant.

Wunsch des Nutzers (29.12.2026): In der Paperless-Ansicht gibt es nichts zu entscheiden. Claude räumt von selbst auf;
solange an einem Dokument gearbeitet wird, steht dort nur „wird gerade …“. Erst was Claude nicht klären konnte, wird eine
Frage unter „Zu tun“ im Persönlichen Assistenten. Alles andere landet gleich unter „Erledigt“.

``auto`` = Befund → {Paperless-Kennung: Zeitpunkt}: Dokumente, die Claude dafür schon einmal bekommen hat. Sie sind erst
danach eine Frage. ``belegt`` = Dokumente, an denen gerade gearbeitet wird (Import, Auswertung, laufender Auftrag).
"""

from __future__ import annotations

from typing import Any

from . import hinweise
from . import ordnung

# Was gerade passiert, je Befund (Karte Paperless-Ordnung, „Gerade in Arbeit“)
ARBEIT = {
    "ordnung_posteingang": "Fehlende Angaben werden ergänzt", "ordnung_dateiname": "Titel wird erstellt",
    "ordnung_unplausibel": "Datum wird geprüft", "ordnung_doppelt": "Wird auf Doppel geprüft",
    "ordnung_ohne_typ": "Dokumenttyp wird zugeordnet", "ordnung_ohne_korr": "Absender wird zugeordnet",
    "ordnung_ohne_tag": "Tags werden vergeben",
}
FEHLT = {"korrespondent": "Absender", "dokumenttyp": "Dokumenttyp", "tag": "Tag", "titel": "Titel"}
AUTO_JE_TAG = 100  # Dokumente, die Claude am Tag von selbst bekommt


def auto_kuerzen(auto: dict[str, dict[str, str]], befunde: list[dict[str, Any]], belegt: set[int]) -> None:
    """Was nicht mehr im Befund steht (und nicht in Arbeit ist), vergessen – kommt es wieder, bekommt Claude es neu."""
    da = {b["id"]: {int(d["id"]) for d in b.get("dokumente") or []} for b in befunde}
    for bid in list(auto):
        auto[bid] = {k: v for k, v in auto[bid].items() if int(k) in da.get(bid, set()) or int(k) in belegt}
        if not auto[bid]:
            del auto[bid]


def heute_schon(auto: dict[str, dict[str, str]], heute: str) -> int:
    return sum(1 for x in auto.values() for z in x.values() if str(z)[:10] == heute)


def faellig(befunde: list[dict[str, Any]], auto: dict[str, dict[str, str]], belegt: set[int], jung: set[int],
            frei: int) -> list[dict[str, Any]]:
    """Aufträge, die jetzt von selbst an Claude gehen: [{befund, was, dokumente, gruppen}] – je Dokument und Befund nur
    einmal, nichts, woran gerade gearbeitet wird oder was eben erst ankam (``jung``), höchstens ``frei`` Dokumente."""
    aus = []
    for b in befunde:
        was = (b.get("aktion") or {}).get("was")
        if not was or frei <= 0:
            continue
        schon = {int(k) for k in auto.get(b["id"]) or {}}
        sperre = belegt | jung
        if was == "doppel":
            gruppen = []
            for g in b.get("doppel_gruppen") or []:
                if set(g) - schon and not set(g) & sperre and len(g) <= frei:
                    gruppen.append(list(g))
                    frei -= len(g)
            ids = [n for g in gruppen for n in g]
        else:
            gruppen = []
            ids = [int(d["id"]) for d in b.get("dokumente") or [] if int(d["id"]) not in schon | sperre][:frei]
            frei -= len(ids)
        if ids:
            aus.append({"befund": b, "was": was, "dokumente": ids, "gruppen": gruppen})
    return aus


def ohne_belege(o: dict[str, Any], belege: set[int]) -> int:
    """Ab 1.106.0: Kassenbelege mit offenem Belegformular (peBs Einkäufe) aus allen Befunden nehmen – weder Claude noch
    du sollt dort etwas an ihnen ergänzen, solange das Formular offen ist. Ändert ``o``; Rückgabe: wie viele Einträge
    herausfielen."""
    if not belege:
        return 0
    weg = 0
    bleiben = []
    for b in o.get("befunde") or []:
        doks = b.get("dokumente")
        if not isinstance(doks, list) or not doks:
            bleiben.append(b)
            continue
        rest = [d for d in doks if int(d.get("id") or 0) not in belege]
        n = len(doks) - len(rest)
        if n:
            weg += n
            b["dokumente"] = rest
            b["anzahl"] = max(len(rest), int(b.get("anzahl") or 0) - n)
            if "beispiele" in b:
                b["beispiele"] = rest[:8]
            if b.get("id") == "ordnung_posteingang":
                b["text"] = ordnung.eingang_text(rest)
            if "doppel_gruppen" in b:
                b["doppel_gruppen"] = [g for g in b["doppel_gruppen"] if not set(g) & belege]
        if rest:
            bleiben.append(b)
    if weg:
        o["befunde"] = bleiben
    return weg


def teilen(o: dict[str, Any], auto: dict[str, dict[str, str]], belegt: set[int]
           ) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    """Befunde aufteilen in (Fragen an dich, gerade in Arbeit). Befunde ohne Auftrag für Claude (Zugangsdaten, fast
    gleiche Namen, unbenutzte Tags) sind immer Fragen; bei den übrigen nur Dokumente, die Claude schon hatte."""
    fragen, arbeit = [], []
    for b in o.get("befunde") or []:
        if not b.get("aktion"):
            fragen.append(b)
            continue
        schon = {int(k) for k in auto.get(b["id"]) or {}}
        gruppen = [g for g in b.get("doppel_gruppen") or [] if set(g) <= schon and not set(g) & belegt]
        frei = {n for g in gruppen for n in g} if b["aktion"].get("was") == "doppel" else schon - belegt
        meine = [d for d in b.get("dokumente") or [] if int(d["id"]) in frei]
        for d in b.get("dokumente") or []:
            if int(d["id"]) not in frei:
                fehlt = ", ".join(FEHLT[f] for f in d.get("fehlt") or [] if f in FEHLT)
                arbeit.append({"id": int(d["id"]), "titel": d.get("titel") or "", "befund": b["id"],
                               "text": ARBEIT.get(b["id"], "Wird bearbeitet") + (f": {fehlt}" if fehlt else "")})
        if meine:
            neu = {**b, "anzahl": len(meine), "dokumente": meine, "beispiele": meine[:8]}
            if "doppel_gruppen" in b:
                neu["doppel_gruppen"] = gruppen
            if b["id"] == "ordnung_posteingang":
                neu["text"] = ordnung.eingang_text(meine)
            fragen.append(neu)
    return fragen, arbeit


def hinweise_bauen(fragen: list[dict[str, Any]], antworten: dict[str, Any], heute: str) -> list[dict[str, Any]]:
    """Zu jeder Frage der Stand deiner Antwort (offen, später, erledigt …) – wie die Hinweise der peBs-Karten."""
    aus = []
    for b in fragen:
        a = antworten.get(b["id"])
        st = hinweise.stand(a, heute)
        if a and a.get("neu_dazu"):
            st["neu_dazu"] = len(a["neu_dazu"])
        aus.append({"id": b["id"], "bereich": "ordnung", "titel": f"Paperless: {b['titel']} ({b['anzahl']})",
                    "text": b.get("text") or "", "schwere": b.get("schwere") or "niedrig",
                    "beispiele": b.get("beispiele") or [], "antwort": st if a else None, "offen": st["offen"]})
    return aus


def vorschlaege_offen(a: dict[str, Any]) -> bool:
    return any(not v.get("erledigt") and not v.get("verworfen")
               for v in (a.get("paperless_plan") or {}).get("vorschlaege") or [])


def fertig(a: dict[str, Any]) -> bool:
    """Ein von selbst erteilter Auftrag, an dem es für dich nichts zu sehen gibt: beantwortet, eingetragen, ohne Fehler
    und ohne offenen Vorschlag."""
    return bool(a.get("auto") and a.get("status") == "beantwortet" and a.get("paperless_stand") != "laeuft"
                and not (a.get("paperless_ergebnis") or {}).get("fehler") and not vorschlaege_offen(a))
