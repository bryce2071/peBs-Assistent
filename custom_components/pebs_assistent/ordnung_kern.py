"""Paperless-Ordnung (ab 1.105.0, vorher in peBs Strom & Wasser): Übersicht holen, von selbst aufräumen, Fragen stellen.

Ablauf: ``pruefen`` liest die Metadaten aller Paperless-Dokumente, ``ordnung.analysieren`` macht daraus Befunde, und
``_selbst`` gibt Claude alles, was er noch nicht hatte (``aufraeumen`` mit ``auto``). Danach teilt ``ordnung_ablauf`` in
„in Arbeit“ (nur ansehen, Karte Paperless-Ordnung) und Fragen („Zu tun“ › „Paperless aufräumen“). Geprüft wird nach jeder
Änderung in Paperless, alle ``TAKT_MIN`` Minuten, solange etwas in Arbeit ist, und sonst alle ``RUHE_H`` Stunden.
"""

from __future__ import annotations

import asyncio
import copy
from datetime import timedelta
import logging
import re
from typing import Any

from homeassistant.core import callback
from homeassistant.helpers import entity_registry as er
from homeassistant.helpers.dispatcher import async_dispatcher_send
from homeassistant.helpers.event import async_track_state_change_event
from homeassistant.helpers.storage import Store
from homeassistant.util import dt as dt_util

from . import hinweise, ordnung, ordnung_ablauf as OA, zusammenfuehren
from . import lernen as LN
from .const import DOMAIN, EREIGNIS_PAPERLESS, SIGNAL_NEU
from .nach_start import async_call_later, async_track_time_interval
from .quellen import Paperless, QuellenFehler

_LOGGER = logging.getLogger(__name__)
HERKUNFT = "Paperless-Ordnung"
ALT_DOMAIN = "pebs_strom_wasser"
ALT_HERKUNFT = "peBs Strom & Wasser"
ABLEGEN_DIENST = ("pyscript", "paperless_ordnung_posteingang")  # nimmt Vollständiges aus dem Posteingang (falls da)
ABLEGEN_WARTEN_S = 3
SAMMELN_S = 20
TAKT_MIN = 5
RUHE_H = 6
JUNG_MIN = 10  # eben erst in Paperless angekommen: erst wertet der Assistent selbst aus
GELOESCHT_MAX = 30
AUSNAHMEN_MAX = 500
OFFEN = ("geplant", "faellig", "laeuft")
IN_ARBEIT = ("neu", "drive", "paperless", "wartet")
_FELDER = "id,title,created,added,correspondent,document_type,tags,original_file_name"


def _iso() -> str:
    return dt_util.now().isoformat(timespec="seconds")


class Ordnung:
    def __init__(self, kern: Any) -> None:
        self.k = kern
        self.hass = kern.hass
        self._store: Store = Store(self.hass, 1, f"{DOMAIN}.ordnung")
        self.daten: dict[str, Any] = {"inventar": {}, "zeit": "", "antworten": {}, "behalten": [], "geloescht": [],
                                      "ausnahmen": {}, "auto": {}, "umgezogen": ""}
        self.o: dict[str, Any] | None = None
        self.sicht: dict[str, Any] = {"fragen": [], "arbeit": [], "hinweise": []}
        self._sperre = asyncio.Lock()
        self._zusammen = asyncio.Lock()
        self._timer: Any = None
        self._stopp = False
        self.fehler = ""
        self._max_pid = 0  # neuestes Dokument des Assistenten beim letzten Prüfen

    # ------------------------------------------------------------ Laden, Umzug, Start

    async def async_laden(self) -> None:
        alt = await self._store.async_load()
        for k, v in (alt or {}).items():
            if k in self.daten and isinstance(v, type(self.daten[k])):
                self.daten[k] = v
        if not self.daten["umgezogen"]:
            await self._umziehen()
        for f in self.k.daten["fragen"].values():  # Aufträge von vor 1.105.0 gehören jetzt hierher
            if f.get("herkunft") == ALT_HERKUNFT and str(f.get("schluessel") or "").startswith("pl-ordnung_"):
                f["herkunft"] = HERKUNFT
        await self._rechnen()

    async def _umziehen(self) -> None:
        """Einmal: Antworten, „So lassen“, „Behalten“ und Gelöschtes aus peBs Strom & Wasser übernehmen (nur lesen)."""
        for e in self.hass.config_entries.async_entries(ALT_DOMAIN):
            try:
                alt = await Store(self.hass, 1, f"{ALT_DOMAIN}.{e.entry_id}").async_load() or {}
            except Exception:  # noqa: BLE001 – ohne die alten Angaben geht es genauso
                _LOGGER.warning("Paperless-Ordnung: Angaben aus peBs Strom & Wasser nicht lesbar", exc_info=True)
                continue
            self.daten["antworten"].update({k: v for k, v in (alt.get("antworten") or {}).items()
                                            if str(k).startswith("ordnung_")})
            hinweise.umstellen(self.daten["antworten"])
            for neu, frueher, art in (("behalten", "ordnung_behalten", list), ("geloescht", "ordnung_geloescht", list),
                                      ("ausnahmen", "ordnung_ausnahmen", dict), ("inventar", "inventar", dict),
                                      ("zeit", "inventar_zeit", str)):
                if isinstance(alt.get(frueher), art) and not self.daten[neu]:
                    self.daten[neu] = alt[frueher]
        self.daten["umgezogen"] = _iso()
        self._speichern()

    def _speichern(self) -> None:
        self._store.async_delay_save(lambda: self.daten, 2)

    @callback
    def starten(self) -> list[Any]:
        aus = [async_call_later(self.hass, 120, self._takt_erst),
               async_track_time_interval(self.hass, self._takt, timedelta(minutes=TAKT_MIN)),
               self.hass.bus.async_listen(EREIGNIS_PAPERLESS, self.bald)]
        zaehler = [e.entity_id for e in er.async_get(self.hass).entities.values()
                   if e.platform == "paperless_ngx" and str(e.unique_id).endswith("documents_inbox")]
        if zaehler:
            aus.append(async_track_state_change_event(self.hass, zaehler, self._eingang_geaendert))
        return aus

    @callback
    def stoppen(self) -> None:
        self._stopp = True
        if self._timer:
            self._timer()
            self._timer = None

    @callback
    def _eingang_geaendert(self, ereignis: Any) -> None:
        alt, neu = ereignis.data.get("old_state"), ereignis.data.get("new_state")
        if alt and neu and alt.state != neu.state and str(neu.state).isdigit():
            self.bald()

    @callback
    def bald(self, _ereignis: Any = None) -> None:
        """Kurz sammeln, dann neu prüfen."""
        if self._stopp:
            return
        if self._timer:
            self._timer()
        self._timer = async_call_later(self.hass, SAMMELN_S, self._pruefen_still)

    async def _takt_erst(self, _jetzt: Any = None) -> None:
        await self._pruefen_still()

    async def _takt(self, _jetzt: Any = None) -> None:
        seit = dt_util.parse_datetime(self.daten["zeit"] or "")
        alt = seit is None or dt_util.now() - seit > timedelta(hours=RUHE_H)
        if alt or self.sicht["arbeit"] or self._belegt() or self._neueste() > self._max_pid:
            await self._pruefen_still()

    def _neueste(self) -> int:
        return max((int(d.get("paperless_id") or 0) for d in self.k.daten["dokumente"].values()), default=0)

    async def _pruefen_still(self, _jetzt: Any = None) -> None:
        self._timer = None
        try:
            await self.pruefen()
        except (QuellenFehler, TimeoutError, OSError) as err:
            self.fehler = str(err)
            _LOGGER.debug("Paperless-Ordnung nicht geprüft: %s", err)

    # ------------------------------------------------------------ Paperless lesen

    async def _alle(self, pl: Paperless, pfad: str, params: dict[str, Any], grenze: int) -> list[dict[str, Any]]:
        aus: list[dict[str, Any]] = []
        seite = 1
        while len(aus) < grenze:
            status, daten = await pl._anfrage("GET", f"/api/{pfad}/",  # noqa: SLF001
                                              params={"page_size": 250, "page": seite, **params}, zeit=60)
            teil = (daten or {}).get("results") if isinstance(daten, dict) else None
            if status >= 400 or not isinstance(teil, list):
                raise QuellenFehler(f"Paperless liefert „{pfad}“ nicht.")
            aus += teil
            if not daten.get("next") or not teil:
                break
            seite += 1
        return aus

    async def _inventar(self, pl: Paperless) -> dict[str, Any]:
        """Nur Metadaten: Dokumente, Tags, Typen, Korrespondenten, Felder, Speicherpfade, Ansichten, Workflows."""
        docs = await self._alle(pl, "documents", {"fields": _FELDER, "ordering": "-added"}, 20000)

        async def liste(pfad: str, schluessel: tuple[str, ...]) -> list[dict[str, Any]]:
            return [{k: x.get(k) for k in schluessel} for x in await self._alle(pl, pfad, {}, 5000)]

        async def neben(pfad: str) -> list[dict[str, Any]]:  # nur für Vorschläge – ohne Recht darauf eben leer
            try:
                return await liste(pfad, ("id", "name"))
            except QuellenFehler:
                return []

        try:
            workflows = ordnung.workflows_kurz(await self._alle(pl, "workflows", {}, 500))
        except QuellenFehler:
            workflows = None
        return {"url": pl.url, "dokumente": [{k: x.get(k) for k in _FELDER.split(",")} for x in docs],
                "tags": await liste("tags", ("id", "name", "is_inbox_tag", "document_count")),
                "typen": await liste("document_types", ("id", "name", "document_count")),
                "korrespondenten": await liste("correspondents", ("id", "name", "document_count")),
                "felder": await neben("custom_fields"), "speicherpfade": await neben("storage_paths"),
                "ansichten": await neben("saved_views"), "workflows": workflows}

    def _paperless(self) -> Paperless:
        pl = self.k._paperless()  # noqa: SLF001
        if pl is None:
            raise QuellenFehler("Paperless-ngx ist in Home Assistant nicht eingerichtet.")
        return pl

    async def _eingang_ablegen(self, inventar: dict[str, Any]) -> bool:
        """Vollständiges gleich aus dem Posteingang nehmen lassen (Regel in Home Assistant)."""
        if not self.hass.services.has_service(*ABLEGEN_DIENST):
            return False
        o = await self.hass.async_add_executor_job(ordnung.analysieren, inventar, self._heute())
        if not any(not d.get("fehlt") for b in o["befunde"] if b["id"] == "ordnung_posteingang" for d in b["dokumente"]):
            return False
        try:
            async with asyncio.timeout(60):
                erg = await self.hass.services.async_call(*ABLEGEN_DIENST, {"ausloeser": "Paperless-Ordnung"},
                                                          blocking=True, return_response=True)
        except Exception as err:  # noqa: BLE001 – ein fremder Dienst darf das Prüfen nicht verhindern
            _LOGGER.warning("Posteingang: Vollständiges nicht abgelegt: %s", err)
            return False
        if not (erg or {}).get("abgelegt"):
            return False
        await asyncio.sleep(ABLEGEN_WARTEN_S)
        return True

    # ------------------------------------------------------------ Prüfen und von selbst aufräumen

    @staticmethod
    def _heute() -> str:
        return dt_util.now().date().isoformat()

    def _fragen(self) -> list[dict[str, Any]]:
        return [f for f in self.k.daten["fragen"].values() if f.get("herkunft") == HERKUNFT]

    def _belegt(self) -> set[int]:
        """Paperless-Kennungen, an denen gerade gearbeitet wird: Auswertung im Assistenten oder Auftrag an Claude."""
        aus: set[int] = set()
        for d in self.k.daten["dokumente"].values():
            pid = d.get("paperless_id")
            if pid and (d.get("warte_auf_neu") or (d.get("status") in IN_ARBEIT and not d.get("auswertung"))):
                aus.add(int(pid))
        for f in self._fragen():
            for a in f.get("auftraege") or []:
                if a.get("paperless") and (a.get("status") in OFFEN or a.get("paperless_stand") == "laeuft"):
                    aus.update(int(n) for n in a["paperless"].get("dokumente") or [])
        return aus

    def _jung(self) -> set[int]:
        """Eben erst in Paperless angekommen und vom Assistenten noch nicht ausgewertet."""
        grenze = dt_util.now() - timedelta(minutes=JUNG_MIN)
        fertig = {int(d["paperless_id"]) for d in self.k.daten["dokumente"].values()
                  if d.get("paperless_id") and d.get("auswertung")}
        aus = set()
        for d in self.daten["inventar"].get("dokumente") or []:
            z = dt_util.parse_datetime(str(d.get("added") or ""))
            if z is not None and z.tzinfo is not None and z > grenze and int(d["id"]) not in fertig:
                aus.add(int(d["id"]))
        return aus

    async def _rechnen(self) -> None:
        """Befunde aus der vorhandenen Übersicht, geteilt in Fragen und in Arbeit; meldet nur echte Änderungen."""
        if not self.daten["inventar"].get("dokumente"):
            return
        o = await self.hass.async_add_executor_job(
            ordnung.analysieren, self.daten["inventar"], self._heute(), copy.deepcopy(self.daten["behalten"]),
            copy.deepcopy(self.daten["ausnahmen"]))
        # ab 1.106.0: Kassenbelege, deren Formular in peBs Einkäufe noch offen ist, bleiben hier ganz draußen – sie
        # sollen im Posteingang warten, ihre Tags kommen nach dem Abschließen aus den Kategorien
        OA.ohne_belege(o, self.k.belege_offen())
        belegt = self._belegt()
        OA.auto_kuerzen(self.daten["auto"], o["befunde"], belegt)
        self.o = o
        self._teilen(belegt)

    @callback
    def _teilen(self, belegt: set[int] | None = None) -> None:
        if self.o is None:
            return
        vorher = (self.offen, self.sicht)
        fragen, arbeit = OA.teilen(self.o, self.daten["auto"], self._belegt() if belegt is None else belegt)
        neu = ordnung.wieder_offen({"befunde": fragen}, self.daten["inventar"], self.daten["antworten"], _iso())
        self.daten["antworten"].update(neu)
        self.sicht = {"fragen": fragen, "arbeit": arbeit,
                      "hinweise": OA.hinweise_bauen(fragen, self.daten["antworten"], self._heute())}
        for h in self.sicht["hinweise"]:  # ab 1.118.0: was du früher dazu geantwortet hast
            if w := self.k.lernen.frueher(f"ordnung:{h['id']}", h["titel"], (h["antwort"] or {}).get("zeit")):
                h["wissen"] = w
        self._speichern()
        if vorher != (self.offen, self.sicht):
            async_dispatcher_send(self.hass, SIGNAL_NEU)

    @property
    def offen(self) -> int:
        """Zahl an „Paperless aufräumen“: offene Fragen und Vorschläge zu Befunden, die es nicht mehr gibt."""
        da = {f"pl-{h['id']}" for h in self.sicht["hinweise"] if h["offen"]}
        rest = sum(1 for f in self._fragen() if f.get("schluessel") not in da
                   and any(a.get("paperless") and OA.vorschlaege_offen(a) for a in f.get("auftraege") or []))
        return len(da) + rest

    async def pruefen(self) -> dict[str, Any]:
        """Paperless neu lesen, Vollständiges ablegen, den Rest an Claude geben."""
        pl = self._paperless()
        async with self._sperre:
            self._max_pid = self._neueste()
            inventar = await self._inventar(pl)
            if await self._eingang_ablegen(inventar):
                inventar = await self._inventar(pl)
            self.daten.update(inventar=inventar, zeit=_iso())
            self.fehler = ""
            self._abschliessen()
            await self._rechnen()
            self._selbst()
        async_dispatcher_send(self.hass, SIGNAL_NEU)  # die Karten zeigen die neue Zeit
        n = self.offen
        return {"ok": True, "stand": self.daten["zeit"], "in_arbeit": len(self.sicht["arbeit"]), "offen": n,
                "text": "Paperless geprüft: " + (f"{n} {'Frage' if n == 1 else 'Fragen'} offen" if n else
                                                 "keine Fragen offen")
                        + (f", {len(self.sicht['arbeit'])} in Arbeit." if self.sicht["arbeit"] else ".")}

    @callback
    def _abschliessen(self) -> None:
        """Fertige Aufträge ohne offene Frage gelten als gesehen; „So lassen“ gilt sofort (außer im Posteingang)."""
        for f in self._fragen():
            bid = str(f.get("schluessel") or "")[3:]
            for a in f.get("auftraege") or []:
                if not a.get("auto") or a.get("status") != "beantwortet" or a.get("paperless_stand") == "laeuft":
                    continue
                if not a.get("lassen_gemerkt"):
                    a["lassen_gemerkt"] = True
                    ids = [int(s["paperless_id"]) for s in (a.get("paperless_plan") or {}).get("so_lassen") or []]
                    if ids and bid != "ordnung_posteingang":
                        self._ausnahme_setzen(bid, set(self.daten["ausnahmen"].get(bid) or []) | set(ids))
                if not a.get("gelesen") and OA.fertig(a):
                    a["gelesen"] = _iso()

    @callback
    def _selbst(self) -> None:
        """Alles, was Claude noch nicht hatte, von selbst beauftragen."""
        if self.o is None:
            return
        frei = OA.AUTO_JE_TAG - OA.heute_schon(self.daten["auto"], self._heute())
        for x in OA.faellig(self.o["befunde"], self.daten["auto"], self._belegt(), self._jung(), frei):
            b = x["befund"]
            erg = self.k.aufraeumen._neu({  # noqa: SLF001
                "was": x["was"], "dokumente": x["dokumente"], "gruppen": x["gruppen"], "herkunft": HERKUNFT,
                "schluessel": f"pl-{b['id']}", "titel": f"Paperless aufräumen: {b['titel']}",
                "kontext": f"{b['titel']}: {b['text']}", "wann": "sofort", "auto": True})
            if not erg.get("ok"):  # läuft dort schon einer: beim nächsten Prüfen
                continue
            self.daten["auto"].setdefault(b["id"], {}).update({str(n): _iso() for n in x["dokumente"]})
        self._teilen()

    # ------------------------------------------------------------ Für die Karten

    def karte(self, bereich: str = "") -> dict[str, Any]:
        if bereich == "importe":
            return {"importe": ordnung.importe(self.daten["inventar"]), "stand": self.daten["zeit"]}
        arbeit = [*self.sicht["arbeit"]]
        gezeigt = {x["id"] for x in arbeit}
        for d in self.k.daten["dokumente"].values():  # was der Assistent gerade erst importiert
            if (d.get("warte_auf_neu") or (d.get("status") in IN_ARBEIT and not d.get("auswertung"))) \
                    and int(d.get("paperless_id") or 0) not in gezeigt:
                arbeit.append({"id": int(d.get("paperless_id") or 0), "titel": d.get("name") or "", "befund": "",
                               "text": "Wird importiert" if d.get("status") != "wartet" else "Wird ausgewertet"})
        o = {**(self.o or {}), "befunde": self.sicht["fragen"], "stand": self.daten["zeit"],
             "geloescht": copy.deepcopy(self.daten["geloescht"]), "arbeit": arbeit} if self.o else None
        offen = self.offen
        return {"ordnung": o, "hinweise": self.sicht["hinweise"], "stand": self.daten["zeit"], "fehler": self.fehler,
                "kennzahlen": {"ordnung": {"hinweise_offen": offen}}}

    def beantworten(self, hid: str, antwort: str, notiz: str | None, spaeter: str | None) -> dict[str, Any]:
        if not re.fullmatch(r"ordnung_[a-z_]{2,30}", hid or ""):
            return {"ok": False, "fehler": "Unbekannte Frage."}
        antworten, heute = self.daten["antworten"], self._heute()
        alt = hinweise.neu_lesen(antworten.get(hid))
        vor = hinweise.stand(alt, heute)
        if antwort == "notiz":
            neu: dict[str, Any] | None = {**(alt or {"status": "offen", "zeit": _iso(), "von": "hand"}),
                                          "notiz": notiz or ""}
            if not notiz and neu.get("status") == "offen" and not neu.get("spaeter"):
                neu = None
        else:
            try:
                neu = hinweise.antwort_neu(antwort, spaeter, heute, _iso())
            except ValueError as err:
                return {"ok": False, "hinweis": hid, "fehler": str(err)}
            if neu is not None:
                if n := (notiz if notiz is not None else alt.get("notiz")):
                    neu["notiz"] = n
                if (dks := ordnung.gesehen({"befunde": self.sicht["fragen"]}, hid)) is not None:
                    neu["dokumente"] = dks
        if neu is None:
            antworten.pop(hid, None)
        else:
            antworten[hid] = neu
        h = next((x for x in self.sicht["hinweise"] if x["id"] == hid), {})
        self.k.lernen.antwort_merken(f"ordnung:{hid}", h.get("titel") or "Paperless aufräumen", neu)  # ab 1.118.0
        self._teilen()
        st = hinweise.stand(antworten.get(hid), heute)
        return {"ok": True, "hinweis": hid, "antwort": antworten.get(hid), "status": st["status"],
                "spaeter": st.get("spaeter", ""),
                "text": LN.verstanden(antwort) or (hinweise.text(st) if antwort != "notiz" else "Notiz gespeichert."),
                "vorher": {"status": vor["status"], "spaeter": vor.get("spaeter", "")}}

    # ------------------------------------------------------------ Knöpfe unter „Paperless aufräumen“

    def _anfrage(self) -> Any:
        pl = self._paperless()

        async def anfrage(methode: str, pfad: str, params: dict[str, Any] | None = None, daten: Any = None
                          ) -> tuple[int, Any]:
            try:
                return await pl._anfrage(methode, f"/api/{pfad.lstrip('/')}",  # noqa: SLF001
                                         params={k: str(v) for k, v in (params or {}).items() if v is not None} or None,
                                         json_daten=daten, zeit=60, erlaubt=tuple(range(400, 600)))
            except QuellenFehler as err:
                raise zusammenfuehren.PaperlessFehler(str(err)) from err

        return anfrage

    @callback
    def _ausnahme_setzen(self, befund: str, ids: set[int]) -> None:
        if ids:
            self.daten["ausnahmen"][befund] = sorted(ids)[-AUSNAHMEN_MAX:]
        else:
            self.daten["ausnahmen"].pop(befund, None)

    async def _ausnahme(self, aktion: str, befund: str, dokumente: list[int]) -> dict[str, Any]:
        if not re.fullmatch(r"ordnung_[a-z_]{2,30}", befund or ""):
            return {"ok": False, "fehler": "Unbekannter Befund."}
        alt = set(self.daten["ausnahmen"].get(befund) or [])
        neu = alt | set(dokumente) if aktion == "ausnehmen" else (alt - set(dokumente) if dokumente else set())
        self._ausnahme_setzen(befund, neu)
        await self._rechnen()
        n = len(neu) if aktion == "ausnehmen" else len(alt - neu)
        return {"ok": True, "anzahl": n, "text": f"{n} {'Dokument bleibt' if n == 1 else 'Dokumente bleiben'} so."
                if aktion == "ausnehmen" else f"{n} {'Dokument zählt' if n == 1 else 'Dokumente zählen'} wieder mit."}

    async def aufraeumen(self, d: dict[str, Any]) -> dict[str, Any]:
        """Unbenutzte Tags und Typen (pruefen, loeschen, behalten, nicht_behalten, wiederherstellen) und „So lassen“."""
        aktion = str(d.get("aktion") or "")
        art, name = str(d.get("art") or ""), str(d.get("name") or "")
        try:
            nr = int(d["id"]) if d.get("id") is not None else None
            dokumente = [int(x) for x in d.get("dokumente") or []]
        except (TypeError, ValueError):
            return {"ok": False, "fehler": "id und dokumente sind Zahlen."}
        if aktion in ("ausnehmen", "einbeziehen"):
            return await self._ausnahme(aktion, str(d.get("befund") or ""), dokumente)
        if aktion not in ("pruefen", "loeschen", "behalten", "nicht_behalten", "wiederherstellen"):
            return {"ok": False, "fehler": f"Unbekannte Aktion „{aktion}“."}
        if not d.get("alle") and (art not in ("tag", "typ") or nr is None):
            return {"ok": False, "fehler": "Bitte art (tag oder typ) und id angeben – oder alle."}
        if aktion in ("behalten", "nicht_behalten"):
            liste = [b for b in self.daten["behalten"] if (b.get("art"), b.get("id")) != (art, nr)]
            if aktion == "behalten":
                liste.append({"art": art, "id": nr, "name": name, "zeit": _iso()})
            self.daten["behalten"] = liste
            await self._rechnen()
            return {"ok": True, "text": f"„{name or nr}“ " + ("bleibt." if aktion == "behalten" else "zählt wieder mit.")}
        try:
            if aktion == "wiederherstellen":
                alt = next((g for g in self.daten["geloescht"] if (g.get("art"), g.get("id")) == (art, nr)), None)
                if alt is None:
                    return {"ok": False, "fehler": "Dazu gibt es keine Sicherung (mehr)."}
                erg = await zusammenfuehren.wiederherstellen(self._anfrage(), art,
                                                             alt.get("sicherung") or {"name": alt.get("name")})
                self.daten["geloescht"] = [g for g in self.daten["geloescht"] if g is not alt]
                self.bald()
                return erg
            eintraege = [{"art": art, "id": nr, "name": name}]
            if d.get("alle"):
                b = next((x for x in self.sicht["fragen"] if x["id"] == "ordnung_leer"), None)
                eintraege = list((b or {}).get("eintraege") or [])
            if not eintraege:
                return {"ok": False, "text": "Keine unbenutzten Tags oder Typen."}
            erg = await zusammenfuehren.unbenutzt_loeschen(self._anfrage(), eintraege, vorschau=aktion == "pruefen")
        except (zusammenfuehren.PaperlessFehler, QuellenFehler) as err:
            return {"ok": False, "fehler": str(err)}
        if weg := [x for x in erg.get("ergebnisse") or [] if x.get("geloescht")]:
            self.daten["geloescht"] = ([{**x, "zeit": _iso()} for x in weg] + self.daten["geloescht"])[:GELOESCHT_MAX]
            await self._pruefen_still()
        return erg

    async def zusammenfuehren(self, art: str, von: list[str], nach: str, probelauf: bool) -> dict[str, Any]:
        """Fast gleiche Tags, Typen oder Korrespondenten zusammenführen (``zusammenfuehren.py``)."""
        if art not in ordnung.ARTEN or not von or not nach:
            return {"ok": False, "fehler": "Bitte art (korrespondent, typ, tag), von und nach angeben."}
        if self._zusammen.locked():
            return {"ok": False, "fehler": "Gerade läuft schon ein Zusammenführen – gleich noch einmal versuchen."}
        async with self._zusammen:
            try:
                anfrage, pfad = self._anfrage(), ordnung.ARTEN[art][0]
                objekte = await zusammenfuehren.alle(anfrage, f"{pfad}/")
                ziel = ordnung.objekt_finden(objekte, nach)
                quellen = [ordnung.objekt_finden(objekte, w) for w in von]
                for q in quellen:
                    ordnung.zusammenfuehren_pruefen(art, q, ziel)
                erg = await zusammenfuehren.zusammenfuehren(anfrage, pfad, int(ziel["id"]),
                                                            [int(q["id"]) for q in quellen], vorschau=probelauf)
            except (ordnung.OrdnungsFehler, zusammenfuehren.PaperlessFehler, QuellenFehler) as err:
                return {"ok": False, "fehler": str(err)}
        if not probelauf and erg.get("ausgefuehrt"):
            await self._pruefen_still()
        return {"ok": bool(erg.get("ok")), "meldung": erg.get("text") or erg.get("fehler") or "", "probelauf": probelauf,
                "schritte": erg.get("schritte") or [], "warnungen": erg.get("warnungen") or [],
                **({"fehler": erg["fehler"]} if erg.get("fehler") else {})}
