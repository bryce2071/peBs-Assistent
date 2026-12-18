"""Termine im Kalender für Rückfragen (ab 1.60.0): Google-Kalender lesen und Termine verschieben.

Die Kalender kommen aus der Google-Integration von Home Assistant (Entitäten der Plattform ``google`` mit ihrer
``calendar_id``). Gelesen und geändert wird über die Google Calendar API mit der Anmeldung dieser Integration
(eigene OAuth2-Sitzung auf deren Eintrag) – Home Assistant selbst kann Google-Termine nur anlegen und löschen, nicht
verschieben. Geändert werden nur Beginn und Ende einzelner eigener Termine ohne Gäste, ohne Nachricht an andere
(``sendUpdates=none``); jede Änderung lässt sich in der Karte zurücknehmen. Regeln und Rechnen: ``termin_logik.py``.
"""

from __future__ import annotations

import asyncio
from collections.abc import Callable
from datetime import datetime, timedelta
import logging
import time
from typing import Any
from urllib.parse import quote

from homeassistant.helpers.dispatcher import async_dispatcher_send
from homeassistant.util import dt as dt_util

from . import termin_logik as TL
from .const import CONF_TERMINE, CONF_TERMINE_AUS, SIGNAL_NEU
from .logik import maskieren, txt, wahr

_LOGGER = logging.getLogger(__name__)

API = "https://www.googleapis.com/calendar/v3"
ZEITLIMIT_S = 30
ZUGRIFF_MERKEN_S = 3600  # Freigabe eines Kalenders (owner, writer, reader …) so lange merken


class KalenderFehler(Exception):
    """Google Kalender nicht erreichbar oder Anfrage abgelehnt."""


def _iso(zeit: datetime | None = None) -> str:
    return (zeit or dt_util.now()).isoformat(timespec="seconds")


def _q(wert: str) -> str:
    return quote(str(wert), safe="")


class GoogleKalender:
    """Google Calendar API mit der Anmeldung eines Eintrags der Google-Integration."""

    def __init__(self, hass: Any, entry: Any) -> None:
        self.hass = hass
        self.entry = entry
        self._sitzung: Any = None

    async def _anfrage(self, methode: str, pfad: str, *, params: dict[str, str] | None = None,
                       json: dict[str, Any] | None = None) -> dict[str, Any]:
        # erst hier: die Tests laufen ohne diese Teile von Home Assistant
        from homeassistant.helpers import config_entry_oauth2_flow  # noqa: PLC0415

        try:
            if self._sitzung is None:
                umsetzung = await config_entry_oauth2_flow.async_get_config_entry_implementation(self.hass, self.entry)
                self._sitzung = config_entry_oauth2_flow.OAuth2Session(self.hass, self.entry, umsetzung)
            antwort = await asyncio.wait_for(
                self._sitzung.async_request(methode, API + pfad, params=params, json=json), ZEITLIMIT_S)
            status = antwort.status
            daten = await antwort.json(content_type=None) if status != 204 else {}
        except TimeoutError as err:
            raise KalenderFehler("Google Kalender antwortet nicht") from err
        except Exception as err:  # noqa: BLE001 – Anmeldung abgelaufen, Netz, unlesbare Antwort
            raise KalenderFehler(f"Google Kalender nicht erreichbar ({type(err).__name__})") from err
        if status >= 400:
            meldung = ""
            if isinstance(daten, dict) and isinstance(daten.get("error"), dict):
                meldung = txt(daten["error"].get("message"), 160)
            raise KalenderFehler({401: "Anmeldung bei Google abgelaufen – Google-Integration neu anmelden",
                                  403: "Google verweigert den Zugriff", 404: "Termin oder Kalender nicht gefunden",
                                  410: "Termin gelöscht"}.get(status, f"Google Kalender: Fehler {status}")
                                 + (f" ({meldung})" if meldung and status not in (401, 404, 410) else ""))
        return daten if isinstance(daten, dict) else {}

    async def termine(self, kalender_id: str, von: datetime, bis: datetime, text: str,
                      maximal: int) -> list[dict[str, Any]]:
        params = {"timeMin": von.isoformat(), "timeMax": bis.isoformat(), "singleEvents": "true",
                  "orderBy": "startTime", "maxResults": str(maximal), "showDeleted": "false"}
        if text:
            params["q"] = text
        daten = await self._anfrage("get", f"/calendars/{_q(kalender_id)}/events", params=params)
        return [x for x in daten.get("items") or [] if isinstance(x, dict)]

    async def termin(self, kalender_id: str, termin_id: str) -> dict[str, Any]:
        return await self._anfrage("get", f"/calendars/{_q(kalender_id)}/events/{_q(termin_id)}")

    async def verschieben(self, kalender_id: str, termin_id: str, start: dict[str, str],
                          ende: dict[str, str]) -> dict[str, Any]:
        """Nur Beginn und Ende ändern – ohne Nachricht an Gäste (es gibt keine; sendUpdates=none)."""
        return await self._anfrage("patch", f"/calendars/{_q(kalender_id)}/events/{_q(termin_id)}",
                                   params={"sendUpdates": "none"}, json={"start": start, "end": ende})

    async def zugriffe(self) -> dict[str, str]:
        """Freigabe aller Kalender des Kontos (calendar_id → owner, writer, reader, freeBusyReader)."""
        aus: dict[str, str] = {}
        seite = ""
        for _ in range(5):
            params = {"maxResults": "250", **({"pageToken": seite} if seite else {})}
            daten = await self._anfrage("get", "/users/me/calendarList", params=params)
            for x in daten.get("items") or []:
                if isinstance(x, dict) and x.get("id"):
                    aus[str(x["id"])] = str(x.get("accessRole") or "")
            seite = str(daten.get("nextPageToken") or "")
            if not seite:
                break
        return aus


class Termine:
    """Termine prüfen und auf Wunsch verschieben – für die Rückfragen an Claude (am Kern als ``termine``)."""

    def __init__(self, kern: Any) -> None:
        self.k = kern
        self.hass = kern.hass
        self._apis: dict[str, Any] = {}
        self._zugriff: dict[str, str] = {}  # calendar_id → accessRole (owner, writer, reader …)
        self._zugriff_stand: dict[str, float] = {}  # entry_id → wann zuletzt gelesen
        self._zugriff_versuch: dict[str, float] = {}  # entry_id → wann zuletzt versucht (auch ohne Erfolg)
        self._zugriff_laeuft = False
        # Tests: eigene Kalenderliste bzw. API je Eintrag der Google-Integration
        self.kalender_quelle: Callable[[], list[dict[str, Any]]] | None = None
        self.api_quelle: Callable[[str], Any] | None = None

    # ------------------------------------------------------------ Kalender

    @property
    def an(self) -> bool:
        return wahr(self.k.opt.get(CONF_TERMINE, True))

    def _google_kalender(self) -> list[dict[str, Any]]:
        """Kalender-Entitäten der Google-Integration mit ihrer Google-Kennung (calendar_id)."""
        from homeassistant.helpers import entity_registry as er  # noqa: PLC0415

        komponente = self.hass.data.get("calendar")
        register = er.async_get(self.hass)
        eintraege = [e for g in self.hass.config_entries.async_entries("google")
                     for e in er.async_entries_for_config_entry(register, g.entry_id)]
        aus: list[dict[str, Any]] = []
        for e in eintraege:
            if e.domain != "calendar" or e.platform != "google" or e.disabled_by or not e.config_entry_id:
                continue
            entitaet = komponente.get_entity(e.entity_id) if komponente is not None else None
            kalender_id = getattr(entitaet, "calendar_id", None)
            if not kalender_id:
                continue
            zustand = self.hass.states.get(e.entity_id)
            name = (zustand.attributes.get("friendly_name") if zustand else None) or e.name or e.original_name
            aus.append({"entity_id": e.entity_id, "name": str(name or e.entity_id), "calendar_id": str(kalender_id),
                        "entry_id": e.config_entry_id})
        return aus

    def alle_kalender(self) -> list[dict[str, Any]]:
        """Alle Google-Kalender mit frei (für Claude freigegeben) und zugriff (zuletzt gemerkt), nach Name."""
        try:
            liste = self.kalender_quelle() if self.kalender_quelle else self._google_kalender()
        except Exception:  # noqa: BLE001 – Google-Integration nicht geladen o. ä.: dann eben keine Kalender
            _LOGGER.debug("peBs Assistent: Kalenderliste nicht lesbar", exc_info=True)
            liste = []
        aus_liste = set(self.k.opt.get(CONF_TERMINE_AUS) or [])
        return sorted(({**k, "frei": k["entity_id"] not in aus_liste, "zugriff": self._zugriff.get(k["calendar_id"], "")}
                       for k in liste), key=lambda k: k["name"].lower())

    def freie_kalender(self) -> list[dict[str, Any]]:
        return [k for k in self.alle_kalender() if k["frei"]] if self.an else []

    def fuer_claude(self) -> list[dict[str, Any]]:
        """Kurzliste der freigegebenen Kalender für offene_auftraege (termine_kalender)."""
        return [{"kalender": k["entity_id"], "name": k["name"],
                 **({"aendern": k["zugriff"] in TL.ZUGRIFF_SCHREIBEN} if k["zugriff"] else {})}
                for k in self.freie_kalender()]

    def status(self) -> dict[str, Any]:
        """Für die Karte (Einstellungen). Ist die Freigabe der Kalender (änderbar oder nur lesen) noch nicht bekannt
        oder älter als eine Stunde, wird sie im Hintergrund gelesen – die Karte zeigt sie beim nächsten Laden."""
        kalender = self.alle_kalender()
        if self.an and kalender and not self._zugriff_laeuft and self.api_quelle is None and any(
                time.monotonic() - self._zugriff_versuch.get(k["entry_id"], -1e9) > ZUGRIFF_MERKEN_S
                for k in kalender):
            self._zugriff_laeuft = True
            self.k.entry.async_create_background_task(self.hass, self._zugriffe_lesen(kalender),
                                                      "pebs_assistent_termine_zugriff")
        return {"an": self.an, "kalender": [{"entity_id": k["entity_id"], "name": k["name"], "frei": k["frei"],
                                             "zugriff": k["zugriff"]} for k in kalender]}

    async def _zugriffe_lesen(self, kalender: list[dict[str, Any]]) -> None:
        """Hintergrund (aus status): Freigaben lesen; nur wenn sich etwas geändert hat, die Karte neu zeichnen lassen."""
        vorher = dict(self._zugriff)
        try:
            for entry_id in sorted({k["entry_id"] for k in kalender}):
                await self._zugriff_auffrischen(entry_id, erzwingen=True)
        finally:
            self._zugriff_laeuft = False
        if self._zugriff != vorher:
            async_dispatcher_send(self.hass, SIGNAL_NEU)

    def _api(self, entry_id: str) -> Any:
        if self.api_quelle is not None:
            return self.api_quelle(entry_id)
        api = self._apis.get(entry_id)
        if api is None:
            entry = self.hass.config_entries.async_get_entry(entry_id)
            if entry is None:
                raise KalenderFehler("Google-Integration nicht gefunden")
            api = self._apis[entry_id] = GoogleKalender(self.hass, entry)
        return api

    async def _zugriff_auffrischen(self, entry_id: str, *, erzwingen: bool = False) -> None:
        """Freigaben aller Kalender eines Google-Kontos lesen (eine Anfrage), höchstens einmal je Stunde."""
        if not erzwingen and time.monotonic() - self._zugriff_stand.get(entry_id, -1e9) < ZUGRIFF_MERKEN_S:
            return
        self._zugriff_versuch[entry_id] = time.monotonic()
        try:
            self._zugriff.update(await self._api(entry_id).zugriffe())
        except KalenderFehler as err:
            _LOGGER.debug("peBs Assistent: Freigaben der Google-Kalender nicht lesbar: %s", err)
            return
        self._zugriff_stand[entry_id] = time.monotonic()

    async def _zugriffe_bereit(self, kalender: list[dict[str, Any]]) -> None:
        """Vor Suche und Änderung: Freigaben lesen, wenn eine fehlt oder sie älter als eine Stunde sind. Unbekannt
        („“) heißt später: nichts ändern."""
        for entry_id in sorted({k["entry_id"] for k in kalender}):
            fehlt = any(k["calendar_id"] not in self._zugriff for k in kalender if k["entry_id"] == entry_id)
            await self._zugriff_auffrischen(entry_id, erzwingen=fehlt)

    @staticmethod
    def _tz() -> Any:
        return dt_util.now().tzinfo

    def _zeitzone(self) -> str:
        return str(getattr(self.hass.config, "time_zone", "") or "Europe/Berlin")

    # ------------------------------------------------------------ Suchen (offene_auftraege mit „termine“)

    async def suchen(self, roh: Any) -> dict[str, Any]:
        """Termine aus den freigegebenen Google-Kalendern – nur lesen. Holt keine Rückfragen ab."""
        if not self.an:
            return {"ok": False, "termine": [], "fehler": [
                "Termine sind im peBs Assistent ausgeschaltet (Einstellungen › Termine im Kalender) – in der Antwort "
                "sagen, dass du nicht nachsehen konntest."]}
        jetzt = dt_util.now()
        tz = self._tz()
        suche, fehler = TL.suche_pruefen(roh, jetzt.date())
        if fehler:
            return {"ok": False, "termine": [], "fehler": fehler}
        kalender = [k for k in self.freie_kalender() if not suche["kalender"] or k["entity_id"] in suche["kalender"]]
        if not kalender:
            return {"ok": False, "termine": [], "fehler": [
                "Keine Google-Kalender freigegeben – Google-Integration in Home Assistant fehlt oder alle Kalender "
                "sind unter Einstellungen › Termine im Kalender abgewählt."]}
        von = datetime(suche["von"].year, suche["von"].month, suche["von"].day, tzinfo=tz)
        bis_tag = suche["bis"] + timedelta(days=1)
        bis = datetime(bis_tag.year, bis_tag.month, bis_tag.day, tzinfo=tz)

        await self._zugriffe_bereit(kalender)

        async def ein_kalender(k: dict[str, Any]) -> tuple[dict[str, Any], str, list[dict[str, Any]], str]:
            zugriff = self._zugriff.get(k["calendar_id"], "")
            try:
                return k, zugriff, await self._api(k["entry_id"]).termine(
                    k["calendar_id"], von, bis, suche["text"], suche["max"]), ""
            except KalenderFehler as err:
                return k, zugriff, [], f"{k['name']}: {err}"

        gefunden: list[tuple[dict[str, Any], dict[str, Any], str]] = []
        for k, zugriff, items, fehlertext in await asyncio.gather(*(ein_kalender(k) for k in kalender)):
            if fehlertext:
                fehler.append(fehlertext)
            for ev in items:
                t = TL.aus_google(ev)
                if t is not None and t["status"] != "cancelled":
                    gefunden.append((t, k, zugriff))
        gefunden.sort(key=lambda x: TL.sortier_schluessel(x[0], tz))
        mehr = max(0, len(gefunden) - suche["max"])
        termine = [TL.fuer_claude(t, k, tz, TL.aendern_grund(t, zugriff)) for t, k, zugriff in gefunden[:suche["max"]]]
        hinweise = [h for h in (suche["hinweis"], f"{mehr} weitere Termine – enger suchen (text, von, bis)."
                                if mehr else "") if h]
        return {"ok": not fehler or bool(termine), "von": suche["von"].isoformat(), "bis": suche["bis"].isoformat(),
                "text": suche["text"], "anzahl": len(termine), "termine": termine,
                "kalender": [k["name"] for k in kalender], **({"hinweis": " ".join(hinweise)} if hinweise else {}),
                "fehler": fehler}

    # ------------------------------------------------------------ Ändern (auftrag_speichern mit „termine“)

    async def aendern(self, a: dict[str, Any], dok: dict[str, Any], roh: Any) -> tuple[list[dict[str, Any]],
                                                                                      list[str]]:
        """Änderungen einer Antwort eintragen. Liefert (Ergebnisse, Fehler); Ergebnisse auch dann, wenn ein anderer
        Eintrag nicht geklappt hat. Gleiche Zeiten zählen als „schon so“ (nichts geändert)."""
        if not self.an:
            return [], ["termine: Termine sind im peBs Assistent ausgeschaltet – nur in der Antwort vorschlagen und "
                        "ohne termine neu senden."]
        if not TL.wunsch_erkannt(a.get("text")):
            return [], ["termine: Die Frage bittet nicht darum, einen Termin zu ändern – nur in der Antwort "
                        "vorschlagen und ohne termine neu senden."]
        aenderungen, fehler = TL.aenderungen_pruefen(roh)
        if not aenderungen:
            return [], fehler
        jetzt = dt_util.now()
        tz = self._tz()
        zone = self._zeitzone()
        kalender = {k["entity_id"]: k for k in self.freie_kalender()}
        await self._zugriffe_bereit([kalender[x["kalender"]] for x in aenderungen if x["kalender"] in kalender])
        aufgaben = {x["id"] for x in dok.get("aufgaben") or [] if not x.get("geloescht")}
        ergebnisse: list[dict[str, Any]] = []
        for nr, x in enumerate(aenderungen, 1):
            k = kalender.get(x["kalender"])
            if k is None:
                fehler.append(f"termine[{nr}]: Kalender {x['kalender']} ist nicht freigegeben – nur Kalender aus "
                              "termine_kalender bzw. der Suche.")
                continue
            if x["aufgabe"] and x["aufgabe"] not in aufgaben:
                fehler.append(f"termine[{nr}]: unbekannte aufgabe „{x['aufgabe']}“ – nur Kennungen aus "
                              "dokument.aufgaben (oder weglassen).")
                continue
            zugriff = self._zugriff.get(k["calendar_id"], "")
            try:
                api = self._api(k["entry_id"])
                t = TL.aus_google(await api.termin(k["calendar_id"], x["termin"]))
            except KalenderFehler as err:
                fehler.append(f"termine[{nr}]: {err} – kalender und termin genau aus der Suche nehmen.")
                continue
            if t is None or t["status"] == "cancelled":
                fehler.append(f"termine[{nr}]: Diesen Termin gibt es nicht (mehr).")
                continue
            neu_s, neu_e, fehlertext = TL.neue_zeiten(t, x["start"], x["ende"], tz, jetzt.date())
            if fehlertext or neu_s is None or neu_e is None:
                fehler.append(f"termine[{nr}] „{t['titel']}“: {fehlertext}.")
                continue
            eintrag: dict[str, Any] = {
                "kalender": k["entity_id"], "kalender_name": k["name"], "termin": t["id"], "titel": t["titel"],
                "ganztags": t["ganztags"], "vorher": TL.zeiten_iso(t["start"], t["ende"], tz),
                "vorher_text": TL.zeiten_text(t["start"], t["ende"], tz), "nachher": TL.zeiten_iso(neu_s, neu_e, tz),
                "nachher_text": TL.zeiten_text(neu_s, neu_e, tz), "link": t["link"], "zeit": _iso(jetzt),
                "aufgabe": x["aufgabe"], "status": "schon_so", "fehler": "",
            }
            if not TL.gleiche_zeiten(t["start"], t["ende"], neu_s, neu_e):
                if grund := TL.aendern_grund(t, zugriff):
                    fehler.append(f"termine[{nr}]: „{t['titel']}“ lässt sich nicht verschieben – {grund}. In der "
                                  "antwort sagen, was selbst zu tun ist, und ohne diesen Eintrag neu senden.")
                    continue
                try:
                    await api.verschieben(k["calendar_id"], t["id"], TL.google_zeit(neu_s, tz, zone),
                                          TL.google_zeit(neu_e, tz, zone))
                except KalenderFehler as err:
                    eintrag.update(status="fehler", fehler=str(err))
                    fehler.append(f"termine[{nr}] „{t['titel']}“: {err}.")
                else:
                    eintrag["status"] = "verschoben"
                    _LOGGER.info("peBs Assistent: Termin auf Wunsch verschoben (%s, %s → %s)", k["entity_id"],
                                 eintrag["vorher_text"], eintrag["nachher_text"])
            ergebnisse.append(eintrag)
        return ergebnisse, fehler

    def nach_antwort(self, a: dict[str, Any], dok: dict[str, Any], neu: list[dict[str, Any]]) -> dict[str, Any]:
        """Nach dem Speichern der Antwort: Ergebnisse an der Rückfrage merken und Aufgaben abhaken, die damit erledigt
        sind (Marke mit_termin – „Rückgängig“ öffnet sie wieder). Gibt eine Zusammenfassung für Claude zurück."""
        a["termine"] = TL.ergebnisse_merken(a.get("termine") or [], neu)
        abgehakt: list[str] = []
        for e in a["termine"]:
            if e.get("status") not in ("verschoben", "schon_so") or not e.get("aufgabe") or e.get("abgehakt") \
                    or e.get("zurueck"):
                continue
            auf = next((x for x in dok.get("aufgaben") or [] if x.get("id") == e["aufgabe"]), None)
            if auf is None or auf.get("erledigt"):
                continue
            notiz = ("Im Kalender verschoben auf " if e["status"] == "verschoben" else "Steht im Kalender schon auf ")
            notiz += f"{e['nachher_text']} ({e['kalender_name']})"
            vorher = auf.get("notiz") or ""
            if self.k.aufgabe_aendern({"id": dok["id"], "aufgabe": auf["id"], "status": "erledigt",
                                       "notiz": notiz}).get("ok"):
                auf["mit_termin"] = a["id"]
                e.update(abgehakt=_iso(), notiz_vorher=vorher)
                abgehakt.append(auf["text"])
        return {"verschoben": sum(1 for e in neu if e["status"] == "verschoben"),
                "schon_so": sum(1 for e in neu if e["status"] == "schon_so"),
                **({"abgehakt": abgehakt} if abgehakt else {})}

    # ------------------------------------------------------------ Rückgängig (Karte)

    async def zurueck(self, daten: dict[str, Any]) -> dict[str, Any]:
        """Karte: eine Verschiebung zurücknehmen – nur, wenn der Termin noch auf der neuen Zeit steht. Eine dabei
        abgehakte Aufgabe wird wieder offen."""
        a, dok = self.k._auftrag_finden(daten.get("auftrag"))  # noqa: SLF001
        if a is None or dok is None:
            return {"ok": False, "fehler": "Unbekannte Rückfrage."}
        try:
            nr = int(daten.get("nr"))
        except (TypeError, ValueError):
            nr = -1
        liste = a.get("termine") or []
        if not 0 <= nr < len(liste):
            return {"ok": False, "fehler": "Unbekannte Terminänderung."}
        e = liste[nr]
        if e.get("status") != "verschoben" or e.get("zurueck"):
            return {"ok": False, "fehler": "Da gibt es nichts zurückzunehmen."}
        k = {x["entity_id"]: x for x in self.alle_kalender()}.get(e.get("kalender"))
        if k is None:
            return {"ok": False, "fehler": "Diesen Kalender gibt es in Home Assistant nicht mehr."}
        tz = self._tz()
        try:
            api = self._api(k["entry_id"])
            t = TL.aus_google(await api.termin(k["calendar_id"], e["termin"]))
        except KalenderFehler as err:
            return {"ok": False, "fehler": str(err)}
        if t is None or t["status"] == "cancelled":
            return {"ok": False, "fehler": "Den Termin gibt es nicht mehr."}
        n_s, n_e = TL.zeiten_aus_iso(e.get("nachher"))
        v_s, v_e = TL.zeiten_aus_iso(e.get("vorher"))
        if v_s is None or v_e is None:
            return {"ok": False, "fehler": "Die alte Zeit ist nicht bekannt."}
        if not TL.gleiche_zeiten(t["start"], t["ende"], n_s, n_e):
            return {"ok": False, "fehler": f"„{t['titel']}“ wurde inzwischen geändert (jetzt "
                                           f"{TL.zeiten_text(t['start'], t['ende'], tz)}) – bitte selbst prüfen."}
        try:
            await api.verschieben(k["calendar_id"], t["id"], TL.google_zeit(v_s, tz, self._zeitzone()),
                                  TL.google_zeit(v_e, tz, self._zeitzone()))
        except KalenderFehler as err:
            return {"ok": False, "fehler": str(err)}
        e["zurueck"] = _iso()
        text = f"„{e['titel']}“ steht wieder auf {e['vorher_text']}."
        if e.get("abgehakt") and e.get("aufgabe"):
            auf = next((x for x in dok.get("aufgaben") or [] if x.get("id") == e["aufgabe"]), None)
            if auf is not None and auf.get("mit_termin") == a["id"] and auf.get("erledigt"):
                self.k.aufgabe_aendern({"id": dok["id"], "aufgabe": auf["id"], "status": "offen",
                                        "notiz": maskieren(e.get("notiz_vorher") or "")})
                auf.pop("mit_termin", None)
                text += " Die Aufgabe ist wieder offen."
        self.k._speichern(dok)  # noqa: SLF001
        _LOGGER.info("peBs Assistent: Terminänderung zurückgenommen (%s)", k["entity_id"])
        return {"ok": True, "text": text}
