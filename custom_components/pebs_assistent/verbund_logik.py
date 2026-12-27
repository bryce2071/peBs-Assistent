"""peBs-Verbund (ab 1.69.0): Regeln der Zentrale ohne Home Assistant – Bezüge, dieselbe Sache, Kurzzeile, Texte.

Jede peBs-Integration mit Meldungen, Aufgaben oder Fragen meldet ihre Einträge mit Bezügen (``art:wert``, siehe
docs/verbund.md). Die Zentrale verknüpft Einträge verschiedener Integrationen:

- **dieselbe Sache** (wird gemeinsam erledigt): gleiches Thema und mindestens ein gemeinsamer starker Bezug – oder von
  Hand bestätigt (Vorschlag);
- **verwandt** (wird nur angezeigt): mindestens ein gemeinsamer starker Bezug.

Claude-Fragen und Aufgaben, die aus einem Eintrag entstanden sind, hängen an seinem Schlüssel (Baustein
„Weitergeben“) und werden mit ihm erledigt.
"""

from __future__ import annotations

from datetime import date
import re
from typing import Any

STARK = frozenset({"buchung", "vertrag", "bestellnr", "vertragsnr", "rechnungsnr", "paperless", "mail", "dokument",
                   "eintrag", "aufgabe"})
SCHWACH = frozenset({"haendler", "konto", "person", "betrag", "produkt"})
STATUS = ("offen", "erledigt", "ignoriert", "spaeter")
GESCHLOSSEN = ("erledigt", "ignoriert")
MAX_BEZUEGE = 80
_ART = re.compile(r"^[a-z_]{2,20}$")
_WERT = re.compile(r"^[^\s<>\"'`]{1,120}$")


def bezug_sauber(t: Any) -> str | None:
    """„art:wert“ prüfen und vereinheitlichen (Art klein, Nummern groß und ohne Leerzeichen); sonst None."""
    art, _, wert = str(t or "").strip().partition(":")
    art = art.strip().lower()
    wert = wert.strip()
    if not _ART.match(art) or not wert:
        return None
    if art in ("bestellnr", "vertragsnr", "rechnungsnr"):
        wert = re.sub(r"\s+", "", wert).upper()
    if art in SCHWACH:
        wert = wert.lower()
    if not _WERT.match(wert):
        return None
    return f"{art}:{wert}"


def bezuege_sauber(liste: Any) -> list[str]:
    if not isinstance(liste, (list, tuple)):
        return []
    return list(dict.fromkeys(b for b in (bezug_sauber(x) for x in liste[: MAX_BEZUEGE * 2]) if b))[:MAX_BEZUEGE]


def stark(bezuege: list[str]) -> set[str]:
    return {b for b in bezuege if b.split(":", 1)[0] in STARK}


def schluessel(herkunft: str, eintrag_id: str) -> str:
    return f"{herkunft}|{eintrag_id}"


def gleiche_sache(a: dict[str, Any], b: dict[str, Any], links: set[frozenset[str]] | None = None) -> bool:
    """Werden a und b gemeinsam erledigt? Nie innerhalb einer Integration (dort sind es verschiedene Hinweise)."""
    if a.get("herkunft") == b.get("herkunft"):
        return False
    ka, kb = schluessel(a["herkunft"], a["id"]), schluessel(b["herkunft"], b["id"])
    if links and frozenset((ka, kb)) in links:
        return True
    if a.get("schluessel") and f"eintrag:{a['schluessel']}" in (b.get("bezuege") or []):
        return True  # b ist aus a entstanden
    if b.get("schluessel") and f"eintrag:{b['schluessel']}" in (a.get("bezuege") or []):
        return True
    thema = str(a.get("thema") or "")
    if not thema or thema != str(b.get("thema") or ""):
        return False
    # ab 1.72.3: tragen beide ein Datum, liegen sie nah beieinander – zwei Beitragserhöhungen desselben Vertrags in
    # verschiedenen Jahren sind zwei Sachen
    ta, tb = _tag(a.get("datum")), _tag(b.get("datum"))
    if ta and tb and abs((ta - tb).days) > GLEICH_TAGE:
        return False
    return bool(stark(a.get("bezuege") or []) & stark(b.get("bezuege") or []))


GLEICH_TAGE = 120


def _tag(t: Any) -> date | None:
    try:
        return date.fromisoformat(str(t or "")[:10])
    except ValueError:
        return None


def verwandt(a: dict[str, Any], b: dict[str, Any]) -> bool:
    return a.get("herkunft") != b.get("herkunft") and bool(
        stark(a.get("bezuege") or []) & stark(b.get("bezuege") or []))


def datum_de(iso: Any) -> str:
    t = str(iso or "")[:10]
    return f"{t[8:10]}.{t[5:7]}.{t[:4]}" if re.fullmatch(r"\d{4}-\d{2}-\d{2}", t) else ""


def status_text(status: str, name: str = "", zeit: Any = None) -> str:
    """„erledigt in peBs Bestellliste am 20.12.2026“ bzw. „offen“."""
    wort = {"erledigt": "erledigt", "ignoriert": "ignoriert", "spaeter": "später"}.get(status, "offen")
    if wort == "offen":
        return "offen"
    am = datum_de(zeit)
    return " ".join(x for x in (wort, f"in {name}" if name else "", f"am {am}" if am else "") if x)


def _zahl_treffer(g: dict[str, Any]) -> int:
    """Treffer einer Gruppe – gebündelte (ab 1.73.2) zählen mit ihrer ``anzahl``."""
    return sum(max(1, int(t.get("anzahl") or 1)) if isinstance(t, dict) else 1 for t in g.get("treffer") or [])


BUENDELN_AB = 3  # ab so vielen Treffern mit gleichem Titel eine Zeile


def _tag_de(t: Any) -> str:
    s = str(t or "")[:10]
    return f"{s[8:10]}.{s[5:7]}.{s[:4]}" if re.fullmatch(r"\d{4}-\d{2}-\d{2}", s) else ""


def _euro_de(x: float) -> str:
    return f"{x:,.2f}".replace(",", "§").replace(".", ",").replace("§", ".") + " €"


def buendeln(treffer: list[dict[str, Any]], ab: int = BUENDELN_AB) -> list[dict[str, Any]]:
    """Ab 1.73.2: Treffer einer Integration mit gleichem Titel (z. B. „Kosten: Haus · Versicherung“ je Zahlung eines
    Vertrags) ab ``ab`` Stück als eine Zeile: „12 Einträge vom … bis …, zusammen … €“, ``anzahl`` = wie viele, Link
    und Stand des neuesten. Die Reihenfolge bleibt (die Zeile steht, wo der erste stand)."""
    je: dict[str, list[dict[str, Any]]] = {}
    for t in treffer:
        je.setdefault(str(t.get("titel") or ""), []).append(t)
    aus: list[dict[str, Any]] = []
    fertig: set[str] = set()
    for t in treffer:
        titel = str(t.get("titel") or "")
        liste = je[titel]
        if not titel or len(liste) < ab:
            aus.append(t)
            continue
        if titel in fertig:
            continue
        fertig.add(titel)
        tage = sorted(str(x.get("datum"))[:10] for x in liste if _tag_de(x.get("datum")))
        betraege = [x.get("betrag") for x in liste]
        neu = max(liste, key=lambda x: str(x.get("datum") or ""))
        text = f"{len(liste)} Einträge" + (f" vom {_tag_de(tage[0])} bis {_tag_de(tage[-1])}" if tage else "")
        summe = None
        if all(isinstance(b, (int, float)) and not isinstance(b, bool) for b in betraege):
            summe = round(sum(betraege), 2)
            gleich = all(b <= 0 for b in betraege) or all(b >= 0 for b in betraege)
            text += f", zusammen {_euro_de(abs(summe) if gleich else summe)}"
        aus.append({**neu, "text": text, "anzahl": len(liste), "betrag": summe})
    return aus


def kurz(gruppen: list[dict[str, Any]]) -> str:
    """Kurzzeile: „Bestellliste 2 · Dokumente · Claude-Fragen“ (Namen ohne „peBs “, gleiche Namen zusammen)."""
    zaehl: dict[str, int] = {}
    for g in gruppen:
        n = _zahl_treffer(g)
        if n:
            name = str(g.get("kurz") or g.get("name") or "").removeprefix("peBs ").strip()
            zaehl[name] = zaehl.get(name, 0) + n
    return " · ".join(f"{name} {n}" if n > 1 else name for name, n in zaehl.items())


def zusammenlegen(gruppen: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Gruppen derselben Integration (Einträge und Treffer) zu einer – Einträge zuerst."""
    aus: dict[tuple[str, str], dict[str, Any]] = {}
    for g in gruppen:
        k = (str(g.get("domain") or ""), str(g.get("name") or ""))
        if k in aus:
            aus[k]["treffer"] = list(aus[k].get("treffer") or []) + list(g.get("treffer") or [])
        else:
            aus[k] = {**g, "treffer": list(g.get("treffer") or [])}
    return list(aus.values())


def anzahl(gruppen: list[dict[str, Any]]) -> int:
    return sum(_zahl_treffer(g) for g in gruppen)


def wg_schluessel(quelle: str, eintrag_id: str) -> str:
    """Schlüssel eines Eintrags wie PebsWeitergeben.schluessel in den Karten (FNV-1a über UTF-16, Basis 36) – damit
    findet die Zentrale das Dokument bzw. die Mail des Assistenten hinter „eintrag:<Schlüssel>“ (ab 1.72.2)."""
    h = 0x811C9DC5
    roh = f"{quelle}|{eintrag_id}".encode("utf-16-le")
    for i in range(0, len(roh), 2):
        h ^= roh[i] | (roh[i + 1] << 8)
        h = (h * 0x01000193) & 0xFFFFFFFF
    ziffern = "0123456789abcdefghijklmnopqrstuvwxyz"
    aus = ""
    while True:
        h, r = divmod(h, 36)
        aus = ziffern[r] + aus
        if not h:
            return f"w{aus}"


# ------------------------------------------------------------------ Verarbeitet und weitergeleitet an (ab 1.85.0)

NICHT_GEFUNDEN = "Übergeben und dort eingelesen – einen Eintrag zu genau diesem Dokument gibt es dort aber nicht."


def posten_einsetzen(ziele: list[dict[str, Any]], domain: str, name: str, posten: list[dict[str, Any]]) -> None:
    """Ab 1.88.0: was eine Integration über ``verbund_korrektur`` zum Zurücknehmen anbietet, an die Orte hängen
    (``korrektur`` je Ort). Ein Posten mit ``treffer`` gehört zu genau diesem Ort; ein einzelner ohne gilt für das ganze
    Dokument (zurückgenommen: nur noch seine Zeile). Was keinen Ort hat, bekommt eine eigene Zeile."""
    ganz = len(posten) == 1 and not posten[0].get("treffer")
    g = next((z for z in ziele if z["domain"] == domain), None)
    if g is None:
        if not posten:
            return
        g = {"domain": domain, "name": name, "status": "ok", "text": "", "orte": []}
        ziele.append(g)
        ziele.sort(key=lambda z: str(z["name"]).lower())
    for p in posten:
        k = {x: p.get(x) for x in ("id", "weg", "weg_text", "wahl_titel", "wahl", "aktuell", "offen") if p.get(x) not in (None, "")}
        if ganz and p.get("weg"):
            g["orte"] = []
        ort = g["orte"][0] if ganz and g["orte"] else next(
            (o for o in g["orte"] if p.get("treffer") and o.get("id") == p["treffer"]), None)
        if ort is None:
            ort = {"titel": str(p.get("titel") or "")[:200], "text": "", "pfad": ""}
            g["orte"].append(ort)
        if p.get("text") and str(p["text"]) not in str(ort.get("text") or ""):
            ort["text"] = " · ".join(x for x in (str(p["text"])[:300], ort.get("text")) if x)
        ort["korrektur"] = k
    if posten:
        zustand = [o["korrektur"] for o in g["orte"] if o.get("korrektur")]
        if all(k.get("weg") for k in zustand) and len(zustand) == len(g["orte"]):
            g.update(status="weg", text="")
        elif any(k.get("offen") for k in zustand):
            g.update(status="hinweis", text="")
        elif g["status"] == "hinweis" and g["orte"]:
            g["text"] = ""


def verteilung(treffer: dict[str, dict[str, Any]], weitergaben: list[dict[str, Any]], domains: dict[str, str],
               gefragt: set[str]) -> list[dict[str, Any]]:
    """Ziele eines Dokuments, je Integration eine Gruppe: status ok | hinweis | fehler | laeuft, text (nur, wenn er
    mehr sagt als die Orte) und orte [{titel, text, pfad}].

    ``treffer``: Domain → {name, orte} (was die Integration zu genau diesem Dokument hat), ``weitergaben``: Stand der
    Weitergaben am Dokument, ``domains``: Ziel der Weitergabe → Domain, ``gefragt``: Domains, die geantwortet haben –
    nur bei ihnen heißt „keine Treffer“, dass dort nichts liegt."""
    aus: dict[str, dict[str, Any]] = {}
    for d, t in treffer.items():
        if t.get("orte"):
            aus[d] = {"domain": d, "name": t.get("name") or d, "status": "ok", "text": "", "orte": t["orte"]}
    for w in weitergaben or []:
        d = domains.get(str(w.get("ziel") or ""))
        if not d or not w.get("text"):
            continue
        stand = w.get("status") or ""
        art = stand if stand in ("ok", "hinweis", "fehler") else "laeuft"
        g = aus.get(d)
        if g is not None:
            if art != "ok":  # z. B. gerade neu übergeben oder Fehler – die Orte bleiben stehen
                g.update(status=art, text=str(w["text"]))
            continue
        text = str(w["text"])
        # „übergeben“ heißt bei diesen Zielen nur „neu eingelesen“ – ohne Treffer sagen, dass nichts eingetragen ist
        if art == "ok" and d in gefragt and "übergeben" in text:
            art, text = "hinweis", NICHT_GEFUNDEN
        aus[d] = {"domain": d, "name": w.get("name") or d, "status": art, "text": text, "orte": []}
    return sorted(aus.values(), key=lambda g: str(g["name"]).lower())
