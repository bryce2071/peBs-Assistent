"""Claude Chat-Archiv (ab 1.100.0): der Wortlaut der Chats mit Claude – in Home Assistant und als Datei in Synology Drive.

Anlass (Wunsch des Nutzers, 28.12.2026): Er schließt Chatfenster gleich nach dem Ende, arbeitet nur am Tablet (dort
lässt sich nicht archivieren) und will trotzdem alles später nachlesen können – vollständig, automatisch, nach jeder
Nachricht.

- Claude ruft nach jeder Antwort ``pebs_assistent.chat_archiv`` auf (nur Administratoren): ``chat`` (Kennung, z. B.
  „2026-12-28-tarif-check“), ``titel`` und ``eintraege`` [{rolle nutzer|claude|hinweis, text, zeit}] – die Nachricht
  und die eigene Antwort im Wortlaut. Schon Gespeichertes kommt nicht doppelt (``chat_logik.zusammenfuehren``).
- Je Chat eine Datei ``<config>/pebs_assistent/chats/<kennung>.json``, die Liste ohne Texte im Speicher
  ``pebs_assistent.chats`` (dazu ``ordner`` = Ordner in Drive, leer = Standard).
- Nach jeder Änderung schreibt der Assistent den Chat als Markdown über die WebDAV-Verbindung nach Synology Drive:
  ``<Ordner>/<Jahr>/<MM Monat>/<JJJJ-MM-TT HH-MM Titel>.md``. Den Ordner stellt der Nutzer ein (Karte bzw. Dienst mit
  aktion ordner, gespeichert in Home Assistant – nicht im Code); ohne Einstellung „<Ablage-Wurzel>/Claude
  Chat-Archiv“. Ändert sich der Titel oder der Ordner, kommt die Datei an den neuen Ort und die alte weg. Klappt es
  nicht (NAS aus), versucht er es alle 15 Minuten wieder. Den Ordner listet der Assistent nicht als Ablageort für
  Dokumente (``kern._ordnerliste``).
- Die Karte ``custom:pebs-chat-archiv-karte`` (Dashboard „Sonstiges“, Tab „Claude Chat-Archiv“) liest über die
  Websocket-Befehle ``chats`` (Liste, Volltextsuche), ``chat`` (ein Chat, auf Wunsch als Markdown) und
  ``chats_abonnieren`` (Meldung nach jeder Änderung). Lesen dürfen ab 1.100.1 alle angemeldeten Benutzer (Wunsch des
  Nutzers), ändern – speichern, Titel, löschen, Ordner, Drive – nur Administratoren über den Dienst.
"""

from __future__ import annotations

import asyncio
from collections.abc import Callable
from datetime import timedelta
import json
import logging
import os
from typing import Any

from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers.dispatcher import async_dispatcher_send
from homeassistant.helpers.storage import Store
from homeassistant.util import dt as dt_util

from . import chat_logik as CL
from . import dateien
from .const import (
    CHAT_DRIVE_NAME,
    CHAT_DRIVE_PAUSE_S,
    CHAT_DRIVE_VERSUCHE,
    CHAT_NACHHOLEN_S,
    CHAT_ORDNER,
    CHAT_SPEICHER,
    DOMAIN,
    ORDNER,
    SIGNAL_CHATS,
)
from .nach_start import async_call_later, async_track_time_interval
from .quellen import QuellenFehler

_LOGGER = logging.getLogger(__name__)

AKTIONEN = ("speichern", "stand", "titel", "loeschen", "ordner", "drive")


def _lesen_datei(pfad: str) -> dict[str, Any] | None:
    if not os.path.isfile(pfad):
        return None
    try:
        with open(pfad, encoding="utf-8") as datei:
            daten = json.load(datei)
    except (OSError, ValueError):
        return None
    return daten if isinstance(daten, dict) else None


def _schreiben_datei(pfad: str, chat: dict[str, Any]) -> None:
    dateien.schreiben(pfad, json.dumps(chat, ensure_ascii=False, separators=(",", ":")).encode("utf-8"))


class ChatArchiv:
    """Liste, Dateien und Drive-Kopien der Chats mit Claude."""

    def __init__(self, kern: Any) -> None:
        self.k = kern
        self.hass: HomeAssistant = kern.hass
        self._store: Store = Store(kern.hass, 1, CHAT_SPEICHER)
        self.daten: dict[str, Any] = {"chats": {}, "ordner": ""}
        self._sperre = asyncio.Lock()
        self._drive_sperre = asyncio.Lock()
        self._warte: set[str] = set()  # Chats, die nach Drive müssen
        self._timer: Callable[[], None] | None = None
        self._abmelden: list[Callable[[], None]] = []
        # je Chat: (geaendert, Chat, normierte Texte) – die Suche liest so nicht bei jedem Buchstaben alle Dateien
        self._cache: dict[str, tuple[str, dict[str, Any], list[str]]] = {}

    # ------------------------------------------------------------ Lebenszyklus

    async def async_laden(self) -> None:
        gespeichert = await self._store.async_load()
        if isinstance(gespeichert, dict):
            if isinstance(gespeichert.get("chats"), dict):
                self.daten["chats"] = gespeichert["chats"]
            self.daten["ordner"] = CL.ordner_sauber(gespeichert.get("ordner"))

    @callback
    def starten(self) -> None:
        self._abmelden.append(async_track_time_interval(self.hass, self._nachholen,
                                                        timedelta(seconds=CHAT_NACHHOLEN_S)))

    def stoppen(self) -> None:
        for abmelden in self._abmelden:
            abmelden()
        self._abmelden.clear()
        if self._timer:
            self._timer()
            self._timer = None

    async def async_sichern(self) -> None:
        await self._store.async_save(self.daten)

    @callback
    def _speichern(self, kennung: str = "") -> None:
        self._store.async_delay_save(lambda: self.daten, 1)
        async_dispatcher_send(self.hass, SIGNAL_CHATS, kennung)

    # ------------------------------------------------------------ Hilfen

    @property
    def standard_ordner(self) -> str:
        return f"{self.k.ablage_wurzel.rstrip('/')}/{CHAT_DRIVE_NAME}"

    @property
    def ordner(self) -> str:
        return self.daten.get("ordner") or self.standard_ordner

    def anzeige(self, pfad: str) -> str:
        return CL.ordner_anzeige(pfad, self.k.ablage_wurzel)

    def _pfad(self, kennung: str) -> str:
        return self.hass.config.path(ORDNER, CHAT_ORDNER, f"{kennung}.json")

    async def _lesen(self, kennung: str) -> dict[str, Any] | None:
        eintrag = self.daten["chats"].get(kennung) or {}
        gemerkt = self._cache.get(kennung)
        if gemerkt and gemerkt[0] == eintrag.get("geaendert"):
            return gemerkt[1]
        chat = await self.hass.async_add_executor_job(_lesen_datei, self._pfad(kennung))
        if chat is not None:
            self._cache[kennung] = (str(chat.get("geaendert") or ""), chat, CL.normen(chat))
        return chat

    async def _schreiben(self, chat: dict[str, Any]) -> None:
        await self.hass.async_add_executor_job(_schreiben_datei, self._pfad(chat["kennung"]), chat)
        self._cache[chat["kennung"]] = (str(chat.get("geaendert") or ""), chat, CL.normen(chat))

    def _eintrag(self, chat: dict[str, Any]) -> dict[str, Any]:
        """Listeneintrag eines Chats – der Stand in Drive bleibt."""
        alt = self.daten["chats"].get(chat["kennung"]) or {}
        return {**CL.uebersicht(chat), "drive": alt.get("drive") or {}}

    # ------------------------------------------------------------ Dienst

    async def dienst(self, daten: dict[str, Any]) -> dict[str, Any]:
        aktion = str(daten.get("aktion") or "speichern").strip().lower()
        if aktion not in AKTIONEN:
            return {"ok": False, "fehler": f"Unbekannte Aktion – möglich: {', '.join(AKTIONEN)}."}
        if aktion == "ordner":
            return await self._ordner_setzen(daten.get("ordner"))
        kennung = CL.kennung_sauber(daten.get("chat") or daten.get("kennung"))
        if aktion == "stand":
            return await self._stand(kennung)
        if aktion == "drive":
            liste = [kennung] if kennung else list(self.daten["chats"])
            liste = [k for k in liste if k in self.daten["chats"]]
            for k in liste:
                self._drive_planen(k, sofort=True)
            return {"ok": True, "anzahl": len(liste), "text": f"{len(liste)} Chat(s) werden gleich nach Synology Drive "
                                                             f"geschrieben ({self.anzeige(self.ordner)})."}
        if not kennung:
            return {"ok": False, "fehler": "Feld chat fehlt: Kennung des Chats, z. B. „2026-12-28-tarif-check“."}
        if aktion == "loeschen":
            return await self._loeschen(kennung)
        if aktion == "titel":
            return await self._titel(kennung, daten.get("titel"))
        return await self._speichern_dienst(kennung, daten)

    async def _speichern_dienst(self, kennung: str, daten: dict[str, Any]) -> dict[str, Any]:
        jetzt = dt_util.now()
        eintraege, hinweise = CL.eintraege_sauber(daten.get("eintraege"), jetzt)
        if not eintraege and not daten.get("ersetzen"):
            return {"ok": False, "fehler": " ".join(hinweise) or "Keine Einträge.", "chat": kennung}
        async with self._sperre:
            chat = await self._lesen(kennung) or {"kennung": kennung, "titel": "", "angelegt": jetzt.isoformat(
                timespec="seconds"), "eintraege": []}
            alt = [] if daten.get("ersetzen") else list(chat.get("eintraege") or [])
            liste, neu = CL.zusammenfuehren(alt, eintraege)
            if not liste:
                return {"ok": False, "fehler": "Keine Einträge.", "chat": kennung}
            weg = max(0, len(liste) - CL.MAX_EINTRAEGE)
            if weg:
                hinweise.append(f"Der Chat hat mehr als {CL.MAX_EINTRAEGE} Einträge – die {weg} ältesten fallen weg.")
            titel = CL.titel_sauber(daten.get("titel")) or chat.get("titel") or CL.titel_aus(liste)
            geaendert = bool(neu) or bool(daten.get("ersetzen")) or titel != chat.get("titel")
            chat = {**chat, "kennung": kennung, "titel": titel, "eintraege": liste[weg:]}
            if geaendert:
                chat["geaendert"] = jetzt.isoformat(timespec="seconds")
                await self._schreiben(chat)
                self.daten["chats"][kennung] = self._eintrag(chat)
                self._speichern(kennung)
                self._drive_planen(kennung)
        doppelt = len(eintraege) - neu
        text = (f"Gespeichert: {neu} neue{'r' if neu == 1 else ''} Eintr{'ag' if neu == 1 else 'äge'}"
                f"{f', {doppelt} schon vorhanden' if doppelt else ''} – jetzt {len(chat['eintraege'])} im Chat."
                if geaendert else "Nichts Neues – alles war schon gespeichert.")
        if geaendert:
            text += f" Die Datei in Synology Drive ({self.anzeige(self.ordner)}) wird gleich aktualisiert."
        return {"ok": True, "chat": kennung, "titel": titel, "neu": neu, "schon_da": doppelt,
                "gesamt": len(chat["eintraege"]), "text": text, "hinweise": hinweise}

    async def _stand(self, kennung: str) -> dict[str, Any]:
        """Für Claude: Gibt es den Chat, wie viele Einträge, die letzten (gekürzt) und der Stand in Drive – ohne
        Kennung die zuletzt geänderten Chats."""
        if not kennung:
            chats = sorted(self.daten["chats"].values(), key=lambda c: str(c.get("geaendert") or ""), reverse=True)
            return {"ok": True, "ordner": self.anzeige(self.ordner), "anzahl": len(chats),
                    "chats": [{k: c.get(k) for k in ("kennung", "titel", "geaendert", "anzahl")} for c in chats[:15]]}
        chat = await self._lesen(kennung) if kennung in self.daten["chats"] else None
        if chat is None:
            return {"ok": True, "chat": kennung, "gibt_es": False}
        letzte = [{"nr": i, "rolle": e.get("rolle"), "zeit": e.get("zeit"),
                   "text": (t[:300] + " …") if len(t := str(e.get("text") or "")) > 300 else t}
                  for i, e in list(enumerate(chat.get("eintraege") or []))[-4:]]
        eintrag = self.daten["chats"].get(kennung) or {}
        return {"ok": True, "chat": kennung, "gibt_es": True, "titel": chat.get("titel"),
                "anzahl": len(chat.get("eintraege") or []), "letzte": letzte,
                "drive": {**(eintrag.get("drive") or {}), "anzeige": self.anzeige((eintrag.get("drive") or {}).get(
                    "pfad") or "")}}

    async def _titel(self, kennung: str, titel: Any) -> dict[str, Any]:
        neu = CL.titel_sauber(titel)
        if not neu:
            return {"ok": False, "fehler": "Feld titel fehlt."}
        async with self._sperre:
            chat = await self._lesen(kennung) if kennung in self.daten["chats"] else None
            if chat is None:
                return {"ok": False, "fehler": "Diesen Chat gibt es im Archiv nicht."}
            if chat.get("titel") == neu:
                return {"ok": True, "chat": kennung, "titel": neu, "text": "Der Titel war schon so."}
            chat = {**chat, "titel": neu, "geaendert": dt_util.now().isoformat(timespec="seconds")}
            await self._schreiben(chat)
            self.daten["chats"][kennung] = self._eintrag(chat)
            self._speichern(kennung)
            self._drive_planen(kennung)
        return {"ok": True, "chat": kennung, "titel": neu, "text": f"Titel geändert: „{neu}“."}

    async def _loeschen(self, kennung: str) -> dict[str, Any]:
        async with self._sperre:
            eintrag = self.daten["chats"].pop(kennung, None)
            if eintrag is None:
                return {"ok": False, "fehler": "Diesen Chat gibt es im Archiv nicht (mehr)."}
            self._cache.pop(kennung, None)
            self._warte.discard(kennung)
            await self.hass.async_add_executor_job(dateien.loeschen, self._pfad(kennung))
            self._speichern(kennung)
        pfad = (eintrag.get("drive") or {}).get("pfad") or ""
        text = f"Chat „{eintrag.get('titel') or kennung}“ gelöscht."
        if pfad:
            wd = self.k._webdav()  # noqa: SLF001
            try:
                if wd is None:
                    raise QuellenFehler("keine WebDAV-Verbindung")
                await wd.loeschen(pfad)
                text += " Die Datei in Synology Drive ist auch weg."
            except QuellenFehler as err:
                text += f" Die Datei in Synology Drive („{self.anzeige(pfad)}“) bitte selbst löschen ({err})."
        return {"ok": True, "chat": kennung, "text": text}

    async def _ordner_setzen(self, wert: Any) -> dict[str, Any]:
        roh = str(wert or "").strip()
        if roh.lower().startswith("meine dateien"):  # so, wie man ihn in Drive sieht
            roh = self.k.ablage_wurzel.rstrip("/") + roh[len("meine dateien"):]
        neu = CL.ordner_sauber(roh) if roh else ""
        if roh and not neu:
            return {"ok": False, "fehler": "Ordner bitte als Pfad mit „/“ vorne, z. B. /home/Drive/Claude-Chats "
                                           "(= Meine Dateien/Claude-Chats)."}
        if neu == self.standard_ordner:
            neu = ""
        if neu == (self.daten.get("ordner") or ""):
            return {"ok": True, "ordner": self.ordner, "anzeige": self.anzeige(self.ordner), "text": "Unverändert."}
        if neu and self.k.import_ordner and (neu == self.k.import_ordner or neu.startswith(self.k.import_ordner + "/")):
            return {"ok": False, "fehler": "Nicht in den Import-Ordner – dort würde der Assistent die Chats als "
                                           "Dokumente einlesen."}
        self.daten["ordner"] = neu
        for k in self.daten["chats"]:
            self._drive_planen(k, sofort=True)
        self._speichern()
        return {"ok": True, "ordner": self.ordner, "anzeige": self.anzeige(self.ordner),
                "text": f"Neuer Ordner: {self.anzeige(self.ordner)} – die Dateien ziehen gleich dorthin um."}

    # ------------------------------------------------------------ Synology Drive

    @callback
    def _drive_planen(self, kennung: str, sofort: bool = False) -> None:
        self._warte.add(kennung)
        if self._timer:
            if not sofort:
                return
            self._timer()
        self._timer = async_call_later(self.hass, 1 if sofort else CHAT_DRIVE_PAUSE_S, self._drive_los)

    @callback
    def _drive_los(self, _jetzt: Any = None) -> None:
        self._timer = None
        self.k.entry.async_create_background_task(self.hass, self.drive_schreiben(), f"{DOMAIN}_chat_drive")

    async def drive_schreiben(self) -> None:
        """Alle wartenden Chats nach Drive schreiben (nacheinander)."""
        async with self._drive_sperre:
            while self._warte:
                kennung = self._warte.pop()
                if kennung in self.daten["chats"]:
                    await self._drive_einer(kennung)

    async def _drive_einer(self, kennung: str) -> None:
        eintrag = self.daten["chats"].get(kennung)
        chat = await self._lesen(kennung)
        if eintrag is None or chat is None:
            return
        stand = dict(eintrag.get("drive") or {})
        ziel = CL.drive_pfad(self.ordner, chat)
        jetzt = dt_util.now()
        wd = self.k._webdav()  # noqa: SLF001
        try:
            if wd is None:
                raise QuellenFehler("Keine WebDAV-Verbindung eingerichtet (Einstellungen des Assistenten).")
            await wd.ordner_anlegen(ziel.rsplit("/", 1)[0])
            await wd.hochladen(ziel, CL.markdown(chat, jetzt).encode("utf-8"), "text/markdown; charset=utf-8")
            alt = stand.get("pfad") or ""
            if alt and alt != ziel:
                try:
                    await wd.loeschen(alt)
                except QuellenFehler as err:
                    _LOGGER.info("Chat-Archiv: alte Datei %s nicht gelöscht: %s", alt, err)
            stand = {"pfad": ziel, "zeit": jetzt.isoformat(timespec="seconds"), "stand": chat.get("geaendert") or "",
                     "fehler": "", "versuche": 0}
        except QuellenFehler as err:
            stand = {**stand, "fehler": str(err), "versuche": int(stand.get("versuche") or 0) + 1,
                     "versucht": jetzt.isoformat(timespec="seconds")}
            _LOGGER.info("Chat-Archiv: %s nicht nach Synology Drive geschrieben: %s", kennung, err)
        if kennung in self.daten["chats"]:
            self.daten["chats"][kennung]["drive"] = stand
            self._speichern(kennung)

    async def _nachholen(self, _jetzt: Any = None) -> None:
        """Alle 15 Minuten: was in Drive fehlt, veraltet ist oder am falschen Ort liegt, noch einmal schreiben."""
        for kennung, eintrag in list(self.daten["chats"].items()):
            d = eintrag.get("drive") or {}
            if d.get("fehler") and int(d.get("versuche") or 0) >= CHAT_DRIVE_VERSUCHE:
                continue
            veraltet = not d.get("pfad") or d.get("fehler") or d.get("stand") != eintrag.get("geaendert") \
                or not str(d.get("pfad") or "").startswith(self.ordner.rstrip("/") + "/")
            if veraltet:
                self._warte.add(kennung)
        if self._warte and not self._drive_sperre.locked():
            await self.drive_schreiben()

    # ------------------------------------------------------------ Karte (Websocket)

    async def liste(self, suche: str = "") -> dict[str, Any]:
        chats = sorted(self.daten["chats"].values(), key=lambda c: str(c.get("ende") or c.get("geaendert") or ""),
                       reverse=True)
        aus: dict[str, Any] = {
            "chats": [{**c, "drive": {**(c.get("drive") or {}), "anzeige": self.anzeige(
                (c.get("drive") or {}).get("pfad") or "")}} for c in chats],
            "ordner": self.ordner, "ordner_anzeige": self.anzeige(self.ordner),
            "standard": not self.daten.get("ordner"), "standard_anzeige": self.anzeige(self.standard_ordner),
            "webdav": self.k._webdav() is not None,  # noqa: SLF001
            "zeit": dt_util.now().isoformat(timespec="seconds"),
        }
        if str(suche or "").strip():
            texte: dict[str, tuple[dict[str, Any], list[str]]] = {}
            for kennung in self.daten["chats"]:
                if await self._lesen(kennung) is not None:
                    _, chat, normen = self._cache[kennung]
                    texte[kennung] = (chat, normen)
            aus["treffer"] = await self.hass.async_add_executor_job(CL.suchen, texte, suche)
            aus["suche"] = suche
        return aus

    async def chat(self, kennung: str, markdown: bool = False) -> dict[str, Any] | None:
        kennung = CL.kennung_sauber(kennung)
        if kennung not in self.daten["chats"]:
            return None
        chat = await self._lesen(kennung)
        if chat is None:
            return None
        if markdown:
            return {"chat": kennung, "markdown": CL.markdown(chat, dt_util.now()), "dateiname": CL.dateiname(chat)}
        eintrag = self.daten["chats"].get(kennung) or {}
        d = eintrag.get("drive") or {}
        return {**chat, **CL.uebersicht(chat), "eintraege": chat.get("eintraege") or [],
                "drive": {**d, "anzeige": self.anzeige(d.get("pfad") or "")}}
