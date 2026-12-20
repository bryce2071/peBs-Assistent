"""Werte lesen lassen (ab 1.48.0) – der Home-Assistant-Teil (Regeln und Prüfung in ``logik.py``, Bilder in
``seiten.py``).

Ablauf: Eine andere peBs-Integration (z. B. peBs Gehaltsabrechnungen) ruft ``werte_lesen`` (aktion neu) mit einem
Paperless-Dokument und den Feldern auf, die ihre Texterkennung nicht lesen konnte. Der Auftrag wird wie eine Frage
aus einer anderen peBs-Karte gespeichert (``daten["fragen"]``, je Eintrag herkunft und schluessel) – mit ``lesen``
(paperless_id, felder, hinweis). ``offene_auftraege`` holt dazu das Original aus Paperless, schneidet die Seiten in
Bilder und legt sie auf freie Plätze (Bild-Entitäten ``image.pebs_assistent_seite_N``); Claude bekommt
``werte_lesen`` (anleitung, hinweis, felder, bilder, text) und sieht die Bilder mit ``ha_get_camera_image`` an.
``auftrag_speichern`` mit ``werte`` (und ``unsicher``) prüft die Werte (Fehler gehen an Claude zurück) und speichert
sie am Auftrag; danach sind die Plätze wieder frei, und das Ereignis ``pebs_assistent_werte_gelesen`` (herkunft,
schluessel, auftrag, anzahl – ohne Werte) meldet die Antwort. Die Integration holt die Werte mit ``werte_lesen``
(aktion stand) ab. Die Karte des Assistenten zeigt diese Aufträge nicht (Werte bleiben bei der Integration).
"""

from __future__ import annotations

import logging
from datetime import datetime
from typing import Any

from homeassistant.core import callback
from homeassistant.util import dt as dt_util

from . import logik, seiten
from .const import (
    AUFTRAG_UHRZEITEN,
    DOMAIN,
    EREIGNIS_WERTE,
    LESEN_PLAETZE,
    LESEN_PLATZ_S,
    LESEN_TEXT_MAX,
    MAX_AUFTRAEGE_JE_DOKUMENT,
)
from .logik import maskieren, mehrzeilig, txt
from .quellen import Paperless, QuellenFehler

_LOGGER = logging.getLogger(__name__)
OFFEN = ("geplant", "faellig", "laeuft")


def _iso() -> str:
    return dt_util.now().isoformat(timespec="seconds")


class WerteLesen:
    """Aufträge „Werte lesen“ und die Plätze für die Seitenbilder."""

    def __init__(self, kern: Any) -> None:
        self.kern = kern
        self.hass = kern.hass
        self._plaetze: dict[int, dict[str, Any]] = {}  # Platz → auftrag, jpeg, teil, seit (nur im Speicher)
        self._entitaeten: dict[int, Any] = {}
        self._frei: dict[int, bytes] = {}  # Platzhalter je Platz
        self._vorrat: dict[str, list[dict[str, Any]]] = {}  # geschnittene Seiten, die auf freie Plätze warten

    # ------------------------------------------------------------ Bild-Entitäten

    @callback
    def anmelden(self, nr: int, entitaet: Any) -> None:
        self._entitaeten[nr] = entitaet

    @callback
    def abmelden(self, nr: int) -> None:
        self._entitaeten.pop(nr, None)

    async def bild(self, nr: int) -> bytes | None:
        """Inhalt eines Platzes (JPEG) – frei: ein kleines Bild „Platz N ist frei“."""
        platz = self._plaetze.get(nr)
        if platz is not None:
            return platz["jpeg"]
        if nr not in self._frei:
            try:
                self._frei[nr] = await self.hass.async_add_executor_job(seiten.platzhalter,
                                                                        f"Platz {nr} ist frei – nichts zu lesen")
            except Exception:  # noqa: BLE001 – ohne Pillow kein Platzhalter
                return None
        return self._frei[nr]

    def platz_info(self, nr: int) -> dict[str, Any]:
        """Für die Attribute der Entität – ohne Inhalt."""
        platz = self._plaetze.get(nr)
        return {"belegt": platz is not None, "teil": platz["teil"] if platz else ""}

    @callback
    def _melden(self, nummern: set[int]) -> None:
        for nr in nummern:
            if (e := self._entitaeten.get(nr)) is not None:
                e.neu()

    @callback
    def freigeben(self, auftrag_id: str | None = None, jetzt: datetime | None = None) -> None:
        """Plätze eines Auftrags freigeben – ohne auftrag_id alle, deren Auftrag nicht mehr läuft oder die zu alt
        sind."""
        weg: set[int] = set()
        for nr, platz in list(self._plaetze.items()):
            if auftrag_id is not None:
                if platz["auftrag"] == auftrag_id:
                    weg.add(nr)
                continue
            a, _f = self.kern._auftrag_finden(platz["auftrag"])  # noqa: SLF001
            zu_alt = jetzt is not None and (jetzt - platz["seit"]).total_seconds() > LESEN_PLATZ_S
            if a is None or a.get("status") != "laeuft" or zu_alt:
                weg.add(nr)
        for nr in weg:
            self._plaetze.pop(nr, None)
        if auftrag_id is not None:
            self._vorrat.pop(auftrag_id, None)
        else:  # Vorrat nur für Aufträge, die noch auf Claude warten
            for kennung in list(self._vorrat):
                a, _f = self.kern._auftrag_finden(kennung)  # noqa: SLF001
                if a is None or a.get("status") not in OFFEN:
                    self._vorrat.pop(kennung, None)
        self._melden(weg)

    # ------------------------------------------------------------ Dienst werte_lesen

    async def dienst(self, daten: dict[str, Any]) -> dict[str, Any]:
        aktion = txt(daten.get("aktion") or "neu", 20).lower()
        if aktion == "neu":
            return self._neu(daten)
        if aktion == "stand":
            return self._stand(daten)
        if aktion == "abbrechen":
            return self._abbrechen(daten)
        return {"ok": False, "fehler": f"Unbekannte Aktion „{aktion}“ – neu, stand oder abbrechen."}

    @callback
    def _neu(self, daten: dict[str, Any]) -> dict[str, Any]:
        werte, fehler = self.kern.frage_werte(daten)
        if fehler:
            return {"ok": False, "fehler": fehler}
        try:
            pid = int(daten.get("paperless_id"))
        except (TypeError, ValueError):
            pid = 0
        if pid <= 0:
            return {"ok": False, "fehler": "paperless_id fehlt – welches Dokument soll Claude lesen?"}
        art = txt(daten.get("art"), 20).lower()
        if art not in ("", "werte", "einkauf", "labor"):
            return {"ok": False, "fehler": "art: werte (Standard), einkauf (Kassenzettel für peBs Einkäufe) oder labor "
                                           "(Laborbefund für peBs Laborwerte)."}
        felder = logik.werte_felder_sauber(daten.get("felder"))
        if not felder and art not in ("einkauf", "labor"):
            return {"ok": False, "fehler": "felder fehlt – Liste mit key, name, typ (zahl, text, datum, monat, jahr)."}
        hinweis = mehrzeilig(daten.get("hinweis"), 2000)
        jetzt = dt_util.now()
        wann, zeitpunkt, fehler = logik.auftrag_faellig(daten.get("wann") or "lauf", daten.get("stunden"), jetzt,
                                                       AUFTRAG_UHRZEITEN)
        if fehler:
            return {"ok": False, "fehler": fehler}
        f = self.kern.frage_holen(werte)
        lesen = {"paperless_id": pid, "felder": felder, "hinweis": hinweis}
        if art in ("einkauf", "labor"):  # ganzer Kassenzettel (ab 1.51.0) bzw. Laborbefund (ab 1.74.0) statt Werten
            lesen["art"] = art
        offen = next((a for a in reversed(f["auftraege"]) if a.get("lesen") and a.get("status") in OFFEN), None)
        if offen is not None:  # schon beauftragt: nur die Angaben auffrischen
            offen["lesen"] = lesen
            self.kern._speichern()  # noqa: SLF001
            return {"ok": True, "frage": f["id"], "auftrag": offen["id"], "schon": True}
        text = txt(daten.get("text"), 300) or (txt(f"Kassenzettel lesen: {txt(daten.get('titel'), 120)}", 300)
                                               if art == "einkauf" else
                                               txt(f"Laborbefund lesen: {txt(daten.get('titel'), 120)}", 300)
                                               if art == "labor" else
                                               txt(f"Werte lesen: {', '.join(x['name'] for x in felder)}", 300))
        a = self.kern.auftrag_neu(text, wann, zeitpunkt)
        a["lesen"] = lesen
        f["auftraege"].append(a)
        del f["auftraege"][:-MAX_AUFTRAEGE_JE_DOKUMENT]
        self.kern._fragen_kuerzen()  # noqa: SLF001
        self.kern._speichern()  # noqa: SLF001
        if wann == "sofort":
            self.kern._sofort_planen()  # noqa: SLF001
        return {"ok": True, "frage": f["id"], "auftrag": a["id"]}

    @callback
    def _stand(self, daten: dict[str, Any]) -> dict[str, Any]:
        """Für die Integration: je Eintrag der neueste Lese-Auftrag mit Status und – wenn beantwortet – den Werten."""
        herkunft = txt(daten.get("herkunft"), 60)
        if not herkunft:
            return {"ok": False, "fehler": "herkunft fehlt."}
        nur = {str(x).strip().lower() for x in daten.get("schluessel") or []} \
            if isinstance(daten.get("schluessel"), list) else set()
        eintraege = []
        # Kassenzettel, die auch als Dokument im Assistenten liegen (ab 1.51.1): Kennung mitgeben, damit peBs Einkäufe
        # und peBs Kontoauszüge den Kassenzettel hier öffnen können (statt nur über Paperless)
        dok_zu_pl: dict[int, str] = {}
        person_zu_pl: dict[int, str] = {}  # ab 1.74.0 für Laborbefunde: für wen das Dokument hier ist
        for d in (self.kern.daten.get("dokumente") or {}).values():
            pid = d.get("paperless_id")
            if isinstance(pid, int) and not isinstance(pid, bool) and d.get("id"):
                dok_zu_pl.setdefault(pid, str(d["id"]))
                person_zu_pl.setdefault(pid, logik.person_von(d)["name"])
        for f in self.kern._fragen():  # noqa: SLF001
            if f.get("herkunft") != herkunft or (nur and f.get("schluessel") not in nur):
                continue
            liste = [a for a in f.get("auftraege") or [] if a.get("lesen")]
            if not liste:
                continue
            a = liste[-1]
            eintraege.append({
                "schluessel": f.get("schluessel"), "auftrag": a["id"], "status": a.get("status"),
                "erstellt": a.get("erstellt"), "beantwortet": a.get("beantwortet") or "",
                "paperless_id": a["lesen"].get("paperless_id"), "werte": dict(a.get("werte") or {}),
                "unsicher": list(a.get("unsicher") or []), "antwort": a.get("antwort") or "",
                "fehler": a.get("fehler") or "",
                **({"art": "einkauf", "einkauf": a.get("einkauf"), "einkauf_pruefung": a.get("einkauf_pruefung"),
                    "dok": dok_zu_pl.get(a["lesen"].get("paperless_id"), "")}
                   if a["lesen"].get("art") == "einkauf" else {}),
                **({"art": "labor", "labor": a.get("labor"), "dok": dok_zu_pl.get(a["lesen"].get("paperless_id"), ""),
                    "person": person_zu_pl.get(a["lesen"].get("paperless_id"), "")}
                   if a["lesen"].get("art") == "labor" else {}),
            })
        return {"ok": True, "eintraege": eintraege, "sofort": self.kern.start.aktiv,
                "naechster_lauf": self.kern.naechster_lauf_iso()}

    @callback
    def _abbrechen(self, daten: dict[str, Any]) -> dict[str, Any]:
        herkunft = txt(daten.get("herkunft"), 60)
        schluessel = txt(daten.get("schluessel"), 40).lower()
        if not herkunft:
            return {"ok": False, "fehler": "herkunft fehlt."}
        anzahl = 0
        for f in self.kern._fragen():  # noqa: SLF001
            if f.get("herkunft") != herkunft or (schluessel and f.get("schluessel") != schluessel):
                continue
            for a in f.get("auftraege") or []:
                if a.get("lesen") and a.get("status") in OFFEN:
                    a.update(status="abgebrochen", abgebrochen=_iso())
                    self.freigeben(a["id"])
                    anzahl += 1
        if anzahl:
            self.kern._speichern()  # noqa: SLF001
        return {"ok": True, "abgebrochen": anzahl}

    @callback
    def abbrechen_fuer(self, paperless_id: int) -> int:
        """Ab 1.54.0: offene Aufträge zu einem Paperless-Dokument abbrechen, gleich aus welcher Integration (das Dokument
        wurde überall gelöscht). Speichern übernimmt der Aufrufer."""
        anzahl = 0
        for f in self.kern._fragen():  # noqa: SLF001
            for a in f.get("auftraege") or []:
                lesen = a.get("lesen") or {}
                if lesen and str(lesen.get("paperless_id")) == str(paperless_id) and a.get("status") in OFFEN:
                    a.update(status="abgebrochen", abgebrochen=_iso())
                    self.freigeben(a["id"])
                    anzahl += 1
        return anzahl

    # ------------------------------------------------------------ Für die Claude-Aufgabe

    async def kontext(self, a: dict[str, Any], pl: Paperless) -> dict[str, Any] | None:
        """werte_lesen für offene_auftraege: Seiten als Bilder auf freie Plätze, dazu Felder, Hinweis und Text.
        None = gerade nicht genug Plätze frei (kommt mit dem nächsten Abruf)."""
        lesen = a["lesen"]
        pid = int(lesen["paperless_id"])
        self.freigeben(jetzt=dt_util.now())
        frei = [nr for nr in range(1, LESEN_PLAETZE + 1) if nr not in self._plaetze]
        if not frei:
            return None
        meta = await pl.dokument(pid)
        inhalt = maskieren(str(meta.get("content") or ""))
        # das Ende zählt mit – dort steht etwa der Auszahlungsbetrag
        text, gekuerzt = logik.text_kuerzen(inhalt, LESEN_TEXT_MAX - 1500, 1500)
        hinweis_bilder = ""
        teile = self._vorrat.get(a["id"])
        if teile is None:
            teile = []
            try:
                daten, _typ, _name = await pl.laden(pid, original=True)
                teile = await self.hass.async_add_executor_job(seiten.teile, daten)
            except seiten.SeitenFehler as err:
                hinweis_bilder = str(err)
            except QuellenFehler as err:
                hinweis_bilder = f"Original nicht abrufbar: {err}"
        if len(teile) > len(frei):
            if len(frei) < LESEN_PLAETZE:  # andere Seiten liegen noch auf Plätzen – mit dem nächsten Abruf
                self._vorrat[a["id"]] = teile
                return None
            teile = teile[:len(frei)]
        self._vorrat.pop(a["id"], None)
        jetzt = dt_util.now()
        bilder = []
        belegt: set[int] = set()
        for nr, teil in zip(frei, teile, strict=False):
            self._plaetze[nr] = {"auftrag": a["id"], "jpeg": teil["jpeg"], "teil": seiten.bezeichnung(teil),
                                 "seit": jetzt}
            belegt.add(nr)
            bilder.append({"bild": self._entity_id(nr), "seite": teil["seite"], "teil": seiten.bezeichnung(teil)})
        self._melden(belegt)
        if not teile and not hinweis_bilder:
            hinweis_bilder = "Keine Seite ist ein Scan – die Werte stehen im text."
        aus = {
            "anleitung": logik.WERTE_ANLEITUNG, "hinweis": lesen.get("hinweis") or "", "felder": lesen["felder"],
            "bilder": bilder, "bilder_hinweis": hinweis_bilder, "titel": txt(meta.get("title"), 128),
            "datum": str(meta.get("created_date") or meta.get("created") or "")[:10], "seiten": meta.get("page_count"),
            "text": text, "text_gekuerzt": gekuerzt,
        }
        if lesen.get("art") == "einkauf":  # ein ganzer Kassenzettel für peBs Einkäufe (ab 1.51.0)
            aus.pop("felder", None)
            aus["anleitung"] = logik.EINKAUF_LESEN_ANLEITUNG
            aus["einkauf_anleitung"] = logik.EINKAUF_ANLEITUNG
            aus["haushalt"] = self.kern._haushalt()  # noqa: SLF001
            if kat := await self.kern._einkauf_kategorien():  # noqa: SLF001
                aus["einkauf_kategorien"], aus["einkauf_konto"] = kat["kategorien"], kat["konto"]
        elif lesen.get("art") == "labor":  # ein Laborbefund für peBs Laborwerte (ab 1.74.0)
            aus.pop("felder", None)
            aus["anleitung"] = logik.LABOR_LESEN_ANLEITUNG
            aus["labor_anleitung"] = logik.LABOR_ANLEITUNG
            aus["haushalt"] = self.kern._haushalt()  # noqa: SLF001
            aus["labor_namen"] = await self.kern._labor_namen() or []  # noqa: SLF001
        return aus

    @staticmethod
    def _entity_id(nr: int) -> str:
        return f"image.{DOMAIN}_seite_{nr}"

    def pruefen(self, a: dict[str, Any], daten: dict[str, Any]) -> tuple[dict[str, Any], list[str], list[str]]:
        return logik.werte_pruefen(daten.get("werte"), daten.get("unsicher"), a["lesen"]["felder"])

    @callback
    def beantwortet(self, a: dict[str, Any], f: dict[str, Any]) -> None:
        """Nach der Antwort: Plätze frei, Ereignis an die Integration (ohne Werte – die holt sie mit stand)."""
        self.freigeben(a["id"])
        self.hass.bus.async_fire(EREIGNIS_WERTE, {
            "herkunft": f.get("herkunft") or "", "schluessel": f.get("schluessel") or "", "auftrag": a["id"],
            "anzahl": len((a.get("einkauf") or {}).get("positionen") or []) if a["lesen"].get("art") == "einkauf"
            else len((a.get("labor") or {}).get("werte") or []) if a["lesen"].get("art") == "labor"
            else sum(1 for v in (a.get("werte") or {}).values() if v is not None)})
