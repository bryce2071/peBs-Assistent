"""Sensoren: offene Aufgaben (zu tun), Dokumente in Arbeit, offene Rezepte und was zu überweisen ist – für
Dashboard-Kacheln und eigene Automationen."""

from __future__ import annotations

from typing import Any

from homeassistant.components.sensor import SensorEntity
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers.device_registry import DeviceEntryType, DeviceInfo
from homeassistant.helpers.entity_platform import AddEntitiesCallback
from homeassistant.util import dt as dt_util

from .const import DOMAIN, NAME, VERSION
from .logik import aufgabe_spaeter, naechste_frist


def geraet(entry_id: str) -> DeviceInfo:
    return DeviceInfo(identifiers={(DOMAIN, entry_id)}, name=NAME, manufacturer="peBs", model="Dokumente",
                      entry_type=DeviceEntryType.SERVICE, sw_version=VERSION)


async def async_setup_entry(hass: HomeAssistant, entry: Any, async_add_entities: AddEntitiesCallback) -> None:
    kern = entry.runtime_data
    async_add_entities([ZuTunSensor(kern, entry.entry_id), InArbeitSensor(kern, entry.entry_id),
                        RezepteSensor(kern, entry.entry_id), ZuUeberweisenSensor(kern, entry.entry_id)])


class _Basis(SensorEntity):
    _attr_has_entity_name = True
    _attr_should_poll = False

    def __init__(self, kern: Any, entry_id: str, schluessel: str) -> None:
        self._kern = kern
        self._attr_unique_id = f"{entry_id}_{schluessel}"
        self._attr_translation_key = schluessel
        self._attr_device_info = geraet(entry_id)
        self.entity_id = f"sensor.{DOMAIN}_{schluessel}"

    async def async_added_to_hass(self) -> None:
        self.async_on_remove(self._kern.werte.anmelden(self._neu))

    @callback
    def _neu(self) -> None:
        self.async_write_ha_state()


class ZuTunSensor(_Basis):
    """Anzahl offener Aufgaben aus ausgewerteten Dokumenten (muss + sollte)."""

    _attr_icon = "mdi:clipboard-check-outline"
    _attr_native_unit_of_measurement = "Aufgaben"
    # Aufgabentexte nicht in die Datenbank (Verlauf) schreiben
    _unrecorded_attributes = frozenset({"aufgaben"})

    def __init__(self, kern: Any, entry_id: str) -> None:
        super().__init__(kern, entry_id, "zu_tun")

    @property
    def native_value(self) -> int:
        z = self._kern.werte.zaehler()
        return int(z["muss"] + z["sollte"])

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        z = self._kern.werte.zaehler()
        heute = dt_util.now().date()
        # ohne zurückgestellte („später“, ab 1.61.0) – die zählen in „spaeter“
        offen = [a for a in self._kern.werte.aufgaben() if not a.get("erledigt") and not aufgabe_spaeter(a, heute)]
        offen.sort(key=lambda a: (a.get("bis") or "9999-99-99", 0 if a.get("stufe") == "muss" else 1))
        return {
            "muss": z["muss"], "sollte": z["sollte"], "spaeter": z["spaeter"], "naechste_frist": z["naechste_frist"],
            "zahlungen_zu_bestaetigen": z["zahlung_vorschlaege"],
            "aufgaben": [{"text": a["text"], "bis": a.get("bis"), "stufe": a.get("stufe"), "dokument": a["dok_titel"]}
                         for a in offen[:15]],
        }


class InArbeitSensor(_Basis):
    """Dokumente, die gerade übertragen werden oder auf die Auswertung warten."""

    _attr_icon = "mdi:file-document-refresh-outline"
    _attr_native_unit_of_measurement = "Dokumente"
    # ab 1.95.0: wo Fragen an Claude offen sind – nur für peBs Menü-Zahlen, nicht in den Verlauf
    _unrecorded_attributes = frozenset({"claude_orte", "claude_schluessel", "claude_reiter", "fehler_dokumente"})

    def __init__(self, kern: Any, entry_id: str) -> None:
        super().__init__(kern, entry_id, "in_arbeit")

    @property
    def native_value(self) -> int:
        z = self._kern.werte.zaehler()
        return int(z["in_arbeit"] + z["wartet"])

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        z = self._kern.werte.zaehler()
        lauf = self._kern.daten.get("lauf") or {}
        sofort = self._kern.sofort_status()
        frist = None
        for dok in self._kern.daten["dokumente"].values():
            f = naechste_frist(dok)
            if f and (frist is None or f < frist):
                frist = f
        return {
            "uebertragen": z["in_arbeit"], "bei_paperless": z["bei_paperless"], "wartet_auf_auswertung": z["wartet"],
            "mit_fehler": z["fehler"], "fehler_dokumente": self._kern.fehler_dokumente(),
            "dokumente": z["dokumente"],
            # ab 1.86.0: wie die Zahlen an den Reitern „Dokumente“ und „E-Mails“ – für peBs Menü-Zahlen
            "dokumente_offen": z["dokumente"] - z["abgeschlossen"], "mails_neu": z["mails_neu"],
            "letzte_auswertung": lauf.get("zeit"), "letzte_auswertung_text":
            lauf.get("text"), "sofort_start": sofort["aktiv"], "sofort_fehler": sofort["fehler"],
            "naechste_frist": frist, "einsortieren": self._kern.einsortieren, "version": VERSION,
            "rueckfragen": z["rueckfragen"], "antworten_neu": z["antworten_neu"],
            # ab 1.95.0: Fragen an Claude, bis die Antwort gesehen ist – gesamt und je Ort/Eintrag (peBs Menü-Zahlen)
            # ab 1.105.0: offene Fragen unter „Paperless aufräumen“ und Zeit der letzten Prüfung
            "paperless_offen": z["paperless_offen"], "paperless_stand": self._kern.ordnung.daten["zeit"] or None,
            "claude_offen": z["claude_offen"], "claude_orte": z["claude_orte"],
            "claude_schluessel": z["claude_schluessel"],
            "claude_reiter": z["claude_reiter"],
            "naechster_lauf": self._kern.naechster_lauf_iso() or None,
        }


class RezepteSensor(_Basis):
    """Offene Rezepte der Rezeptliste (E-Rezepte aus Auswertung, Teilen und von Hand) mit dem nächsten Ablauf."""

    _attr_icon = "mdi:pill"
    _attr_native_unit_of_measurement = "Rezepte"
    # Medikamente nicht in die Datenbank (Verlauf) schreiben
    _unrecorded_attributes = frozenset({"rezepte"})

    def __init__(self, kern: Any, entry_id: str) -> None:
        super().__init__(kern, entry_id, "rezepte")

    @property
    def native_value(self) -> int:
        return int(self._kern.werte.zaehler()["rezepte_offen"])

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        z = self._kern.werte.zaehler()
        offen = [r for r in self._kern.rezepte_anzeige() if r.get("status") != "eingeloest"]
        return {
            "bald": z["rezepte_bald"], "abgelaufen": z["rezepte_abgelaufen"],
            "naechster_ablauf": z["rezepte_naechster_ablauf"],
            "rezepte": [{"medikament": r["titel"], "einloesbar_bis": r.get("einloesbar_bis") or None,
                         "tage": r.get("tage"), "stand": r["stand"], "fuer": r.get("fuer") or ""} for r in offen[:15]],
        }


class ZuUeberweisenSensor(_Basis):
    """Was zu überweisen ist (Reiter Zahlungen): offene und überfällige Rechnungen und Zahlungsaufgaben aus Dokumenten
    und Mails, teilweise bezahlte mit dem Rest – mit Summe, nächster Fälligkeit und was zu prüfen ist."""

    _attr_icon = "mdi:bank-transfer-out"
    _attr_native_unit_of_measurement = "Zahlungen"
    # Empfänger und Beträge nicht in die Datenbank (Verlauf) schreiben
    _unrecorded_attributes = frozenset({"liste"})

    def __init__(self, kern: Any, entry_id: str) -> None:
        super().__init__(kern, entry_id, "zu_ueberweisen")

    @property
    def native_value(self) -> int:
        return int(self._kern.werte.zahlungen()["anzahl"])

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        u = self._kern.werte.zahlungen()
        return {
            "summe": u["summe"], "ohne_betrag": u["ohne_betrag"], "ueberfaellig": u["ueberfaellig"],
            "naechste_faelligkeit": u["naechste_faelligkeit"], "zu_bestaetigen": u["zu_bestaetigen"],
            "buchung_fehlt": u["buchung_fehlt"], "bezahlt_markiert": u["markiert"], "erwartet": u["erwartet"],
            "ohne_buchung": u["ohne_buchung"],  # ab 1.90.0: Buchung überfällig, nicht gefunden
            "lastschriften": u["lastschriften"],  # ab 1.99.0: Gruppe „Lastschriften & Gutschriften“
            "doppelt": u["doppelt"],  # ab 1.63.0: als doppelt aussortiert
            "kontoauszuege_bis": u["bis"], "kontoauszuege_ab": u["ab"], "vermutlich_erledigt": u["vermutlich"],
            "liste": u["liste"],
        }
