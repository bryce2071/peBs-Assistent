"""Seitenbilder für „Werte lesen“ (ab 1.48.0): image.pebs_assistent_seite_1 … _6.

Während Claude ein Dokument liest, liegt auf jedem Platz ein Teil einer Seite (obere bzw. untere Hälfte); Claude holt
sie mit ``ha_get_camera_image``. Nach der Antwort – spätestens nach ``LESEN_PLATZ_S`` – sind die Plätze wieder frei und
zeigen nur „Platz N ist frei“. Die Entitäten sind ausgeblendet und gehören zur Diagnose; im Verlauf steht nur der
Zeitpunkt der letzten Änderung, nie der Inhalt.
"""

from __future__ import annotations

from typing import Any

from homeassistant.components.image import ImageEntity
from homeassistant.const import EntityCategory
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers.entity_platform import AddEntitiesCallback
from homeassistant.util import dt as dt_util

from .const import DOMAIN, LESEN_PLAETZE
from .sensor import geraet


async def async_setup_entry(hass: HomeAssistant, entry: Any, async_add_entities: AddEntitiesCallback) -> None:
    kern = entry.runtime_data
    async_add_entities([SeiteBild(hass, kern, entry.entry_id, nr) for nr in range(1, LESEN_PLAETZE + 1)])


class SeiteBild(ImageEntity):
    """Ein Platz für ein Seitenbild, das Claude lesen soll."""

    _attr_has_entity_name = True
    _attr_should_poll = False
    _attr_content_type = "image/jpeg"
    _attr_entity_category = EntityCategory.DIAGNOSTIC
    _attr_entity_registry_visible_default = False
    _attr_translation_key = "seite"
    _attr_icon = "mdi:file-image-outline"

    def __init__(self, hass: HomeAssistant, kern: Any, entry_id: str, nr: int) -> None:
        super().__init__(hass)
        self._kern = kern
        self._nr = nr
        self._attr_unique_id = f"{entry_id}_seite_{nr}"
        self._attr_translation_placeholders = {"nr": str(nr)}
        self._attr_device_info = geraet(entry_id)
        self._attr_image_last_updated = dt_util.utcnow()
        self.entity_id = f"image.{DOMAIN}_seite_{nr}"

    async def async_added_to_hass(self) -> None:
        self._kern.lesen.anmelden(self._nr, self)

    async def async_will_remove_from_hass(self) -> None:
        self._kern.lesen.abmelden(self._nr)

    @callback
    def neu(self) -> None:
        """Inhalt hat sich geändert: neuer Zeitpunkt, damit Home Assistant das Bild nicht aus dem Zwischenspeicher
        nimmt."""
        self._attr_image_last_updated = dt_util.utcnow()
        self.async_write_ha_state()

    async def async_image(self) -> bytes | None:
        return await self._kern.lesen.bild(self._nr)

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        return self._kern.lesen.platz_info(self._nr)
