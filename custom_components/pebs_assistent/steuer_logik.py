"""Steuer (ab 1.66.0) – reine Logik ohne Home Assistant (testbar mit ``python -m pytest tests``).

Was für die Einkommensteuererklärung zählt, merkt sich der Assistent je Dokument bzw. Mail als Steuer-Eintrag:
relevant, Steuerjahr, Art (Beleg, Bescheinigung, Bescheid), Posten (Bereich, Betrag, Hinweis) und ob eine
Bescheinigung jedes Jahr kommt. Quellen, die erste gilt:

- von Hand in der Karte (``eintrag["steuer_hand"]``, Dienst ``steuer``),
- die Auswertung durch Claude (Feld ``steuer``; Regeln in STEUER_ANLEITUNG, kommen mit ``offene_dokumente`` und
  ``offene_auftraege`` – kein neues Einfügen der Anweisung nötig), eine Rückfrage (``auftrag_speichern`` mit
  ``steuer``) oder das einmalige Nachtragen (Dienst ``steuer_nachtragen``) – alle drei in
  ``auswertung["steuer"]``, woher in ``auswertung["steuer_von"]``,
- als Notlösung eine Aufgabe „… für die Steuererklärung vormerken“ aus der Zeit davor (``aus_aufgabe``).

Steuerjahr: Belege zählen im Jahr der Zahlung (Abflussprinzip). Hat der Abgleich mit peBs Kontoauszüge die Zahlung
gefunden, gilt deren Tag – außer bei Beiträgen in den 10 Tagen um den Jahreswechsel, dort Claudes Jahr (regelmäßig
wiederkehrende Ausgaben, § 11 Abs. 2 EStG). Bescheinigungen und Bescheide gelten für das Jahr, das sie nennen.
"""

from __future__ import annotations

from datetime import date
import re
from typing import Any

from .logik import betrag_zahl, datum_de, datum_sauber, euro_text, maskieren, txt, wahr

# Schlüssel, Name, wo er in der Steuererklärung hingehört, Symbol – in dieser Reihenfolge in Karte und Liste
BEREICHE: tuple[tuple[str, str, str, str], ...] = (
    ("einkuenfte", "Einkünfte & Bescheinigungen", "Anlage N, KAP, SO, R", "mdi:file-certificate-outline"),
    ("werbungskosten", "Werbungskosten", "Anlage N", "mdi:briefcase-outline"),
    ("vorsorge", "Versicherungen & Vorsorge", "Anlage Vorsorgeaufwand, Riester: Anlage AV", "mdi:shield-account-outline"),
    ("krankheit", "Krankheitskosten", "Anlage Außergewöhnliche Belastungen", "mdi:medical-bag"),
    ("handwerker", "Handwerker & haushaltsnahe Dienste", "Anlage Haushaltsnahe Aufwendungen", "mdi:hammer-wrench"),
    ("spenden", "Spenden & Mitgliedsbeiträge", "Anlage Sonderausgaben", "mdi:hand-heart-outline"),
    ("kinder", "Kinder", "Anlage Kind", "mdi:human-male-child"),
    ("sonstiges", "Sonstiges", "", "mdi:dots-horizontal-circle-outline"),
)
BEREICH_NAME = {k: n for k, n, _w, _i in BEREICHE}
BEREICH_REIHE = {k: i for i, (k, _n, _w, _i) in enumerate(BEREICHE)}
ARTEN = ("beleg", "bescheinigung", "bescheid")
ART_TEXT = {"beleg": "Beleg", "bescheinigung": "Bescheinigung", "bescheid": "Bescheid"}
VON = ("hand", "auswertung", "rueckfrage", "nachtrag", "aufgabe")
VON_TEXT = {"hand": "von dir eingetragen", "auswertung": "von Claude erkannt", "rueckfrage": "aus einer Rückfrage",
            "nachtrag": "von Claude nachgetragen", "aufgabe": "aus einer Aufgabe übernommen – bitte prüfen"}
MAX_POSTEN = 4
ERSTES_JAHR = 2000
BEHALTEN_JAHRE = 2  # steuerlich Wichtiges bleibt in der Liste bis Ende des übernächsten Jahres nach dem Steuerjahr

# andere Schreibweisen der Bereiche (ohne Umlaute, nur Buchstaben und Ziffern)
_SYNONYME = {
    "einkuenfte": "einkuenfte", "einkunft": "einkuenfte", "einkommen": "einkuenfte", "einnahmen": "einkuenfte",
    "lohnsteuer": "einkuenfte", "kapital": "einkuenfte", "kapitalertraege": "einkuenfte", "kap": "einkuenfte",
    "bescheinigung": "einkuenfte", "bescheinigungen": "einkuenfte",
    "werbungskosten": "werbungskosten", "wk": "werbungskosten", "beruf": "werbungskosten",
    "beruflich": "werbungskosten",
    "vorsorge": "vorsorge", "vorsorgeaufwand": "vorsorge", "vorsorgeaufwendungen": "vorsorge",
    "versicherung": "vorsorge", "versicherungen": "vorsorge", "altersvorsorge": "vorsorge",
    "krankheit": "krankheit", "krankheitskosten": "krankheit", "gesundheit": "krankheit",
    "aussergewoehnlichebelastungen": "krankheit", "agb": "krankheit",
    "handwerker": "handwerker", "haushaltsnah": "handwerker", "haushaltsnahe": "handwerker",
    "haushaltsnaheaufwendungen": "handwerker", "haushaltsnahedienste": "handwerker",
    "haushaltsnahedienstleistungen": "handwerker", "35a": "handwerker",
    "spenden": "spenden", "spende": "spenden", "mitgliedsbeitraege": "spenden", "mitgliedsbeitrag": "spenden",
    "kinder": "kinder", "kind": "kinder", "kinderbetreuung": "kinder", "schulgeld": "kinder",
    "sonstiges": "sonstiges", "sonstige": "sonstiges", "andere": "sonstiges",
}

STEUER_ANLEITUNG = (
    "steuer (Schritt 2r, für jedes Dokument): Ist es für die Einkommensteuererklärung des Haushalts wichtig? Der "
    "Assistent sammelt das selbst in seiner Steuerliste (Reiter „Steuer“, in Paperless Tag „Steuer“ und Feld "
    "„Steuerjahr“) – leg dafür keine Aufgabe „für die Steuererklärung vormerken“ an. Eine Aufgabe nur, wenn wirklich "
    "etwas zu tun ist (Zuwendungsbestätigung anfordern, Arbeitskosten getrennt ausweisen lassen, Erstattung bei der "
    "Kasse einreichen).\n"
    "Nicht wichtig: steuer = {\"relevant\": false} – etwa Werbung, Kontoauszug, Gehaltsabrechnung (es zählt die "
    "Lohnsteuerbescheinigung), Kfz-Steuer- oder Grundsteuerbescheid für das eigene Auto bzw. Haus, Strom, Gas, "
    "Wasser, Müll, Rundfunkbeitrag, Tankbeleg, private Einkäufe, Kasko-, Hausrat-, Rechtsschutz- und "
    "Wohngebäudeversicherung, Bestätigungen ohne Betrag.\n"
    "Wichtig: steuer = {\"relevant\": true, \"jahr\": 2026, \"art\": \"beleg\", \"posten\": [{\"bereich\": "
    "\"vorsorge\", \"betrag\": 52.99, \"hinweis\": \"…\"}], \"jaehrlich\": false, \"hinweis\": \"…\"}.\n"
    "- art: beleg (Rechnung, Beitrag, Quittung), bescheinigung (Lohnsteuer-, Jahressteuer-, Spenden- oder "
    "Beitragsbescheinigung, Rentenbezugsmitteilung), bescheid (Einkommensteuerbescheid).\n"
    "- jahr: Belege zählen im Jahr der Zahlung – bei Lastschrift oder Überweisung meist die Fälligkeit, sonst das "
    "Rechnungsdatum; regelmäßige Beiträge, die in den 10 Tagen um den Jahreswechsel fällig sind und gezahlt werden, "
    "im Jahr, zu dem sie gehören. Bescheinigungen und Bescheide gelten für das Jahr, das sie nennen "
    "(Lohnsteuerbescheinigung 2025 → 2025). Findet der Abgleich die Zahlung in den Kontoauszügen, nimmt der "
    "Assistent deren Tag.\n"
    "- posten (höchstens 4): bereich = einkuenfte | werbungskosten | vorsorge | krankheit | handwerker | spenden | "
    "kinder | sonstiges; betrag = was zählt (Zahl in Euro, z. B. 52.99; bei Bescheinigungen ohne Betrag weglassen); "
    "hinweis = kurz, was zu beachten ist.\n"
    "- jaehrlich: true bei Bescheinigungen, die jedes Jahr kommen (Lohnsteuer, Bank, Depot, Krankenkasse, Rente) – "
    "fehlt sie im Folgejahr, zeigt der Assistent das.\n"
    "Bereiche: einkuenfte – Lohnsteuerbescheinigung, Jahressteuerbescheinigung von Bank, Depot oder Krypto-Börse, "
    "Rentenbezugsmitteilung, Lohnersatzleistungen (Eltern-, Kranken-, Arbeitslosengeld). werbungskosten – "
    "Arbeitsmittel, Fortbildung, Fachliteratur, Gewerkschaft, Bewerbung, beruflicher Anteil von Handy und Internet. "
    "vorsorge – Beiträge zu Haftpflicht, Unfall, Risikoleben, Berufsunfähigkeit, Zusatz-Kranken- und "
    "Pflegeversicherung, Kfz-Haftpflicht (nur der Haftpflichtanteil; steht er nicht da, alles mit hinweis), Riester "
    "und Basisrente, Beitragsbescheinigungen; der Beitrag fürs Jahr; hinweis: der Höchstbetrag für sonstige "
    "Vorsorge ist oft schon durch Kranken- und Pflegeversicherung ausgeschöpft. krankheit – selbst bezahlte "
    "Zuzahlungen, Rezepte, Arzt-, Zahnarzt- und Heilpraktikerrechnungen, Brille, Hörgerät, Therapie – ohne das, was "
    "Kasse oder Versicherung erstatten; hinweis: zählt erst über der zumutbaren Belastung. handwerker – Handwerker "
    "und haushaltsnahe Dienste im eigenen Haushalt (Reparatur, Wartung von Heizung oder Wärmepumpe, Schornsteinfeger, "
    "Garten, Reinigung; auch ausgewiesene Beträge einer Nebenkosten- oder Hausgeldabrechnung): betrag nur Arbeits-, "
    "Maschinen- und Fahrtkosten mit Umsatzsteuer, ohne Material – steht kein Arbeitsanteil da, der Gesamtbetrag mit "
    "hinweis „Arbeitskosten getrennt ausweisen lassen“; zählt nur unbar bezahlt. spenden – Spenden und "
    "Mitgliedsbeiträge an gemeinnützige Vereine und Parteien (bis 300 € reicht der Zahlungsbeleg, darüber braucht es "
    "eine Zuwendungsbestätigung). kinder – Kinderbetreuung (Kita, Hort, Tagesmutter, Ferienbetreuung), Schulgeld "
    "einer Privatschule. sonstiges – was sonst zählt (z. B. Einkommensteuerbescheid).\n"
    "Unfallversicherung: Gilt sie auch für Unfälle bei der Arbeit (der Normalfall – Schutz rund um die Uhr), zwei "
    "Posten zu je 50 %: werbungskosten (hinweis „50 % beruflicher Anteil“) und vorsorge (hinweis „50 % privat“), die "
    "Hälften auf den Cent, zusammen der Beitrag; nur Berufsunfälle: alles werbungskosten; versichert sie ein Kind: "
    "nur vorsorge.\n"
    "Erstattungen (Beitragsrückerstattung, Kostenerstattung) als negativer betrag im passenden bereich.\n"
    "Mails: steuer nur, wenn die Mail selbst der Beleg ist; kommt er als Anhang, gehört steuer zum übernommenen "
    "Dokument – sonst weglassen.\n"
    "Rückfragen: steuer (wie oben) in auftrag_speichern ersetzt den Eintrag des Dokuments – nur, wenn die Frage es "
    "klärt oder darum bittet. steuer_uebersicht zeigt je Steuerjahr, was gesammelt ist (Bereiche mit Summen, "
    "fehlende Jahresbescheinigungen). Keine Steuerberatung: Regeln anwenden, Grenzen nur im hinweis nennen."
)


# ---------------------------------------------------------------- prüfen

def bereich_sauber(wert: Any) -> tuple[str, bool]:
    """Bereich aus der Eingabe – (Schlüssel, unbekannt). Unbekanntes wird „sonstiges“."""
    s = str(wert or "").strip().lower()
    for a, b in (("ä", "ae"), ("ö", "oe"), ("ü", "ue"), ("ß", "ss")):
        s = s.replace(a, b)
    s = re.sub(r"[^a-z0-9]", "", s)
    if not s:
        return "sonstiges", False
    if s in _SYNONYME:
        return _SYNONYME[s], False
    for k in BEREICH_NAME:
        if s.startswith(k):
            return k, False
    return "sonstiges", True


def _betrag(wert: Any) -> float | None:
    """Betrag mit Vorzeichen (Erstattungen negativ); None, wenn keiner da ist."""
    if wert is None or wert == "" or isinstance(wert, bool):
        return None
    zahl = betrag_zahl(wert)
    if zahl is None:
        return 0.0 if str(wert).strip() in ("0", "0.0", "0,00", "0,0") else None
    negativ = (isinstance(wert, (int, float)) and wert < 0) or str(wert).strip().startswith(("-", "−"))
    return round(-zahl if negativ else zahl, 2)


def jahr_sauber(wert: Any, heute: date) -> int | None:
    """Steuerjahr: ganze Zahl von 2000 bis nächstes Jahr – sonst None."""
    if isinstance(wert, bool):
        return None
    try:
        j = int(str(wert).strip()[:4]) if not isinstance(wert, int) else wert
    except (TypeError, ValueError):
        return None
    return j if ERSTES_JAHR <= j <= heute.year + 1 else None


def steuer_pruefen(roh: Any, heute: date, *, relevant_standard: bool = False
                   ) -> tuple[dict[str, Any] | None, list[str]]:
    """Feld „steuer“ (Auswertung, Rückfrage, Nachtragen, Karte) prüfen und bereinigen. None = nicht angegeben.

    Kurzform {relevant, bereich, betrag} wird ein Posten. relevant_standard: ohne „relevant“ und ohne Posten (Karte:
    „Als steuerrelevant markieren“)."""
    if roh is None or roh == {} or roh == "":
        return None, []
    if isinstance(roh, bool):
        roh = {"relevant": roh}
    if not isinstance(roh, dict):
        return None, ["„steuer“ ist kein Objekt – weggelassen."]
    hinweise: list[str] = []
    posten_roh = roh.get("posten")
    if posten_roh in (None, "", []) and (roh.get("bereich") or roh.get("betrag") not in (None, "")):
        posten_roh = [{"bereich": roh.get("bereich"), "betrag": roh.get("betrag"), "hinweis": roh.get("posten_hinweis")}]
    relevant = roh.get("relevant")
    relevant = (bool(posten_roh) or relevant_standard) if relevant in (None, "") else wahr(relevant)
    if not relevant:
        aus: dict[str, Any] = {"relevant": False}
        if h := maskieren(txt(roh.get("hinweis"), 200)):
            aus["hinweis"] = h
        return aus, hinweise
    liste = posten_roh if isinstance(posten_roh, list) else ([posten_roh] if isinstance(posten_roh, dict) else [])
    if len(liste) > MAX_POSTEN:
        hinweise.append(f"steuer: {len(liste) - MAX_POSTEN} Posten über der Höchstzahl {MAX_POSTEN} weggelassen.")
    posten: list[dict[str, Any]] = []
    for p in liste[:MAX_POSTEN]:
        if not isinstance(p, dict):
            continue
        bereich, unbekannt = bereich_sauber(p.get("bereich"))
        if unbekannt:
            hinweise.append(f"steuer: Bereich „{txt(p.get('bereich'), 40)}“ unbekannt – „Sonstiges“ genommen.")
        eintrag: dict[str, Any] = {"bereich": bereich}
        betrag = _betrag(p.get("betrag"))
        if betrag is not None:
            if abs(betrag) > 10_000_000:
                hinweise.append("steuer: Betrag unplausibel hoch – weggelassen.")
            else:
                eintrag["betrag"] = betrag
        elif p.get("betrag") not in (None, ""):
            hinweise.append(f"steuer: Betrag „{txt(p.get('betrag'), 30)}“ nicht lesbar – ohne Betrag übernommen.")
        try:
            anteil = int(float(str(p.get("anteil")).replace("%", "").strip())) if p.get("anteil") not in (
                None, "") else 0
        except (TypeError, ValueError):
            anteil = 0
        if 0 < anteil < 100:
            eintrag["anteil"] = anteil
        if h := maskieren(txt(p.get("hinweis"), 200)):
            eintrag["hinweis"] = h
        posten.append(eintrag)
    if not posten:
        posten = [{"bereich": "sonstiges"}]
        hinweise.append("steuer ohne Posten – als „Sonstiges“ übernommen.")
    art = str(roh.get("art") or "").strip().lower()
    if art not in ARTEN:
        if art:
            hinweise.append(f"steuer: Art „{txt(roh.get('art'), 30)}“ unbekannt – „Beleg“ genommen.")
        art = "beleg"
    aus = {"relevant": True, "art": art, "posten": posten}
    if roh.get("jahr") not in (None, ""):
        if jahr := jahr_sauber(roh.get("jahr"), heute):
            aus["jahr"] = jahr
        else:
            hinweise.append(f"steuer: Jahr „{txt(roh.get('jahr'), 10)}“ nicht lesbar – wird aus Zahlung bzw. Datum "
                            "bestimmt.")
    if wahr(roh.get("jaehrlich")):
        aus["jaehrlich"] = True
    if h := maskieren(txt(roh.get("hinweis"), 300)):
        aus["hinweis"] = h
    return aus, hinweise


# ---------------------------------------------------------------- Aufgaben „… für die Steuererklärung vormerken“

_VORMERK = re.compile(r"steuer\w*[^.!?]*?vormerk|vormerk\w*[^.!?]*?steuer", re.IGNORECASE)
# Was eine Aufgabe außer dem Vormerken noch verlangt – dann bleibt sie offen (z. B. „… einreichen bzw. vormerken“)
_ANDERES_TUN = re.compile(
    r"\b(einreichen|überweisen|ueberweisen|bezahlen|zahlen|prüfen|pruefen|klären|klaeren|anrufen|kündigen|kuendigen|"
    r"abgleichen|beantragen|anfordern|melden|schicken|senden|unterschreiben|widersprechen|ansehen)\b", re.IGNORECASE)
_AUS_AUFGABE: tuple[tuple[str, str, re.Pattern[str]], ...] = (
    ("einkuenfte", "bescheinigung", re.compile(
        r"lohnsteuerbescheinigung|jahressteuerbescheinigung|steuerbescheinigung|rentenbezug|kapitalertr", re.I)),
    ("krankheit", "beleg", re.compile(
        r"krankheitskosten|zuzahlung|zahnarzt|zahnreinigung|arztrechnung|\barzt|apothek|brille|hörgerät|hoergeraet|"
        r"physio|therapie|heilpraktiker", re.I)),
    ("spenden", "beleg", re.compile(r"spende|zuwendung|mitgliedsbeitr", re.I)),
    ("handwerker", "beleg", re.compile(r"handwerker|haushaltsnah|35a|schornstein|wartung|reparatur", re.I)),
    ("kinder", "beleg", re.compile(r"kinderbetreuung|\bkita\b|kindergarten|\bhort\b|tagesmutter|schulgeld", re.I)),
    ("werbungskosten", "beleg", re.compile(r"werbungskosten|arbeitsmittel|fortbildung|fachliteratur|gewerkschaft",
                                           re.I)),
    ("vorsorge", "beleg", re.compile(r"versicherung|vorsorge|beitrag|riester|rürup|ruerup|basisrente", re.I)),
)
_BETRAG_TEXT = re.compile(r"(-?\d{1,3}(?:\.\d{3})*,\d{2}|-?\d+,\d{2})\s?(?:€|eur\b)", re.IGNORECASE)
_JAHR_TEXT = re.compile(r"steuer(?:erkl\w*)?\s+(\d{4})", re.IGNORECASE)


def vormerk_aufgabe(text: Any) -> bool:
    """Geht es in der Aufgabe darum, etwas für die Steuererklärung vorzumerken?"""
    return bool(_VORMERK.search(str(text or "")))


def nur_vormerken(text: Any) -> bool:
    """Eine Aufgabe, die nur das Vormerken verlangt (ab 1.66.0 erledigt das die Steuerliste) – nicht etwa „… bei der
    Krankenkasse einreichen bzw. vormerken“ oder „… vormerken und Werte abgleichen“."""
    s = str(text or "")
    return vormerk_aufgabe(s) and not _ANDERES_TUN.search(s)


def aus_aufgabe(text: Any, heute: date) -> dict[str, Any] | None:
    """Notlösung für Dokumente von vor 1.66.0: ein Steuer-Eintrag aus einer Aufgabe „… für die Steuererklärung
    vormerken“ (Bereich nach Stichwörtern, Betrag und Jahr aus dem Text). None, wenn es keine solche Aufgabe ist."""
    s = str(text or "")
    if not vormerk_aufgabe(s):
        return None
    bereich, art = "sonstiges", "beleg"
    for b, a, muster in _AUS_AUFGABE:
        if muster.search(s):
            bereich, art = b, a
            break
    posten: dict[str, Any] = {"bereich": bereich}
    if art == "beleg" and (m := _BETRAG_TEXT.search(s)):
        betrag = _betrag(m.group(1))
        if betrag is not None:
            if re.search(r"/\s*monat|monatlich|je monat|pro monat", s, re.IGNORECASE):
                posten["hinweis"] = f"Jahresbetrag aus 12 × {euro_text(betrag)}"
                betrag = round(betrag * 12, 2)
            posten["betrag"] = betrag
    aus: dict[str, Any] = {"relevant": True, "art": art, "posten": [posten],
                           "hinweis": f"Aus der Aufgabe „{txt(s, 160)}“ übernommen – bitte prüfen."}
    if (m := _JAHR_TEXT.search(s)) and (jahr := jahr_sauber(m.group(1), heute)):
        aus["jahr"] = jahr
    if art == "bescheinigung":
        aus["jaehrlich"] = True
    return aus


def wirksam(eintrag: dict[str, Any], heute: date) -> tuple[dict[str, Any] | None, str]:
    """Der geltende Steuer-Eintrag eines Dokuments bzw. einer Mail und woher er stammt (VON) – (None, "") ungeprüft."""
    hand = eintrag.get("steuer_hand")
    if isinstance(hand, dict) and hand:
        return hand, "hand"
    aus = eintrag.get("auswertung") or {}
    s = aus.get("steuer")
    if isinstance(s, dict) and s:
        von = str(aus.get("steuer_von") or "auswertung")
        return s, von if von in VON else "auswertung"
    for a in eintrag.get("aufgaben") or []:
        if not isinstance(a, dict) or a.get("geloescht"):
            continue
        if (abgeleitet := aus_aufgabe(a.get("text_original") or a.get("text"), heute)) is not None:
            return abgeleitet, "aufgabe"
    return None, ""


def behalten(eintrag: dict[str, Any], heute: date) -> bool:
    """Steuerlich Wichtiges bleibt in der Liste des Assistenten (Dokumente nach 400 Tagen, Mails nach der eingestellten
    Zeit fielen sonst heraus), bis die Steuererklärung sicher durch ist: bis Ende des übernächsten Jahres."""
    s, _von = wirksam(eintrag, heute)
    if not s or not s.get("relevant"):
        return False
    jahr = s.get("jahr") if isinstance(s.get("jahr"), int) else None
    if jahr is None:
        tag = _tag((eintrag.get("auswertung") or {}).get("datum")) or _tag(eintrag.get("datum")) or _tag(
            eintrag.get("hochgeladen"))
        jahr = tag.year if tag else heute.year
    return jahr >= heute.year - BEHALTEN_JAHRE


# ---------------------------------------------------------------- Steuerjahr

def _tag(wert: Any) -> date | None:
    s = datum_sauber(str(wert or "")[:10])
    try:
        return date.fromisoformat(s) if s else None
    except ValueError:
        return None


def um_jahreswechsel(tag: date) -> bool:
    """Innerhalb der 10 Tage vor oder nach dem Jahreswechsel (22.12. bis 10.01.)."""
    return (tag.month == 12 and tag.day >= 22) or (tag.month == 1 and tag.day <= 10)


def steuerjahr(s: dict[str, Any], von: str, *, bezahlt: Any = "", faellig: Any = "", datum: Any = ""
               ) -> tuple[int | None, str, str]:
    """(Jahr, woher, Text) – woher: hand | zahlung | zehn_tage | claude | datum | "" (unbekannt)."""
    jahr = s.get("jahr") if isinstance(s.get("jahr"), int) else None
    if von == "hand" and jahr:
        return jahr, "hand", "von dir gewählt"
    if von == "hand":  # von Hand ohne Jahr: wie automatisch – mit dem Jahr, das Claude vorher genannt hatte
        jahr = s.get("jahr_auto") if isinstance(s.get("jahr_auto"), int) else None
    if s.get("art") in ("bescheinigung", "bescheid"):
        if jahr:
            return jahr, "claude", f"laut {ART_TEXT[s['art']]}"
        if tag := _tag(datum):
            return tag.year, "datum", "nach dem Datum des Schreibens"
        return None, "", ""
    if bez := _tag(bezahlt):
        vorsorge = any(p.get("bereich") == "vorsorge" for p in s.get("posten") or [])
        if jahr and abs(jahr - bez.year) == 1 and vorsorge and um_jahreswechsel(bez):
            return jahr, "zehn_tage", (f"bezahlt am {datum_de(bez.isoformat())} – zählt nach der 10-Tage-Regel für "
                                       f"{jahr}")
        return bez.year, "zahlung", f"bezahlt am {datum_de(bez.isoformat())}"
    if jahr:
        return jahr, "claude", "laut Claude" if von != "aufgabe" else "laut Aufgabe"
    for wert, text in ((faellig, "nach der Fälligkeit"), (datum, "nach dem Datum des Dokuments")):
        if tag := _tag(wert):
            return tag.year, "datum", text
    return None, "", ""


# ---------------------------------------------------------------- Liste und Jahre

def summe(posten: list[dict[str, Any]]) -> float | None:
    werte = [p["betrag"] for p in posten if isinstance(p.get("betrag"), (int, float))]
    return round(sum(werte), 2) if werte else None


def eintrag_bauen(s: dict[str, Any], von: str, *, kennung: str, mail: bool = False, titel: str = "",
                  absender: str = "", datum: str = "", person: str = "", bezahlt: str = "", faellig: str = "",
                  paperless_id: Any = None) -> dict[str, Any]:
    """Eine Zeile der Steuerliste (Karte, Claude, Paperless): der Eintrag mit Steuerjahr, Namen der Bereiche, woher."""
    jahr, jahr_von, jahr_text = steuerjahr(s, von, bezahlt=bezahlt, faellig=faellig, datum=datum)
    posten = [{**p, "name": BEREICH_NAME.get(p.get("bereich") or "", "Sonstiges")} for p in s.get("posten") or []]
    return {
        "id": kennung, "mail": mail, "titel": titel, "absender": absender, "datum": datum, "person": person,
        "relevant": bool(s.get("relevant")), "jahr": jahr, "jahr_von": jahr_von, "jahr_text": jahr_text,
        "art": s.get("art") or "beleg", "art_text": ART_TEXT.get(s.get("art") or "beleg", "Beleg"), "posten": posten,
        "summe": summe(posten), "jaehrlich": bool(s.get("jaehrlich")), "hinweis": s.get("hinweis") or "",
        "von": von, "von_text": VON_TEXT.get(von, ""), "bezahlt": bezahlt or "", "paperless_id": paperless_id,
        "jahr_hand": s.get("jahr") if von == "hand" else None,
    }


def _schluessel(text: Any) -> str:
    s = str(text or "").lower()
    for a, b in (("ä", "ae"), ("ö", "oe"), ("ü", "ue"), ("ß", "ss")):
        s = s.replace(a, b)
    return re.sub(r"[^a-z0-9]+", " ", s).strip()


def _bescheinigung_art(e: dict[str, Any]) -> str:
    """Grobe Art einer Bescheinigung aus dem Titel – damit „Lohnsteuerbescheinigung“ und „Spendenbescheinigung“
    desselben Absenders nicht dasselbe sind."""
    t = _schluessel(e.get("titel"))
    for wort in ("lohnsteuer", "jahressteuer", "kapital", "spende", "zuwendung", "beitrag", "rente", "riester",
                 "basisrente", "krypto", "depot"):
        if wort in t:
            return wort
    return (e.get("posten") or [{}])[0].get("bereich") or ""


def jahre(eintraege: list[dict[str, Any]], heute: date) -> list[dict[str, Any]]:
    """Je Steuerjahr (neuestes zuerst): Bereiche mit Summe und Anzahl, Zahl der Einträge und die Bescheinigungen, die
    es im Vorjahr gab (jaehrlich bzw. Art Bescheinigung) und die für dieses Jahr noch fehlen."""
    relevante = [e for e in eintraege if e.get("relevant") and e.get("jahr")]
    nach_jahr: dict[int, list[dict[str, Any]]] = {}
    for e in relevante:
        nach_jahr.setdefault(int(e["jahr"]), []).append(e)
    if nach_jahr:  # das Folgejahr des neuesten Jahres mit Bescheinigungen zeigt, was erwartet wird
        neuestes = max(nach_jahr)
        if any(e.get("jaehrlich") for e in nach_jahr[neuestes]) and neuestes + 1 <= heute.year:
            nach_jahr.setdefault(neuestes + 1, [])
    aus = []
    for jahr in sorted(nach_jahr, reverse=True):
        liste = nach_jahr[jahr]
        bereiche = []
        for k, name, wo, icon in BEREICHE:
            teile = [(e, p) for e in liste for p in e.get("posten") or [] if p.get("bereich") == k]
            if not teile:
                continue
            betraege = [p["betrag"] for _e, p in teile if isinstance(p.get("betrag"), (int, float))]
            bereiche.append({"bereich": k, "name": name, "wo": wo, "icon": icon, "anzahl": len(teile),
                             "summe": round(sum(betraege), 2), "ohne_betrag": len(teile) - len(betraege)})
        da = {(_schluessel(e.get("absender")), _bescheinigung_art(e)) for e in liste
              if e.get("art") == "bescheinigung" or e.get("jaehrlich")}
        fehlend = []
        gesehen: set[tuple[str, str]] = set()
        for e in nach_jahr.get(jahr - 1) or []:
            if not (e.get("jaehrlich") or e.get("art") == "bescheinigung"):
                continue
            k = (_schluessel(e.get("absender")), _bescheinigung_art(e))
            if not k[0] or k in da or k in gesehen:
                continue
            gesehen.add(k)
            fehlend.append({"absender": e.get("absender") or "", "titel": e.get("titel") or "",
                            "vorjahr_id": e.get("id") or "", "bereich": (e.get("posten") or [{}])[0].get("bereich")
                            or ""})
        aus.append({"jahr": jahr, "anzahl": len(liste), "bereiche": bereiche, "fehlend": fehlend})
    return aus


def uebersicht(jahre_liste: list[dict[str, Any]], maximal: int = 3) -> list[dict[str, Any]]:
    """Kurzfassung für Claude (Rückfragen): je Steuerjahr Bereiche mit Summe, Zahl der Einträge, fehlende
    Jahresbescheinigungen."""
    return [{"jahr": j["jahr"], "eintraege": j["anzahl"],
             "bereiche": {b["name"]: {"summe": b["summe"], "anzahl": b["anzahl"]} for b in j["bereiche"]},
             "fehlende_bescheinigungen": [f"{f['titel']} ({f['absender']})" for f in j["fehlend"]]}
            for j in jahre_liste[:maximal]]
