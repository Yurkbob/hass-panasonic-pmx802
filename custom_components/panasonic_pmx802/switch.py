"""Переключатели D.Bass, Surround, Dimmer и High-Res Re-Master."""
from __future__ import annotations

from homeassistant.components.switch import SwitchEntity
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddEntitiesCallback
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from .const import DOMAIN


async def async_setup_entry(
    hass: HomeAssistant, entry: ConfigEntry, async_add_entities: AddEntitiesCallback
) -> None:
    coordinator = hass.data[DOMAIN][entry.entry_id]
    async_add_entities([
        PanasonicAllJoynSwitch(coordinator, entry, "dbass", "SetDBass", "D.Bass", "mdi:speaker-wireless"),
        PanasonicAllJoynSwitch(coordinator, entry, "surround", "SetSurround", "Surround", "mdi:surround-sound"),
        PanasonicAllJoynSwitch(coordinator, entry, "dimmer", "SetDimmer", "Dimmer (Экран)", "mdi:brightness-6"),
        PanasonicAllJoynSwitch(coordinator, entry, "remaster", "SetRemaster", "High-Res Re-Master", "mdi:waveform"),
    ])


class PanasonicAllJoynSwitch(CoordinatorEntity, SwitchEntity):
    """Переключатель функции усилителя."""

    _attr_has_entity_name = True

    def __init__(self, coordinator, entry: ConfigEntry, key: str, cmd: str, name: str, icon: str) -> None:
        super().__init__(coordinator)
        self._key = key
        self._cmd = cmd
        self._attr_name = name
        self._attr_icon = icon
        self._attr_unique_id = f"{entry.entry_id}_{key}"
        self._attr_device_info = {"identifiers": {(DOMAIN, entry.entry_id)}}

    @property
    def is_on(self) -> bool | None:
        return bool(self.coordinator.data.get(self._key))

    async def async_turn_on(self, **kwargs) -> None:
        await self.coordinator.async_send_alljoyn(self._cmd, "AQ==")
        self.coordinator.data[self._key] = True
        self.async_write_ha_state()
        await self.coordinator.async_request_refresh()

    async def async_turn_off(self, **kwargs) -> None:
        await self.coordinator.async_send_alljoyn(self._cmd, "AA==")
        self.coordinator.data[self._key] = False
        self.async_write_ha_state()
        await self.coordinator.async_request_refresh()
