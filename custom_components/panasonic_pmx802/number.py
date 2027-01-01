"""Ползунки регулировки тембра Bass и Treble (-4..+4)."""
from __future__ import annotations

import asyncio
import base64

from homeassistant.components.number import NumberEntity, NumberMode
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers.entity_platform import AddEntitiesCallback
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from .const import DOMAIN

async def async_setup_entry(
    hass: HomeAssistant, entry: ConfigEntry, async_add_entities: AddEntitiesCallback
) -> None:
    coordinator = hass.data[DOMAIN][entry.entry_id]
    async_add_entities([
        PanasonicToneNumber(coordinator, entry, "bass", "Низкие (Bass)", "mdi:sine-wave"),
        PanasonicToneNumber(coordinator, entry, "treble", "Высокие (Treble)", "mdi:waveform"),
    ])

class PanasonicToneNumber(CoordinatorEntity, NumberEntity):
    """Регулятор тембра (-4..+4) с двусторонней синхронизацией."""

    _attr_has_entity_name = True
    _attr_native_min_value = -4.0
    _attr_native_max_value = 4.0
    _attr_native_step = 1.0
    _attr_mode = NumberMode.SLIDER

    def __init__(self, coordinator, entry: ConfigEntry, key: str, name: str, icon: str) -> None:
        super().__init__(coordinator)
        self._key = key
        self._attr_name = name
        self._attr_icon = icon
        self._attr_unique_id = f"{entry.entry_id}_{key}"
        self._attr_device_info = {"identifiers": {(DOMAIN, entry.entry_id)}}

    @property
    def native_value(self) -> float | None:
        val = self.coordinator.data.get(self._key)
        return float(val) if val is not None else None

    async def async_set_native_value(self, value: float) -> None:
        if (
            self.coordinator.data.get("bass") is None
            or self.coordinator.data.get("treble") is None
        ):
            raise HomeAssistantError(
                "Bass and treble values have not been read from the device yet. Turn on the stereo first."
            )

        new_val = int(round(value))
        self.coordinator.data[self._key] = new_val
        self.coordinator.data["eq"] = "MANUAL"
        self.async_write_ha_state()

        b = int(self.coordinator.data["bass"]) + 4
        t = int(self.coordinator.data["treble"]) + 4
        arg = base64.b64encode(bytes([1, b, t])).decode()
        await self.coordinator.async_send_alljoyn("SetEqMode", arg)

        await asyncio.sleep(0.4)
        await self.coordinator.async_request_refresh()
