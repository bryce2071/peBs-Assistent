"""Altbestand (ab 1.56.0): einmal alles durchsehen, was schon in Paperless lag, bevor es den Assistenten gab.

- „Starten“ (Dienst ``altbestand``, aktion start – Karte, Einstellungen) merkt sich alle Dokumente in Paperless, die
  den Import-Tag nicht tragen und nicht in der Liste stehen – die zuletzt hinzugefügten zuerst.
- In Schüben zu ``ALTBESTAND_SCHUB`` (so viele schafft ein Claude-Lauf) übernimmt der Assistent sie wie ein Dokument,
  das direkt in Paperless ankam (``PaperlessEingang.uebernehmen`` mit ``altbestand``): Auswertung durch Claude, Aufgaben,
  Weitergabe an die anderen peBs-Integrationen, Titel, Absender, Typ, Datum, Tags und Notiz in Paperless – aber ohne
  Kopie nach Synology Drive und ohne Ablagevorschlag (Feld ``altbestand`` am Dokument). Das Tageslimit des
  Paperless-Eingangs zählt dafür nicht.
- Der nächste Schub kommt, wenn der vorige ausgewertet ist (oder seine Sofort-Starts verbraucht hat) und seit dem
  letzten Schub ``ALTBESTAND_ABSTAND_S`` vergangen sind – etwa 100 Dokumente am Tag. Die Dokumente starten die
  Claude-Aufgabe wie jedes neue Dokument (mit Token sofort); neue Uploads kommen in offene_dokumente zuerst dran.
- Vor dem Übernehmen merkt er sich die bisherigen Angaben in Paperless (Titel, Absender, Typ, Datum, Tags) in einem
  eigenen Speicher – aktion ``zuruecksetzen`` stellt sie wieder her (alle oder eine ``paperless_id``).
- Stand in ``daten["altbestand"]``: status (aus|laeuft|pause|fertig), beginn, liste (wartende Paperless-Dokumente mit
  id, title, added, original_file_name, mime_type), gesamt, uebernommen, uebersprungen (die letzten), versuche, schuebe,
  letzter_schub, fertig, fehler.
"""

from __future__ import annotations

from datetime import datetime, timezone
import logging
from typing import Any

from homeassistant.helpers.storage import Store
from homeassistant.util import dt as dt_util

from .const import (
    ALTBESTAND_ABSTAND_S,
    ALTBESTAND_SCHUB,
    ALTBESTAND_VERSUCHE,
    DOMAIN,
    ZIELE,
)
from .logik import txt
from .quellen import QuellenFehler

_LOGGER = logging.getLogger(__name__)

STATUS = ("aus", "laeuft", "pause", "fertig")
IN_ARBEIT = ("neu", "drive", "paperless")
MAX_UEBERSPRUNGEN = 60  # so viele übersprungene merkt sich der Stand (gezählt werden alle)
MAX_LISTE = 5000  # so viele Dokumente höchstens in einem Durchgang
VORHER_FELDER = ("title", "correspondent", "document_type", "created_date", "tags")
_ANFANG = datetime(1970, 1, 1, tzinfo=timezone.utc)


def _iso(zeit: datetime | None = None) -> str:
    return (zeit or dt_util.now()).isoformat(timespec="seconds")


def _zeit(iso: Any) -> datetime | None:
    try:
        t = datetime.fromisoformat(str(iso or "").replace("Z", "+00:00"))
    except (TypeError, ValueError):
        return None
    return t if t.tzinfo else t.replace(tzinfo=dt_util.now().tzinfo)


class Altbestand:
    """Altbestand in Paperless einmal durchsehen (gehört zum Kern)."""

    def __init__(self, kern: Any) -> None:
        self.k = kern
        self._vorher_store: Store = Store(kern.hass, 1, f"{DOMAIN}.altbestand_vorher")
        self.vorher: dict[str, dict[str, Any]] = {}  # Paperless-Kennung → Angaben vor dem Übernehmen
        self._laeuft = False

    @property
    def st(self) -> dict[str, Any]:
        return self.k.daten.setdefault("altbestand", {})

    async def async_laden(self) -> None:
        gespeichert = await self._vorher_store.async_load()
        self.vorher = gespeichert if isinstance(gespeichert, dict) else {}
        if self.st.get("status") not in STATUS:
            self.st["status"] = "aus"

    def _vorher_sichern(self) -> None:
        self._vorher_store.async_delay_save(lambda: self.vorher, 5)

    # ------------------------------------------------------------ Dienst altbestand

    async def dienst(self, daten: dict[str, Any]) -> dict[str, Any]:
        aktion = txt(daten.get("aktion") or "stand", 20).lower()
        st = self.st
        if aktion == "stand":
            return {"ok": True, **self.status()}
        if aktion == "start":
            if st.get("status") in ("laeuft", "pause") and st.get("liste"):
                return {"ok": False, "fehler": "Die Durchsicht läuft schon – erst abbrechen, dann neu starten."}
            return await self._starten()
        if aktion == "pause":
            if st.get("status") != "laeuft":
                return {"ok": False, "fehler": "Die Durchsicht läuft gerade nicht."}
            st["status"] = "pause"
            self.k._speichern()  # noqa: SLF001
            return {"ok": True, "text": "Angehalten – was schon übernommen ist, wertet Claude noch aus.", **self.status()}
        if aktion in ("weiter", "jetzt"):
            if not st.get("liste"):
                return {"ok": False, "fehler": "Es wartet nichts mehr aus dem Altbestand."}
            st["status"] = "laeuft"
            schub = await self.takt(sofort=aktion == "jetzt")
            self.k._speichern()  # noqa: SLF001
            if aktion == "jetzt" and not schub:
                return {"ok": True, "text": "Der vorige Schub ist noch nicht ausgewertet – der nächste kommt danach.",
                        **self.status()}
            return {"ok": True, "text": f"{schub} Dokumente übernommen – Claude wertet sie aus." if schub else
                    "Fortgesetzt – der nächste Schub kommt, sobald der vorige ausgewertet ist.", **self.status()}
        if aktion == "abbrechen":
            rest = len(st.get("liste") or [])
            st.update(status="aus", liste=[], fertig=_iso(), abgebrochen=True)
            self.k._speichern()  # noqa: SLF001
            return {"ok": True, "text": f"Abgebrochen – {rest} Dokumente bleiben unberührt; Übernommenes bleibt in der "
                                        "Liste.", **self.status()}
        if aktion == "zuruecksetzen":
            return await self._zuruecksetzen(daten.get("paperless_id"))
        return {"ok": False, "fehler": f"Unbekannte Aktion „{aktion}“ – start, pause, weiter, jetzt, abbrechen, stand "
                                       "oder zuruecksetzen."}

    async def _starten(self) -> dict[str, Any]:
        pl = self.k._paperless()  # noqa: SLF001
        if pl is None:
            return {"ok": False, "fehler": "Paperless-ngx ist in Home Assistant nicht eingerichtet."}
        try:
            tag = await self.k.pl_eingang._import_tag(pl)  # noqa: SLF001
            treffer = await pl.neue_dokumente(_ANFANG, ohne_tag=tag, maximal=MAX_LISTE)
        except QuellenFehler as err:
            return {"ok": False, "fehler": f"Paperless: {err}"}
        liste: list[dict[str, Any]] = []
        for x in treffer:
            try:
                nr = int(x.get("id"))
            except (TypeError, ValueError):
                continue
            if (tag is not None and tag in (x.get("tags") or [])) or self.k.pl_eingang.dok_zu(nr) is not None:
                continue
            liste.append({"id": nr, "title": txt(x.get("title"), 128), "added": str(x.get("added") or ""),
                          "original_file_name": txt(x.get("original_file_name"), 200),
                          "mime_type": txt(x.get("mime_type"), 80)})
        liste.sort(key=lambda x: (x["added"], x["id"]), reverse=True)  # zuletzt hinzugefügte zuerst
        self.st.clear()
        self.st.update(status="laeuft" if liste else "fertig", beginn=_iso(), liste=liste, gesamt=len(liste),
                       uebernommen=0, uebersprungen=[], uebersprungen_anzahl=0, versuche={}, schuebe=0,
                       letzter_schub="", fertig="" if liste else _iso(), fehler="")
        _LOGGER.info("peBs Assistent: Altbestand – %s Dokumente aus Paperless zum Durchsehen", len(liste))
        schub = await self.takt(sofort=True) if liste else 0
        self.k._speichern()  # noqa: SLF001
        if not liste:
            return {"ok": True, "text": "Nichts zu tun – der Assistent kennt schon alle Dokumente in Paperless.",
                    **self.status()}
        return {"ok": True, "text": f"{len(liste)} Dokumente aus Paperless warten auf die Durchsicht – die ersten {schub} "
                                    "sind übernommen.", **self.status()}

    # ------------------------------------------------------------ Takt

    def _unerledigt(self) -> int:
        """Altbestands-Dokumente, die noch in Arbeit sind oder auf Claude warten (und noch gestartet werden)."""
        from .kern import MAX_SOFORT_JE_DOKUMENT  # noqa: PLC0415 – vermeidet einen Kreis beim Laden

        n = alle = 0
        for d in self.k.daten["dokumente"].values():
            if not d.get("altbestand"):
                continue
            if d.get("status") in (*IN_ARBEIT, "wartet"):
                alle += 1
            if d.get("status") in IN_ARBEIT or (d.get("status") == "wartet" and (
                    not self.k.start.aktiv or int(d.get("starts") or 0) < MAX_SOFORT_JE_DOKUMENT)):
                n += 1
        # Kommt Claude nicht nach (Sofort-Starts verbraucht), stauen sich höchstens zwei Schübe
        return n or (alle if alle >= 2 * ALTBESTAND_SCHUB else 0)

    async def takt(self, jetzt: datetime | None = None, *, sofort: bool = False) -> int:
        """Alle 5 Minuten (Kern-Takt): den nächsten Schub übernehmen, wenn er dran ist. Rückgabe: übernommen."""
        st = self.st
        if st.get("status") != "laeuft" or self._laeuft or self.k._stopp:  # noqa: SLF001
            return 0
        if not st.get("liste"):
            st.update(status="fertig", fertig=st.get("fertig") or _iso())
            self.k._speichern()  # noqa: SLF001
            return 0
        if self._unerledigt():
            return 0
        jetzt = jetzt or dt_util.now()
        letzter = _zeit(st.get("letzter_schub"))
        if not sofort and letzter is not None and (jetzt - letzter).total_seconds() < ALTBESTAND_ABSTAND_S:
            return 0
        self._laeuft = True
        try:
            return await self._schub()
        finally:
            self._laeuft = False

    async def _schub(self) -> int:
        st = self.st
        pl = self.k._paperless()  # noqa: SLF001
        if pl is None:
            st["fehler"] = "Paperless-ngx ist in Home Assistant nicht eingerichtet."
            return 0
        liste: list[dict[str, Any]] = st.setdefault("liste", [])
        versuche: dict[str, int] = st.setdefault("versuche", {})
        anzahl = 0
        st["fehler"] = ""
        while liste and anzahl < ALTBESTAND_SCHUB and not self.k._stopp:  # noqa: SLF001
            x = liste.pop(0)
            nr = int(x["id"])
            if self.k.pl_eingang.dok_zu(nr) is not None:
                continue  # inzwischen anders übernommen (z. B. „Doch übernehmen“)
            try:
                meta = await pl.dokument(nr)
            except QuellenFehler as err:
                try:
                    da = await pl.gibt_es(nr)
                except QuellenFehler:
                    da = True
                if da:
                    liste.insert(0, x)  # Paperless gerade nicht erreichbar – beim nächsten Takt weiter
                    st["fehler"] = f"Paperless: {err}"[:300]
                    break
                self._ueberspringen(x, "nicht mehr in Paperless")
                continue
            self._vorher_merken(nr, meta)
            erg = await self.k.pl_eingang.uebernehmen(pl, {**x, "title": meta.get("title") or x.get("title")},
                                                      altbestand=True)
            if erg.get("ok"):
                versuche.pop(str(nr), None)
                if not erg.get("hinweis"):  # „steht schon in der Liste“ zählt nicht
                    st["uebernommen"] = int(st.get("uebernommen") or 0) + 1
                    anzahl += 1
            elif erg.get("uebersprungen"):
                versuche.pop(str(nr), None)
                self._ueberspringen(x, erg["uebersprungen"])
            else:
                versuche[str(nr)] = int(versuche.get(str(nr)) or 0) + 1
                if versuche[str(nr)] >= ALTBESTAND_VERSUCHE:
                    versuche.pop(str(nr), None)
                    self._ueberspringen(x, erg.get("fehler") or "nicht zu laden")
                else:
                    liste.append(x)  # später noch einmal
        if anzahl:
            st["schuebe"] = int(st.get("schuebe") or 0) + 1
            st["letzter_schub"] = _iso()
            _LOGGER.info("peBs Assistent: Altbestand – %s Dokumente übernommen, %s warten noch", anzahl, len(liste))
        if not liste:
            st.update(status="fertig", fertig=_iso())
        self._vorher_sichern()
        self.k._speichern()  # noqa: SLF001
        return anzahl

    def _ueberspringen(self, x: dict[str, Any], grund: str) -> None:
        st = self.st
        st["uebersprungen_anzahl"] = int(st.get("uebersprungen_anzahl") or 0) + 1
        st["uebersprungen"] = [*(st.get("uebersprungen") or []),
                               {"id": int(x["id"]), "titel": txt(x.get("title"), 120) or f"#{x['id']}",
                                "grund": txt(grund, 200), "zeit": _iso()}][-MAX_UEBERSPRUNGEN:]

    # ------------------------------------------------------------ Angaben vorher (zum Zurücksetzen)

    def _vorher_merken(self, nr: int, meta: dict[str, Any]) -> None:
        if str(nr) in self.vorher:  # das erste Mal zählt
            return
        self.vorher[str(nr)] = {
            "title": str(meta.get("title") or ""), "correspondent": meta.get("correspondent"),
            "document_type": meta.get("document_type"),
            "created_date": str(meta.get("created_date") or meta.get("created") or "")[:10],
            "tags": [int(t) for t in meta.get("tags") or [] if str(t).lstrip("-").isdigit()], "zeit": _iso(),
        }

    async def _zuruecksetzen(self, paperless_id: Any) -> dict[str, Any]:
        """Titel, Absender, Typ, Datum und Tags in Paperless wieder so setzen wie vor dem Übernehmen (Notizen bleiben,
        die Dokumente bleiben in der Liste)."""
        pl = self.k._paperless()  # noqa: SLF001
        if pl is None:
            return {"ok": False, "fehler": "Paperless-ngx ist in Home Assistant nicht eingerichtet."}
        if paperless_id not in (None, ""):
            schluessel = [str(paperless_id).split(".")[0].strip()]
            if schluessel[0] not in self.vorher:
                return {"ok": False, "fehler": "Für dieses Dokument sind keine früheren Angaben gemerkt."}
        else:
            schluessel = list(self.vorher)
        fertig, fehler = 0, []
        for s in schluessel:
            v = self.vorher[s]
            try:
                await pl.aendern(int(s), {"title": v["title"], "correspondent": v.get("correspondent"),
                                          "document_type": v.get("document_type"), "tags": v.get("tags") or []})
                if v.get("created_date"):
                    await pl.datum_setzen(int(s), v["created_date"])
            except QuellenFehler as err:
                fehler.append(f"#{s}: {err}"[:200])
                continue
            fertig += 1
        return {"ok": not fehler, "zurueckgesetzt": fertig, "fehler": "; ".join(fehler[:5]),
                "text": f"{fertig} Dokumente in Paperless zurückgesetzt."}

    # ------------------------------------------------------------ Stand für die Karte

    def status(self) -> dict[str, Any]:
        st = self.st
        doks = [d for d in self.k.daten["dokumente"].values() if d.get("altbestand")]
        arten: dict[str, int] = {}
        ziele: dict[str, int] = {}
        aufgaben = 0
        for d in doks:
            a = d.get("auswertung") or {}
            if not a:
                continue
            art = txt(a.get("art"), 40) or "Sonstiges"
            arten[art] = arten.get(art, 0) + 1
            for z in d.get("ziele") or []:
                name = (ZIELE.get(z) or {}).get("kurz") or z
                ziele[name] = ziele.get(name, 0) + 1
            if a.get("einkauf"):
                ziele["Einkäufe"] = ziele.get("Einkäufe", 0) + 1
            if a.get("labor"):
                ziele["Laborwerte"] = ziele.get("Laborwerte", 0) + 1
            if a.get("kosten"):
                ziele["Kostenaufstellung"] = ziele.get("Kostenaufstellung", 0) + 1
            aufgaben += sum(1 for x in d.get("aufgaben") or [] if not x.get("erledigt"))
        letzter = _zeit(st.get("letzter_schub"))
        naechster = ""
        if st.get("status") == "laeuft" and st.get("liste") and letzter is not None:
            naechster = _iso(datetime.fromtimestamp(letzter.timestamp() + ALTBESTAND_ABSTAND_S, tz=letzter.tzinfo))
        return {
            "status": st.get("status") or "aus", "beginn": st.get("beginn") or "", "fertig": st.get("fertig") or "",
            "abgebrochen": bool(st.get("abgebrochen")), "gesamt": int(st.get("gesamt") or 0),
            "offen": len(st.get("liste") or []), "uebernommen": int(st.get("uebernommen") or 0),
            "uebersprungen": list(reversed(st.get("uebersprungen") or []))[:20],
            "uebersprungen_anzahl": int(st.get("uebersprungen_anzahl") or 0),
            "in_arbeit": sum(1 for d in doks if d.get("status") in (*IN_ARBEIT, "wartet")),
            "ausgewertet": sum(1 for d in doks if d.get("auswertung")),
            "aufgaben_offen": aufgaben, "schub": ALTBESTAND_SCHUB, "abstand_h": ALTBESTAND_ABSTAND_S / 3600,
            "letzter_schub": st.get("letzter_schub") or "", "naechster_schub": naechster,
            "arten": sorted(arten.items(), key=lambda kv: (-kv[1], kv[0]))[:10],
            "ziele": sorted(ziele.items(), key=lambda kv: (-kv[1], kv[0])),
            "zuruecksetzbar": len(self.vorher), "fehler": st.get("fehler") or "",
        }
