"""Выпадающие списки Эквалайзера и FM-станций."""
from __future__ import annotations

import asyncio
import base64

from homeassistant.components.select import SelectEntity
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddEntitiesCallback
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from .const import DOMAIN, EQ_MODES, EQ_PRESET_MAP


async def async_setup_entry(
    hass: HomeAssistant, entry: ConfigEntry, async_add_entities: AddEntitiesCallback
) -> None:
    coordinator = hass.data[DOMAIN][entry.entry_id]
    async_add_entities([
        PanasonicEQSelect(coordinator, entry),
        PanasonicFMPresetSelect(coordinator, entry),
    ])


class PanasonicEQSelect(CoordinatorEntity, SelectEntity):
    """Выбор режима эквалайзера (включая корректный возврат в MANUAL)."""

    _attr_has_entity_name = True
    _attr_name = "Эквалайзер"
    _attr_icon = "mdi:equalizer"
    _attr_options = EQ_MODES

    def __init__(self, coordinator, entry: ConfigEntry) -> None:
        super().__init__(coordinator)
        self._attr_unique_id = f"{entry.entry_id}_eq"
        self._attr_device_info = {"identifiers": {(DOMAIN, entry.entry_id)}}

    @property
    def current_option(self) -> str | None:
        return self.coordinator.data.get("eq")

    async def async_select_option(self, option: str) -> None:
        if option == "MANUAL":
            b = int(self.coordinator.data.get("bass", 0)) + 4
            t = int(self.coordinator.data.get("treble", 0)) + 4
            arg = base64.b64encode(bytes([1, b, t])).decode()
            await self.coordinator.async_send_alljoyn("SetEqMode", arg)
        else:
            code = EQ_PRESET_MAP.get(option, "AA==")
            await self.coordinator.async_send_alljoyn("SetPresetEQ", code)

        self.coordinator.data["eq"] = option
        self.async_write_ha_state()
        await asyncio.sleep(0.4)
        await self.coordinator.async_request_refresh()


class PanasonicFMPresetSelect(CoordinatorEntity, SelectEntity):
    """Динамический список FM-станций (1–30) из памяти PMX802."""

    _attr_has_entity_name = True
    _attr_name = "FM Станция"
    _attr_icon = "mdi:radio"

    def __init__(self, coordinator, entry: ConfigEntry) -> None:
        super().__init__(coordinator)
        self._attr_unique_id = f"{entry.entry_id}_fm_preset"
        self._attr_device_info = {"identifiers": {(DOMAIN, entry.entry_id)}}
        self._current: str | None = None

    @property
    def options(self) -> list[str]:
        fm_opts = self.coordinator.data.get("fm_options", {})
        return list(fm_opts.keys()) if fm_opts else ["Нет сохранённых станций"]

    @property
    def current_option(self) -> str | None:
        preset = self.coordinator.data.get("fm_preset")
        if preset and preset in self.options:
            return preset
        if self._current and self._current in self.options:
            return self._current
        return None

    async def async_select_option(self, option: str) -> None:
        fm_opts = self.coordinator.data.get("fm_options", {})
        if code := fm_opts.get(option):
            self._current = option
            # Если центр не в режиме FM — сначала переключаем на FM
            if self.coordinator.data.get("source") != "FM":
                await self.coordinator.async_send_alljoyn("SetSelector", "AgU=")
                await asyncio.sleep(0.5)
            await self.coordinator.async_send_alljoyn("SetFolderMusicPlay", code)
            self.async_write_ha_state()
            # Ждём ~2.5 сек, пока тюнер поймает RDS-название, и обновляем список
            await asyncio.sleep(2.5)
            await self.coordinator.async_request_refresh()
