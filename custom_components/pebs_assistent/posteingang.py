"""Posteingang von peBs Assistent: Import-Ordner in Synology Drive beobachten und Dokumente an andere
peBs-Integrationen weitergeben.

Import-Ordner beobachten
- Jede Minute wird der Import-Ordner über WebDAV angesehen (nur dieser Ordner und seine direkten Unterordner).
  Neue Dateien und Unterordner, die nicht vom Assistenten selbst stammen, werden gesammelt. Importiert wird erst, wenn
  sich 5 Minuten lang nichts mehr geändert hat – Zeit, um weitere Dateien nachzulegen. In der Karte hochgeladene
  Dateien warten nicht.
- Eine Datei wird ein Dokument und bleibt liegen, wo sie ist (sie ist zugleich die Ablage in Drive).
- Ein Unterordner wird ein Dokument: Fotos und PDFs darin werden nach Namen sortiert zu einem PDF zusammengefügt, das
  im Import-Ordner abgelegt wird; die Originale wandern nach „_Originale/<Ordner>“. Andere Dateien darin werden einzeln
  importiert.
- Beim ersten Ansehen (und nach dem Einschalten) gilt alles, was dann schon im Ordner liegt, als bekannt – es bleibt
  liegen. Neu ist nur, was danach dazukommt; eigene Kopien des Assistenten (Hochladen in der Karte) zählen nie.
- Ordner mit „_“ vorne bleiben immer liegen: „_Originale“ (Fotos zusammengefügter Unterordner), „_Unsortiert“ von peBs
  Ordnerstruktur und ähnliche.
- Schon importiert (ab 1.83.0): Eine Datei mit genau dem gleichen Inhalt wie ein Dokument der Liste wird nicht noch
  einmal importiert, sondern nach „_Duplikate“ verschoben (nie gelöscht, nichts überschrieben) – nur, wenn das Dokument
  in Paperless oder an anderer Stelle in Drive liegt. Die Datei eines Dokuments selbst bleibt immer, wo sie ist. Nach
  dem Update sieht der Assistent den Import-Ordner dafür einmal ganz durch (``_duplikate_durchsehen``).

Import-Ordner wechseln (Einstellungen)
- Der Inhalt des bisherigen Import-Ordners zieht in den neuen um: nichts wird überschrieben (gleiche Namen bekommen
  „ (2)“, gleichnamige Ordner wie „_Originale“ werden zusammengeführt), die Pfade der Dokumente werden angepasst, und
  der bisherige Ordner wird gelöscht, wenn danach nichts mehr darin liegt (Systemdateien wie „.DS_Store“ zählen nicht).
- Was dort schon lag, gilt im neuen Ordner als bekannt; was noch auf den Import wartete, wird im neuen importiert.
- Kein Umzug, wenn der neue Ordner im bisherigen liegt, der bisherige die Ablage selbst ist (oder darüber liegt) oder
  mehr als 500 Einträge enthält. Ist Synology Drive nicht erreichbar, wird es jede Minute erneut versucht.

Weitergeben
- Finanzguru-Export: sofort an peBs Kontoauszüge – in deren Ordner legen und dort importieren. Er geht weder an
  Paperless noch an Claude.
- Nach der Texterkennung bekommt das Fahrtenbuch jedes Dokument angeboten (es erkennt Tankbelege selbst). Kam der
  Upload aus der Karte einer Integration (Feld „ziel“, z. B. Krankenkasse), bekommt diese es ebenfalls gleich.
- Nach der Auswertung (Feld „ziel“): Fahrtenbuch, Krankenkassenleistungen, Versicherungen & Verträge und Strom &
  Wasser werden angestoßen, ihre Quellen (Paperless) neu zu lesen.
- Je Dokument steht in „weitergaben“, was daraus wurde; die Karte zeigt es mit einem Link zur Karte der Integration.
- „Tankbeleg erkannt“ ohne Bestätigung durch Auswertung oder Upload (ab 1.57.1): Sagt die Auswertung, dass es kein
  Tankbeleg ist, sieht der Assistent im Fahrtenbuch nach – „kein Tankbeleg“ bzw. „schon geprüft“ heißt, der Beleg steht
  dort nicht (mehr), z. B. verworfen; dann verschwindet der Hinweis am Dokument. Einmal nach dem Update auf 1.57.1 gilt
  das für alle solchen Dokumente; ältere als die letzten 3 Tage fragt er einzeln und nur als Probelauf ab.
- Bestätigte Tankbelege (Auswertung oder Upload aus dem Fahrtenbuch), die nicht in den letzten 3 Tagen nach Paperless
  kamen – z. B. aus dem Altbestand –, bekommt das Fahrtenbuch ab 1.57.2 einzeln (`paperless_id`): Es hängt sie an die
  passende Tankung oder schlägt eine vor; Belege, die älter als 60 Tage sind, schlägt es ab Fahrtenbuch 1.13.2 nicht
  mehr vor. Vorher hieß es „hat den Beleg in Paperless nicht gefunden“ mit Aufgabe – solche Dokumente bietet der
  Assistent nach dem Update einmal neu an.
"""

from __future__ import annotations

import asyncio
from collections.abc import Callable, Iterator
import contextlib
from datetime import datetime, timedelta
from functools import partial
import hashlib
import logging
import time
from typing import Any
import unicodedata

from homeassistant.core import HomeAssistant, callback
from homeassistant.util import dt as dt_util

from . import logik
from .const import (
    CONF_BEOBACHTEN,
    DRIVE_VON,
    DUPLIKATE,
    DUPLIKATE_V,
    EIGENE_HALTEN_S,
    LEER_WARTEN_S,
    MAX_DRIVE_BYTES,
    MAX_DRIVE_VERSUCHE_IMPORT,
    MAX_STAPEL_TEILE,
    MAX_UMZUG,
    MAX_UMZUG_VERSUCHE,
    MAX_UMZUG_WEGE,
    MAX_WEITERGABE_VERSUCHE,
    KARTE_TYP,
    ORIGINALE,
    ORT_ASSISTENT,
    ORTE_S,
    RUHE_S,
    WEITERGABE_PAUSE_S,
    WEITERGABE_WIEDERHOLEN_S,
    ZIEL_FAHRTENBUCH,
    ZIEL_KONTOAUSZUEGE,
    ZIELE,
    ZIELE_AUSWERTUNG,
)
from .nach_start import async_call_later
from .logik import ERLAUBTE_ENDUNGEN, txt, wahr
from .pdf_bauen import ZusammenfuegenFehler, zusammenfuegen
from .quellen import QuellenFehler, WebDav, ZielExistiert

_LOGGER = logging.getLogger(__name__)

AUFGABE_FAHRTENBUCH = "Tankung im Fahrtenbuch eintragen (Beleg liegt in Paperless)"
# „Tankbeleg erkannt“ (1.57.1) und offene Aufgaben „Tankung im Fahrtenbuch eintragen“ (1.57.2) einmal im Fahrtenbuch
# nachsehen lassen (Stand in daten["weitergabe"])
FAHRTENBUCH_ABGLEICH_V = 2
MAX_LISTE = 10  # zuletzt importierte bzw. übersprungene Einträge im Stand des Ordners


class WeitergabeFehler(Exception):
    """Eine andere Integration war nicht erreichbar oder hat abgelehnt (Text für die Karte)."""


def _iso(zeit: datetime | None = None) -> str:
    return (zeit or dt_util.now()).isoformat(timespec="seconds")


def _zeit(iso: Any) -> datetime | None:
    try:
        t = datetime.fromisoformat(str(iso))
    except (TypeError, ValueError):
        return None
    return t if t.tzinfo else t.replace(tzinfo=dt_util.now().tzinfo)


def _kartentypen(knoten: Any, tiefe: int = 0) -> Iterator[str]:
    """Typen aller Karten unter einer Ansicht (auch in Abschnitten, Stapeln und bedingten Karten)."""
    if tiefe > 10:
        return
    if isinstance(knoten, list):
        for x in knoten:
            yield from _kartentypen(x, tiefe + 1)
    elif isinstance(knoten, dict):
        if tiefe and isinstance(knoten.get("type"), str):
            yield knoten["type"]
        for wert in knoten.values():
            if isinstance(wert, (dict, list)):
                yield from _kartentypen(wert, tiefe + 1)


class Posteingang:
    """Import-Ordner beobachten und an andere peBs-Integrationen weitergeben (gehört zum Kern)."""

    def __init__(self, kern: Any) -> None:
        self.k = kern
        self.hass: HomeAssistant = kern.hass
        self._laeuft = False
        self._eigene: dict[str, float] = {}  # eigene Kopien im Import-Ordner (Name → Zeitpunkt), noch nicht sichtbar
        self._timer: dict[str, Callable[[], None]] = {}
        self._offen: dict[str, set[str]] = {}
        self._orte_zeit = 0.0
        self._orte_laeuft = False
        self._versuche: dict[tuple[str, str], int] = {}
        self._nach_umzug: set[str] = set()  # wartete im bisherigen Import-Ordner – im neuen gleich wieder ansehen
        self.orte: dict[str, dict[str, str]] = {}

    def stoppen(self) -> None:
        for abmelden in self._timer.values():
            abmelden()
        self._timer.clear()
        self._offen.clear()

    # ------------------------------------------------------------ Import-Ordner beobachten

    @property
    def st(self) -> dict[str, Any]:
        return self.k.daten.setdefault("beobachten", {})

    @property
    def an(self) -> bool:
        return wahr(self.k.opt.get(CONF_BEOBACHTEN, True))

    def neu_beginnen(self) -> None:
        """Nach dem Einschalten: Grundstand neu nehmen (was dann schon länger im Ordner liegt, bleibt liegen)."""
        self.st.clear()

    @callback
    def eigene_datei(self, name: str) -> None:
        """Der Assistent legt gleich selbst eine Datei in den Import-Ordner – sie nicht noch einmal importieren."""
        self.st.setdefault("bekannt", {})[name] = _iso()
        self._eigene[name] = time.monotonic()

    def _eigen_frisch(self, name: str) -> bool:
        """Eigene Kopie, die gerade erst hochgeladen wird (eventuell noch nicht im Ordner zu sehen)."""
        zeit = self._eigene.get(name)
        return zeit is not None and time.monotonic() - zeit < EIGENE_HALTEN_S

    async def pruefen(self, _jetzt: Any = None) -> None:
        """Jede Minute: einen gewechselten Import-Ordner erst umziehen, dann den Import-Ordner ansehen und fällige
        Dateien importieren."""
        if self.k._stopp or self._laeuft:
            return
        wd = self.k._webdav()
        if wd is None:
            return
        self._laeuft = True
        geaendert = False
        try:
            geaendert = await self._umzug_pruefen(wd)
            if self.an and not self.umzug_wartet():
                geaendert = await self._ansehen(wd) or geaendert
        finally:
            self._laeuft = False
        if geaendert:
            self.k._speichern()

    async def _ansehen(self, wd: WebDav) -> bool:
        st = self.st
        fehler_vorher = st.get("fehler") or ""
        geaendert = False
        try:
            geaendert = await self._pruefen(wd)
            st["fehler"] = ""
        except QuellenFehler as err:
            st["fehler"] = str(err)[:300]
        except Exception as err:  # noqa: BLE001 – der nächste Durchgang soll trotzdem laufen
            _LOGGER.exception("peBs Assistent: Import-Ordner ansehen fehlgeschlagen")
            st["fehler"] = f"Unerwarteter Fehler: {type(err).__name__}: {err}"[:300]
        st["geprueft"] = _iso()
        return geaendert or (st.get("fehler") or "") != fehler_vorher

    # ------------------------------------------------------------ Import-Ordner gewechselt: umziehen

    @property
    def imp(self) -> dict[str, Any]:
        """{bisher: zuletzt benutzter Import-Ordner, umzug: letzter Umzug nach einem Wechsel}."""
        return self.k.daten.setdefault("import", {})

    def umzug_wartet(self) -> bool:
        """Der Import-Ordner hat gewechselt, der Umzug ist aber noch nicht durch (Synology Drive nicht erreichbar)."""
        bisher = str(self.imp.get("bisher") or "")
        return bool(bisher) and bisher.rstrip("/") != self.k.import_ordner.rstrip("/")

    async def _umzug_pruefen(self, wd: WebDav) -> bool:
        """Hat der Import-Ordner gewechselt? Dann zieht der Inhalt des bisherigen um. Rückgabe: etwas geändert."""
        d = self.imp
        neu = self.k.import_ordner
        bisher = str(d.get("bisher") or self.st.get("pfad") or "")
        if not bisher or bisher.rstrip("/") == neu.rstrip("/"):
            if d.get("bisher") != neu:
                d["bisher"] = neu
                return True
            return False
        u = d.get("umzug") or {}
        if u.get("status") != "wartet" or u.get("von") != bisher or u.get("nach") != neu:
            u = {"von": bisher, "nach": neu, "status": "wartet", "versuche": 0, "beginn": _iso(), "wege": []}
            d["umzug"] = u
        offen = set(self.st.get("kandidaten") or {}) if self.st.get("pfad") == bisher else set()
        wege: list[tuple[str, str]] = [(w["von"], w["nach"]) for w in u.get("wege") or []]  # aus früheren Versuchen
        try:
            erg = await self._umziehen(wd, bisher, neu, wege)
        except Exception as err:  # noqa: BLE001 – meist ist Synology Drive gerade nicht erreichbar
            if not isinstance(err, QuellenFehler):
                _LOGGER.exception("peBs Assistent: Umzug des Import-Ordners fehlgeschlagen")
            u["wege"] = [{"von": q, "nach": z} for q, z in wege][-MAX_UMZUG_WEGE:]
            u["versuche"] = int(u.get("versuche") or 0) + 1
            u["fehler"] = (str(err) if isinstance(err, QuellenFehler) else
                           f"Unerwarteter Fehler: {type(err).__name__}: {err}")[:300]
            u["zeit"] = _iso()
            if u["versuche"] < MAX_UMZUG_VERSUCHE:
                return True
            erg = {"status": "fehler", "hinweis": "Umzug aufgegeben – bitte den Rest selbst verschieben.",
                   "verschoben": len(wege), "geloescht": False, "rest": []}
        basis = bisher.rstrip("/")
        self._nach_umzug = {z.rsplit("/", 1)[-1] for q, z in wege
                            if q.rsplit("/", 1)[0] == basis and q.rsplit("/", 1)[-1] in offen}
        d["umzug"] = {"von": bisher, "nach": neu, "beginn": u.get("beginn") or _iso(), "zeit": _iso(),
                      "versuche": int(u.get("versuche") or 0), "fehler": "", "hinweis": "", **erg,
                      "wege": [{"von": q, "nach": z} for q, z in wege][-MAX_UMZUG_WEGE:]}
        d["bisher"] = neu
        _LOGGER.info("peBs Assistent: Import-Ordner gewechselt – %s Einträge umgezogen, bisheriger Ordner %s",
                     len(wege), "gelöscht" if erg.get("geloescht") else "geblieben")
        return True

    async def _umziehen(self, wd: WebDav, bisher: str, neu: str, wege: list[tuple[str, str]]) -> dict[str, Any]:
        """Inhalt des bisherigen Import-Ordners in den neuen verschieben, Pfade der Dokumente anpassen und den
        bisherigen Ordner löschen, wenn danach nichts mehr darin liegt. ``wege`` sammelt (alt, neu) – auch über
        abgebrochene Versuche hinweg."""
        basis = bisher.rstrip("/")
        if logik.ist_unter(neu, bisher):
            return {"status": "uebersprungen", "verschoben": 0, "geloescht": False, "rest": [],
                    "hinweis": "Der neue Import-Ordner liegt im bisherigen – dort bleibt alles liegen."}
        if logik.ist_unter(self.k.ablage_wurzel, bisher) or basis.count("/") < 2:
            return {"status": "uebersprungen", "verschoben": 0, "geloescht": False, "rest": [],
                    "hinweis": "Der bisherige Import-Ordner ist die Ablage selbst oder liegt darüber – dort bleibt "
                               "alles liegen."}
        eintraege = await wd.eintraege(bisher, "1")
        if eintraege is None:  # schon weg (oder nie angelegt) – Pfade früherer Versuche sind schon angepasst
            return {"status": "fertig", "verschoben": len(wege), "geloescht": False, "rest": [], "dokumente": 0,
                    "hinweis": "" if wege else "Den bisherigen Import-Ordner gibt es nicht mehr."}
        inhalt = [e for e in eintraege if e["pfad"].rstrip("/") != basis and not logik.muell(e["name"])]
        if len(inhalt) > MAX_UMZUG:
            return {"status": "uebersprungen", "verschoben": 0, "geloescht": False, "rest": [],
                    "hinweis": f"Im bisherigen Import-Ordner liegen mehr als {MAX_UMZUG} Einträge – bitte selbst "
                               "verschieben."}
        fehler: list[str] = []
        rest: list[str] = []
        geloescht = False
        vorher = len(wege)  # Pfade aus abgebrochenen Versuchen sind schon angepasst
        dokumente = 0
        try:
            async with self.k._sem:
                await wd.ordner_anlegen(neu)
                await self._alle_verschieben(wd, inhalt, neu, wege, fehler, 0)
                rest = [e["name"] for e in await wd.eintraege(bisher, "1") or []
                        if e["pfad"].rstrip("/") != basis and not logik.muell(e["name"])]
                if not rest:
                    try:
                        await wd.loeschen(bisher, ordner=True)
                        geloescht = True
                    except QuellenFehler as err:
                        fehler.append(f"Bisherigen Ordner löschen: {err}")
        finally:  # auch nach einem Abbruch: was verschoben ist, steht bei den Dokumenten richtig
            dokumente = self._pfade_umschreiben(wege[vorher:])
        return {"status": "teilweise" if fehler or rest else "fertig", "verschoben": len(wege),
                "dokumente": dokumente, "geloescht": geloescht, "rest": rest[:20], "fehler": "; ".join(fehler)[:300]}

    async def _alle_verschieben(self, wd: WebDav, eintraege: list[dict[str, Any]], ziel_ordner: str,
                                wege: list[tuple[str, str]], fehler: list[str], tiefe: int) -> None:
        """Einträge in den Zielordner verschieben; nichts wird überschrieben. Gibt es einen gleichnamigen Ordner schon,
        kommt der Inhalt hinein (bis zur dritten Ebene)."""
        ziel_basis = ziel_ordner.rstrip("/")
        da = {e["name"]: bool(e["ordner"]) for e in await wd.eintraege(ziel_basis, "1") or []
              if e["pfad"].rstrip("/") != ziel_basis}
        for e in sorted(eintraege, key=lambda x: logik.natuerlich(x["name"])):
            name, quelle = e["name"], e["pfad"].rstrip("/")
            gleich = next((n for n in da if n.lower() == name.lower()), None)
            if e["ordner"] and gleich is not None and da[gleich] and tiefe < 3:  # z. B. „_Originale“ in beiden
                unter = [x for x in await wd.eintraege(quelle, "1") or []
                         if x["pfad"].rstrip("/") != quelle and not logik.muell(x["name"])]
                await self._alle_verschieben(wd, unter, f"{ziel_basis}/{gleich}", wege, fehler, tiefe + 1)
                if not [x for x in await wd.eintraege(quelle, "1") or []
                        if x["pfad"].rstrip("/") != quelle and not logik.muell(x["name"])]:
                    with contextlib.suppress(QuellenFehler):
                        await wd.loeschen(quelle, ordner=True)
                continue
            for _versuch in range(3):
                frei = logik.frei_name(name, set(da))
                ziel = f"{ziel_basis}/{frei}"
                try:
                    await wd.verschieben(quelle, ziel, ordner=bool(e["ordner"]))
                except ZielExistiert:
                    da[frei] = False
                    continue
                except QuellenFehler as err:
                    await wd.existiert(quelle)  # Synology Drive gar nicht erreichbar? Dann abbrechen, später weiter
                    fehler.append(f"„{name}“: {err}"[:200])
                    break
                da[frei] = bool(e["ordner"])
                wege.append((quelle, ziel))
                break

    def _pfade_umschreiben(self, wege: list[tuple[str, str]]) -> int:
        """Pfade der Dokumente (Datei in Drive, Herkunft vor dem Einsortieren) an verschobene Einträge anpassen.
        Rückgabe: Zahl der angepassten Dokumente."""
        if not wege:
            return 0
        anzahl = 0
        for dok in self.k.daten["dokumente"].values():
            ablage = dok.get("ablage") if isinstance(dok.get("ablage"), dict) else {}
            for halter, schluessel in ((dok, "drive_pfad"), (ablage, "von")):
                pfad = str(halter.get(schluessel) or "")
                if not pfad:
                    continue
                for quelle, ziel in wege:
                    if logik.ist_unter(pfad, quelle):
                        halter[schluessel] = ziel + pfad[len(quelle.rstrip("/")):]
                        anzahl += schluessel == "drive_pfad"
                        break
        return anzahl

    async def _pruefen(self, wd: WebDav) -> bool:
        st = self.st
        ordner = self.k.import_ordner
        jetzt = dt_util.now()
        if st.get("pfad") != ordner:  # anderer Import-Ordner: alles neu
            st.clear()
            st.update(pfad=ordner, bekannt={}, kandidaten={}, importiert=[], uebersprungen=[])
        bekannt: dict[str, str] = st.setdefault("bekannt", {})
        kand: dict[str, dict[str, Any]] = st.setdefault("kandidaten", {})
        eintraege = await wd.eintraege(ordner, "1")
        if eintraege is None:  # den Ordner gibt es (noch) nicht – er wird beim ersten Hochladen angelegt
            if not st.get("grundstand"):
                st["grundstand"] = _iso(jetzt)
                return True
            return False
        basis = ordner.rstrip("/")
        liste = [e for e in eintraege if e["pfad"].rstrip("/") != basis and not logik.ignorieren(e["name"], e["ordner"])]
        namen = {e["name"] for e in liste}
        geaendert = False

        if not st.get("grundstand"):  # erstes Ansehen: was schon da ist, bleibt liegen
            frisch, self._nach_umzug = self._nach_umzug, set()
            for e in liste:
                if e["name"] not in frisch:  # wartete im bisherigen Import-Ordner noch auf den Import
                    bekannt[e["name"]] = _iso(jetzt)
            st["grundstand"] = _iso(jetzt)
            geaendert = True

        # Verschwundenes vergessen – eigene Kopien, die gerade erst hochgeladen werden, aber noch nicht
        for name in [n for n in bekannt if n not in namen]:
            if not self._eigen_frisch(name):
                bekannt.pop(name, None)
                self._eigene.pop(name, None)
        for name in [n for n in kand if n not in namen]:
            kand.pop(name, None)
            geaendert = True

        neu = False
        for e in liste:
            name = e["name"]
            if name in bekannt:
                continue
            if self._eigen_frisch(name):  # eigene Kopie, z. B. vor dem ersten Ansehen hochgeladen
                bekannt[name] = _iso(jetzt)
                continue
            if e["ordner"]:
                inhalt = await wd.eintraege(e["pfad"], "1") or []
                teile = [x for x in inhalt if not x["ordner"] and x["pfad"].rstrip("/") != e["pfad"].rstrip("/")
                         and not logik.ignorieren(x["name"])]
                marke = "|".join(f"{x['name']}:{x['groesse']}:{x.get('geaendert')}"
                                 for x in sorted(teile, key=lambda x: x["name"]))
                groesse = sum(int(x["groesse"] or 0) for x in teile)
                leer = not teile or any(not x["groesse"] for x in teile)
                anzahl = len(teile)
            else:
                marke = f"{e['groesse']}:{e.get('geaendert')}:{e.get('etag')}"
                groesse, leer, anzahl = int(e["groesse"] or 0), not e["groesse"], 1
            alt = kand.get(name) or {}
            if alt.get("marke") != marke:
                kand[name] = {"marke": marke, "seit": alt.get("seit") or _iso(jetzt), "ordner": bool(e["ordner"]),
                              "groesse": groesse, "anzahl": anzahl, "leer": leer,
                              "versuche": int(alt.get("versuche") or 0)}
                neu = True
        if neu:
            st["aenderung"] = _iso(jetzt)
            geaendert = True

        letzte = _zeit(st.get("aenderung"))
        if kand and (letzte is None or (jetzt - letzte).total_seconds() >= RUHE_S):
            await self._importieren(wd, ordner, jetzt)
            geaendert = True
        elif not kand and (st.get("duplikate") or {}).get("stand") != DUPLIKATE_V:
            await self._duplikate_durchsehen(wd, ordner, liste)
            geaendert = True
        return geaendert

    def _liste(self, art: str, eintrag: dict[str, Any]) -> None:
        self.st[art] = ([*(self.st.get(art) or []), eintrag])[-MAX_LISTE:]

    def _ueberspringen(self, name: str, grund: str) -> None:
        self.st.setdefault("kandidaten", {}).pop(name, None)
        self.st.setdefault("bekannt", {})[name] = _iso()
        self._liste("uebersprungen", {"name": name, "grund": txt(grund, 200), "zeit": _iso()})
        _LOGGER.info("peBs Assistent: „%s“ im Import-Ordner übersprungen: %s", name, grund)

    async def _importieren(self, wd: WebDav, ordner: str, jetzt: datetime) -> None:
        """Alle wartenden Einträge importieren (die Ruhezeit ist vorbei)."""
        st = self.st
        kand = st["kandidaten"]
        for name, k in sorted(list(kand.items()), key=lambda kv: str(kv[1].get("seit") or "")):
            if self.k._stopp:
                return
            pfad = f"{ordner.rstrip('/')}/{name}"
            if k.get("leer"):  # noch nicht fertig übertragen (leer) – eine Weile abwarten
                seit = _zeit(k.get("seit"))
                if seit and (jetzt - seit).total_seconds() > LEER_WARTEN_S:
                    self._ueberspringen(name, "leer – die Übertragung ist wohl nicht fertig geworden")
                continue
            try:
                erg = await (self._unterordner(wd, ordner, name, pfad) if k.get("ordner") else
                             self._datei(wd, name, pfad, k))
            except QuellenFehler as err:
                k["versuche"] = int(k.get("versuche") or 0) + 1
                k["fehler"] = str(err)[:200]
                if k["versuche"] >= MAX_DRIVE_VERSUCHE_IMPORT:
                    self._ueberspringen(name, str(err))
                continue
            if erg.get("uebersprungen"):
                self._ueberspringen(name, erg["uebersprungen"])
                continue
            kand.pop(name, None)
            st.setdefault("bekannt", {})[name] = _iso()
            self._liste("importiert", {"name": name, "zeit": _iso(), "dokumente": erg.get("ids") or [],
                                       "hinweis": erg.get("hinweis") or ""})

    def _schon_da(self, inhalt: bytes) -> bool:
        """Gleicher Inhalt schon in der Liste (eigene Prüfsumme oder die an Paperless gesendete)?"""
        return bool(self._gleiche(inhalt))

    def _gleiche(self, inhalt: bytes) -> list[dict[str, Any]]:
        """Dokumente der Liste mit genau diesem Inhalt."""
        sha = hashlib.sha256(inhalt).hexdigest()
        treffer = []
        for d in self.k.daten["dokumente"].values():
            if d.get("sha256") == sha or ((d.get("schritte") or {}).get("paperless") or {}).get("sha256") == sha or \
                    (d.get("textebene") or {}).get("sha256") == sha or \
                    (d.get("pdf_schutz") or {}).get("sha256_vorher") == sha:  # 1.49: mit Text, 1.55: mit Passwort
                treffer.append(d)
        return treffer

    def _gehoert_dokument(self, pfad: str) -> bool:
        """Ist das die Datei, auf die ein Dokument der Liste zeigt? Dann bleibt sie, wo sie ist."""
        ziel = unicodedata.normalize("NFC", pfad)
        return any(unicodedata.normalize("NFC", str(d.get("drive_pfad") or "")) == ziel
                   for d in self.k.daten["dokumente"].values())

    async def _duplikat_weg(self, wd: WebDav, name: str, pfad: str, gleiche: list[dict[str, Any]], *,
                            loeschen: bool = False) -> bool:
        """Schon importierte Datei nach „_Duplikate“ verschieben (nie löschen). Nur, wenn ein Dokument mit diesem Inhalt
        in Paperless oder an anderer Stelle in Drive liegt und die Datei selbst zu keinem Dokument gehört. Mit
        ``loeschen`` (ab 1.87.0, Aufrufer hat sie in Paperless nachgesehen) wird sie gelöscht."""
        if not any(d.get("paperless_id") or d.get("drive_pfad") for d in gleiche):
            return False
        ziel_ordner = f"{self.k.import_ordner.rstrip('/')}/{DUPLIKATE}"
        async with self.k._sem:
            if self._gehoert_dokument(pfad) or self._eigen_frisch(name):
                return False
            if loeschen:
                await wd.loeschen(pfad)
                return True
            await wd.ordner_anlegen(ziel_ordner)
            frei = logik.frei_name(name, await wd.namen(ziel_ordner))
            if self._gehoert_dokument(pfad):  # inzwischen zugeordnet, z. B. „Zurück in den Import-Ordner“
                return False
            await wd.verschieben(pfad, f"{ziel_ordner}/{frei}")
        return True

    async def _in_paperless(self, gleiche: list[dict[str, Any]]) -> int | None:
        """Kennung des Dokuments mit diesem Inhalt, das jetzt wirklich in Paperless liegt (ab 1.87.0)."""
        pl = self.k._paperless()
        for d in gleiche:
            if pl is not None and d.get("paperless_id") and await pl.gibt_es(int(d["paperless_id"])):
                return int(d["paperless_id"])
        return None

    async def _duplikate_durchsehen(self, wd: WebDav, ordner: str, liste: list[dict[str, Any]]) -> None:
        """Einmal nach dem Update (und in einem neuen Import-Ordner): Dateien, die im Import-Ordner liegen und zu keinem
        Dokument gehören, nach ihrem Inhalt prüfen. Schon importierte wandern nach „_Duplikate“, die übrigen bleiben und
        stehen in der Karte (``rest``)."""
        vorher = self.st.get("duplikate") or {}
        verschoben = int(vorher.get("verschoben") or 0) if vorher.get("versuche") else 0
        fehler = 0
        rest: list[dict[str, str]] = []
        for e in liste:
            if self.k._stopp:
                return  # beim nächsten Start noch einmal – Verschobenes liegt dann nicht mehr hier
            name, pfad = e["name"], f"{ordner.rstrip('/')}/{e['name']}"
            if e["ordner"] or self._gehoert_dokument(pfad) or self._eigen_frisch(name):
                continue
            grund = "Inhalt noch nicht importiert"
            try:
                if int(e.get("groesse") or 0) > MAX_DRIVE_BYTES:
                    grund = f"größer als {MAX_DRIVE_BYTES // (1024 * 1024)} MB – nicht geprüft"
                else:
                    inhalt = await wd.laden(pfad, MAX_DRIVE_BYTES)
                    gleiche = self._gleiche(inhalt) if inhalt else []
                    if gleiche and await self._duplikat_weg(wd, name, pfad, gleiche):
                        verschoben += 1
                        continue
                    if gleiche:
                        grund = "gleicher Inhalt wie ein Dokument, das noch nicht fertig importiert ist"
            except QuellenFehler as err:
                fehler += 1
                grund = f"nicht geprüft: {err}"
            rest.append({"name": name, "grund": txt(grund, 200)})
        versuche = int(vorher.get("versuche") or 0) + 1 if fehler else 0
        fertig = not fehler or versuche >= MAX_DRIVE_VERSUCHE_IMPORT  # sonst in einer Minute noch einmal
        self.st["duplikate"] = {"stand": DUPLIKATE_V if fertig else 0, "versuche": 0 if fertig else versuche,
                                "zeit": _iso(), "verschoben": verschoben, "rest": rest[:100],
                                "rest_anzahl": len(rest)}
        _LOGGER.info("peBs Assistent: Import-Ordner durchgesehen – %s schon importierte Dateien nach „%s“, %s bleiben",
                     verschoben, DUPLIKATE, len(rest))

    @callback
    def doch_importieren(self, namen: Any) -> dict[str, Any]:
        """Dateien, die im Import-Ordner liegen geblieben sind (galten beim ersten Ansehen als bekannt), doch importieren:
        Sie gelten wieder als neu und kommen nach der üblichen Ruhezeit dran."""
        liste = [namen] if isinstance(namen, str) else list(namen or [])
        bekannt = self.st.setdefault("bekannt", {})
        basis = self.k.import_ordner.rstrip("/")
        genommen: list[str] = []
        fehler: list[dict[str, str]] = []
        for n in (txt(x, 300) for x in liste[:100]):
            if n not in bekannt:
                fehler.append({"name": n, "fehler": "liegt nicht (mehr) im Import-Ordner oder wartet schon"})
            elif self._gehoert_dokument(f"{basis}/{n}"):
                fehler.append({"name": n, "fehler": "gehört schon zu einem Dokument in der Liste"})
            else:
                bekannt.pop(n)
                self._eigene.pop(n, None)
                genommen.append(n)
        if genommen:
            self.k._speichern()
        return {"ok": bool(genommen), "namen": genommen, "fehler": fehler, "ruhe_min": RUHE_S // 60}

    def _duplikate_status(self) -> dict[str, Any] | None:
        """Stand der Durchsicht für die Karte – ohne Dateien, die inzwischen weg, neu oder importiert sind."""
        d = self.st.get("duplikate")
        if not d:
            return None
        bekannt, basis = self.st.get("bekannt") or {}, self.k.import_ordner.rstrip("/")
        rest = [r for r in d.get("rest") or []
                if r["name"] in bekannt and not self._gehoert_dokument(f"{basis}/{r['name']}")]
        return {**d, "rest": rest, "rest_anzahl": len(rest)}

    async def _datei(self, wd: WebDav, name: str, pfad: str, k: dict[str, Any]) -> dict[str, Any]:
        if logik.endung(name) not in ERLAUBTE_ENDUNGEN:
            return {"uebersprungen": f"Dateityp „{logik.endung(name) or 'ohne Endung'}“ wird nicht unterstützt"}
        if int(k.get("groesse") or 0) > MAX_DRIVE_BYTES:
            return {"uebersprungen": f"größer als {MAX_DRIVE_BYTES // (1024 * 1024)} MB"}
        inhalt = await wd.laden(pfad, MAX_DRIVE_BYTES)
        if not inhalt:
            return {"uebersprungen": "die Datei ist leer"}
        if gleiche := self._gleiche(inhalt):
            grund = "schon importiert (gleicher Inhalt)"
            try:
                original = await self._in_paperless(gleiche)
                if original and await self._duplikat_weg(wd, name, pfad, gleiche, loeschen=True):
                    self.k.dubletten.melden(name=name, von=DRIVE_VON, original=original, orte=["Synology Drive"])
                    return {"uebersprungen": f"Dublette (gleicher Inhalt wie Paperless #{original}) – gelöscht"}
                if await self._duplikat_weg(wd, name, pfad, gleiche):
                    grund += f" – liegt jetzt in „{DUPLIKATE}“"
            except QuellenFehler as err:
                grund += f" – bleibt liegen: {err}"
            return {"uebersprungen": grund}
        dok = await self.k._anlegen(inhalt, logik.dateiname_sauber(name), "", DRIVE_VON, quelle="drive",
                                    drive_pfad=pfad)
        return {"ids": [dok["id"]]}

    async def _unterordner(self, wd: WebDav, ordner: str, name: str, pfad: str) -> dict[str, Any]:
        """Ein Unterordner ist ein Dokument: Fotos und PDFs → ein PDF, andere Dateien einzeln; danach die Originale
        nach „_Originale“. Erst wird alles geladen, dann angelegt – ein Fehler beim Laden legt nichts doppelt an."""
        inhalt = await wd.eintraege(pfad, "1") or []
        dateien = sorted([x for x in inhalt if not x["ordner"] and x["pfad"].rstrip("/") != pfad.rstrip("/")
                          and not logik.ignorieren(x["name"])], key=lambda x: logik.natuerlich(x["name"]))
        seiten = [x for x in dateien if logik.ist_bild(x["name"]) or logik.endung(x["name"]) == ".pdf"]
        andere = [x for x in dateien if x not in seiten and logik.endung(x["name"]) in ERLAUBTE_ENDUNGEN]
        if not seiten and not andere:
            return {"uebersprungen": "keine Fotos, PDFs oder Office-Dateien im Unterordner"}
        if len(seiten) > MAX_STAPEL_TEILE:
            return {"uebersprungen": f"mehr als {MAX_STAPEL_TEILE} Seiten"}
        if sum(int(x["groesse"] or 0) for x in seiten + andere) > MAX_DRIVE_BYTES:
            return {"uebersprungen": f"zusammen größer als {MAX_DRIVE_BYTES // (1024 * 1024)} MB"}
        geladen_seiten = [(x["name"], await wd.laden(x["pfad"], MAX_DRIVE_BYTES)) for x in seiten]
        geladen_andere = [(x["name"], await wd.laden(x["pfad"], MAX_DRIVE_BYTES)) for x in andere]
        pdf = b""
        if geladen_seiten:
            try:
                pdf = await self.hass.async_add_executor_job(zusammenfuegen, geladen_seiten, self.k.schutz.paare())
            except ZusammenfuegenFehler as err:
                return {"uebersprungen": str(err)}
        ids: list[str] = []
        if pdf and not self._schon_da(pdf):
            dok = await self.k._anlegen(pdf, logik.dateiname_sauber(name, ".pdf"), logik.txt(name, 120), DRIVE_VON,
                                        seiten_hochgeladen=len(geladen_seiten), quelle="drive-ordner")
            ids.append(dok["id"])
        for datei, daten in geladen_andere:
            if daten and not self._schon_da(daten):
                dok = await self.k._anlegen(daten, logik.dateiname_sauber(datei), "", DRIVE_VON, quelle="drive-ordner")
                ids.append(dok["id"])
        hinweis = ""
        try:  # die Originale aus dem Import-Ordner nehmen (nicht löschen)
            ziel_ordner = f"{ordner.rstrip('/')}/{ORIGINALE}"
            async with self.k._sem:
                await wd.ordner_anlegen(ziel_ordner)
                ziel_name = logik.frei_name(name, await wd.namen(ziel_ordner))
                await wd.verschieben(pfad, f"{ziel_ordner}/{ziel_name}", ordner=True)
        except QuellenFehler as err:
            hinweis = f"Die Originale bleiben im Import-Ordner: {err}"[:200]
        if not ids and not hinweis:
            hinweis = "schon importiert (gleicher Inhalt) – die Originale liegen in „_Originale“"
        return {"ids": ids, "hinweis": hinweis}

    def status(self) -> dict[str, Any]:
        """Stand für die Karte (Einstellungen)."""
        st = self.st
        kand = st.get("kandidaten") or {}
        letzte = _zeit(st.get("aenderung"))
        return {
            "an": self.an,
            "ordner": self.k.import_ordner,
            "geprueft": st.get("geprueft") or "",
            "fehler": st.get("fehler") or "",
            "ruhe_min": RUHE_S // 60,
            "wartend": [{"name": n, "ordner": bool(k.get("ordner")), "anzahl": k.get("anzahl") or 0,
                         "seit": k.get("seit") or "", "fehler": k.get("fehler") or "", "leer": bool(k.get("leer"))}
                        for n, k in sorted(kand.items(), key=lambda kv: str(kv[1].get("seit") or ""))][:20],
            "import_um": _iso(letzte + timedelta(seconds=RUHE_S)) if kand and letzte else "",
            "importiert": list(reversed(st.get("importiert") or []))[:5],
            "uebersprungen": list(reversed(st.get("uebersprungen") or []))[:5],
            "duplikate": self._duplikate_status(),
            "umzug": {k: v for k, v in (self.imp.get("umzug") or {}).items() if k != "wege"} or None,
            "umzug_wartet": self.umzug_wartet(),
        }

    # ------------------------------------------------------------ Weitergabe: Hilfen

    def da(self, ziel: str) -> bool:
        info = ZIELE[ziel]
        return self.hass.services.has_service(info["domain"], info["dienst"])

    def ziele_fuer_auswertung(self) -> dict[str, str]:
        """Für die Claude-Aufgabe: eingerichtete Ziele mit Beschreibung, wofür sie da sind."""
        return {z: ZIELE[z]["was"] for z in ZIELE_AUSWERTUNG if self.da(z)}

    def ziele_status(self) -> list[dict[str, Any]]:
        """Für die Karte: alle Ziele, ob eingerichtet und wo ihre Karte steht."""
        self.orte_auffrischen()
        return [{"ziel": z, "name": i["name"], "kurz": i["kurz"], "was": i["was"], "da": self.da(z),
                 "domain": i["domain"], "ort": self.orte.get(z)} for z, i in ZIELE.items()]

    @staticmethod
    def weitergabe(dok: dict[str, Any], ziel: str) -> dict[str, Any] | None:
        return next((w for w in dok.get("weitergaben") or [] if w.get("ziel") == ziel), None)

    def _setzen(self, dok: dict[str, Any], ziel: str, status: str, text: str) -> None:
        liste = dok.setdefault("weitergaben", [])
        eintrag = self.weitergabe(dok, ziel)
        if eintrag is None:
            eintrag = {"ziel": ziel}
            liste.append(eintrag)
        eintrag.update(status=status, text=txt(text, 300), zeit=_iso(), name=ZIELE[ziel]["name"],
                       kurz=ZIELE[ziel]["kurz"])

    def _versuch(self, dok: dict[str, Any], ziel: str) -> int:
        """Versuche je Dokument und Ziel (nur im Speicher – nach einem Neustart beginnt es von vorn)."""
        schluessel = (str(dok.get("id")), ziel)
        self._versuche[schluessel] = self._versuche.get(schluessel, 0) + 1
        return self._versuche[schluessel]

    async def _dienst(self, ziel: str, dienst: str, daten: dict[str, Any], *, antwort: bool,
                      zeit: float) -> dict[str, Any]:
        info = ZIELE[ziel]
        try:
            async with asyncio.timeout(zeit):
                erg = await self.hass.services.async_call(info["domain"], dienst, daten, blocking=True,
                                                          return_response=antwort)
        except TimeoutError as err:
            raise WeitergabeFehler(f"{info['name']} antwortet nicht innerhalb von {int(zeit // 60) or 1} Minuten.") \
                from err
        except Exception as err:  # noqa: BLE001 – Fehler der anderen Integration gehören in die Karte
            raise WeitergabeFehler(f"{info['name']}: {txt(err, 200) or type(err).__name__}") from err
        return erg if isinstance(erg, dict) else {}

    def _aufgabe_dazu(self, dok: dict[str, Any], text: str) -> None:
        aufgaben = dok.setdefault("aufgaben", [])
        if any(a.get("system") == "fahrtenbuch" or a.get("text") == text for a in aufgaben):
            return
        aufgaben.append({"id": logik.neue_id("a"), "text": text, "bis": None, "stufe": "sollte", "erledigt": None,
                         "geloescht": False, "system": "fahrtenbuch", "erstellt": _iso()})
        self.k._tags_abgleichen_planen(dok["id"])

    def _aufgabe_weg(self, dok: dict[str, Any]) -> None:
        vorher = len(dok.get("aufgaben") or [])
        dok["aufgaben"] = [a for a in dok.get("aufgaben") or [] if a.get("system") != "fahrtenbuch" or a.get("erledigt")]
        if len(dok["aufgaben"]) != vorher:
            self.k._tags_abgleichen_planen(dok["id"])

    # ------------------------------------------------------------ „Weiterleiten an …?“ (ab 1.85.0)

    def _weiterleiten_fragen(self, dok: dict[str, Any], ziele: list[str]) -> None:
        """Je unsicherem Ziel eine Aufgabe „Weiterleiten an …?“ (system „weiterleiten“) – sie zählt und steht unter „Zu
        tun“ wie jede andere. Offene zu Zielen, die nicht mehr in Frage kommen, fallen weg."""
        aufgaben = dok.get("aufgaben") or []
        neu = [a for a in aufgaben if a.get("system") != "weiterleiten" or a.get("erledigt") or a.get("ziel") in ziele]
        da = {a.get("ziel") for a in neu if a.get("system") == "weiterleiten"}
        for z in ziele:
            if z not in da:
                neu.append({"id": logik.neue_id("a"), "text": f"Weiterleiten an {ZIELE[z]['name']}?", "bis": None,
                            "stufe": "sollte", "erledigt": None, "geloescht": False, "system": "weiterleiten", "ziel": z,
                            "erstellt": _iso()})
        if neu != aufgaben:
            dok["aufgaben"] = neu
            self.k._tags_abgleichen_planen(dok["id"])

    def weiterleiten_beantwortet(self, dok: dict[str, Any], aufgabe: dict[str, Any]) -> None:
        """Die Aufgabe „Weiterleiten an …?“ wurde abgeschlossen: erledigt = ja (jetzt übergeben), ohne Tun = nein; wieder
        geöffnet = noch offen (schon Übergebenes bleibt, wo es ist)."""
        z = aufgabe.get("ziel")
        if z not in ZIELE_AUSWERTUNG:
            return
        antworten = dok.setdefault("ziele_antwort", {})
        if not aufgabe.get("erledigt"):
            antworten.pop(z, None)
        elif logik.aufgabe_gemacht(aufgabe):
            if antworten.get(z) != "ja":
                self._weiterleiten_jetzt(dok, z)
        else:
            antworten[z] = "nein"

    def _weiterleiten_jetzt(self, dok: dict[str, Any], ziel: str) -> None:
        dok.setdefault("ziele_antwort", {})[ziel] = "ja"
        dok["ziele"] = list(dict.fromkeys([*(dok.get("ziele") or []), ziel]))
        self._setzen(dok, ziel, "geplant", f"Von dir gewählt – wird an {ZIELE[ziel]['name']} übergeben …")
        self._planen(ziel, dok["id"])

    def weiterleiten(self, daten: dict[str, Any]) -> dict[str, Any]:
        """Dienst ``weiterleiten`` (id, ziel): ein Dokument von Hand an eine Integration geben."""
        dok, ziel = self.k._dok(daten.get("id")), str(daten.get("ziel") or "")
        if dok is None or dok.get("frage"):
            return {"ok": False, "fehler": "Unbekanntes Dokument (Kennung d…)."}
        if ziel not in ZIELE_AUSWERTUNG or not self.da(ziel):
            return {"ok": False, "fehler": "Unbekanntes oder nicht eingerichtetes Ziel."}
        if not dok.get("paperless_id"):
            return {"ok": False, "fehler": "Das Dokument ist noch nicht in Paperless – bitte kurz warten."}
        frage = next((a for a in dok.get("aufgaben") or [] if a.get("system") == "weiterleiten" and a.get("ziel") == ziel
                      and not a.get("erledigt") and not a.get("geloescht")), None)
        if frage is not None:
            r = self.k.aufgabe_aendern({"id": dok["id"], "aufgabe": frage["id"], "status": "erledigt"})
            if not r.get("ok"):
                return r
        else:
            self._weiterleiten_jetzt(dok, ziel)
            self.k._speichern(dok)
        return {"ok": True, "text": f"Wird an {ZIELE[ziel]['name']} übergeben …"}

    def nicht_weiterleiten(self, dok: dict[str, Any], ziel: str) -> None:
        """Ab 1.88.0: „Gehört nicht dorthin“ – gilt auch nach dem neuen Auswerten, bis er es wieder dorthin gibt."""
        dok.setdefault("ziele_antwort", {})[ziel] = "nein"
        dok["ziele"] = [z for z in dok.get("ziele") or [] if z != ziel]
        dok["weitergaben"] = [w for w in dok.get("weitergaben") or [] if w.get("ziel") != ziel]
        self._offen.get(ziel, set()).discard(dok["id"])
        if ziel == ZIEL_FAHRTENBUCH:
            self._aufgabe_weg(dok)

    @callback
    def _planen(self, ziel: str, dok_id: str, pause: float = WEITERGABE_PAUSE_S) -> None:
        """Kurz sammeln, dann die Integration einmal für alle gesammelten Dokumente anstoßen."""
        self._offen.setdefault(ziel, set()).add(dok_id)
        if ziel not in self._timer and not self.k._stopp:
            self._timer[ziel] = async_call_later(self.hass, pause, partial(self._ausloesen, ziel))

    async def _ausloesen(self, ziel: str, _jetzt: Any = None) -> None:
        self._timer.pop(ziel, None)
        ids = self._offen.pop(ziel, set())
        doks = [d for d in (self.k._dok(i) for i in sorted(ids)) if d is not None]
        if not doks or self.k._stopp:
            return
        try:
            if ziel == ZIEL_FAHRTENBUCH:
                await self._fahrtenbuch(doks)
            else:
                await self._anstossen(ziel, doks)
        except Exception:  # noqa: BLE001
            _LOGGER.exception("peBs Assistent: Weitergabe an %s fehlgeschlagen", ziel)
        self.k._speichern()

    # ------------------------------------------------------------ Weitergabe: Finanzguru-Export → Kontoauszüge

    async def _ka_ordner(self) -> str:
        """Ordner, in dem peBs Kontoauszüge die Exporte sucht (sucht ihn notfalls erst)."""
        for versuch in range(2):
            antwort = await self._dienst(ZIEL_KONTOAUSZUEGE, "daten", {"teile": ["ablage"]}, antwort=True, zeit=60)
            ordner = [str(o).strip() for o in ((antwort.get("ablage") or {}).get("ordner") or []) if str(o).strip()]
            if ordner:
                return ordner[0]
            if versuch == 0:
                await self._dienst(ZIEL_KONTOAUSZUEGE, "aktualisieren", {}, antwort=True, zeit=300)
        return ""

    async def kontoauszuege(self, dok: dict[str, Any]) -> None:
        """Finanzguru-Export an peBs Kontoauszüge: in deren Ordner legen und dort importieren lassen."""
        s = dok.setdefault("schritte", {}).setdefault("kontoauszuege", {})
        if s.get("ok"):
            return
        s["versucht"] = _iso()
        info = ZIELE[ZIEL_KONTOAUSZUEGE]
        if not self.da(ZIEL_KONTOAUSZUEGE):
            s["versuche"] = int(s.get("versuche") or 0) + 1
            text = "peBs Kontoauszüge ist nicht eingerichtet – der Export wurde nicht übernommen."
            self._setzen(dok, ZIEL_KONTOAUSZUEGE, "fehler", text)
            dok.update(status="fehler", fehler=f"Finanzguru-Export erkannt, aber {text}")
            return
        wd = self.k._webdav()
        if wd is None:
            s["versuche"] = int(s.get("versuche") or 0) + 1
            text = "WebDAV ist nicht eingerichtet – der Export lässt sich nicht in den Ordner von peBs Kontoauszüge legen."
            self._setzen(dok, ZIEL_KONTOAUSZUEGE, "fehler", text)
            dok.update(status="fehler", fehler=text)
            return
        self._setzen(dok, ZIEL_KONTOAUSZUEGE, "laeuft", f"Finanzguru-Export erkannt – wird an {info['name']} übergeben …")
        self.k._speichern()
        try:
            if not s.get("datei"):
                ordner = await self._ka_ordner()
                if not ordner:
                    raise WeitergabeFehler("peBs Kontoauszüge kennt noch keinen Ordner für die Finanzguru-Exporte – "
                                           "dort in den Optionen einen Ordner eintragen.")
                name = logik.finanzguru_dateiname(dok["name"], dt_util.now().date())
                async with self.k._sem:
                    await wd.ordner_anlegen(ordner)
                    name = logik.frei_name(name, await wd.namen(ordner))
                    ziel = f"{ordner.rstrip('/')}/{name}"
                    quelle = dok.get("drive_pfad") if dok.get("quelle") == "drive" else ""
                    if quelle:  # direkt in den Import-Ordner gelegt: dorthin verschieben
                        await wd.verschieben(quelle, ziel)
                    else:
                        inhalt = await self.k._lokale_datei(dok)
                        if inhalt is None:
                            raise WeitergabeFehler("Die Datei ist nicht mehr vorhanden – bitte neu hochladen.")
                        await wd.hochladen(ziel, inhalt, logik.mime_von(name))
                s.update(datei=name, ordner=ordner, zeit=_iso())
                dok["drive_pfad"] = ziel
                self.k._speichern()
            antwort = await self._dienst(ZIEL_KONTOAUSZUEGE, "importieren", {"datei": s["datei"], "neu_lesen": False},
                                         antwort=True, zeit=600)
        except (QuellenFehler, WeitergabeFehler) as err:
            s["versuche"] = int(s.get("versuche") or 0) + 1
            self._setzen(dok, ZIEL_KONTOAUSZUEGE, "fehler", str(err))
            dok.update(status="fehler", fehler=f"Finanzguru-Export: {err}"[:300])
            return
        importe = [i for i in antwort.get("importe") or [] if isinstance(i, dict)]
        if not importe:
            s["versuche"] = int(s.get("versuche") or 0) + 1
            meldungen = [txt(m, 200) for m in antwort.get("meldungen") or [] if txt(m, 200)]
            text = "peBs Kontoauszüge hat den Export nicht übernommen" + (
                f": {'; '.join(meldungen)}" if meldungen else " – dort „Jetzt prüfen“ antippen.")
            self._setzen(dok, ZIEL_KONTOAUSZUEGE, "fehler", text)
            dok.update(status="fehler", fehler=text[:300])
            return
        try:
            neu = int(antwort.get("neu") if antwort.get("neu") is not None else
                      sum(int(i.get("neu") or 0) for i in importe))
        except (TypeError, ValueError):
            neu = 0
        bis = max((str(i.get("bis") or "") for i in importe), default="")
        if neu:
            text = (f"Danke! Finanzguru-Export erkannt – {neu} neue {'Buchung' if neu == 1 else 'Buchungen'}"
                    f"{f' bis {logik.datum_de(bis)}' if bis else ''} in peBs Kontoauszüge übernommen.")
        else:
            text = "Danke! Finanzguru-Export erkannt – keine neuen Buchungen, alles war schon in peBs Kontoauszüge."
        s.update(ok=True, fertig=_iso(), neu=neu)
        self._setzen(dok, ZIEL_KONTOAUSZUEGE, "ok", text)
        dok.update(status="weitergegeben", fehler="", warnung="")

    # ------------------------------------------------------------ Weitergabe: Fahrtenbuch, Krankenkasse & Co.

    @callback
    def fahrtenbuch_anbieten(self, dok_id: str) -> None:
        """Nach der Texterkennung: Das Fahrtenbuch erkennt Tankbelege selbst – ihm das Dokument zeigen."""
        if self.da(ZIEL_FAHRTENBUCH):
            self._planen(ZIEL_FAHRTENBUCH, dok_id)

    def _fahrtenbuch_nachsehen(self, dok: dict[str, Any]) -> bool:
        """Steht „Tankbeleg erkannt“ am Dokument, ohne dass Auswertung oder Upload es bestätigen? Dann zeigt der
        Assistent nur, was das Fahrtenbuch damals gesagt hat – im Fahrtenbuch kann es inzwischen verworfen sein."""
        w = self.weitergabe(dok, ZIEL_FAHRTENBUCH)
        return bool(dok.get("paperless_id") and w and w.get("status") == "ok" and not self._tankbeleg_bestaetigt(dok))

    def _fahrtenbuch_offen(self, dok: dict[str, Any]) -> bool:
        """Laut Auswertung bzw. Upload ein Tankbeleg mit offener Aufgabe „Tankung im Fahrtenbuch eintragen“ – bis 1.57.1
        z. B. „nicht gefunden“, weil er nicht in den letzten 3 Tagen nach Paperless kam (Altbestand)."""
        return bool(dok.get("paperless_id") and self._tankbeleg_bestaetigt(dok) and any(
            a.get("system") == "fahrtenbuch" and not a.get("erledigt") and not a.get("geloescht")
            for a in dok.get("aufgaben") or []))

    @callback
    def fahrtenbuch_abgleichen(self, _jetzt: Any = None) -> None:
        """Einmal nach einem Update: alle unbestätigten „Tankbeleg erkannt“ im Fahrtenbuch nachsehen – was dort nicht
        (mehr) ist (z. B. als Lohnabrechnung verworfen), verliert den Hinweis (1.57.1). Bestätigte Tankbelege mit offener
        Aufgabe „Tankung im Fahrtenbuch eintragen“ noch einmal einzeln anbieten (1.57.2)."""
        stand = self.k.daten.setdefault("weitergabe", {})
        if int(stand.get("fahrtenbuch_abgleich") or 0) >= FAHRTENBUCH_ABGLEICH_V or self.k._stopp:
            return
        if not self.da(ZIEL_FAHRTENBUCH):
            return  # Fahrtenbuch (noch) nicht da – beim nächsten Start wieder
        for dok in list(self.k.daten["dokumente"].values()):
            if self._fahrtenbuch_nachsehen(dok) or self._fahrtenbuch_offen(dok):
                self._planen(ZIEL_FAHRTENBUCH, dok["id"])
        stand["fahrtenbuch_abgleich"] = FAHRTENBUCH_ABGLEICH_V
        self.k._speichern()

    @callback
    def sofort_weitergeben(self, dok: dict[str, Any], ziel: str) -> None:
        """Upload aus der Karte einer Integration: ihr das Dokument nach der Texterkennung gleich geben."""
        w = self.weitergabe(dok, ziel)
        if not self.da(ziel) or (w and w.get("status") in ("ok", "laeuft", "geplant")):
            return
        self._setzen(dok, ziel, "geplant", f"Aus der Karte von {ZIELE[ziel]['name']} hochgeladen – wird gleich "
                                           f"übergeben …")
        self._planen(ziel, dok["id"])

    def nach_auswertung(self, dok: dict[str, Any]) -> list[str]:
        """Ziele der Auswertung übernehmen und die Integrationen anstoßen. Rückgabe: angestoßene Ziele."""
        a = dok.get("auswertung") or {}
        ziele = a.get("ziel")
        if ziele is None:  # ältere Anweisung der Aufgabe ohne „ziel“: aus Art und Titel raten
            ziele = logik.ziele_raten(a.get("art"), a.get("titel"), (a.get("paperless") or {}).get("dokumenttyp"))
        hinweis = dok.get("ziel_hinweis")  # aus dieser Karte hochgeladen – schon übergeben, bleibt
        # ab 1.85.0: Unsicheres geht nicht mehr von selbst weiter – „Weiterleiten an …?“ fragt den Nutzer
        ziele, fragen = logik.ziele_aufteilen(
            [z for z in ziele if z in ZIELE_AUSWERTUNG], [z for z in a.get("ziel_unsicher") or [] if z in ZIELE_AUSWERTUNG],
            str(a.get("sicherheit") or ""), dok.get("ziele_antwort"), (ZIEL_FAHRTENBUCH, *((hinweis,) if hinweis else ())))
        dok["ziele"] = ziele
        self._weiterleiten_fragen(dok, [z for z in fragen if self.da(z)])
        behalten = []
        for w in dok.get("weitergaben") or []:
            z = w.get("ziel")
            if z in ziele or z == ZIEL_KONTOAUSZUEGE or z == hinweis or (
                    z == ZIEL_FAHRTENBUCH and w.get("status") in ("ok", "hinweis")):
                behalten.append(w)
        dok["weitergaben"] = behalten
        if ZIEL_FAHRTENBUCH not in ziele:
            self._aufgabe_weg(dok)
            if self._fahrtenbuch_nachsehen(dok) and self.da(ZIEL_FAHRTENBUCH):
                # „Tankbeleg erkannt“, laut Auswertung aber keiner: nachsehen, ob er im Fahrtenbuch noch vorkommt
                self._planen(ZIEL_FAHRTENBUCH, dok["id"])
        geplant = []
        for z in ziele:
            if not self.da(z):
                continue
            w = self.weitergabe(dok, z)
            if z == ZIEL_FAHRTENBUCH and w and w.get("status") in ("ok", "hinweis"):
                continue  # das Fahrtenbuch hat den Beleg schon übernommen
            if z == hinweis and w and w.get("status") in ("ok", "laeuft", "geplant"):
                continue  # schon nach der Texterkennung übergeben
            self._setzen(dok, z, "geplant", f"Wird an {ZIELE[z]['name']} übergeben …")
            self._planen(z, dok["id"])
            geplant.append(z)
        return geplant

    async def _fahrtenbuch(self, doks: list[dict[str, Any]]) -> None:
        mit_id = [d for d in doks if d.get("paperless_id")]
        if not mit_id:
            return
        try:
            antwort = await self._dienst(ZIEL_FAHRTENBUCH, ZIELE[ZIEL_FAHRTENBUCH]["dienst"], {"tage": 3},
                                         antwort=True, zeit=300)
        except WeitergabeFehler as err:
            antwort = {"ok": False, "fehler": str(err)}
        if not antwort.get("ok"):  # z. B. „Das Fahrtenbuch startet noch.“ – später noch einmal
            for d in mit_id:
                bestaetigt = self._tankbeleg_bestaetigt(d)
                if self._versuch(d, ZIEL_FAHRTENBUCH) < MAX_WEITERGABE_VERSUCHE:
                    self._planen(ZIEL_FAHRTENBUCH, d["id"], WEITERGABE_WIEDERHOLEN_S)
                    if bestaetigt:
                        self._setzen(d, ZIEL_FAHRTENBUCH, "geplant", "Fahrtenbuch noch nicht bereit – wird gleich "
                                                                     "erneut versucht.")
                elif bestaetigt:
                    self._setzen(d, ZIEL_FAHRTENBUCH, "fehler", f"Fahrtenbuch: {txt(antwort.get('fehler'), 200)}")
                    self._aufgabe_dazu(d, AUFGABE_FAHRTENBUCH)
            return
        je_id = {str(e.get("id")): e for e in antwort.get("ergebnis") or [] if isinstance(e, dict)}
        for d in mit_id:
            eintrag = je_id.get(str(d["paperless_id"]))
            bestaetigt = self._tankbeleg_bestaetigt(d)
            einzeln = eintrag is None and self._fahrtenbuch_nachsehen(d)
            if einzeln:  # lag nicht in den letzten Tagen: nur dieses Dokument nachsehen (Probelauf, ändert nichts)
                eintrag = await self._fahrtenbuch_einzeln(d)
            elif eintrag is None and bestaetigt:
                # Laut Auswertung bzw. Upload ein Tankbeleg, aber nicht in den letzten 3 Tagen nach Paperless gekommen
                # (z. B. Altbestand): genau dieses Dokument ansehen lassen – das Fahrtenbuch hängt ihn an die passende
                # Tankung oder schlägt eine vor; alte Belege ab Fahrtenbuch 1.13.2 nur anhängen (ab 1.57.2)
                eintrag = await self._fahrtenbuch_einzeln(d, probelauf=False)
            zustand, text = logik.fahrtenbuch_aktion((eintrag or {}).get("aktion"))
            if bestaetigt and zustand == "nein" and eintrag is not None:
                # Laut Auswertung bzw. Upload aus dem Fahrtenbuch ein Tankbeleg, aber nicht sicher lesbar: trotzdem
                # als Vorschlag übernehmen lassen – die Werte trägt der Nutzer beim Eintragen hier selbst ein.
                erzwungen = await self._fahrtenbuch_erzwingen(d)
                if erzwungen is not None:
                    zustand, text = erzwungen
            if zustand in ("ok", "hinweis"):
                self._setzen(d, ZIEL_FAHRTENBUCH, zustand, text)
                self._aufgabe_weg(d)
            elif eintrag is not None and zustand == "" and not einzeln and \
                    self._versuch(d, ZIEL_FAHRTENBUCH) < MAX_WEITERGABE_VERSUCHE:
                self._planen(ZIEL_FAHRTENBUCH, d["id"], WEITERGABE_WIEDERHOLEN_S)  # z. B. Download gescheitert
            elif bestaetigt:
                grund = ("konnte Liter und Preis nicht sicher lesen" if zustand == "nein" else
                         "hat den Beleg in Paperless nicht gefunden")
                self._setzen(d, ZIEL_FAHRTENBUCH, "hinweis", f"Laut Auswertung ein Tankbeleg – das Fahrtenbuch "
                                                             f"{grund}. Bitte die Tankung dort eintragen.")
                self._aufgabe_dazu(d, AUFGABE_FAHRTENBUCH)
            else:  # kein Tankbeleg – nur angeboten, nichts vermerken
                # Sagt das Fahrtenbuch „kein Tankbeleg“ bzw. „schon geprüft“, steht er dort nicht (mehr) – dann ist auch
                # ein früheres „Tankbeleg erkannt“ überholt (z. B. dort verworfen; ab 1.57.1). Hinweise bleiben.
                bleibt = ("hinweis",) if zustand == "nein" else ("ok", "hinweis")
                d["weitergaben"] = [w for w in d.get("weitergaben") or [] if w.get("ziel") != ZIEL_FAHRTENBUCH or
                                    w.get("status") in bleibt]

    async def _fahrtenbuch_einzeln(self, dok: dict[str, Any], *, probelauf: bool = True) -> dict[str, Any] | None:
        """Nur dieses Dokument im Fahrtenbuch ansehen lassen – als Probelauf (nur nachsehen, nichts vorschlagen) oder
        richtig (bestätigter Tankbeleg: anhängen bzw. vorschlagen)."""
        daten: dict[str, Any] = {"paperless_id": dok["paperless_id"]}
        if probelauf:
            daten["probelauf"] = True
        try:
            antwort = await self._dienst(ZIEL_FAHRTENBUCH, ZIELE[ZIEL_FAHRTENBUCH]["dienst"], daten,
                                         antwort=True, zeit=300)
        except WeitergabeFehler as err:
            _LOGGER.debug("peBs Assistent: Fahrtenbuch nicht nachgesehen: %s", err)
            return None
        if not antwort.get("ok"):
            return None
        return next((e for e in antwort.get("ergebnis") or [] if isinstance(e, dict) and
                     str(e.get("id")) == str(dok["paperless_id"])), None)

    @staticmethod
    def _tankbeleg_bestaetigt(dok: dict[str, Any]) -> bool:
        """Sagt die Auswertung oder der Upload (aus dem Fahrtenbuch), dass es ein Tankbeleg ist?"""
        return ZIEL_FAHRTENBUCH in (dok.get("ziele") or []) or dok.get("ziel_hinweis") == ZIEL_FAHRTENBUCH

    async def _fahrtenbuch_erzwingen(self, dok: dict[str, Any]) -> tuple[str, str] | None:
        """Das Fahrtenbuch das Dokument auch ohne sicher gelesene Werte übernehmen lassen (ältere Fassungen ohne
        „paperless_id“ suchen nur wie sonst – dann bleibt es bei der Aufgabe)."""
        try:
            antwort = await self._dienst(ZIEL_FAHRTENBUCH, ZIELE[ZIEL_FAHRTENBUCH]["dienst"],
                                         {"paperless_id": dok["paperless_id"], "erzwingen": True},
                                         antwort=True, zeit=300)
        except WeitergabeFehler as err:
            _LOGGER.debug("peBs Assistent: Fahrtenbuch hat den Beleg nicht übernommen: %s", err)
            return None
        if not antwort.get("ok"):
            return None
        eintrag = next((e for e in antwort.get("ergebnis") or [] if isinstance(e, dict) and
                        str(e.get("id")) == str(dok["paperless_id"])), None)
        zustand, text = logik.fahrtenbuch_aktion((eintrag or {}).get("aktion"))
        if zustand == "ok" and str((eintrag or {}).get("aktion") or "").startswith("als Tankung vorgeschlagen"):
            return "ok", ("Tankbeleg – Liter und Preis waren nicht sicher lesbar. Das Fahrtenbuch schlägt die Tankung "
                          "trotzdem vor; die Werte trägst du hier unter „Zu tun“ › „Zu entscheiden“ ein.")
        return (zustand, text) if zustand in ("ok", "hinweis") else None

    async def _anstossen(self, ziel: str, doks: list[dict[str, Any]]) -> None:
        """Krankenkasse, Versicherungen, Strom & Wasser: Quellen (Paperless) neu lesen lassen."""
        info = ZIELE[ziel]
        for d in doks:
            self._setzen(d, ziel, "laeuft", f"An {info['name']} übergeben – liest gerade neu ein …")
        self.k._speichern()
        try:
            await self._dienst(ziel, info["dienst"], {}, antwort=False, zeit=900)
        except WeitergabeFehler as err:
            for d in doks:
                if self._versuch(d, ziel) < MAX_WEITERGABE_VERSUCHE:
                    self._setzen(d, ziel, "geplant", f"{err} – wird in ein paar Minuten erneut versucht.")
                    self._planen(ziel, d["id"], WEITERGABE_WIEDERHOLEN_S)
                else:
                    self._setzen(d, ziel, "fehler", str(err))
            return
        for d in doks:
            self._setzen(d, ziel, "ok", f"An {info['name']} übergeben – dort neu eingelesen.")

    # ------------------------------------------------------------ Wo stehen die Karten? (Link in der Karte)

    @callback
    def orte_auffrischen(self) -> None:
        if self._orte_laeuft or self.k._stopp or (self._orte_zeit and time.monotonic() - self._orte_zeit < ORTE_S):
            return
        self._orte_laeuft = True
        self.k.entry.async_create_background_task(self.hass, self.orte_laden(), "pebs_assistent orte")

    async def orte_laden(self, _jetzt: Any = None) -> None:
        """Dashboard und Ansicht, in denen die Karten der Ziel-Integrationen stehen (erste Fundstelle)."""
        karten = {i["karte"].removeprefix("custom:"): z for z, i in ZIELE.items()}
        karten[KARTE_TYP.removeprefix("custom:")] = ORT_ASSISTENT
        gefunden: dict[str, dict[str, str]] = {}
        try:
            lovelace = self.hass.data.get("lovelace")
            dashboards = getattr(lovelace, "dashboards", None)
            if dashboards is None and isinstance(lovelace, dict):
                dashboards = lovelace.get("dashboards")
            panels = self.hass.data.get("frontend_panels") or {}
            for url_path, dash in list((dashboards or {}).items()):
                try:
                    cfg = await dash.async_load(False)
                except Exception:  # noqa: BLE001 – leeres oder fehlerhaftes Dashboard
                    continue
                if not isinstance(cfg, dict):
                    continue
                basis = url_path or "lovelace"
                panel = panels.get(basis) if isinstance(panels, dict) else None
                dash_titel = str(getattr(panel, "sidebar_title", None) or
                                 ((getattr(dash, "config", None) or {}).get("title") if isinstance(
                                     getattr(dash, "config", None), dict) else "") or "").strip()
                if not dash_titel and basis == "lovelace":
                    dash_titel = "Übersicht"
                for nr, ansicht in enumerate(cfg.get("views") or []):
                    if not isinstance(ansicht, dict):
                        continue
                    for typ in _kartentypen(ansicht):
                        ziel = karten.get(typ.removeprefix("custom:"))
                        if ziel and ziel not in gefunden:
                            name = str(ansicht.get("title") or "").strip()
                            gefunden[ziel] = {"titel": " › ".join(x for x in (dash_titel, name) if x),
                                              "pfad": f"/{basis}/{ansicht.get('path') or nr}"}
        except Exception:  # noqa: BLE001 – ohne Fundstelle zeigt die Karte nur den Namen
            _LOGGER.debug("peBs Assistent: Karten in den Dashboards nicht gefunden", exc_info=True)
        finally:
            self._orte_laeuft = False
        self.orte = gefunden
        self._orte_zeit = time.monotonic()

    async def ort_assistent(self) -> dict[str, str] | None:
        """Wo steht die Karte des Assistenten? (Sprung aus anderen peBs-Karten; sucht notfalls gleich.)"""
        for _ in range(100):  # eine laufende Suche abwarten (höchstens 10 s)
            if not self._orte_laeuft:
                break
            await asyncio.sleep(0.1)
        if ORT_ASSISTENT not in self.orte or not self._orte_zeit or \
                time.monotonic() - self._orte_zeit >= ORTE_S:
            if not self._orte_laeuft:
                self._orte_laeuft = True
                await self.orte_laden()
        return self.orte.get(ORT_ASSISTENT)
