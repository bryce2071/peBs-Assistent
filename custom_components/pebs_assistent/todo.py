"""To-do-Liste „Zu tun“: Aufgaben aus den ausgewerteten Dokumenten – abhaken, Frist ändern, umbenennen, löschen."""

from __future__ import annotations

from datetime import date, datetime, timedelta
from typing import Any

from homeassistant.components.todo import TodoItem, TodoItemStatus, TodoListEntity, TodoListEntityFeature
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers.dispatcher import async_dispatcher_connect
from homeassistant.helpers.entity_platform import AddEntitiesCallback
from homeassistant.util import dt as dt_util

from .const import DOMAIN, SIGNAL_NEU
from .logik import AUFGABE_NICHT_GEMACHT, AUFGABE_STATUS_TEXT, aufgabe_spaeter
from .sensor import geraet

ERLEDIGTE_TAGE = 30  # so lange bleiben abgehakte Aufgaben in der Liste sichtbar


async def async_setup_entry(hass: HomeAssistant, entry: Any, async_add_entities: AddEntitiesCallback) -> None:
    async_add_entities([ZuTunListe(entry.runtime_data, entry.entry_id)])


def _datum(wert: Any) -> date | None:
    try:
        return date.fromisoformat(str(wert)[:10]) if wert else None
    except ValueError:
        return None


class ZuTunListe(TodoListEntity):
    _attr_has_entity_name = True
    _attr_should_poll = False
    _attr_translation_key = "zu_tun"
    _attr_icon = "mdi:clipboard-text-clock-outline"
    _attr_supported_features = (TodoListEntityFeature.UPDATE_TODO_ITEM | TodoListEntityFeature.DELETE_TODO_ITEM
                                | TodoListEntityFeature.SET_DUE_DATE_ON_ITEM)

    def __init__(self, kern: Any, entry_id: str) -> None:
        self._kern = kern
        self._attr_unique_id = f"{entry_id}_zu_tun_liste"
        self._attr_device_info = geraet(entry_id)
        self.entity_id = f"todo.{DOMAIN}_zu_tun"

    async def async_added_to_hass(self) -> None:
        self.async_on_remove(async_dispatcher_connect(self.hass, SIGNAL_NEU, self._neu))

    @callback
    def _neu(self) -> None:
        self.async_write_ha_state()

    @property
    def todo_items(self) -> list[TodoItem]:
        grenze = (dt_util.now() - timedelta(days=ERLEDIGTE_TAGE)).isoformat()
        heute = dt_util.now().date()
        offen, fertig = [], []
        for a in self._kern.aufgaben_liste():
            if a.get("erledigt") and str(a["erledigt"]) < grenze:
                continue
            if aufgabe_spaeter(a, heute):  # zurückgestellt („später“, ab 1.61.0): erst ab ihrem Tag wieder hier
                continue
            beschreibung = a["dok_titel"] + (f" – {a['dok_absender']}" if a.get("dok_absender") else "")
            beschreibung += " · " + ("muss" if a.get("stufe") == "muss" else "sollte")
            # ab 1.59.0 auch die Abschlüsse ohne Tun: abgehakt, aber mit „ignoriert“ usw. dahinter
            if a.get("status") in ("zu_pruefen", "zu_klaeren", "wartet", *AUFGABE_NICHT_GEMACHT):
                beschreibung += " · " + AUFGABE_STATUS_TEXT[a["status"]]
            if a.get("dok_vergleich"):  # Beitrag, Preis, Abschlag: vorher → nachher
                beschreibung += f"\n{a['dok_vergleich']}"
            if a.get("notiz"):
                beschreibung += f"\n{a['notiz']}"
            eintrag = TodoItem(
                uid=f"{a['dok']}:{a['id']}", summary=a["text"],
                status=TodoItemStatus.COMPLETED if a.get("erledigt") else TodoItemStatus.NEEDS_ACTION,
                due=_datum(a.get("bis")), description=beschreibung,
            )
            (fertig if a.get("erledigt") else offen).append((a, eintrag))
        offen.sort(key=lambda x: (x[0].get("bis") or "9999-99-99", 0 if x[0].get("stufe") == "muss" else 1))
        fertig.sort(key=lambda x: str(x[0].get("erledigt")), reverse=True)
        return [e for _a, e in offen + fertig]

    def _aufgabe(self, uid: str) -> tuple[str, str, dict[str, Any]] | None:
        dok_id, _, aufgabe_id = str(uid or "").partition(":")
        for a in self._kern.aufgaben_liste():
            if a["dok"] == dok_id and a["id"] == aufgabe_id:
                return dok_id, aufgabe_id, a
        return None

    async def async_update_todo_item(self, item: TodoItem) -> None:
        treffer = self._aufgabe(item.uid or "")
        if treffer is None:
            raise ValueError("Unbekannte Aufgabe")
        dok_id, aufgabe_id, a = treffer
        daten: dict[str, Any] = {"id": dok_id, "aufgabe": aufgabe_id,
                                 "erledigt": item.status == TodoItemStatus.COMPLETED}
        if item.summary and item.summary != a["text"]:
            daten["text"] = item.summary
        faellig = item.due.date() if isinstance(item.due, datetime) else item.due
        if faellig != _datum(a.get("bis")):
            daten["bis"] = faellig.isoformat() if faellig else ""
        self._kern.aufgabe_aendern(daten)

    async def async_delete_todo_items(self, uids: list[str]) -> None:
        for uid in uids:
            if treffer := self._aufgabe(uid):
                self._kern.aufgabe_aendern({"id": treffer[0], "aufgabe": treffer[1], "geloescht": True})
