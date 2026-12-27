"""peBs-Verbund (ab 1.69.0): die Zentrale für Meldungen, Aufgaben und Fragen aller peBs-Integrationen.

- Einträge holen: jede Integration mit dem Dienst ``verbund_eintraege`` (nach ihrem Ereignis
  ``pebs_verbund_geaendert``, kurz nach dem Start und alle ``VERBUND_HOLEN_S``).
- Stand weitergeben (Dienst ``verbund_status`` hier): erledigt, ignoriert oder wieder offen an einer Stelle → an den
  Einträgen derselben Sache in den anderen Integrationen (deren ``verbund_status``), an den Claude-Fragen zum Eintrag
  (offene werden abgebrochen, beantwortete als gelesen markiert) und an Aufgaben in peBs Familienaufgaben, die aus dem
  Eintrag angelegt wurden (dort ``verbund_status`` mit ``verweis``).
- Zusammenhang (Dienst ``zusammenhang`` für den Baustein „Verbund“ in allen peBs-Karten): je Eintrag, was die
  anderen Integrationen dazu wissen – deren ``verbund_suchen`` mit den Bezügen, verwandte Einträge, eigene Dokumente
  und Mails, Claude-Fragen und Aufgaben. Links bauen sich aus dem Kartentyp der Integration und dem Dashboard, in dem
  die Karte steht.

Regeln ohne Home Assistant in ``verbund_logik.py``; Beschreibung für alle Repos in ``docs/verbund.md``.
"""

from __future__ import annotations

import asyncio
from datetime import timedelta
import logging
import re
import time
from typing import Any
from urllib.parse import urlencode

from homeassistant.core import HomeAssistant, callback
from homeassistant.util import dt as dt_util

from . import logik
from . import verbund_logik as VL
from .const import (
    DOMAIN,
    FAMILIENAUFGABEN_DOMAIN,
    GERAETE_DOMAIN,
    KORRIGIEREN_S,
    KONTOAUSZUEGE_DOMAIN,
    MEDIKAMENTE_DOMAIN,
    NAME,
    ORT_ASSISTENT,
    VERBUND_EREIGNIS,
    VERBUND_HOLEN_S,
    VERBUND_LOG_MAX,
    VERBUND_ORTE_S,
    VERBUND_SUCHEN_S,
    VERBUND_KORREKTUR,
    VERBUND_ZEITLIMIT_S,
    ZIELE,
    ZIELE_AUSWERTUNG,
)
from .nach_start import async_call_later, async_track_time_interval
from .posteingang import _kartentypen

_LOGGER = logging.getLogger(__name__)
_NUMMER = re.compile(r"[^a-z0-9]")


def _norm(t: Any) -> str:
    return _NUMMER.sub("", str(t or "").lower())


class Verbund:
    """Zentrale am Kern (``kern.verbund``)."""

    def __init__(self, kern: Any) -> None:
        self.k = kern
        self.hass: HomeAssistant = kern.hass
        self.quellen: dict[str, dict[str, Any]] = {}  # Domain → {name, karte, zeit, eintraege: {id: Eintrag}}
        self.orte: dict[str, dict[str, str]] = {}  # Kartentyp (ohne custom:) → {pfad, titel}
        self._orte_zeit = 0.0
        self._suche_cache: dict[tuple[str, tuple[str, ...]], tuple[float, list[dict[str, Any]]]] = {}
        self._holen_timer: dict[str, Any] = {}
        self._sperre = asyncio.Lock()

    # ------------------------------------------------------------------ Lebenszyklus

    def starten(self) -> list[Any]:
        """Hörer und Zeitpläne – die Rückgaben meldet der Kern beim Stoppen ab."""
        return [
            self.hass.bus.async_listen(VERBUND_EREIGNIS, self._ereignis),
            async_call_later(self.hass, 75, self._alle_holen),
            async_track_time_interval(self.hass, self._alle_holen, timedelta(seconds=VERBUND_HOLEN_S)),
        ]

    @property
    def _daten(self) -> dict[str, Any]:
        return self.k.daten.setdefault("verbund", {"log": [], "links": []})

    @callback
    def _ereignis(self, ev: Any) -> None:
        herkunft = str((ev.data or {}).get("herkunft") or "")
        if not re.fullmatch(r"[a-z0-9_]{2,60}", herkunft) or herkunft == DOMAIN:
            return
        alt = self._holen_timer.pop(herkunft, None)
        if alt:
            alt()

        async def holen(_jetzt: Any = None) -> None:
            self._holen_timer.pop(herkunft, None)
            await self.holen(herkunft)

        self._holen_timer[herkunft] = async_call_later(self.hass, 5, holen)

    def _domains(self, dienst: str) -> list[str]:
        return sorted(d for d, s in self.hass.services.async_services().items() if dienst in s and d != DOMAIN)

    async def _rufen(self, domain: str, dienst: str, daten: dict[str, Any], zeit: float = VERBUND_ZEITLIMIT_S) -> dict[str, Any] | None:
        if not self.hass.services.has_service(domain, dienst):
            return None
        try:
            async with asyncio.timeout(zeit):
                r = await self.hass.services.async_call(domain, dienst, daten, blocking=True, return_response=True)
        except Exception as err:  # noqa: BLE001 – eine Integration darf die Zentrale nicht stören
            _LOGGER.debug("peBs-Verbund: %s.%s fehlgeschlagen: %s", domain, dienst, err)
            return None
        return r if isinstance(r, dict) else None

    async def _alle_holen(self, _jetzt: Any = None) -> None:
        for d in self._domains("verbund_eintraege"):
            await self.holen(d)

    async def holen(self, domain: str) -> None:
        r = await self._rufen(domain, "verbund_eintraege", {})
        if not r or not r.get("ok"):
            return
        eintraege: dict[str, dict[str, Any]] = {}
        for e in r.get("eintraege") or []:
            if not isinstance(e, dict) or not e.get("id"):
                continue
            eid = str(e["id"])[:120]
            eintraege[eid] = {
                "herkunft": domain, "id": eid, "art": str(e.get("art") or "")[:30],
                "thema": str(e.get("thema") or "")[:40], "titel": str(e.get("titel") or "")[:200],
                "text": str(e.get("text") or "")[:600], "status": e.get("status") if e.get("status") in VL.STATUS
                else "offen", "datum": e.get("datum"), "zeit": e.get("zeit"), "schluessel": str(
                    e.get("schluessel") or "")[:40], "bezuege": VL.bezuege_sauber(e.get("bezuege")),
                "verbund": e.get("verbund") if isinstance(e.get("verbund"), dict) else None,
                "link": e.get("link") if isinstance(e.get("link"), dict) else None,
            }
        self.quellen[domain] = {"name": str(r.get("name") or domain)[:60], "karte": str(r.get("karte") or "")[:80],
                                "zeit": time.monotonic(), "eintraege": eintraege}

    def _alle(self) -> list[dict[str, Any]]:
        return [e for q in self.quellen.values() for e in q["eintraege"].values()]

    def _name(self, domain: str) -> str:
        if domain == DOMAIN:
            return NAME
        if domain == FAMILIENAUFGABEN_DOMAIN:
            return "peBs Familienaufgaben"
        return (self.quellen.get(domain) or {}).get("name") or domain

    def _links(self) -> set[frozenset[str]]:
        return {frozenset(x) for x in self._daten.get("links") or [] if isinstance(x, list) and len(x) == 2}

    # ------------------------------------------------------------------ Orte der Karten (für Links)

    async def _orte_laden(self) -> None:
        if self.orte and time.monotonic() - self._orte_zeit < VERBUND_ORTE_S:
            return
        gefunden: dict[str, dict[str, str]] = {}
        try:
            lovelace = self.hass.data.get("lovelace")
            dashboards = getattr(lovelace, "dashboards", None)
            if dashboards is None and isinstance(lovelace, dict):
                dashboards = lovelace.get("dashboards")
            for url_path, dash in list((dashboards or {}).items()):
                try:
                    cfg = await dash.async_load(False)
                except Exception:  # noqa: BLE001 – leeres oder fehlerhaftes Dashboard
                    continue
                if not isinstance(cfg, dict):
                    continue
                basis = url_path or "lovelace"
                for nr, ansicht in enumerate(cfg.get("views") or []):
                    if not isinstance(ansicht, dict):
                        continue
                    for typ in _kartentypen(ansicht):
                        t = str(typ).removeprefix("custom:")
                        if t not in gefunden:
                            gefunden[t] = {"pfad": f"/{basis}/{ansicht.get('path') or nr}",
                                           "titel": str(ansicht.get("title") or "")}
        except Exception:  # noqa: BLE001 – ohne Orte gibt es keine Links
            _LOGGER.debug("peBs-Verbund: Karten in den Dashboards nicht gefunden", exc_info=True)
        self.orte = gefunden
        self._orte_zeit = time.monotonic()

    def _pfad(self, link: Any) -> str:
        if not isinstance(link, dict):
            return ""
        pfad = str(link.get("pfad") or "")
        if not pfad and link.get("karte"):
            pfad = (self.orte.get(str(link["karte"]).removeprefix("custom:")) or {}).get("pfad") or ""
        if not pfad.startswith("/") or len(pfad) > 200:
            return ""
        par = link.get("parameter")
        if isinstance(par, dict) and par:
            sauber = {str(k)[:40]: str(v)[:200] for k, v in list(par.items())[:6] if v not in (None, "")}
            pfad += ("&" if "?" in pfad else "?") + urlencode({**sauber, "pebs_t": str(int(time.time()))})
        return pfad

    # ------------------------------------------------------------------ Stand weitergeben

    async def status(self, daten: dict[str, Any]) -> dict[str, Any]:
        """Dienst ``verbund_status``: eine Integration meldet eine Antwort ihres Nutzers."""
        herkunft = str(daten.get("herkunft") or "").strip()
        eid = str(daten.get("id") or "").strip()[:120]
        stand = str(daten.get("status") or "").strip()
        if not re.fullmatch(r"[a-z0-9_]{2,60}", herkunft) or not eid or stand not in VL.STATUS:
            return {"ok": False, "fehler": "herkunft, id und status (offen, erledigt, ignoriert, spaeter) angeben."}
        async with self._sperre:
            q = self.quellen.setdefault(herkunft, {"name": herkunft, "karte": "", "zeit": 0.0, "eintraege": {}})
            e = q["eintraege"].get(eid)
            if e is None:
                e = q["eintraege"][eid] = {"herkunft": herkunft, "id": eid, "art": "", "thema": "",
                                           "titel": str(daten.get("titel") or "")[:200], "text": "",
                                           "schluessel": str(daten.get("schluessel") or "")[:40],
                                           "bezuege": VL.bezuege_sauber(daten.get("bezuege")), "link": None}
            elif daten.get("bezuege"):
                e["bezuege"] = VL.bezuege_sauber(daten.get("bezuege")) or e.get("bezuege") or []
            e["status"] = stand
            jetzt = dt_util.now().isoformat(timespec="seconds")
            e["zeit"] = jetzt
            name = self._name(herkunft)
            weiter: list[str] = []
            andere: list[str] = []
            links = self._links()
            for z in self._alle():
                if z is e or z.get("status") == stand or not VL.gleiche_sache(e, z, links):
                    continue
                if stand == "spaeter":
                    continue  # „später“ gilt nur dort, wo es gewählt wurde
                r = await self._rufen(z["herkunft"], "verbund_status", {
                    "id": z["id"], "status": stand, "von": herkunft, "von_name": name})
                if r and r.get("ok"):
                    z["status"] = stand
                    z["verbund"] = {"von": herkunft, "von_name": name, "status": stand, "zeit": jetzt}
                    weiter.append(f"{z['herkunft']}:{z['id']}")
                    if z.get("schluessel"):
                        andere.append(z["schluessel"])
            # ab 1.72.0 auch die Claude-Fragen und Aufgaben der Einträge, an die es weiterging
            ausser = set(daten.get("_ausser") or ())
            fragen = aufgaben = 0
            for schl in dict.fromkeys([e.get("schluessel") or ""] + andere):
                if not schl:
                    continue
                if stand in VL.GESCHLOSSEN:
                    fragen += self.fragen_schliessen(schl, name, ausser)
                if stand in ("erledigt", "ignoriert", "offen"):
                    r = await self._rufen(FAMILIENAUFGABEN_DOMAIN, "verbund_status", {
                        "verweis": schl, "status": stand, "von": herkunft, "von_name": name})
                    aufgaben += int((r or {}).get("geaendert") or 0)
            log = self._daten.setdefault("log", [])
            log.append({"zeit": jetzt, "herkunft": herkunft, "id": eid, "status": stand,
                        "titel": e.get("titel") or "", "weiter": weiter, "fragen": fragen, "aufgaben": aufgaben})
            del log[:-VERBUND_LOG_MAX]
            self.k._speichern()
        return {"ok": True, "weiter": weiter, "fragen": fragen, "aufgaben": aufgaben}

    def fragen_schliessen(self, schluessel: str, von_name: str, ausser: set[str] | None = None) -> int:
        """Claude-Fragen zu einem erledigten Eintrag: offene abbrechen, beantwortete als gelesen markieren (ohne
        ``ausser`` – z. B. die Antwort, mit der Claude den Eintrag erledigt hat)."""
        if not schluessel:
            return 0
        jetzt = dt_util.now().isoformat(timespec="seconds")
        n = 0
        for f in self.k.daten.get("fragen", {}).values():
            if f.get("schluessel") != schluessel:
                continue
            for a in f.get("auftraege") or []:
                if ausser and a.get("id") in ausser:
                    continue
                if a.get("status") in ("geplant", "faellig"):
                    a.update(status="abgebrochen", beendet=jetzt, grund=f"Eintrag in {von_name} erledigt")
                    n += 1
                elif a.get("status") != "laeuft" and not a.get("gelesen"):
                    a["gelesen"] = jetzt
                    n += 1
        return n

    # ------------------------------------------------------------------ Zusammenhang

    async def zusammenhang(self, daten: dict[str, Any]) -> dict[str, Any]:
        """Dienst ``zusammenhang``: je Eintrag (ref, herkunft, id, schluessel, bezuege) Kurzzeile und – mit
        ``voll`` – alle Treffer nach Integration."""
        anfrage = [x for x in (daten.get("eintraege") or [])[:150] if isinstance(x, dict) and x.get("ref")]
        voll = bool(daten.get("voll"))
        if not anfrage:
            return {"ok": True, "eintraege": {}}
        await self._orte_laden()
        eintraege = []
        for x in anfrage:
            herkunft = str(x.get("herkunft") or "")[:60]
            eid = str(x.get("id") or "")[:120]
            schl = str(x.get("schluessel") or "")[:40]
            bekannt = (self.quellen.get(herkunft) or {}).get("eintraege", {}).get(eid) or {}
            if not bekannt and schl:  # ab 1.72.0: auch über den Schlüssel aus „Weitergeben“
                bekannt = self.eintrag_zu(schl) or {}
                if bekannt and not herkunft:
                    herkunft, eid = bekannt["herkunft"], bekannt["id"]
            bez = VL.bezuege_sauber(x.get("bezuege")) or bekannt.get("bezuege") or []
            if herkunft == DOMAIN and eid:
                bez = VL.bezuege_sauber(bez + self._eigene_bezuege(eid))
            eintraege.append({"ref": str(x["ref"])[:40], "herkunft": herkunft, "id": eid,
                              "schluessel": schl or str(bekannt.get("schluessel") or "")[:40],
                              "bezuege": bez, "such": self._such_bezuege(bez), "thema": bekannt.get("thema") or "",
                              "datum": bekannt.get("datum"), "status": bekannt.get("status") or "offen"})
        treffer = await self._suchen_bei_allen(eintraege)
        aufgaben = await self._aufgaben([e["schluessel"] for e in eintraege if e["schluessel"]])
        links = self._links()
        aus: dict[str, Any] = {}
        for e in eintraege:
            gruppen: list[dict[str, Any]] = []
            erledigt = None
            # dieselbe Sache bzw. verwandte Einträge in anderen Integrationen
            verw: dict[str, list[dict[str, Any]]] = {}
            for z in self._alle():
                if z["herkunft"] == e["herkunft"]:
                    continue
                gleich = VL.gleiche_sache(e, z, links)
                if not gleich and not VL.verwandt({**e, "bezuege": e["such"]}, z):
                    continue
                if gleich and z.get("status") in VL.GESCHLOSSEN and e["status"] not in VL.GESCHLOSSEN:
                    t = VL.status_text(z["status"], self._name(z["herkunft"]), z.get("zeit"))
                    erledigt = {"von": z["herkunft"], "von_name": self._name(z["herkunft"]), "status": z["status"],
                                "zeit": z.get("zeit"), "text": t[:1].upper() + t[1:]}
                zst = z.get("status") or "offen"
                verb = z.get("verbund") or {}
                verw.setdefault(z["herkunft"], []).append({
                    "art": "eintrag", "titel": z.get("titel") or "", "text": z.get("text") or "",
                    "status": zst, "status_text": VL.status_text(zst, verb.get("von_name") or "", verb.get("zeit")
                                                                 or z.get("zeit")),
                    "gleich": gleich, "link": {"pfad": self._pfad(z.get("link"))}})
            for d, liste in verw.items():
                gruppen.append({"domain": d, "name": self._name(d), "icon": "mdi:alert-circle-outline",
                                "treffer": liste[:10]})
            # Treffer aus den Integrationen (Buchungen, Bestellungen …)
            for d, liste in treffer.items():
                if d == e["herkunft"]:
                    continue
                passend, gesehen = [], set()
                for t in liste:
                    if t.get("bezug") not in e["such"]:
                        continue
                    # ab 1.73.1: derselbe Treffer über mehrere Bezüge (Buchung, Dokument, Paperless …) nur einmal
                    k = (str(t.get("art") or ""), str(t.get("id"))) if t.get("id") not in (None, "") else None
                    if k is not None and k in gesehen:
                        continue
                    if k is not None:
                        gesehen.add(k)
                    passend.append(t)
                if passend:
                    # ab 1.73.2: gleiche Treffer (gleicher Titel, z. B. je Zahlung eines Vertrags) als eine Zeile
                    liste = VL.buendeln([{**{k: t.get(k) for k in ("art", "titel", "text", "datum", "betrag")},
                                          "link": {"pfad": self._pfad(t.get("link"))}} for t in passend])
                    gruppen.append({"domain": d, "name": self._name(d), "icon": "mdi:link-variant",
                                    "treffer": liste[:12]})
            # eigene Dokumente und Mails
            if e["herkunft"] != DOMAIN:
                docs = self._intern_suchen(e["such"])
                if docs:
                    gruppen.append({"domain": DOMAIN, "name": "Dokumente und Mails", "kurz": "Dokumente",
                                    "icon": "mdi:file-document-outline", "treffer": docs})
            # Claude-Fragen und Aufgaben, die aus dem Eintrag entstanden sind
            fr = self._fragen(e["schluessel"]) + [f for o in self._urspruenge(e["bezuege"])
                                                  for f in self._fragen(o.get("schluessel") or "")]
            if fr:
                gruppen.append({"domain": DOMAIN, "name": "Claude-Fragen", "icon": "mdi:chat-question-outline",
                                "treffer": fr})
            au = aufgaben.get(e["schluessel"]) or []
            if au:
                gruppen.append({"domain": FAMILIENAUFGABEN_DOMAIN, "name": "Aufgaben", "icon":
                                "mdi:clipboard-check-outline", "treffer": au})
            gruppen = VL.zusammenlegen(gruppen)
            eintrag: dict[str, Any] = {"anzahl": VL.anzahl(gruppen), "kurz": VL.kurz(gruppen), "erledigt": erledigt}
            if voll:
                eintrag["gruppen"] = gruppen
            aus[e["ref"]] = eintrag
        return {"ok": True, "eintraege": aus}

    async def _suchen_bei_allen(self, eintraege: list[dict[str, Any]]) -> dict[str, list[dict[str, Any]]]:
        """Je Integration mit ``verbund_suchen`` ein Aufruf mit den Bezügen aller Einträge (gemerkt kurze Zeit)."""
        aus: dict[str, list[dict[str, Any]]] = {}
        for d in self._domains("verbund_suchen"):
            bez = sorted({b for e in eintraege if e["herkunft"] != d for b in e.get("such") or e["bezuege"]})
            if not bez:
                continue
            schluessel = (d, tuple(bez))
            alt = self._suche_cache.get(schluessel)
            if alt and time.monotonic() - alt[0] < VERBUND_SUCHEN_S:
                aus[d] = alt[1]
                continue
            gesammelt: list[dict[str, Any]] = []
            for i in range(0, len(bez), 250):
                r = await self._rufen(d, "verbund_suchen", {"bezuege": bez[i:i + 250]})
                if r and r.get("ok"):
                    gesammelt += [t for t in r.get("treffer") or [] if isinstance(t, dict)]
                    if r.get("name"):
                        self.quellen.setdefault(d, {"name": r["name"], "karte": r.get("karte") or "", "zeit": 0.0,
                                                    "eintraege": {}})
            self._suche_cache[schluessel] = (time.monotonic(), gesammelt)
            if len(self._suche_cache) > 200:
                for k in list(self._suche_cache)[:100]:
                    self._suche_cache.pop(k, None)
            aus[d] = gesammelt
        return aus

    # ------------------------------------------------------------------ Verarbeitet und weitergeleitet an (ab 1.85.0)

    async def verteilung(self, daten: dict[str, Any]) -> dict[str, Any]:
        """Dienst ``verteilung``: wo ein Dokument überall angekommen ist. Je Integration zählt nur, was an genau diesem
        Dokument hängt (Bezug ``dokument:``/``paperless:``, bei peBs Kontoauszüge auch die zugeordnete Buchung) – nicht
        Verwandtes über Rechnungs- oder Vertragsnummern, das zeigt ``zusammenhang``. Gefragt wird
        ``verbund_dokumente`` (nur Bereich, keine Inhalte), sonst ``verbund_suchen``."""
        dok = self.k._dok(str(daten.get("id") or ""))
        if dok is None or dok.get("frage"):
            return {"ok": False, "fehler": "Unbekanntes Dokument (Kennung d…)."}
        await self._orte_laden()
        eigen = [f"dokument:{dok['id']}"]
        if dok.get("paperless_id") not in (None, ""):
            eigen.append(f"paperless:{dok['paperless_id']}")
        buchungen = [f"buchung:{u}" for u in self.k._zahlung_ids(dok)]
        dienste = {d: "verbund_suchen" for d in self._domains("verbund_suchen")}
        dienste.update({d: "verbund_dokumente" for d in self._domains("verbund_dokumente")})

        async def fragen(d: str, dienst: str) -> tuple[str, dict[str, Any] | None, list[str]]:
            bez = VL.bezuege_sauber(eigen + (buchungen if d == KONTOAUSZUEGE_DOMAIN else []))
            return d, await self._rufen(d, dienst, {"bezuege": bez}), bez

        treffer: dict[str, dict[str, Any]] = {}
        gefragt: set[str] = set()
        stumm: list[str] = []
        for d, r, bez in await asyncio.gather(*(fragen(d, x) for d, x in dienste.items())):
            if not r or not r.get("ok"):
                stumm.append(self._name(d))
                continue
            gefragt.add(d)
            gesehen: set[tuple[str, str]] = set()
            passend: list[dict[str, Any]] = []
            for t in r.get("treffer") or []:
                if not isinstance(t, dict) or t.get("bezug") not in bez:
                    continue
                k = (str(t.get("art") or ""), str(t.get("id") or t.get("titel") or ""))
                if k in gesehen:
                    continue
                gesehen.add(k)
                passend.append({**{x: t.get(x) for x in ("id", "art", "titel", "text", "datum", "betrag")},
                                "link": {"pfad": self._pfad(t.get("link"))}})
            orte = [{"titel": str(t.get("titel") or "")[:200], "text": str(t.get("text") or "")[:300],
                     "pfad": (t.get("link") or {}).get("pfad") or "", "id": str(t.get("id") or "")} for t in VL.buendeln(passend)[:12]]
            treffer[d] = {"name": str(r.get("name") or self._name(d))[:60], "orte": orte}
        ziele = VL.verteilung(treffer, dok.get("weitergaben") or [], {z: i["domain"] for z, i in ZIELE.items()}, gefragt)
        packung = dok.get("packung_stand")
        if isinstance(packung, dict) and not any(z["domain"] == MEDIKAMENTE_DOMAIN for z in ziele):
            ziele.append({"domain": MEDIKAMENTE_DOMAIN, "name": "peBs Medikamente",
                          "status": "ok" if packung.get("ok") else "fehler",
                          "text": packung.get("text") or "Packungsfoto übergeben.", "orte": []})
        geraete = dok.get("geraete_stand")
        if isinstance(geraete, dict) and not geraete.get("ok"):
            ziele.append({"domain": GERAETE_DOMAIN, "name": "peBs Geräteverwaltung", "status": "fehler",
                          "text": geraete.get("text") or "Geräte noch nicht übergeben – wird wiederholt.", "orte": []})
        moeglich = await self._korrekturen(dok, ziele)
        ab = dok.get("ablage") or {}
        pfad = str(dok.get("drive_pfad") or "")
        return {"ok": True, "id": dok["id"], "ziele": ziele, "moeglich": moeglich, "eigen": self._eigene_bereiche(dok),
                "paperless": dok.get("paperless_id"), "drive": pfad.rsplit("/", 1)[0] if "/" in pfad else "",
                "einsortiert": bool(ab.get("erledigt")), "stumm": sorted(stumm)}

    # ------------------------------------------------------------------ Korrigieren (ab 1.88.0)

    @staticmethod
    def _dok_angaben(dok: dict[str, Any]) -> dict[str, Any]:
        return {"dokument": dok["id"], "paperless_id": dok.get("paperless_id") or None}

    async def _korrekturen(self, dok: dict[str, Any], ziele: list[dict[str, Any]]) -> list[dict[str, Any]]:
        """Je Integration fragen, was sich zurücknehmen lässt (in ``ziele`` eingesetzt) und welche das Dokument noch
        annehmen könnten → Liste für „Gehört zu“ [{domain, name, wahl}]."""
        domains = self._domains(VERBUND_KORREKTUR)
        antworten = await asyncio.gather(*(self._rufen(d, VERBUND_KORREKTUR, {"aktion": "stand", **self._dok_angaben(dok)})
                                           for d in domains))
        moeglich: dict[str, dict[str, Any]] = {}
        for d, r in zip(domains, antworten, strict=True):
            if not r or not r.get("ok"):
                continue
            name = str(r.get("name") or self._name(d))[:60]
            VL.posten_einsetzen(ziele, d, name, [p for p in r.get("posten") or [] if isinstance(p, dict)])
            if r.get("annehmen"):
                moeglich[d] = {"domain": d, "name": name, "wahl": r.get("annehmen_wahl") or []}
        for z in ziele:
            if z["domain"] == KONTOAUSZUEGE_DOMAIN and z["orte"] and isinstance(dok.get("zahlung"), dict):
                z["orte"][0]["korrektur"] = {"id": "zahlung", "weg_text": "Falsche Zahlung"}
        je_domain = {i["domain"]: z for z, i in ZIELE.items() if z in ZIELE_AUSWERTUNG}
        for d, z in je_domain.items():
            g = next((x for x in ziele if x["domain"] == d), None)
            if g is None and self.k.post.da(z):
                moeglich[d] = {"domain": d, "name": ZIELE[z]["name"], "wahl": []}
            elif g is not None and not any(o.get("korrektur") for o in g["orte"]):
                g["korrektur"] = {"id": "", "weg_text": "Gehört nicht dorthin"}  # übergeben, dort aber (noch) nichts
        if not dok.get("auswertung") or not dok.get("paperless_id"):
            return []
        # was schon dort liegt, wird nicht noch einmal angeboten – ganz Zurückgenommenes hat „Rückgängig“ in der Zeile
        da = {z["domain"] for z in ziele}
        fragen = {ZIELE[a["ziel"]]["domain"] for a in dok.get("aufgaben") or []
                  if a.get("system") == "weiterleiten" and not a.get("erledigt") and a.get("ziel") in ZIELE}
        return sorted((m for d, m in moeglich.items() if d not in fragen and (d not in da or d == GERAETE_DOMAIN and not any(
            z["domain"] == d and z["orte"] for z in ziele))), key=lambda m: m["name"].lower())

    async def korrigieren(self, daten: dict[str, Any]) -> dict[str, Any]:
        """Dienst ``korrigieren`` (id, domain, aktion weg|zurueck|aendern|annehmen, eintrag, wert): was ein Dokument in
        einer Integration bewirkt hat, von hier aus zurücknehmen, ändern oder das Dokument dorthin geben."""
        dok = self.k._dok(str(daten.get("id") or ""))
        if dok is None or dok.get("frage"):
            return {"ok": False, "fehler": "Unbekanntes Dokument (Kennung d…)."}
        domain, aktion = str(daten.get("domain") or ""), str(daten.get("aktion") or "")
        eintrag, wert = str(daten.get("eintrag") or ""), str(daten.get("wert") or "")
        if aktion not in ("weg", "zurueck", "aendern", "annehmen"):
            return {"ok": False, "fehler": "Unbekannte Aktion (weg, zurueck, aendern, annehmen)."}
        if domain == DOMAIN:
            if eintrag != "steuer" or aktion not in ("weg", "zurueck"):
                return {"ok": False, "fehler": "Das lässt sich hier nicht ändern."}
            if aktion == "weg":
                r = self.k._steuer_dienst({"aktion": "setzen", "id": dok["id"], "relevant": False})
                return {**r, "text": "Steht nicht mehr in der Steuerliste."} if r.get("ok") else r
            r = self.k._steuer_dienst({"aktion": "automatisch", "id": dok["id"]})
            return {**r, "text": "Steht wieder in der Steuerliste."} if r.get("ok") else r
        if domain == KONTOAUSZUEGE_DOMAIN:
            if aktion != "weg":
                return {"ok": False, "fehler": "Eine andere Zahlung wählst du unten unter „Zahlung“."}
            r = await self.k._zahlung_dienst({"aktion": "loesen", "id": dok["id"]})
            return {**r, "text": "Zahlung gelöst – eine andere wählst du unter „Zahlung“."} if r.get("ok") else r
        ziel = next((z for z in ZIELE_AUSWERTUNG if ZIELE[z]["domain"] == domain), "")
        if not ziel and domain not in self._domains(VERBUND_KORREKTUR):
            return {"ok": False, "fehler": "Diese Integration ist nicht da oder nimmt keine Korrekturen an."}
        if aktion == "annehmen":
            return await self._annehmen(dok, domain, ziel, wert)
        text = "Wird nicht mehr dorthin gegeben."
        if eintrag:
            r = await self._rufen(domain, VERBUND_KORREKTUR, {"aktion": aktion, "id": eintrag, "wert": wert,
                                                              **self._dok_angaben(dok)}, KORRIGIEREN_S)
            if not r or not r.get("ok"):
                return {"ok": False, "fehler": str((r or {}).get("fehler") or f"{self._name(domain)} hat nicht geantwortet – "
                                                                              "bitte gleich noch einmal ansehen.")}
            text = str(r.get("text") or "Gespeichert.")
        elif not ziel or aktion != "weg":
            return {"ok": False, "fehler": "Welcher Eintrag?"}
        if ziel:
            if aktion == "weg":
                self.k.post.nicht_weiterleiten(dok, ziel)
            else:
                (dok.get("ziele_antwort") or {}).pop(ziel, None)
        self.k._speichern(dok)
        return {"ok": True, "text": text}

    async def _annehmen(self, dok: dict[str, Any], domain: str, ziel: str, wert: str) -> dict[str, Any]:
        if ziel:
            return self.k.post.weiterleiten({"id": dok["id"], "ziel": ziel})
        kopf = self._dok_angaben(dok)
        stand = await self._rufen(domain, VERBUND_KORREKTUR, {"aktion": "stand", **kopf}) or {}
        name = str(stand.get("name") or self._name(domain))
        if stand.get("annehmen") == "lesen":  # braucht Werte, die Claude lesen muss: gezielt neu auswerten
            wunsch = [w for w in dok.get("ziel_wunsch") or [] if w.get("domain") != domain]
            dok["ziel_wunsch"] = [*wunsch, {"domain": domain, "name": name,
                                            "hinweis": str(stand.get("lesen_hinweis") or "")[:600]}]
            r = self.k._neu_auswerten({"ids": [dok["id"]]})
            if not r.get("ok"):
                dok["ziel_wunsch"] = wunsch
                return r
            return {"ok": True, "text": f"Claude liest das Dokument noch einmal für {name} – danach steht es dort."}
        if stand.get("annehmen") != "direkt":
            return {"ok": False, "fehler": f"{name} kann mit diesem Dokument nichts anfangen."}
        if stand.get("annehmen_wahl") and not wert:
            return {"ok": False, "fehler": "Bitte auswählen, wohin genau."}
        r = await self._rufen(domain, VERBUND_KORREKTUR, {
            "aktion": "annehmen", "wert": wert, "angaben": self.k.angaben_fuer_integration(dok), **kopf}, KORRIGIEREN_S)
        if not r or not r.get("ok"):
            return {"ok": False, "fehler": str((r or {}).get("fehler") or f"{name} hat nicht geantwortet.")}
        self.k._speichern(dok)
        return {"ok": True, "text": str(r.get("text") or f"An {name} gegeben.")}

    def _eigene_bereiche(self, dok: dict[str, Any]) -> list[dict[str, str]]:
        """Reiter des Assistenten, in denen das Dokument auch steht: Zahlungen, Steuer, Rezepte."""
        heute = dt_util.now().date()
        aus: list[dict[str, str]] = []
        try:
            r = self.k.zahlung_status(dok, heute, str(self.k.daten.get("abgleich", {}).get("bis") or ""))
            if r and r.get("stand") not in (None, "", "keine", "beleg"):
                aus.append({"reiter": "zahlungen", "titel": "Zahlungen", "text": ""})
            s = self.k._steuer_eintrag(dok, heute)
        except Exception:  # noqa: BLE001 – die übrigen Ziele trotzdem zeigen
            _LOGGER.debug("peBs-Verbund: eigene Bereiche nicht bestimmt", exc_info=True)
            s = None
        if s and s.get("relevant"):
            namen = list(dict.fromkeys(p["name"] for p in s.get("posten") or []))
            aus.append({"reiter": "steuer", "titel": f"Steuer {s['jahr']}" if s.get("jahr") else "Steuer",
                        "text": ", ".join(namen), "korrektur": {"id": "steuer", "weg_text": "Nicht für die Steuer"}})
        elif isinstance(dok.get("steuer_hand"), dict) and dok["steuer_hand"].get("relevant") is False and (
                (dok.get("auswertung") or {}).get("steuer") or {}).get("relevant"):
            aus.append({"reiter": "steuer", "titel": "Steuer", "text": "von dir herausgenommen",
                        "korrektur": {"id": "steuer", "weg": True}})
        n = sum(1 for x in self.k.daten.get("rezepte", {}).values() if x.get("dokument") == dok["id"])
        if n:
            aus.append({"reiter": "rezepte", "titel": "Rezepte", "text": f"{n} {'Rezept' if n == 1 else 'Rezepte'}"})
        return aus

    async def _aufgaben(self, schluessel: list[str]) -> dict[str, list[dict[str, Any]]]:
        if not schluessel:
            return {}
        r = await self._rufen(FAMILIENAUFGABEN_DOMAIN, "verweise", {"verweise": sorted(set(schluessel))})
        aus: dict[str, list[dict[str, Any]]] = {}
        for v, a in ((r or {}).get("verweise") or {}).items():
            if isinstance(a, dict):
                erledigt = a.get("status") == "erledigt"
                aus.setdefault(v, []).append({
                    "art": "aufgabe", "titel": a.get("titel") or "Aufgabe", "status": "erledigt" if erledigt else "offen",
                    "status_text": "erledigt" if erledigt else "offen",
                    "link": {"pfad": a.get("link") if str(a.get("link") or "").startswith("/") else ""}})
        return aus

    def _fragen(self, schluessel: str) -> list[dict[str, Any]]:
        if not schluessel:
            return []
        aus = []
        for f in self.k.daten.get("fragen", {}).values():
            if f.get("schluessel") != schluessel:
                continue
            for a in (f.get("auftraege") or [])[-5:]:
                if a.get("lesen"):
                    continue
                st = a.get("status") or ""
                antwort = str(a.get("antwort") or "")
                aus.append({"art": "frage", "titel": str(a.get("text") or "")[:200],
                            "text": (antwort[:300] + ("…" if len(antwort) > 300 else "")) if antwort else "",
                            "status": "offen" if st in ("geplant", "faellig", "laeuft") else "erledigt",
                            "status_text": {"geplant": "geplant", "faellig": "wartet auf Claude", "laeuft": "läuft",
                                            "beantwortet": "beantwortet", "abgebrochen": "abgebrochen"}.get(st, st),
                            "link": {"pfad": ""}})
        return aus

    def _intern_suchen(self, bezuege: list[str]) -> list[dict[str, Any]]:
        """Dokumente und Mails des Assistenten zu Bezügen: Paperless-Kennung, Buchung (Zahlung zugeordnet),
        Bestell-, Rechnungs- oder Vertragsnummer im Titel, in den Eckdaten oder in der Zusammenfassung."""
        paperless = {b.split(":", 1)[1] for b in bezuege if b.startswith("paperless:")}
        buchungen = {b.split(":", 1)[1] for b in bezuege if b.startswith("buchung:")}
        nummern = {_norm(b.split(":", 1)[1]) for b in bezuege
                   if b.split(":", 1)[0] in ("bestellnr", "rechnungsnr", "vertragsnr")}
        nummern = {n for n in nummern if len(n) >= 5}
        dok_ids = {b.split(":", 1)[1] for b in bezuege if b.split(":", 1)[0] in ("dokument", "mail")}
        if not (paperless or buchungen or nummern or dok_ids):
            return []
        ort = (getattr(self.k.post, "orte", None) or {}).get(ORT_ASSISTENT)
        aus = []
        quellen = list(self.k.daten.get("dokumente", {}).values())
        quellen += list((getattr(self.k.mail, "daten", {}) or {}).get("mails", {}).values())
        for d in quellen:
            ausw = d.get("auswertung") or {}
            grund = ""
            if str(d.get("id")) in dok_ids:
                grund = "dokument"
            elif d.get("paperless_id") is not None and str(d.get("paperless_id")) in paperless:
                grund = "paperless"
            elif buchungen and buchungen & set(self.k._zahlung_ids(d)):
                grund = "buchung"
            elif nummern:
                text = _norm(" ".join([str(ausw.get("titel") or ""), str(d.get("betreff") or ""),
                                       str(ausw.get("zusammenfassung") or "")]
                                      + [str(x.get("wert") or "") for x in ausw.get("eckdaten") or []
                                         if isinstance(x, dict)]))
                if any(n in text for n in nummern):
                    grund = "nummer"
            if not grund:
                continue
            titel = ausw.get("titel") or d.get("betreff") or d.get("name") or "Dokument"
            pfad = ""
            if ort and ort.get("pfad") and not d.get("mail"):
                pfad = f"{ort['pfad']}?{urlencode({'pebs': 'dokument', 'pebs_dok': d['id']})}"
            aus.append({"art": "mail" if d.get("mail") else "dokument", "titel": f"{'Mail' if d.get('mail') else 'Dokument'}: "
                        f"{str(titel)[:150]}", "text": str(ausw.get("zusammenfassung") or "")[:300],
                        "datum": ausw.get("datum") or str(d.get("hochgeladen") or d.get("datum") or "")[:10],
                        "link": {"pfad": pfad}})
            if len(aus) >= 12:
                break
        return aus

    def _urspruenge(self, bezuege: list[str]) -> list[dict[str, Any]]:
        """Einträge, aus denen dieser entstanden ist (Bezug „eintrag:<Schlüssel>“, z. B. eine Aufgabe aus einem
        Hinweis) – ab 1.72.2 auch Dokumente und Mails des Assistenten (Schlüssel aus „Weitergeben“)."""
        aus = []
        for b in bezuege:
            if not b.startswith("eintrag:"):
                continue
            schl = b.split(":", 1)[1]
            o = self.eintrag_zu(schl)
            if o is None and (eigen := self._eigene_schluessel().get(schl)):
                o = {"herkunft": DOMAIN, "id": eigen, "schluessel": schl, "bezuege": self._eigene_bezuege(eigen)}
            if o:
                aus.append(o)
        return aus

    def _eigene_schluessel(self) -> dict[str, str]:
        """Schlüssel aus „Weitergeben“ (Quelle „peBs Assistent“, „dok:<id>“ bzw. „mail:<id>“) → Kennung; neu
        gerechnet, wenn Dokumente oder Mails dazukommen."""
        doks = self.k.daten.get("dokumente", {})
        mails = (getattr(self.k.mail, "daten", {}) or {}).get("mails", {})
        stand = (len(doks), len(mails), next(reversed(doks), None), next(reversed(mails), None))
        if getattr(self, "_schl_stand", None) != stand:
            self._schl_index = {VL.wg_schluessel(NAME, f"dok:{i}"): i for i in doks}
            self._schl_index.update({VL.wg_schluessel(NAME, f"mail:{i}"): i for i in mails})
            self._schl_stand = stand
        return self._schl_index

    def _such_bezuege(self, bezuege: list[str]) -> list[str]:
        """Gesucht wird auch mit den Bezügen des Ursprungs – eine Aufgabe aus einem Hinweis zeigt so dessen Buchung,
        Bestellung und Dokumente (ab 1.72.0)."""
        dazu = [y for o in self._urspruenge(bezuege) for y in o.get("bezuege") or [] if not y.startswith("eintrag:")]
        return VL.bezuege_sauber(list(bezuege) + dazu) if dazu else list(bezuege)

    def _eigene_bezuege(self, eid: str) -> list[str]:
        """Bezüge eines Dokuments oder einer Mail des Assistenten (ab 1.72.0): Paperless-Kennung, zugeordnete
        Buchungen, Rechnungs- bzw. Kunden-/Vertragsnummern."""
        d = self.k._eintrag(eid)
        if not isinstance(d, dict):
            return []
        bez = [f"{'mail' if d.get('mail') else 'dokument'}:{eid}"]
        if d.get("paperless_id") not in (None, ""):
            bez.append(f"paperless:{d['paperless_id']}")
        bez += [f"buchung:{u}" for u in self.k._zahlung_ids(d)]
        try:
            r = logik.rechnung_oder_aufgabe(d) if d.get("auswertung") else None
        except Exception:  # noqa: BLE001 – Bezüge sind nur Anzeige
            r = None
        for x in (r or {}).get("referenzen") or []:
            if isinstance(x, dict) and x.get("wert") and not x.get("zahlung"):  # Zahlungsreferenz: keine Rechnungsnr.
                bez.append(f"{'rechnungsnr' if x.get('fest') else 'vertragsnr'}:{x['wert']}")
        return VL.bezuege_sauber(bez)

    def eintrag_zu(self, schluessel: str) -> dict[str, Any] | None:
        """Eintrag einer Integration zum Schlüssel aus „Weitergeben“ (Claude-Fragen hängen daran)."""
        if not schluessel:
            return None
        return next((x for x in self._alle() if x.get("schluessel") == schluessel), None)

    # ------------------------------------------------------------------ Anzeige in der Karte des Assistenten

    def uebersicht(self) -> dict[str, Any]:
        return {
            "quellen": [{"domain": d, "name": q["name"], "eintraege": len(q["eintraege"]),
                         "offen": sum(1 for e in q["eintraege"].values() if e.get("status") == "offen")}
                        for d, q in sorted(self.quellen.items())],
            "log": list(reversed((self._daten.get("log") or [])[-30:])),
        }
