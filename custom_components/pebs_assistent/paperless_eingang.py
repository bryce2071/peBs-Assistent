"""Paperless-Eingang von peBs Assistent: Dokumente, die ohne den Assistenten in Paperless-ngx ankommen – Scan-App mit
Upload nach Paperless, Mail-Regel von Paperless, Hochladen in Paperless selbst –, übernimmt er in seine Liste.

- Alle 2 Minuten fragt er Paperless nach Dokumenten, die seit dem Einschalten hinzugekommen sind (beim allerersten
  Start: seit 3 Tagen) und den Import-Tag („HA-Import“) nicht tragen – den bekommt alles, was der Assistent selbst
  hochlädt. Gesucht wird in den letzten 7 Tagen; was schon einmal dran war, merkt er sich (``gesehen``).
- Je Dokument lädt er das Original und legt es wie einen Upload an (``quelle`` „paperless“, ``paperless_id``
  gesetzt): Kopie in den Import-Ordner in Synology Drive, Auswertung durch Claude, Weitergabe, Einsortieren. Ab 1.36.0
  trägt die Auswertung wie bei eigenen Uploads Titel, Absender, Typ, Datum, Tags (mit dem Import-Tag, „Zu erledigen“,
  „Bezahlt“) und eine Notiz in Paperless ein.
- Übersprungen werden Dokumente, die schon in der Liste stehen (gleiche Paperless-Kennung oder gleicher Inhalt),
  Dateitypen, die der Assistent nicht kennt, und Dateien über 50 MB. Mehr als 20 an einem Tag (z. B. beim
  Nachimportieren eines Archivs) übernimmt er nicht von selbst – „Doch übernehmen“ in der Karte holt sie einzeln
  (Dienst ``paperless_uebernehmen``).
"""

from __future__ import annotations

import asyncio
from datetime import datetime, timedelta
import hashlib
import logging
from typing import Any

from homeassistant.util import dt as dt_util

from . import logik
from .const import (
    ALTBESTAND_VON,
    CONF_IMPORT_TAG,
    CONF_PAPERLESS_EINGANG,
    MAX_DRIVE_BYTES,
    PAPERLESS_EINGANG_ERSTE_TAGE,
    PAPERLESS_EINGANG_FENSTER_TAGE,
    PAPERLESS_EINGANG_JE_BLICK,
    PAPERLESS_EINGANG_MAX_TAG,
    PAPERLESS_EINGANG_S,
    PAPERLESS_EINGANG_VERSUCHE,
    PAPERLESS_VON,
    QUELLE_PAPERLESS,
)
from .logik import ERLAUBTE_ENDUNGEN, txt, wahr
from .quellen import Paperless, QuellenFehler

_LOGGER = logging.getLogger(__name__)

MAX_LISTE = 40  # zuletzt übernommene bzw. übersprungene Dokumente im Stand (zählt auch das Tageslimit)
GRUND_TAG = "tageslimit"  # übersprungen, weil schon so viele an einem Tag kamen – lässt sich nachholen
NACHHOLBAR = (GRUND_TAG, "fehler")  # „Doch übernehmen“ nur hier (Typ, Größe, leer, doppelt ändern sich nicht)


def _iso(zeit: datetime | None = None) -> str:
    return (zeit or dt_util.now()).isoformat(timespec="seconds")


def _zeit(iso: Any) -> datetime | None:
    try:
        t = datetime.fromisoformat(str(iso or "").replace("Z", "+00:00"))
    except (TypeError, ValueError):
        return None
    return t if t.tzinfo else t.replace(tzinfo=dt_util.now().tzinfo)


class PaperlessEingang:
    """Neue Dokumente in Paperless finden und wie einen Upload übernehmen (gehört zum Kern)."""

    def __init__(self, kern: Any) -> None:
        self.k = kern
        self._laeuft = False
        self._sperre = asyncio.Lock()  # Blick und „Doch übernehmen“ nicht gleichzeitig für dasselbe Dokument

    @property
    def st(self) -> dict[str, Any]:
        """{beginn, gesehen {Kennung: hinzugefügt}, versuche, uebernommen [...], uebersprungen [...], geprueft,
        fehler}"""
        return self.k.daten.setdefault("paperless_eingang", {})

    @property
    def an(self) -> bool:
        return wahr(self.k.opt.get(CONF_PAPERLESS_EINGANG, True))

    def neu_beginnen(self) -> None:
        """Nach dem Einschalten: nur, was ab jetzt in Paperless ankommt (Gesehenes bleibt gemerkt)."""
        self.st["beginn"] = _iso()
        self.st["fehler"] = ""

    # ------------------------------------------------------------ Paperless ansehen

    async def pruefen(self, _jetzt: Any = None) -> None:
        """Alle 2 Minuten: neue Dokumente in Paperless übernehmen."""
        if self.k._stopp or self._laeuft or not self.an:  # noqa: SLF001
            return
        pl = self.k._paperless()  # noqa: SLF001
        if pl is None:
            return
        self._laeuft = True
        try:
            geaendert = await self._ansehen(pl)
        finally:
            self._laeuft = False
        if geaendert:
            self.k._speichern()  # noqa: SLF001

    async def _ansehen(self, pl: Paperless) -> bool:
        st = self.st
        jetzt = dt_util.now()
        fehler_vorher = st.get("fehler") or ""
        if not st.get("beginn"):  # allererster Start: die letzten Tage mitnehmen
            st["beginn"] = _iso(jetzt - timedelta(days=PAPERLESS_EINGANG_ERSTE_TAGE))
        beginn = _zeit(st["beginn"]) or jetzt
        seit = max(beginn, jetzt - timedelta(days=PAPERLESS_EINGANG_FENSTER_TAGE))
        gesehen: dict[str, str] = st.setdefault("gesehen", {})
        versuche: dict[str, int] = st.setdefault("versuche", {})
        geaendert = False
        try:
            tag = await self._import_tag(pl)
            treffer = await pl.neue_dokumente(seit, ohne_tag=tag)
            angefasst = 0
            for x in sorted(treffer, key=lambda x: str(x.get("added") or "")):
                try:
                    nr = int(x.get("id"))
                except (TypeError, ValueError):
                    continue
                schluessel, hinzu = str(nr), str(x.get("added") or "")
                if schluessel in gesehen or self.k._stopp:  # noqa: SLF001
                    continue
                if (tag is not None and tag in (x.get("tags") or [])) or self.dok_zu(nr) is not None:
                    gesehen[schluessel] = hinzu or _iso(jetzt)  # vom Assistenten selbst bzw. schon in der Liste
                    geaendert = True
                    continue
                if angefasst >= PAPERLESS_EINGANG_JE_BLICK:
                    break  # der Rest beim nächsten Blick
                angefasst += 1
                geaendert = True
                if self.heute_uebernommen(jetzt) >= PAPERLESS_EINGANG_MAX_TAG:
                    self._ueberspringen(x, f"mehr als {PAPERLESS_EINGANG_MAX_TAG} an einem Tag – nicht von selbst "
                                           "übernommen", art=GRUND_TAG)
                    gesehen[schluessel] = hinzu or _iso(jetzt)
                    continue
                erg = await self.uebernehmen(pl, x)
                if erg.get("ok") or erg.get("uebersprungen"):
                    gesehen[schluessel] = hinzu or _iso(jetzt)
                    versuche.pop(schluessel, None)
                    continue
                versuche[schluessel] = int(versuche.get(schluessel) or 0) + 1
                if versuche[schluessel] >= PAPERLESS_EINGANG_VERSUCHE:
                    self._ueberspringen(x, erg.get("fehler") or "nicht zu laden", art="fehler")
                    gesehen[schluessel] = hinzu or _iso(jetzt)
                    versuche.pop(schluessel, None)
            st["fehler"] = ""
        except QuellenFehler as err:
            st["fehler"] = str(err)[:300]
        except Exception as err:  # noqa: BLE001 – der nächste Blick soll trotzdem laufen
            _LOGGER.exception("peBs Assistent: neue Dokumente in Paperless ansehen fehlgeschlagen")
            st["fehler"] = f"Unerwarteter Fehler: {type(err).__name__}: {err}"[:300]
        # Gemerktes, das längst aus dem Suchfenster gefallen ist, vergessen
        grenze = seit - timedelta(days=1)
        for schluessel, zeit in list(gesehen.items()):
            z = _zeit(zeit)
            if z is not None and z < grenze:
                gesehen.pop(schluessel, None)
                geaendert = True
        st["geprueft"] = _iso(jetzt)
        return geaendert or (st.get("fehler") or "") != fehler_vorher

    async def _import_tag(self, pl: Paperless) -> int | None:
        """Kennung des Import-Tags („HA-Import“) – None, wenn keiner eingestellt ist oder es ihn noch nicht gibt."""
        name = self.k.opt.get(CONF_IMPORT_TAG) or ""
        if not name:
            return None
        return await self.k._name_id(pl, "tags", name, anlegen=False, auto=False)  # noqa: SLF001

    def dok_zu(self, paperless_id: int) -> dict[str, Any] | None:
        """Dokument der Liste, das schon mit diesem Paperless-Dokument verknüpft ist."""
        return next((d for d in self.k.daten["dokumente"].values() if d.get("paperless_id") == paperless_id), None)

    def _gleicher_inhalt(self, inhalt: bytes) -> dict[str, Any] | None:
        sha = hashlib.sha256(inhalt).hexdigest()
        for d in self.k.daten["dokumente"].values():
            if d.get("sha256") == sha or ((d.get("schritte") or {}).get("paperless") or {}).get("sha256") == sha or \
                    (d.get("textebene") or {}).get("sha256") == sha or \
                    (d.get("pdf_schutz") or {}).get("sha256_vorher") == sha:  # 1.49: mit Text, 1.55: mit Passwort
                return d
        return None

    def heute_uebernommen(self, jetzt: datetime | None = None) -> int:
        """Von selbst übernommene Dokumente der letzten 24 Stunden."""
        grenze = (jetzt or dt_util.now()) - timedelta(days=1)
        return sum(1 for u in self.st.get("uebernommen") or [] if not u.get("von_hand")
                   and (z := _zeit(u.get("zeit"))) is not None and z > grenze)

    # ------------------------------------------------------------ Übernehmen

    async def uebernehmen(self, pl: Paperless, x: dict[str, Any], *, von_hand: bool = False,
                          altbestand: bool = False) -> dict[str, Any]:
        """Original laden und wie einen Upload anlegen. Antwort: {ok, id} | {uebersprungen: Grund} | {fehler}.
        ``altbestand`` (ab 1.56.0): aus der einmaligen Durchsicht – ohne Kopie nach Drive, zählt nicht für das
        Tageslimit und steht nicht im Stand des Paperless-Eingangs (den führt ``altbestand.py``)."""
        nr = int(x["id"])
        titel = txt(x.get("title"), 120)
        name = logik.paperless_dateiname(x.get("original_file_name"), titel, x.get("mime_type"))
        merken = not altbestand
        if logik.endung(name) not in ERLAUBTE_ENDUNGEN:
            return self._ueberspringen(x, f"Dateityp „{logik.endung(name) or 'ohne Endung'}“ kennt der Assistent "
                                          "nicht", art="typ", merken=merken)
        async with self._sperre:
            if (schon := self.dok_zu(nr)) is not None:
                return {"ok": True, "id": schon["id"], "hinweis": "Steht schon in der Liste."}
            try:
                inhalt, _typ, _name = await pl.laden(nr, original=True)
            except QuellenFehler as err:
                return {"ok": False, "fehler": str(err)[:200]}
            if not inhalt:
                return self._ueberspringen(x, "die Datei ist leer", art="leer", merken=merken)
            if len(inhalt) > MAX_DRIVE_BYTES:
                return self._ueberspringen(x, f"größer als {MAX_DRIVE_BYTES // (1024 * 1024)} MB", art="gross",
                                           merken=merken)
            if (gleich := self._gleicher_inhalt(inhalt)) is not None:
                vorhanden = int(gleich.get("paperless_id") or 0)
                if not altbestand and not von_hand and 0 < vorhanden < nr:  # ab 1.87.0: das neuere Exemplar weg
                    try:
                        if await pl.gibt_es(vorhanden):
                            await pl.loeschen(nr)
                            self.k.dubletten.melden(name=name, von=PAPERLESS_VON, original=vorhanden, geloescht=nr,
                                                    orte=["Paperless (Papierkorb)"])
                            return self._ueberspringen(x, f"Dublette von Paperless #{vorhanden} – gelöscht (Papierkorb)",
                                                       art="doppelt", merken=merken)
                    except QuellenFehler as err:
                        return {"ok": False, "fehler": str(err)[:200]}
                return self._ueberspringen(x, f"steht schon in der Liste („{txt(gleich.get('name'), 80)}“)",
                                           art="doppelt", merken=merken)
            dok = await self.k._anlegen(  # noqa: SLF001
                inhalt, name, titel, ALTBESTAND_VON if altbestand else PAPERLESS_VON, quelle=QUELLE_PAPERLESS,
                paperless_id=nr,
                zusatz={"aus_paperless": {"id": nr, "titel": titel, "hinzugefuegt": str(x.get("added") or "")},
                        **({"altbestand": True} if altbestand else {})})
        if merken:
            self._liste("uebernommen", {"id": nr, "dok": dok["id"], "titel": titel or name, "zeit": _iso(),
                                        **({"von_hand": True} if von_hand else {})})
        self.st["uebersprungen"] = [u for u in self.st.get("uebersprungen") or [] if u.get("id") != nr]
        _LOGGER.info("peBs Assistent: Paperless-Dokument #%s übernommen (%s%s)", nr, dok["id"],
                     ", Altbestand" if altbestand else "")
        return {"ok": True, "id": dok["id"]}

    async def von_hand(self, daten: dict[str, Any]) -> dict[str, Any]:
        """Dienst paperless_uebernehmen: ein (übersprungenes) Paperless-Dokument doch übernehmen."""
        try:
            nr = int(daten.get("paperless_id"))
        except (TypeError, ValueError):
            return {"ok": False, "fehler": "Paperless-Kennung fehlt."}
        if (dok := self.dok_zu(nr)) is not None:
            return {"ok": True, "id": dok["id"], "hinweis": "Steht schon in der Liste."}
        pl = self.k._paperless()  # noqa: SLF001
        if pl is None:
            return {"ok": False, "fehler": "Paperless-ngx ist in Home Assistant nicht eingerichtet."}
        try:
            x = await pl.dokument(nr)
        except QuellenFehler as err:
            return {"ok": False, "fehler": f"Paperless: {err}"}
        erg = await self.uebernehmen(pl, x, von_hand=True)
        if erg.get("ok"):
            self.st.setdefault("gesehen", {})[str(nr)] = str(x.get("added") or _iso())
        self.k._speichern()  # noqa: SLF001
        if erg.get("uebersprungen"):
            return {"ok": False, "fehler": f"Nicht übernommen: {erg['uebersprungen']}."}
        return erg

    # ------------------------------------------------------------ Stand

    def _liste(self, art: str, eintrag: dict[str, Any]) -> None:
        self.st[art] = [*(u for u in self.st.get(art) or [] if u.get("id") != eintrag.get("id")), eintrag][-MAX_LISTE:]

    def _ueberspringen(self, x: dict[str, Any], grund: str, *, art: str = "", merken: bool = True) -> dict[str, Any]:
        nr = int(x["id"])
        if merken:  # der Altbestand führt seine eigene Liste
            self._liste("uebersprungen", {"id": nr, "titel": txt(x.get("title"), 120) or f"#{nr}",
                                          "grund": txt(grund, 200), "art": art, "zeit": _iso()})
        _LOGGER.info("peBs Assistent: Paperless-Dokument #%s nicht übernommen: %s", nr, grund)
        return {"uebersprungen": grund, "art": art}

    def status(self) -> dict[str, Any]:
        """Stand für die Karte (Einstellungen)."""
        st = self.st
        return {
            "an": self.an,
            "beginn": st.get("beginn") or "",
            "geprueft": st.get("geprueft") or "",
            "fehler": st.get("fehler") or "",
            "takt_min": max(1, PAPERLESS_EINGANG_S // 60),
            "max_tag": PAPERLESS_EINGANG_MAX_TAG,
            "heute": self.heute_uebernommen(),
            "uebernommen": list(reversed(st.get("uebernommen") or []))[:5],
            "uebersprungen": [{**u, "nachholbar": u.get("art") in NACHHOLBAR and self.dok_zu(u.get("id")) is None}
                              for u in reversed(st.get("uebersprungen") or [])][:8],
        }
