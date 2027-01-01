"""Hinweise abhaken – mit denselben Zuständen wie „Zu tun“ im peBs Assistenten (ab 1.26.0, gleich in den
peBs-Integrationen mit Hinweisen; Vorlage: peBs Krankenkassenleistungen 1.14.0, peBs Kontoauszüge 1.47.0).

Reine Logik ohne Home Assistant (testbar mit ``python -m pytest tests``):

- Zustände: offen, zu prüfen, zu klären, wartet auf Antwort, später (bis zu einem Tag) – abgeschlossen: erledigt und
  ohne Tun nichts zu tun, nein – mache ich nicht, ignoriert. Schlüssel wie im Assistenten (``hat_sich_erledigt`` heißt
  in der Anzeige „nichts zu tun“, ``abgelehnt`` „nein – mache ich nicht“).
- Antworten stehen je Hinweis-Kennung in ``daten["antworten"]``: {status, spaeter, zeit, von, notiz, auftrag,
  verbund}. „Später“ ist status offen mit ``spaeter`` = Tag, ab dem der Hinweis wieder oben steht.
- Bis 1.25 hießen die Antworten {art: erledigt | ignorieren | notiz}. ``umstellen`` bringt gespeicherte Antworten beim
  Laden ins neue Format; ``stand`` liest beide.
"""

from __future__ import annotations

from datetime import date, timedelta
from typing import Any

STATUS = ("offen", "zu_pruefen", "zu_klaeren", "wartet", "erledigt", "hat_sich_erledigt", "abgelehnt", "ignoriert", "falsch")
ABSCHLUSS = ("erledigt", "hat_sich_erledigt", "abgelehnt", "ignoriert", "falsch")
OHNE_TUN = ("hat_sich_erledigt", "abgelehnt", "ignoriert", "falsch")
STATUS_TEXT = {
    "offen": "offen", "zu_pruefen": "zu prüfen", "zu_klaeren": "zu klären", "wartet": "wartet auf Antwort",
    "spaeter": "später", "erledigt": "erledigt", "hat_sich_erledigt": "nichts zu tun",
    "abgelehnt": "nein – mache ich nicht", "ignoriert": "ignoriert", "falsch": "stimmt nicht",
}
# andere Schreibweisen (Dienst von Hand, ältere Karten, Claude)
ALIAS = {"stimmt_nicht": "falsch", "nichts_zu_tun": "hat_sich_erledigt", "nein": "abgelehnt", "ignorieren": "ignoriert",
         "wieder_offen": "offen", "zuruecksetzen": "offen", "pruefen": "zu_pruefen", "klaeren": "zu_klaeren"}
SPAETER_MAX_TAGE = 730
# „Später“ ohne Tag (Dienst von Hand, Zentrale im peBs Assistenten)
SPAETER_STANDARD_TAGE = 30
# Stand im peBs-Verbund (offen | erledigt | ignoriert | spaeter)
VERBUND = {"erledigt": "erledigt", "hat_sich_erledigt": "erledigt", "abgelehnt": "ignoriert", "ignoriert": "ignoriert", "falsch": "ignoriert",
           "spaeter": "spaeter"}
# Antworten bis 1.25 (Feld „art“; „spaeter“ gab es hier nicht, gilt wie in peBs Kontoauszüge 30 Tage)
ALT = {"erledigt": "erledigt", "ignorieren": "ignoriert", "spaeter": "spaeter", "notiz": "offen"}


def _d(iso: Any) -> date | None:
    try:
        return date.fromisoformat(str(iso)[:10]) if iso else None
    except ValueError:
        return None

# ---------------------------------------------------------------- „stimmt nicht“ und eigene Antworten
#
# - „stimmt nicht“ (``falsch``): Der Hinweis war falsch. Abgeschlossen ohne Tun; im peBs-Verbund zählt er als ignoriert.
# - Eigene Antwort: freier Text statt eines Zustands, im Dienst als ``eigen:<Text>``. ``deuten`` liest daraus einen
#   Zustand; gelingt das nicht, steht der Hinweis auf „zu klären“. Der Text bleibt an der Antwort (Feld ``eigen``).
#   Gleich in allen peBs-Integrationen mit dieser Datei (Vorlage: peBs Hausanalyse Live 1.28.0).
EIGEN = "eigen:"
EIGEN_MAX = 60
EIGEN_SPAETER_TAGE = 30
# Reihenfolge zählt: „war gar nicht so“ vor „nicht“, „mache ich nicht“ vor „mache“
DEUTUNG: tuple[tuple[str, str], ...] = (
    ("falsch", r"stimmt\s+(so\s+)?nicht|falsch|fehlalarm|fehlmeldung|irrtum|unsinn|quatsch|war\s+(gar\s+|ja\s+)?nicht\s+so"
               r"|gar\s+nicht\s+(so|wahr)|trifft\s+nicht\s+zu|gibt\s+es\s+nicht"),
    ("abgelehnt", r"(mache|mach|will|möchte)\s+ich\s+nicht|kommt\s+nicht\s+in\s*frage|\bnein\b"),
    ("ignoriert", r"ignor|egal|interessiert\s+(mich\s+)?nicht|nicht\s+wichtig|unwichtig"),
    ("spaeter", r"später|spaeter|morgen|nächste\s+woche|irgendwann|keine\s+zeit"),
    ("wartet", r"\bwarte|angefragt|bestellt|unterwegs|beantragt|termin\s+(ist\s+)?(gemacht|vereinbart)"),
    ("zu_klaeren", r"klär|klaer|nachfragen|\bfrage\b|weiß\s+(ich\s+)?nicht|unklar"),
    ("zu_pruefen", r"prüf|pruef|schau|nachsehen|kontrollier|beobacht"),
    ("erledigt", r"erledigt|gemacht|behoben|bezahlt|überwiesen|gekündigt|getauscht|gewechselt|umgestellt|geändert|geaendert|\bfertig\b"),
    ("hat_sich_erledigt", r"gewollt|absicht|passt(\s+so)?|in\s+ordnung|\bok\b|okay|nichts\s+zu\s+tun|so\s+richtig|bleibt\s+so|normal"),
)


def eigen_text(status: Any) -> str:
    """Der Text einer eigenen Antwort (``eigen:<Text>``), sonst „“."""
    s = str(status or "").strip()
    return " ".join(s[len(EIGEN):].split())[:EIGEN_MAX] if s.lower().startswith(EIGEN) else ""


GELERNT: dict[str, str] = {}  # eigene Antwort (klein) → Zustand: was du unter „Zu entscheiden“ gesagt hast (lernen.py)


def deuten(text: Any) -> str:
    """Eigene Antwort → Zustand oder „“, wenn der Text nichts davon erkennen lässt."""
    import re

    t = " ".join(str(text or "").split()).casefold()
    if not t:
        return ""
    if t[:EIGEN_MAX] in GELERNT:
        return GELERNT[t[:EIGEN_MAX]]
    for bedeutung, muster in DEUTUNG:
        if re.search(muster, t):
            return bedeutung
    return ""


def eigen_spaeter(status: Any, spaeter: Any, heute: str) -> Any:
    """Tag für „später“ aus einer eigenen Antwort ohne Tag: in EIGEN_SPAETER_TAGE Tagen."""
    if spaeter or not eigen_text(status):
        return spaeter
    h = _d(heute) or date.today()
    return (h + timedelta(days=EIGEN_SPAETER_TAGE)).isoformat()


def status_sauber(status: Any) -> str:
    if eigen_text(status):  # eigene Antwort: gedeutet, sonst „zu klären“
        return deuten(eigen_text(status)) or "zu_klaeren"
    s = str(status or "").strip().lower()
    s = ALIAS.get(s, s)
    if s != "spaeter" and s not in STATUS:
        raise ValueError(f"Unbekannter Zustand „{status}“.")
    return s


def spaeter_sauber(wert: Any, heute: str) -> str:
    """Tag für „später“: ab morgen, höchstens SPAETER_MAX_TAGE voraus."""
    tag, h = _d(wert), _d(heute)
    if not tag or not h:
        raise ValueError("Für „später“ einen Tag angeben (JJJJ-MM-TT).")
    if tag <= h:
        raise ValueError("„Später“ geht ab morgen.")
    if tag > h + timedelta(days=SPAETER_MAX_TAGE):
        raise ValueError(f"„Später“ höchstens {SPAETER_MAX_TAGE} Tage voraus.")
    return tag.isoformat()


def spaeter_standard(heute: str) -> str:
    h = _d(heute) or date.today()
    return (h + timedelta(days=SPAETER_STANDARD_TAGE)).isoformat()


def antwort_neu(status: Any, spaeter: Any, heute: str, zeit: str, von: str = "hand") -> dict[str, Any] | None:
    """Neue Antwort aus dem Dienst. None = wieder offen (die gespeicherte Antwort fällt weg)."""
    s = status_sauber(status)
    if s == "offen":
        return None
    a: dict[str, Any] = {"status": s, "zeit": zeit, "von": von}
    if eigen_text(status):
        a["eigen"] = eigen_text(status)
    if s == "spaeter":
        a["status"] = "offen"
        a["spaeter"] = spaeter_sauber(spaeter or spaeter_standard(heute), heute)
    return a


def neu_lesen(a: Any) -> dict[str, Any]:
    """Antwort im neuen Format – eine im alten (bis 1.25: art) wird umgerechnet, ohne das Original zu ändern."""
    if not isinstance(a, dict):
        return {}
    if "status" in a or "art" not in a:
        return a
    neu = {k: v for k, v in a.items() if k != "art"}
    art = a.get("art")
    neu["status"] = "offen" if art == "spaeter" else ALT.get(art, "erledigt")
    if art == "spaeter":
        tag = _d(a.get("zeit"))
        if tag:
            neu["spaeter"] = (tag + timedelta(days=SPAETER_STANDARD_TAGE)).isoformat()
    return neu


def umstellen(antworten: dict[str, Any]) -> int:
    """Gespeicherte Antworten im alten Format (bis 1.25) ins neue bringen. Antwort: wie viele umgestellt wurden."""
    n = 0
    for k, a in list(antworten.items()):
        if isinstance(a, dict) and "art" in a and "status" not in a:
            antworten[k] = neu_lesen(a)
            n += 1
    return n


def stand(antwort: dict[str, Any] | None, heute: str) -> dict[str, Any]:
    """Was die Karte zu einem Hinweis zeigt: status (mit „spaeter“, solange zurückgestellt), offen (steht unter den
    offenen Hinweisen), zu (abgeschlossen), spaeter (Tag), wieder (zurückgestellt gewesen, der Tag ist da), zeit, von,
    notiz, auftrag, verbund."""
    a = neu_lesen(antwort)
    s = a.get("status") if a.get("status") in STATUS else "offen"
    tag = str(a.get("spaeter") or "")
    aus: dict[str, Any] = {"status": s, "offen": s not in ABSCHLUSS, "zu": s in ABSCHLUSS}
    if tag and s not in ABSCHLUSS:
        if tag > heute:
            aus.update(status="spaeter", offen=False, spaeter=tag)
        else:
            aus["wieder"] = tag
    for f in ("zeit", "von", "notiz", "auftrag", "verbund", "eigen"):
        if a.get(f):
            aus[f] = a[f]
    return aus


def verbund_status(antwort: dict[str, Any] | None, heute: str) -> str:
    """Stand für den peBs-Verbund: offen | erledigt | ignoriert | spaeter."""
    return VERBUND.get(stand(antwort, heute)["status"], "offen")


def text(st: dict[str, Any]) -> str:
    """Rückmeldung nach einer Antwort (Karte zeigt sie mit „Rückgängig“)."""
    if st["status"] == "spaeter":
        t = st["spaeter"]
        return f"Zurückgestellt – kommt am {t[8:10]}.{t[5:7]}.{t[:4]} wieder."
    if st["zu"]:
        return f"Abgeschlossen: „{STATUS_TEXT[st['status']]}“."
    return "Wieder offen." if st["status"] == "offen" else f"Zustand: „{STATUS_TEXT[st['status']]}“."
