"""Dubletten (ab 1.87.0): Was schon da ist, kommt ohne Rückfrage und ohne Aufgabe wieder weg – mit einer Meldung.

Geprüft wird jedes neue Dokument, sobald Paperless den Text erkannt hat, vor der Auswertung durch Claude
(``kern._paperless_fertig``): gegen alle Dokumente in Paperless, nicht nur die der Liste. Regeln: ``dubletten_logik``.

- Sicher (gleiche Datei oder gleicher Text): das neue Exemplar geht in Paperless in den Papierkorb, seine Datei in
  Synology Drive und der Eintrag hier weg. Behalten wird immer das ältere (kleinere Paperless-Kennung), und nur, wenn es
  gerade noch da ist. „Zurückholen“ an der Meldung macht das rückgängig, solange Paperless es im Papierkorb hat.
- Unsicher: ``dok["dublette_frage"]`` und genau eine Aufgabe (system „dublette“) mit „Ja“/„Nein“ am Dokument.

Meldungen in ``daten["dubletten"]["liste"]`` – sie zählen nirgends mit. Altbestand wird nie angefasst.
"""

from __future__ import annotations

import asyncio
from datetime import datetime
import logging
from typing import Any

from homeassistant.util import dt as dt_util

from . import dubletten_logik as DL
from . import logik
from .const import EREIGNIS_PAPERLESS, QUELLE_PAPERLESS, ZIELE_SOFORT
from .logik import txt
from .quellen import Paperless, QuellenFehler

_LOGGER = logging.getLogger(__name__)

MAX_MELDUNGEN = 60
KANDIDATEN = 50  # je Suchstelle, neueste zuerst
SYSTEM = "dublette"


def _iso() -> str:
    return dt_util.now().isoformat(timespec="seconds")


def _zeit(wert: Any) -> datetime | None:
    try:
        t = datetime.fromisoformat(str(wert or "").replace("Z", "+00:00"))
    except ValueError:
        return None
    return t if t.tzinfo else t.replace(tzinfo=dt_util.now().tzinfo)


class Dubletten:
    def __init__(self, kern: Any) -> None:
        self.k = kern
        self._sperre = asyncio.Lock()  # nacheinander – zwei gleiche Dateien dürfen sich nicht gegenseitig löschen

    @property
    def liste(self) -> list[dict[str, Any]]:
        return self.k.daten["dubletten"].setdefault("liste", [])

    def _titel(self, pid: int, daten: dict[str, Any] | None = None) -> str:
        d = self._in_liste(pid)
        return txt((d or {}).get("auswertung", {}).get("titel") if (d or {}).get("auswertung") else "", 120) or \
            txt((daten or {}).get("title"), 120) or txt((d or {}).get("name"), 120) or f"Paperless #{pid}"

    def _in_liste(self, pid: int, ausser: str = "") -> dict[str, Any] | None:
        return next((d for d in self.k.daten["dokumente"].values()
                     if d.get("paperless_id") == pid and d["id"] != ausser), None)

    # ------------------------------------------------------------ Prüfen

    async def pruefen(self, dok: dict[str, Any], pl: Paperless, daten: dict[str, Any]) -> bool:
        """Neues Dokument prüfen (Text aus Paperless in ``daten``). True: Dublette – sie ist weg, nichts weiter tun."""
        if dok.get("auswertung") or dok.get("altbestand") or dok.get("keine_dublette") or dok.get("dublette_geprueft") \
                or (dok.get("pdf_schutz") or {}).get("ersetzt"):  # neue Fassung eines PDFs mit Passwort
            return False
        try:
            async with self._sperre:
                treffer = await self._suchen(dok, pl, daten)
                if treffer and treffer["urteil"] == "sicher" and await self._weg(dok, pl, treffer):
                    return True
        except QuellenFehler as err:  # Paperless gerade nicht erreichbar: normal weiter, nichts löschen
            _LOGGER.warning("peBs Assistent: Dubletten-Prüfung von %s nicht möglich: %s", dok["id"], err)
            return False
        dok["dublette_geprueft"] = _iso()
        if treffer and treffer["urteil"] == "unsicher":
            self._fragen(dok, treffer)
        return False

    async def _suchen(self, dok: dict[str, Any], pl: Paperless, daten: dict[str, Any]) -> dict[str, Any] | None:
        pid = int(dok["paperless_id"])
        if dok.get("duplikat"):  # Paperless kennt genau diese Datei schon
            hinzu, hoch = _zeit(daten.get("added")), _zeit(dok.get("hochgeladen"))
            # Nur, wenn sie wirklich vorher da war – sonst ist es der eigene, eben erst angekommene Upload
            if self._in_liste(pid, dok["id"]) is None and not (hinzu and hoch and hinzu < hoch):
                return None
            return {"id": pid, "titel": self._titel(pid, daten), "urteil": "sicher", "gleich": 100, "art": "datei"}
        text = str(daten.get("content") or "")
        namen = self.k._haushalt()  # noqa: SLF001
        unsicher: dict[str, Any] | None = None
        gesehen: set[int] = set()
        for stelle in DL.suchstellen(text):
            _anzahl, gefunden = await pl.liste(filter={"content__icontains": stelle, "ordering": "-id"},
                                               anzahl=KANDIDATEN)
            for x in gefunden:
                nr = int(x["id"])
                if nr >= pid or nr in gesehen:  # behalten wird das ältere
                    continue
                gesehen.add(nr)
                urteil, gleich = await self.k.hass.async_add_executor_job(
                    DL.vergleichen, text, daten.get("page_count"), x.get("content"), x.get("page_count"), namen)
                if not urteil:
                    continue
                t = {"id": nr, "titel": self._titel(nr, x), "urteil": urteil, "gleich": gleich, "art": "text"}
                if urteil == "sicher":
                    return t
                if unsicher is None or gleich > unsicher["gleich"]:
                    unsicher = t
        return unsicher

    async def von_claude(self, dok: dict[str, Any], roh: Any) -> bool:
        """Claude hält das Dokument für ein Doppel (Feld ``dublette_von`` der Auswertung). Gelöscht wird nur, was der
        eigene Vergleich bestätigt; sonst wird gefragt. True: Dublette – sie ist weg."""
        try:
            nr = int(str(roh).strip().lstrip("#"))
        except (TypeError, ValueError):
            return False
        pl = self.k._paperless()  # noqa: SLF001
        pid = dok.get("paperless_id")
        if pl is None or not pid or dok.get("auswertung") or dok.get("altbestand") or dok.get("keine_dublette") \
                or dok.get("duplikat") or dok.get("dublette_frage") or not 0 < nr < int(pid):
            return False
        try:
            async with self._sperre:
                neu, alt = await pl.dokument(int(pid)), await pl.dokument(nr)
                urteil, gleich = await self.k.hass.async_add_executor_job(
                    DL.vergleichen, neu.get("content"), neu.get("page_count"), alt.get("content"),
                    alt.get("page_count"), self.k._haushalt())  # noqa: SLF001
                treffer = {"id": nr, "titel": self._titel(nr, alt), "urteil": urteil or "unsicher", "gleich": gleich,
                           "art": "text" if urteil else "claude"}
                if urteil == "sicher" and await self._weg(dok, pl, treffer):
                    return True
        except QuellenFehler as err:
            _LOGGER.warning("peBs Assistent: Dublette laut Claude nicht prüfbar (%s): %s", dok["id"], err)
            return False
        self._fragen(dok, treffer)
        return False

    # ------------------------------------------------------------ Entfernen und melden

    async def _weg(self, dok: dict[str, Any], pl: Paperless, treffer: dict[str, Any], *, hand: bool = False) -> bool:
        nr = int(treffer["id"])
        original = self._in_liste(nr, dok["id"])
        ziel = str(dok.get("ziel_hinweis") or "")
        if ziel and original is None and not hand:  # für eine Integration hochgeladen, die es noch nicht hat
            return False
        if not await pl.gibt_es(nr):  # das behaltene muss jetzt noch da sein
            return False
        eigene = int(dok["paperless_id"]) if dok.get("paperless_id") and int(dok["paperless_id"]) != nr else None
        orte: list[str] = []
        if eigene is not None:
            await pl.loeschen(eigene)
            orte.append("Paperless (Papierkorb)")
        pfad = str(dok.get("drive_pfad") or "")
        hinweis = ""
        if self.k._drive_eigen(dok) and not any(  # noqa: SLF001
                d.get("drive_pfad") == pfad for d in self.k.daten["dokumente"].values() if d["id"] != dok["id"]):
            wd = self.k._webdav()  # noqa: SLF001
            try:
                if wd is None:
                    raise QuellenFehler("WebDAV ist nicht eingerichtet")
                await wd.loeschen(pfad)
                orte.append("Synology Drive")
            except QuellenFehler as err:
                hinweis = f"Die Datei in Synology Drive ließ sich nicht löschen ({err}): {pfad}"
        self.k._laufend.pop(dok["id"], None)  # noqa: SLF001 – läuft gerade selbst, nicht abbrechen
        await self.k._aus_liste(dok)  # noqa: SLF001
        if original is not None:  # was am neuen Exemplar hing, gilt jetzt für das vorhandene
            if ziel in ZIELE_SOFORT:
                self.k.post.sofort_weitergeben(original, ziel)
            elif ziel:
                self.k.post.fahrtenbuch_anbieten(original["id"])
            if (dok.get("aus_mail") or {}).get("id") and original.get("auswertung"):
                self.k.mail.aufgaben_uebergeben(dok["aus_mail"]["id"], original)
        if eigene is not None:
            self.k.hass.bus.async_fire(EREIGNIS_PAPERLESS, {
                "herkunft": "", "schluessel": "", "auftrag": "", "was": "loeschen", "anzahl": 1,
                "paperless_id": eigene})
        self.melden(name=dok.get("name"), von=dok.get("von"), original=nr, titel=treffer["titel"],
                    art="hand" if hand else treffer["art"], geloescht=eigene, orte=orte, hinweis=hinweis)
        return True

    def melden(self, *, name: Any, original: int, titel: str = "", von: Any = "", art: str = "datei",
               geloescht: int | None = None, orte: list[str] | None = None, hinweis: str = "") -> None:
        """Meldung „war eine Dublette“ für die Karte – keine Aufgabe, zählt nirgends mit."""
        self.liste.append({"id": logik.neue_id("x"), "zeit": _iso(), "name": txt(name, 160), "von": txt(von, 60),
                           "original": int(original), "titel": titel or self._titel(int(original)), "art": art,
                           "geloescht": geloescht, "orte": list(orte or []), "hinweis": txt(hinweis, 300),
                           "gesehen": False})
        del self.liste[:-MAX_MELDUNGEN]
        _LOGGER.info("peBs Assistent: Dublette entfernt (%s) – vorhanden als Paperless #%s, gelöscht: %s", art, original,
                     ", ".join(orte or []) or "nur der Eintrag")
        self.k._speichern()  # noqa: SLF001

    # ------------------------------------------------------------ Unsicher: fragen

    def _fragen(self, dok: dict[str, Any], treffer: dict[str, Any]) -> None:
        dok["dublette_frage"] = {"id": treffer["id"], "titel": treffer["titel"], "gleich": treffer["gleich"],
                                 "art": treffer["art"], "zeit": _iso()}
        self.aufgabe_dazu(dok)

    def aufgabe_dazu(self, dok: dict[str, Any]) -> None:
        """Die eine Aufgabe zur Frage – auch nach der Auswertung, die die Aufgabenliste neu zusammenstellt."""
        f = dok.get("dublette_frage")
        aufgaben = dok.setdefault("aufgaben", [])
        if not f or any(a.get("system") == SYSTEM for a in aufgaben):
            return
        aufgaben.append({"id": logik.neue_id("a"), "bis": None, "stufe": "sollte", "erledigt": None,
                         "geloescht": False, "system": SYSTEM, "erstellt": f["zeit"],
                         "text": f"Doppelt? Sieht aus wie „{f['titel']}“ (Paperless #{f['id']}) – ja oder nein"})

    # ------------------------------------------------------------ Dienst für die Karte

    async def dienst(self, daten: dict[str, Any]) -> dict[str, Any]:
        aktion = str(daten.get("aktion") or "").strip().lower()
        kennung = str(daten.get("id") or "").strip()
        if aktion == "gesehen":  # ohne id: alle
            for m in self.liste:
                if not kennung or m["id"] == kennung:
                    m["gesehen"] = True
            self.k._speichern()  # noqa: SLF001
            return {"ok": True}
        pl = self.k._paperless()  # noqa: SLF001
        if pl is None:
            return {"ok": False, "fehler": "Paperless-ngx ist nicht eingerichtet."}
        try:
            if aktion == "zurueck":
                async with self._sperre:
                    return await self._zurueck(kennung, pl)
            if aktion in ("ja", "nein"):
                async with self._sperre:
                    return await self._antwort(kennung, pl, aktion == "ja")
        except QuellenFehler as err:
            return {"ok": False, "fehler": f"Paperless: {err}"}
        return {"ok": False, "fehler": "Unbekannte Aktion (gesehen, zurueck, ja, nein)."}

    async def _antwort(self, kennung: str, pl: Paperless, ja: bool) -> dict[str, Any]:
        dok = self.k._dok(kennung)  # noqa: SLF001
        f = (dok or {}).get("dublette_frage")
        if not f:
            return {"ok": False, "fehler": "Zu diesem Dokument ist keine Dubletten-Frage offen."}
        if ja:
            if not await self._weg(dok, pl, f, hand=True):
                return {"ok": False, "fehler": "Das vorhandene Exemplar gibt es in Paperless nicht mehr – nichts "
                                               "gelöscht."}
            return {"ok": True, "text": "Dublette gelöscht."}
        dok["keine_dublette"] = True
        dok.pop("dublette_frage", None)
        dok["aufgaben"] = [a for a in dok.get("aufgaben") or [] if a.get("system") != SYSTEM]
        self.k._tags_abgleichen_planen(dok["id"])  # noqa: SLF001
        self.k._speichern()  # noqa: SLF001
        return {"ok": True, "text": "Bleibt – keine Dublette."}

    async def _zurueck(self, kennung: str, pl: Paperless) -> dict[str, Any]:
        """Doch keine Dublette: aus dem Papierkorb von Paperless holen und normal auswerten lassen. War die Datei nur
        einmal in Paperless (gleiche Datei), wird das vorhandene Dokument ausgewertet."""
        m = next((x for x in self.liste if x["id"] == kennung), None)
        if m is None:
            return {"ok": False, "fehler": "Diese Meldung gibt es nicht mehr."}
        if m.get("zurueck"):
            return {"ok": False, "fehler": "Schon zurückgeholt."}
        nr = int(m.get("geloescht") or m["original"])
        if self._in_liste(nr) is not None:
            return {"ok": False, "fehler": "Das Dokument steht schon in der Liste."}
        if m.get("geloescht") and not await pl.gibt_es(nr):
            await pl.papierkorb_zurueck([nr])
        inhalt, _typ, _name = await pl.laden(nr, original=True)
        if not inhalt:
            return {"ok": False, "fehler": "Paperless hat die Datei nicht mehr."}
        dok = await self.k._anlegen(  # noqa: SLF001
            inhalt, m["name"] or f"Paperless {nr}.pdf", "", m.get("von") or "", quelle=QUELLE_PAPERLESS,
            paperless_id=nr, zusatz={"keine_dublette": True})
        m.update(zurueck=_iso(), gesehen=True)
        self.k._speichern()  # noqa: SLF001
        return {"ok": True, "id": dok["id"], "text": "Zurückgeholt – wird jetzt ausgewertet."}

    def anzeige(self, pl_url: str) -> list[dict[str, Any]]:
        aus = []
        for m in reversed(self.liste[-30:]):
            original = self._in_liste(int(m["original"]))
            aus.append({**m, "dok": (original or {}).get("id") or "",
                        "url": f"{pl_url.rstrip('/')}/documents/{m['original']}/details" if pl_url else "",
                        "zurueckholbar": not m.get("zurueck") and (bool(m.get("geloescht")) or original is None)})
        return aus
