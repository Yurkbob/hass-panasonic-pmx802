"""Сенсор текущего источника воспроизведения для Panasonic SC-PMX802."""
from __future__ import annotations

from homeassistant.components.sensor import SensorEntity
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers.entity_platform import AddEntitiesCallback
from homeassistant.helpers.event import async_track_state_change_event
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from .const import CONF_CAST_ENTITY, DOMAIN

SOURCE_ICONS = {
    "CD": "mdi:disc",
    "USB": "mdi:usb",
    "Bluetooth": "mdi:bluetooth",
    "FM": "mdi:radio",
    "DAB+": "mdi:radio-tower",
    "PC": "mdi:desktop-tower",
    "Optical": "mdi:audio-video",
    "Network": "mdi:lan",
    "Internet Radio": "mdi:radio-tower",
    "Chromecast": "mdi:cast-audio",
    "AUX": "mdi:audio-input-rca",
    "Standby": "mdi:power-standby",
}

async def async_setup_entry(
    hass: HomeAssistant, entry: ConfigEntry, async_add_entities: AddEntitiesCallback
) -> None:
    coordinator = hass.data[DOMAIN][entry.entry_id]
    cast_entity = entry.options.get(CONF_CAST_ENTITY) or entry.data.get(CONF_CAST_ENTITY)
    async_add_entities([PanasonicSourceSensor(coordinator, entry, cast_entity)])

class PanasonicSourceSensor(CoordinatorEntity, SensorEntity):
    """Отображает активный источник воспроизведения (включая Chromecast / Internet Radio)."""

    _attr_has_entity_name = True
    _attr_name = "Источник"

    def __init__(self, coordinator, entry: ConfigEntry, cast_entity: str | None) -> None:
        super().__init__(coordinator)
        self._cast_entity = cast_entity
        self._attr_unique_id = f"{entry.entry_id}_source"
        self._attr_device_info = {"identifiers": {(DOMAIN, entry.entry_id)}}

    async def async_added_to_hass(self) -> None:
        await super().async_added_to_hass()
        if self._cast_entity:
            self.async_on_remove(
                async_track_state_change_event(
                    self.hass, [self._cast_entity], self._handle_cast_update
                )
            )

    @callback
    def _handle_cast_update(self, event) -> None:
        self.async_write_ha_state()

    @property
    def native_value(self) -> str:
        if not self.coordinator.data.get("power"):
            return "Standby"
        src = self.coordinator.data.get("source") or "Network"
        if src == "Network":
            if self._cast_entity and (cast := self.hass.states.get(self._cast_entity)):
                if cast.state in ("playing", "paused", "buffering"):
                    return "Chromecast"
            if self.coordinator.data.get("net_is_radio"):
                return "Internet Radio"
        return src

    @property
    def icon(self) -> str:
        return SOURCE_ICONS.get(self.native_value, "mdi:import")
