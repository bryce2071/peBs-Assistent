"""Paperless aufräumen lassen (ab 1.39.0) – der Home-Assistant-Teil (Regeln in ``paperless_regeln.py``).

Ablauf: Ein Knopf in „peBs Paperless-Ordnung“ (peBs Strom & Wasser) ruft ``paperless_auftrag`` (aktion neu) auf. Der
Auftrag wird wie eine Frage aus einer anderen peBs-Karte gespeichert (``daten["fragen"]``, je Befund ein Eintrag mit
herkunft und schluessel) – mit Teilaufträgen zu je 20 Dokumenten, jeder mit ``paperless`` (was, dokumente, gruppen,
teil, teile). ``offene_auftraege`` gibt Claude dazu ``paperless_auftrag`` (Dokumente aus Paperless, Vorbilder, Regeln);
``auftrag_speichern`` mit dem Feld ``paperless`` prüft die Entscheidung (Fehler gehen an Claude zurück) und trägt sie
danach im Hintergrund ein (``ausfuehren``). Ergebnis, Vorschläge und „Rückgängig“ stehen am Auftrag
(``paperless_plan``, ``paperless_ergebnis``) und kommen über den Websocket ``pebs_assistent/fragen`` in die Karte.
Nach jeder Änderung in Paperless meldet das Ereignis ``pebs_assistent_paperless_geaendert`` (herkunft, schluessel,
auftrag, was, anzahl) – peBs Strom & Wasser liest dann seine Paperless-Übersicht neu.

Von Hand zuordnen (ab 1.44.0): ``paperless_auftrag`` mit aktion ``zuordnen`` (Knopf „Von Hand zuordnen“ der Karte)
gibt markierten Dokumenten einen vorhandenen oder neuen Korrespondenten bzw. Dokumenttyp – ohne Claude, ebenso ohne zu
überschreiben. Das Ergebnis steht als eigener, schon gelesener Eintrag (``hand``) beim Befund, mit Rückgängig.
"""

from __future__ import annotations

import asyncio
import copy
import logging
from typing import Any

from homeassistant.core import callback
from homeassistant.util import dt as dt_util

from . import logik
from . import paperless_regeln as R
from .const import (
    AUFTRAG_UHRZEITEN,
    CONF_BEZAHLT_TAG,
    CONF_ERLEDIGEN_TAG,
    CONF_IMPORT_TAG,
    EREIGNIS_PAPERLESS,
    MAX_AUFTRAEGE_JE_DOKUMENT,
)
from .logik import txt, wahr
from .quellen import Paperless, QuellenFehler

_LOGGER = logging.getLogger(__name__)
OFFEN = ("geplant", "faellig", "laeuft")
DOPPEL_MERKEN = 60  # so viele Einträge gelöschter Kopien bleiben für „Rückgängig“ gemerkt


def _iso() -> str:
    return dt_util.now().isoformat(timespec="seconds")


class Aufraeumen:
    """Aufträge „Paperless aufräumen lassen“: anlegen, für Claude aufbereiten, prüfen, eintragen, zurücknehmen."""

    def __init__(self, kern: Any) -> None:
        self.kern = kern
        self.hass = kern.hass
        self._sperre = asyncio.Lock()  # immer nur ein Auftrag zur Zeit schreibt in Paperless

    # ------------------------------------------------------------ Dienst paperless_auftrag

    async def dienst(self, daten: dict[str, Any]) -> dict[str, Any]:
        aktion = txt(daten.get("aktion") or "neu", 20).lower()
        if aktion == "neu":
            return self._neu(daten)
        if aktion == "zuordnen":
            return await self._zuordnen(daten)
        if aktion == "doppel":
            return await self._doppel_hand(daten)
        a, f = self.kern._auftrag_finden(daten.get("auftrag"))  # noqa: SLF001
        if a is None or f is None or not a.get("paperless"):
            return {"ok": False, "fehler": "Unbekannter Paperless-Auftrag – die Kennung q… aus der Karte nehmen."}
        if aktion == "rueckgaengig":
            return await self._rueckgaengig(f, a, daten.get("vorschlag"))
        if aktion == "uebernehmen":
            return await self._uebernehmen(f, a, daten.get("vorschlag"), daten.get("behalten"))
        if aktion == "verwerfen":
            return self._verwerfen(f, a, daten.get("vorschlag"))
        return {"ok": False, "fehler": f"Unbekannte Aktion „{aktion}“ – neu, zuordnen, doppel, rueckgaengig, uebernehmen oder "
                                       "verwerfen."}

    @callback
    def _neu(self, daten: dict[str, Any]) -> dict[str, Any]:
        was = txt(daten.get("was"), 20).lower()
        if was not in R.AUFGABEN:
            return {"ok": False, "fehler": f"was: eines von {', '.join(R.AUFGABEN)}."}
        gruppen = R.gruppen_sauber(daten.get("gruppen")) if was == "doppel" else []
        dokumente = [n for g in gruppen for n in g] if was == "doppel" else R.ids_sauber(daten.get("dokumente"))
        if not dokumente:
            return {"ok": False, "fehler": "Keine Dokumente – bei Doppeln gruppen mit je mindestens zwei Kennungen."}
        werte, fehler = self.kern.frage_werte(daten)
        if fehler:
            return {"ok": False, "fehler": fehler}
        jetzt = dt_util.now()
        wann, zeitpunkt, fehler = logik.auftrag_faellig(daten.get("wann") or "sofort", daten.get("stunden"), jetzt,
                                                       AUFTRAG_UHRZEITEN)
        if fehler:
            return {"ok": False, "fehler": fehler}
        f = self.kern.frage_holen(werte)
        if any(x.get("paperless") and x.get("status") in OFFEN for x in f["auftraege"]):
            return {"ok": False, "fehler": "Claude ist mit diesem Befund schon beauftragt – erst das Ergebnis abwarten "
                                           "oder den offenen Auftrag abbrechen."}
        neu = []
        for teil in R.teile_bilden(was, dokumente, gruppen):
            a = self.kern.auftrag_neu(R.auftrag_text(teil), wann, zeitpunkt)
            a["paperless"] = teil
            if daten.get("auto"):  # ab 1.105.0: von selbst erteilt (ordnung_kern) – niemand hat gefragt
                a["auto"] = True
            f["auftraege"].append(a)
            neu.append(a)
        del f["auftraege"][:-MAX_AUFTRAEGE_JE_DOKUMENT]
        self.kern._fragen_kuerzen()  # noqa: SLF001
        self.kern._speichern()  # noqa: SLF001
        if wann == "sofort":
            self.kern._sofort_planen()  # noqa: SLF001
        return {"ok": True, "frage": f["id"], "auftraege": [a["id"] for a in neu], "teile": len(neu),
                "hinweis": self.kern._auftrag_hinweis(neu[0], "hier unter dem Befund")}  # noqa: SLF001

    # ------------------------------------------------------------ Für die Claude-Aufgabe

    async def _rueck(self, pl: Paperless) -> dict[str, dict[int, str]]:
        return {art: {nr: n for n, nr in (await self.kern._namen(art, pl)).items()}  # noqa: SLF001
                for art in ("correspondents", "document_types", "tags")}

    async def _sonder(self, pl: Paperless, tags: dict[str, int]) -> set[int]:
        """Tags, die Claude nie setzt: Posteingang sowie Import-, Zu-erledigen- und Bezahlt-Tag des Assistenten."""
        sonder = set(await pl.posteingang_tags())
        for conf in (CONF_IMPORT_TAG, CONF_ERLEDIGEN_TAG, CONF_BEZAHLT_TAG):
            if name := self.kern.opt.get(conf):
                nr = logik.name_finden(tags, name)
                if nr is not None:
                    sonder.add(nr)
        return sonder

    def _verwaltet(self) -> set[int]:
        """Paperless-Kennungen der Dokumente, die der Assistent führt (die behalten Vorrang, werden nie gelöscht)."""
        aus = set()
        for d in self.kern.daten["dokumente"].values():
            try:
                aus.add(int(d.get("paperless_id")))
            except (TypeError, ValueError):
                continue
        return aus

    async def kontext(self, a: dict[str, Any], pl: Paperless) -> dict[str, Any] | None:
        """paperless_auftrag für offene_auftraege – frisch aus Paperless. None = nichts mehr zu tun."""
        p = a["paperless"]
        was = p["was"]
        rueck = await self._rueck(pl)
        verwaltet = self._verwaltet()
        aus: dict[str, Any] = {"was": was, "titel": R.AUFGABEN[was]["titel"], "anleitung": R.anleitung(was),
                               "teil": f"{p.get('teil', 1)} von {p.get('teile', 1)}"}
        if was == "doppel":
            doks: dict[int, dict[str, Any]] = {}
            for nr in p["dokumente"]:
                try:
                    doks[nr] = await pl.dokument(nr)
                except QuellenFehler:
                    continue  # schon gelöscht
            gruppen = []
            for g in p.get("gruppen") or []:
                da = [doks[n] for n in g if n in doks]
                if len(da) < 2:
                    continue
                summen = {int(d["id"]): await pl.pruefsumme(int(d["id"])) for d in da}
                gruppen.append({"dokumente": [R.dokument_kontext(d, rueck, R.DOPPEL_TEXT, int(d["id"]) in verwaltet)
                                              for d in da], **R.gruppe_vergleich(da, summen)})
            if not gruppen:
                return None
            aus.update(gruppen=gruppen, fehlen=[n for n in p["dokumente"] if n not in doks])
            return aus
        posteingang = await pl.posteingang_tags()
        _gesamt, liste = await pl.liste(filter={"id__in": ",".join(str(n) for n in p["dokumente"])}, anzahl=100)
        gefunden = {int(d["id"]): d for d in liste if int(d["id"]) in p["dokumente"]}  # unlesbare Filter: alle
        offen = [gefunden[n] for n in p["dokumente"] if n in gefunden and R.offen(was, gefunden[n], posteingang)]
        if not offen:
            return None
        sonder = await self._sonder(pl, {n: nr for nr, n in rueck["tags"].items()})
        aus.update(
            dokumente=[R.dokument_kontext(d, rueck, R.TEXT_LAENGE, int(d["id"]) in verwaltet) for d in offen],
            sonder_tags=sorted(rueck["tags"][t] for t in sonder if t in rueck["tags"]),
            fehlen=[n for n in p["dokumente"] if n not in gefunden],
            schon_erledigt=[n for n in p["dokumente"] if n in gefunden and gefunden[n] not in offen])
        if was in ("tags", "dokumenttyp", "posteingang"):
            korr = sorted({int(d["correspondent"]) for d in offen if d.get("correspondent")})
            if korr:
                aus["vorbilder"] = R.vorbilder(await pl.mit_korrespondenten(korr), rueck, set(p["dokumente"]))
        return aus

    async def plan_pruefen(self, a: dict[str, Any], roh: Any) -> tuple[dict[str, Any] | None, list[str]]:
        """Entscheidung von Claude zu einem Auftrag prüfen (mit den aktuellen Namen aus Paperless)."""
        pl = self.kern._paperless()  # noqa: SLF001
        if pl is None:
            return None, ["Paperless-ngx ist in Home Assistant nicht eingerichtet."]
        try:
            namen = {"tags": await self.kern._namen("tags", pl, neu=True),  # noqa: SLF001
                     "korrespondenten": await self.kern._namen("correspondents", pl, neu=True),  # noqa: SLF001
                     "dokumenttypen": await self.kern._namen("document_types", pl, neu=True)}  # noqa: SLF001
            sonder = await self._sonder(pl, namen["tags"])
        except QuellenFehler as err:
            return None, [f"Paperless: {err}"]
        p = a["paperless"]
        if R._als_objekt(roh) is None and roh not in (None, "", {}, []):  # noqa: SLF001
            return None, ["paperless: ein Objekt mit dokumente, neu, so_lassen bzw. doppel angeben."]
        return R.plan_pruefen(roh, p["was"], p["dokumente"], p.get("gruppen") or [], namen, sonder,
                              dt_util.now().date())

    # ------------------------------------------------------------ Eintragen

    def _melden(self, f: dict[str, Any], a: dict[str, Any], anzahl: int) -> None:
        self.hass.bus.async_fire(EREIGNIS_PAPERLESS, {
            "herkunft": f.get("herkunft") or "", "schluessel": f.get("schluessel") or "", "auftrag": a["id"],
            "was": (a.get("paperless") or {}).get("was") or "", "anzahl": anzahl})

    async def _name_neu(self, pl: Paperless, art: str, name: str, erg: dict[str, Any], *, auto: bool) -> int | None:
        """Vorhandenen Namen finden oder anlegen (angelegte stehen im Ergebnis)."""
        nr = await self.kern._name_id(pl, art, name, anlegen=False, auto=auto)  # noqa: SLF001
        if nr is None:
            nr = await self.kern._name_id(pl, art, name, anlegen=True, auto=auto)  # noqa: SLF001
            if nr is not None:
                erg.setdefault("angelegt", []).append(name)
        return nr

    async def _eintragen(self, pl: Paperless, nr: int, aenderung: dict[str, Any], erg: dict[str, Any],
                         herkunft: str = "") -> None:
        try:
            d = await pl.dokument(nr)
            b = R.aenderung_berechnen(d, aenderung)
            if b["werte"]:
                await pl.aendern(nr, b["werte"])
            if b["datum"]:
                await pl.datum_setzen(nr, b["datum"])
        except QuellenFehler as err:
            erg["fehler"].append({"paperless_id": nr, "text": str(err)[:200]})
            return
        titel = txt(b["werte"].get("title") or d.get("title"), 128)
        if b["werte"] or b["datum"]:
            erg["geaendert"].append({"paperless_id": nr, "titel": titel, "merken": b["merken"],
                                     "text": R.aenderung_text(b["merken"]), "link": pl.link(nr),
                                     **({"herkunft": herkunft} if herkunft else {})})
        else:
            erg["uebersprungen"].append({"paperless_id": nr, "titel": titel,
                                         "grund": "; ".join(b["gruende"]) or "nichts zu ändern"})

    async def ausfuehren(self, auftrag_id: str) -> None:
        """Geprüfte Entscheidung von Claude in Paperless eintragen (im Hintergrund nach auftrag_speichern)."""
        async with self._sperre:
            a, f = self.kern._auftrag_finden(auftrag_id)  # noqa: SLF001
            if a is None or f is None or not a.get("paperless_plan"):
                return
            erg: dict[str, Any] = {"geaendert": [], "uebersprungen": [], "fehler": [], "angelegt": [], "zeit": ""}
            pl = self.kern._paperless()  # noqa: SLF001
            if pl is None:
                erg["fehler"].append({"text": "Paperless-ngx ist in Home Assistant nicht eingerichtet."})
            else:
                for schluessel, aenderung in (a["paperless_plan"].get("dokumente") or {}).items():
                    aenderung = dict(aenderung)
                    if name := aenderung.get("korrespondent_neu"):
                        try:
                            k = await self._name_neu(pl, "correspondents", name, erg, auto=True)
                        except QuellenFehler as err:
                            erg["fehler"].append({"paperless_id": int(schluessel), "text": f"„{name}“: {err}"[:200]})
                            continue
                        aenderung.update(korrespondent=k, korrespondent_name=name)
                    await self._eintragen(pl, int(schluessel), aenderung, erg)
                await self._tags_selbst(pl, a, erg)
            erg["zeit"] = _iso()
            a.update(paperless_ergebnis=erg, paperless_stand="fertig")
            self.kern._speichern()  # noqa: SLF001
        if erg["geaendert"]:
            _LOGGER.info("peBs Assistent: Paperless aufgeräumt (%s): %s Dokument(e) geändert",
                         a["paperless"].get("was"), len(erg["geaendert"]))
            self._melden(f, a, len(erg["geaendert"]))
        else:
            self.kern.ordnung.bald()

    async def _tags_selbst(self, pl: Paperless, a: dict[str, Any], erg: dict[str, Any]) -> None:
        """Ab 1.104.0: Neue Tags, denen kein vorhandener ähnelt, gleich anlegen und setzen (``R.tag_selbst``). Klappt es
        nicht, bleibt der Vorschlag offen und steht mit „Übernehmen“ in der Karte."""
        for v in a["paperless_plan"].get("vorschlaege") or []:
            if v.get("art") != "tag":
                continue
            try:
                if not R.tag_selbst(v, await self.kern._namen("tags", pl, neu=True)):  # noqa: SLF001
                    continue
                nr = await self._name_neu(pl, "tags", v["name"], erg, auto=False)
            except QuellenFehler as err:
                erg["fehler"].append({"text": f"„{v['name']}“: {err}"[:200]})
                continue
            if nr is None:
                continue
            vorher = len(erg["geaendert"])
            for dok in v["dokumente"]:
                await self._eintragen(pl, int(dok), {"tags": [nr], "tag_namen": [v["name"]]}, erg,
                                      herkunft="Tag neu angelegt")
            n = len(erg["geaendert"]) - vorher
            v.update(erledigt=_iso(), von_selbst=True,
                     ergebnis=f"„{v['name']}“ von selbst angelegt und {n} Dokument{'' if n == 1 else 'en'} gegeben.")

    # ------------------------------------------------------------ Von Hand zuordnen (ab 1.44.0)

    async def _zuordnen(self, daten: dict[str, Any]) -> dict[str, Any]:
        """Karte peBs Paperless-Ordnung, „Von Hand zuordnen“: den markierten Dokumenten einen Korrespondenten (oder
        Dokumenttyp) geben – Feld ``korrespondent`` bzw. ``dokumenttyp``: „#12“ aus der Liste der Karte oder ein
        Name; gibt es ihn nicht, legt ``anlegen`` ihn neu an (Zuweisung „Automatisch“, wie in der Oberfläche von
        Paperless). Ohne Claude, aber wie bei Claudes Aufträgen ohne zu überschreiben. Das Ergebnis steht als eigener,
        schon gelesener Eintrag „Von Hand: …“ beim Befund (``hand``) – mit Rückgängig; danach meldet das Ereignis die
        Änderung (Strom & Wasser liest neu)."""
        was = txt(daten.get("was") or "korrespondent", 20).lower()
        if was not in R.HAND:
            return {"ok": False, "fehler": f"was: {' oder '.join(R.HAND)}."}
        art, wort = R.HAND[was]
        dokumente = R.ids_sauber(daten.get("dokumente"))
        if not dokumente:
            return {"ok": False, "fehler": "Keine Dokumente markiert."}
        kennung, name = R.hand_wahl(daten.get(was))
        if kennung is None and not name:
            return {"ok": False, "fehler": f"{wort} fehlt – aus der Liste wählen oder einen neuen Namen eingeben."}
        werte, fehler = self.kern.frage_werte(daten)
        if fehler:
            return {"ok": False, "fehler": fehler}
        pl = self.kern._paperless()  # noqa: SLF001
        if pl is None:
            return {"ok": False, "fehler": "Paperless-ngx ist in Home Assistant nicht eingerichtet."}
        erg: dict[str, Any] = {"geaendert": [], "uebersprungen": [], "fehler": [], "angelegt": [], "zeit": ""}
        async with self._sperre:
            nr: int | None
            try:
                namen = await self.kern._namen(art, pl, neu=True)  # noqa: SLF001
                if kennung is not None:
                    name = next((n for n, k in namen.items() if k == kennung), "")
                    if not name:
                        return {"ok": False, "fehler": f"Diesen {wort} gibt es in Paperless nicht mehr – bitte neu "
                                                       "suchen."}
                    nr = kennung
                else:
                    nr = logik.name_finden(namen, name)
                    if nr is not None:
                        name = next(n for n, k in namen.items() if k == nr)  # so geschrieben wie in Paperless
                    elif not wahr(daten.get("anlegen")):
                        aehnlich = logik.aehnliche_namen(namen, name)
                        return {"ok": False, "aehnlich": aehnlich,
                                "fehler": f"{wort} „{name}“ gibt es in Paperless nicht – mit anlegen: true wird er "
                                          "neu angelegt." + (f" Ähnlich: {', '.join(aehnlich)}." if aehnlich else "")}
                    else:
                        nr = await self._name_neu(pl, art, name, erg, auto=True)
            except QuellenFehler as err:
                return {"ok": False, "fehler": f"Paperless: {err}"[:300]}
            aenderung = {was: nr, f"{was}_name": name}
            for dok in dokumente:
                await self._eintragen(pl, dok, aenderung, erg)
            erg["zeit"] = _iso()
            anzahl = len(erg["geaendert"])
            a: dict[str, Any] | None = None
            f: dict[str, Any] | None = None
            if anzahl or erg["angelegt"] or erg["fehler"]:  # nur übersprungen: nichts zu merken
                f = self.kern.frage_holen(werte)
                a = self.kern.auftrag_neu(R.hand_text(was, name, len(dokumente)), "hand", None)
                a.update(status="beantwortet", beantwortet=erg["zeit"], gelesen=erg["zeit"], hand=True,
                         paperless={"was": was, "dokumente": dokumente, "gruppen": [], "teil": 1, "teile": 1,
                                    "hand": True},
                         paperless_ergebnis=erg, paperless_stand="fertig")
                f["auftraege"].append(a)
                del f["auftraege"][:-MAX_AUFTRAEGE_JE_DOKUMENT]
                self.kern._fragen_kuerzen()  # noqa: SLF001
                self.kern._speichern()  # noqa: SLF001
        if anzahl and a is not None and f is not None:
            _LOGGER.info("peBs Assistent: %s Paperless-Dokument(e) von Hand zugeordnet (%s „%s“)", anzahl, wort, name)
            self._melden(f, a, anzahl)
        text = R.hand_meldung(name, erg)
        aus: dict[str, Any] = {
            "ok": anzahl > 0, "anzahl": anzahl, "name": name, "text": text, "angelegt": list(erg["angelegt"]),
            "geaendert": [g["paperless_id"] for g in erg["geaendert"]],
            "uebersprungen": [{"paperless_id": u["paperless_id"], "grund": u.get("grund") or ""}
                              for u in erg["uebersprungen"]],
        }
        if a is not None and f is not None:
            aus.update(auftrag=a["id"], frage=f["id"])
        if not anzahl:
            aus["fehler"] = text
        elif erg["fehler"]:
            aus["fehler_dokumente"] = [{"paperless_id": x.get("paperless_id"), "text": x.get("text") or ""}
                                       for x in erg["fehler"]]
        return aus

    # ------------------------------------------------------------ Rückgängig, Vorschläge

    async def _doppel_hand(self, daten: dict[str, Any]) -> dict[str, Any]:
        """Ab 1.120.0: ein mögliches Doppel ohne Vorschlag von Claude entscheiden („Dieses behalten“ im Vergleich) –
        ``gruppen`` mit genau einer Gruppe und ``behalten``. Gemerkt wie ein übernommener Vorschlag, mit Rückgängig."""
        gruppen = R.gruppen_sauber(daten.get("gruppen"))
        behalten = next(iter(R.ids_sauber(daten.get("behalten"))), None)
        if len(gruppen) != 1 or behalten not in gruppen[0]:
            return {"ok": False, "fehler": "Eine Gruppe und das Dokument daraus nennen, das bleiben soll."}
        werte, fehler = self.kern.frage_werte(daten)
        if fehler:
            return {"ok": False, "fehler": fehler}
        pl = self.kern._paperless()  # noqa: SLF001
        if pl is None:
            return {"ok": False, "fehler": "Paperless-ngx ist in Home Assistant nicht eingerichtet."}
        v: dict[str, Any] = {"art": "doppel", "behalten": behalten, "loeschen": [n for n in gruppen[0] if n != behalten],
                             "grund": "von dir gewählt"}
        async with self._sperre:
            geschafft, text, weg = await self._doppel_loeschen(pl, v)
            if not weg:
                return {"ok": False, "fehler": text}
            v.update(erledigt=_iso(), ergebnis=text)
            f = self.kern.frage_holen(werte)
            a = self.kern.auftrag_neu("Doppel von Hand entschieden", "hand", None)
            a.update(status="beantwortet", beantwortet=_iso(), gelesen=_iso(), paperless_stand="fertig",
                     paperless={"was": "doppel", "dokumente": gruppen[0], "gruppen": gruppen, "teil": 1, "teile": 1},
                     paperless_plan={"dokumente": {}, "vorschlaege": [v], "so_lassen": []})
            f["auftraege"].append(a)
            del f["auftraege"][:-MAX_AUFTRAEGE_JE_DOKUMENT]
            self.kern._fragen_kuerzen()  # noqa: SLF001
            self.kern._speichern()  # noqa: SLF001
        self._melden(f, a, weg)
        return {"ok": True, "vollstaendig": geschafft, "text": text, "anzahl": weg, "auftrag": a["id"], "vorschlag": 0}

    async def _rueckgaengig(self, f: dict[str, Any], a: dict[str, Any], vorschlag: Any = None) -> dict[str, Any]:
        """Alles zurücknehmen – mit ``vorschlag`` (Nummer, ab 1.120.0) nur dieses eine Doppel; es ist danach wieder offen."""
        erg = a.get("paperless_ergebnis") or {}
        alle = (a.get("paperless_plan") or {}).get("vorschlaege") or []
        nur = str(vorschlag if vorschlag is not None else "").strip()
        if nur:
            if not nur.isdigit() or int(nur) >= len(alle):
                return {"ok": False, "fehler": "Unbekannter Vorschlag."}
            alle = [alle[int(nur)]]
        offen = [] if nur else [e for e in erg.get("geaendert") or [] if not e.get("zurueck")]
        weg = [n for v in alle for n in v.get("geloescht") or [] if not v.get("wieder_da")]
        if not offen and not weg:
            return {"ok": False, "fehler": "Nichts mehr zurückzunehmen."}
        pl = self.kern._paperless()  # noqa: SLF001
        if pl is None:
            return {"ok": False, "fehler": "Paperless-ngx ist in Home Assistant nicht eingerichtet."}
        zurueck, bleibt, fehler = 0, [], []
        async with self._sperre:
            if weg:
                try:
                    await pl.papierkorb_zurueck(weg)
                    self._eintraege_zurueck(weg)
                    for v in alle:
                        self._umzug_zurueck(v)
                        if v.get("geloescht") and nur:  # wieder offen, wie Claude es vorgeschlagen hat
                            v.update(v.pop("urspruenglich", None) or {})
                            for k in ("erledigt", "ergebnis", "geloescht", "fehler"):
                                v.pop(k, None)
                        elif v.get("geloescht"):
                            v["wieder_da"] = _iso()
                    zurueck += len(weg)
                except QuellenFehler as err:
                    fehler.append(f"Papierkorb: {err}"[:200])
            for e in offen:
                try:
                    d = await pl.dokument(e["paperless_id"])
                    b = R.rueckgaengig_berechnen(d, e.get("merken") or {})
                    if b["werte"]:
                        await pl.aendern(e["paperless_id"], b["werte"])
                    if b["datum"]:
                        await pl.datum_setzen(e["paperless_id"], b["datum"])
                except QuellenFehler as err:
                    fehler.append(f"#{e['paperless_id']}: {err}"[:200])
                    continue
                e["zurueck"] = _iso()
                if b["werte"] or b["datum"]:
                    zurueck += 1
                if b["gruende"]:
                    bleibt.append({"paperless_id": e["paperless_id"], "grund": "; ".join(b["gruende"])})
            if not nur:
                erg["rueckgaengig"] = {"zeit": _iso(), "anzahl": zurueck, "bleibt": bleibt, "fehler": fehler}
                a["paperless_ergebnis"] = erg
            self.kern._speichern()  # noqa: SLF001
        if zurueck:
            self._melden(f, a, zurueck)
        text = f"{zurueck} Dokument{'' if zurueck == 1 else 'e'} zurückgesetzt."
        if bleibt:
            text += f" {len(bleibt)} inzwischen anders geändert – so gelassen."
        if erg.get("angelegt"):
            text += " Neu angelegte Namen bleiben in Paperless."
        return {"ok": zurueck > 0 or not fehler, "anzahl": zurueck, "text": text, "fehler": fehler}

    @callback
    def _verwerfen(self, f: dict[str, Any], a: dict[str, Any], vorschlag: Any) -> dict[str, Any]:
        vs = (a.get("paperless_plan") or {}).get("vorschlaege") or []
        try:
            v = vs[int(vorschlag)]
        except (TypeError, ValueError, IndexError):
            return {"ok": False, "fehler": "Unbekannter Vorschlag."}
        v["verworfen"] = _iso()
        self.kern._speichern()  # noqa: SLF001
        return {"ok": True}

    async def _uebernehmen(self, f: dict[str, Any], a: dict[str, Any], vorschlag: Any,
                           behalten: Any = None) -> dict[str, Any]:
        """Vorschlag aus der Karte umsetzen: neuen Tag bzw. Dokumenttyp anlegen und zuordnen oder Doppel löschen
        (vorher gehen Tags, Notizen und fehlende Angaben ans behaltene Dokument). „alle“ = alle offenen. Ab
        1.120.0 mit ``behalten``: bei einem einzelnen Doppel das andere Dokument behalten (Tipp auf seine Seite)."""
        vs = (a.get("paperless_plan") or {}).get("vorschlaege") or []
        if str(vorschlag or "").strip().lower() in ("", "alle"):
            nummern = list(range(len(vs)))
        else:
            try:
                nummern = [int(vorschlag)]
            except (TypeError, ValueError):
                nummern = []
            if not nummern or not 0 <= nummern[0] < len(vs):
                return {"ok": False, "fehler": "Unbekannter Vorschlag."}
        nummern = [n for n in nummern if not vs[n].get("erledigt") and not vs[n].get("verworfen")]
        if not nummern:
            return {"ok": False, "fehler": "Schon erledigt."}
        if behalten not in (None, ""):
            v = vs[nummern[0]]
            wahl = next(iter(R.ids_sauber(behalten)), None)
            gruppe = [v.get("behalten"), *(v.get("loeschen") or [])]
            if len(nummern) != 1 or v.get("art") != "doppel" or wahl not in gruppe:
                return {"ok": False, "fehler": "Dieses Dokument gehört nicht zu dem Doppel."}
            if wahl != v["behalten"]:
                v.setdefault("urspruenglich", {k: v[k] for k in ("behalten", "loeschen", "grund") if k in v})
                v.update(behalten=wahl, loeschen=[n for n in gruppe if n != wahl], grund="von dir gewählt")
        pl = self.kern._paperless()  # noqa: SLF001
        if pl is None:
            return {"ok": False, "fehler": "Paperless-ngx ist in Home Assistant nicht eingerichtet."}
        erg = a.setdefault("paperless_ergebnis", {"geaendert": [], "uebersprungen": [], "fehler": [], "angelegt": [],
                                                  "zeit": _iso()})
        for k in ("geaendert", "uebersprungen", "fehler", "angelegt"):
            erg.setdefault(k, [])
        texte: list[str] = []
        nicht: list[str] = []
        geaendert = 0
        async with self._sperre:
            for n in nummern:
                v = vs[n]
                vorher = len(erg["geaendert"])
                if v["art"] in ("tag", "dokumenttyp"):
                    art = "tags" if v["art"] == "tag" else "document_types"
                    try:
                        nr = await self._name_neu(pl, art, v["name"], erg, auto=art != "tags")
                    except QuellenFehler as err:
                        erg["fehler"].append({"text": f"„{v['name']}“: {err}"[:200]})
                        continue
                    for dok in v.get("dokumente") or []:
                        aenderung = ({"tags": [nr], "tag_namen": [v["name"]]} if art == "tags" else
                                     {"dokumenttyp": nr, "dokumenttyp_name": v["name"]})
                        await self._eintragen(pl, int(dok), aenderung, erg, herkunft=f"Vorschlag „{v['name']}“")
                    v["ergebnis"] = (f"„{v['name']}“ angelegt und {len(erg['geaendert']) - vorher} Dokument"
                                     f"{'' if len(erg['geaendert']) - vorher == 1 else 'en'} gegeben.")
                elif v["art"] == "doppel":
                    geschafft, text, weg = await self._doppel_loeschen(pl, v)
                    geaendert += weg
                    if not geschafft:  # ab 1.100.2: bleibt offen, statt als übernommen zu gelten
                        v["fehler"] = text
                        if not weg:
                            v.update(v.pop("urspruenglich", None) or {})
                        nicht.append(text)
                        continue
                    v.pop("fehler", None)
                    v["ergebnis"] = text
                v["erledigt"] = _iso()
                texte.append(v.get("ergebnis") or "")
                geaendert += len(erg["geaendert"]) - vorher
            self.kern._speichern()  # noqa: SLF001
        if geaendert:
            self._melden(f, a, geaendert)
        if nicht and not texte and not geaendert:
            return {"ok": False, "fehler": " ".join(nicht), "anzahl": 0}
        return {"ok": True, "text": " ".join(t for t in [*texte, *nicht] if t), "anzahl": geaendert}

    def _eintraege(self, nr: int) -> list[dict[str, Any]]:
        return [d for d in self.kern.daten["dokumente"].values() if str(d.get("paperless_id") or "") == str(nr)]

    def _haelt_fest(self, d: dict[str, Any], zieht_um: bool = False) -> str:
        """Warum eine Kopie, die der Assistent führt, noch nicht weg darf – sonst „“."""
        if d["id"] in self.kern._laufend or not d.get("auswertung") or d.get("warte_auf_neu"):  # noqa: SLF001
            return "wird im peBs Assistenten noch verarbeitet"
        if zieht_um:
            return ""
        if any(not x.get("erledigt") and not x.get("geloescht") for x in d.get("aufgaben") or []):
            return "hat noch offene Aufgaben unter „Zu tun“"
        if any(x.get("status") in OFFEN for x in d.get("auftraege") or []):
            return "hat noch eine offene Rückfrage an Claude"
        if d.get("zahlung_hand"):
            return "ist von dir als bezahlt markiert – erst die Zahlung am anderen Dokument markieren und hier lösen"
        return ""

    async def _doppel_loeschen(self, pl: Paperless, v: dict[str, Any]) -> tuple[bool, str, int]:
        """Kopien eines Doppels löschen (Papierkorb von Paperless) – nach dem Übertragen der Angaben. Ab 1.100.2 auch
        Kopien, die der Assistent führt, wenn er das behaltene Dokument ebenfalls führt: ihr Eintrag geht mit
        (Abschrift für „Rückgängig“ in ``daten["doppel_entfernt"]``), die Datei in Synology Drive bleibt liegen.
        Antwort: ob alles geschafft ist, der Text für die Karte und wie viele Kopien weg sind."""
        try:
            behalten = await pl.dokument(int(v["behalten"]))
        except QuellenFehler as err:
            return False, f"#{v['behalten']} ist nicht mehr da ({err}) – nichts gelöscht.", 0
        verwaltet = self._verwaltet()
        umzug = 0  # ab 1.120.0: diese Kopie führt der Assistent, das behaltene Dokument nicht – ihr Eintrag zieht um
        weg: list[dict[str, Any]] = []
        hinweise: list[str] = []
        for n in v.get("loeschen") or []:
            if not await pl.gibt_es(int(n)):
                continue  # schon weg
            try:
                d = await pl.dokument(int(n))
            except QuellenFehler as err:
                hinweise.append(f"#{n}: {err}"[:200])
                continue
            zieht_um = int(n) in verwaltet and int(v["behalten"]) not in verwaltet and not umzug
            # Aufgaben, Fragen und Zahlung gehen beim Umzug mit – dann darf nur nichts mehr in Arbeit sein
            grund = next((g for x in self._eintraege(int(n)) if (g := self._haelt_fest(x, zieht_um))), "")
            if d.get("archive_serial_number"):
                hinweise.append(f"#{n} hat eine Archivnummer – nicht gelöscht")
            elif grund:
                hinweise.append(f"#{n} {grund} – nicht gelöscht")
            else:
                weg.append(d)
                umzug = int(n) if zieht_um else umzug
        geloescht: list[int] = []
        drive = 0
        if weg:
            try:
                werte = R.doppel_werte(behalten, weg)
                if werte:
                    await pl.aendern(int(v["behalten"]), werte)
                for d in weg:
                    nr = int(d["id"])
                    for notiz in await pl.notizen_lesen(nr):
                        await pl.notiz(int(v["behalten"]), f"(aus #{nr}) {notiz}"[:2000])
                    await pl.loeschen(nr)
                    geloescht.append(nr)
                    if nr == umzug:
                        self._umziehen(v, nr)
                    else:
                        drive += await self._eintraege_weg(nr)
            except QuellenFehler as err:
                hinweise.append(str(err)[:200])
        if geloescht:
            v["geloescht"] = ([] if v.get("wieder_da") else list(v.get("geloescht") or [])) + geloescht
            v.pop("wieder_da", None)
        if not geloescht:
            return not hinweise, "; ".join(hinweise) or "Die Kopie war schon weg.", 0
        text = (f"{len(geloescht)} Kopie{'' if len(geloescht) == 1 else 'n'} von „{txt(behalten.get('title'), 80)}“ in "
                "den Papierkorb von Paperless gelegt")
        if drive:
            text += " – die Datei in Synology Drive bleibt" if drive == 1 else " – die Dateien in Synology Drive bleiben"
        return not hinweise, text + (f" ({'; '.join(hinweise)})." if hinweise else "."), len(geloescht)

    def _umziehen(self, v: dict[str, Any], nr: int) -> None:
        """Ab 1.120.0: Der Eintrag einer gelöschten Kopie (Auswertung, Aufgaben, Zahlung) zeigt auf das behaltene
        Dokument, das der Assistent bisher nicht führte."""
        for d in self._eintraege(nr):
            d["paperless_id"] = int(v["behalten"])
            v.setdefault("umgezogen", []).append([d["id"], nr])
        self.kern._abgleich_planen()  # noqa: SLF001

    def _umzug_zurueck(self, v: dict[str, Any]) -> None:
        for kennung, nr in v.pop("umgezogen", None) or []:
            if d := self.kern.daten["dokumente"].get(kennung):
                d["paperless_id"] = nr

    async def _eintraege_weg(self, nr: int) -> int:
        """Einträge einer gelöschten Kopie aus der Liste nehmen; Zahl der Dateien, die in Synology Drive bleiben."""
        ablage = self.kern.daten["doppel_entfernt"]
        drive = 0
        for d in self._eintraege(nr):
            ablage.pop(d["id"], None)
            ablage[d["id"]] = {"zeit": _iso(), "dok": copy.deepcopy({k: x for k, x in d.items() if k != "zahlung"})}
            drive += bool(d.get("drive_pfad"))
            await self.kern._aus_liste(d)  # noqa: SLF001
        while len(ablage) > DOPPEL_MERKEN:
            ablage.pop(next(iter(ablage)))
        self.kern._abgleich_planen()  # noqa: SLF001 – eine Zahlung der Kopie findet jetzt zum behaltenen Dokument
        return drive

    def _eintraege_zurueck(self, nummern: list[int]) -> None:
        """„Rückgängig“: die Einträge der Kopien wieder in die Liste – die Zahlung sucht der Abgleich neu."""
        ablage = self.kern.daten["doppel_entfernt"]
        for kennung, x in list(ablage.items()):
            if x["dok"].get("paperless_id") not in nummern:
                continue
            ablage.pop(kennung)
            if not self._eintraege(int(x["dok"]["paperless_id"])):
                self.kern.daten["dokumente"][kennung] = {**x["dok"], "lokal": ""}
        self.kern._abgleich_planen()  # noqa: SLF001

    def fehlgeschlagene_oeffnen(self) -> None:
        """Bis 1.100.1 galten Vorschläge als übernommen, obwohl nichts gelöscht wurde („führt der peBs Assistent“) –
        beim Laden wieder öffnen, damit „Übernehmen“ sie jetzt wirklich umsetzt."""
        for f in self.kern.daten["fragen"].values():
            for a in f.get("auftraege") or []:
                for v in (a.get("paperless_plan") or {}).get("vorschlaege") or []:
                    if v.get("art") == "doppel" and v.get("erledigt") and not v.get("geloescht") \
                            and "führt der peBs Assistent" in str(v.get("ergebnis") or ""):
                        for k in ("erledigt", "ergebnis", "geloescht"):
                            v.pop(k, None)
