"""Выпадающие списки Эквалайзера, FM-станций (1–30) и Избранного (Fav 1–9)."""
from __future__ import annotations

import asyncio
import base64
import json
import logging

from homeassistant.components.select import SelectEntity
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant, callback
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers.entity_platform import AddEntitiesCallback
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from .const import DOMAIN, EQ_MODES, EQ_PRESET_MAP, FAVORITE_PRESETS, SOURCES

_LOGGER = logging.getLogger(__name__)

FAV_SOURCE_NAMES = {
    2: "DAB+",
    4: "CD",
    5: "USB",
    6: "Bluetooth",
    8: "Optical",
    10: "AUX",
}


async def async_setup_entry(
    hass: HomeAssistant, entry: ConfigEntry, async_add_entities: AddEntitiesCallback
) -> None:
    coordinator = hass.data[DOMAIN][entry.entry_id]
    async_add_entities([
        PanasonicEQSelect(coordinator, entry),
        PanasonicFMPresetSelect(coordinator, entry),
        PanasonicFavSelect(coordinator, entry),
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
            raw_bass = self.coordinator.data.get("bass")
            raw_treble = self.coordinator.data.get("treble")
            if raw_bass is None or raw_treble is None:
                raise HomeAssistantError(
                    translation_domain=DOMAIN,
                    translation_key="tone_not_ready",
                )
            b = int(raw_bass) + 4
            t = int(raw_treble) + 4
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
    """Выбор сохранённой FM-станции (1–30) из настроек интеграции."""

    _attr_has_entity_name = True
    _attr_name = "FM Станция"
    _attr_icon = "mdi:radio"

    def __init__(self, coordinator, entry: ConfigEntry) -> None:
        super().__init__(coordinator)
        self._attr_unique_id = f"{entry.entry_id}_fm_preset"
        self._attr_device_info = {"identifiers": {(DOMAIN, entry.entry_id)}}
        self._presets = coordinator.get_fm_presets()
        self._attr_options = list(self._presets.keys())

    @property
    def current_option(self) -> str | None:
        fm_freq = self.coordinator.data.get("fm_freq")
        if fm_freq and self.coordinator.data.get("source") == "FM":
            try:
                freq_val = float(fm_freq.replace("MHz", ""))
                freq_full = f"{freq_val:.2f}"
                freq_short = f"{freq_val:.1f}"
                idx = getattr(self.coordinator, "fm_preset_index", None)
                if idx is not None and 0 <= idx < len(self._attr_options):
                    if freq_full in self._attr_options[idx] or freq_short in self._attr_options[idx]:
                        return self._attr_options[idx]
                for i, opt in enumerate(self._attr_options):
                    if freq_full in opt or freq_short in opt:
                        self.coordinator.fm_preset_index = i
                        return opt
            except ValueError:
                pass

        idx = getattr(self.coordinator, "fm_preset_index", None)
        if idx is not None and 0 <= idx < len(self._attr_options):
            return self._attr_options[idx]
        return None

    async def async_select_option(self, option: str) -> None:
        if code := self._presets.get(option):
            self.coordinator.fm_preset_index = self._attr_options.index(option)
            if self.coordinator.data.get("source") != "FM":
                await self.coordinator.async_send_alljoyn("SetSelector", SOURCES["FM"])
                await asyncio.sleep(0.6)
            await self.coordinator.async_send_alljoyn("SetFolderMusicPlay", code)
            self.async_write_ha_state()
            await asyncio.sleep(0.5)
            await self.coordinator.async_request_refresh()


class PanasonicFavSelect(CoordinatorEntity, SelectEntity):
    """Выбор ячейки общего избранного Fav 1–9 с точным сопоставлением индексов."""

    _attr_has_entity_name = True
    _attr_name = "Избранное Fav"
    _attr_icon = "mdi:star-outline"

    def __init__(self, coordinator, entry: ConfigEntry) -> None:
        super().__init__(coordinator)
        self._attr_unique_id = f"{entry.entry_id}_fav_preset"
        self._attr_device_info = {"identifiers": {(DOMAIN, entry.entry_id)}}
        self._default_labels = list(FAVORITE_PRESETS.keys())
        self._codes = list(FAVORITE_PRESETS.values())
        self._attr_options = list(self._default_labels)
        self._current_index: int | None = None
        self._names_loaded = False
        self._loading_task: asyncio.Task | None = None

    async def async_added_to_hass(self) -> None:
        await super().async_added_to_hass()
        self._schedule_load_names()

    @callback
    def _handle_coordinator_update(self) -> None:
        if not self._names_loaded:
            self._schedule_load_names()
        super()._handle_coordinator_update()

    def _schedule_load_names(self) -> None:
        if self._loading_task is None or self._loading_task.done():
            self._loading_task = self.hass.async_create_task(self._async_fetch_fav_names())

    async def _async_fetch_fav_names(self) -> None:
        """Сопоставляет GetFavListInfo (тип + id) со списком settings:/contentsmanager/favoritesList."""
        titles: dict[int, str] = {}
        url = f"http://{self.coordinator.host}/api/getData?path=settings:/contentsmanager/favoritesList&roles=value"
        try:
            async with self.coordinator.session.get(url, timeout=4) as resp:
                if resp.status == 200:
                    data = json.loads(await resp.text())
                    if isinstance(data, list) and data:
                        contents = data[0].get("favoritesList", {}).get("contents", [])
                        for item in contents:
                            fav_id = item.get("id")
                            title = item.get("title", "").strip()
                            if isinstance(fav_id, int) and title:
                                titles[fav_id] = title
        except Exception as err:
            _LOGGER.debug("Ошибка чтения favoritesList: %s", err)

        fm_labels = list(self.coordinator.get_fm_presets().keys())
        new_options: list[str] = []
        any_resolved = False

        for idx, b64_code in enumerate(self._codes, start=1):
            label = self._default_labels[idx - 1]
            try:
                resp = await self.coordinator.async_send_alljoyn("GetFavListInfo", b64_code, with_newline=False)
                raw = base64.b64decode(resp.get("arg", ""))
                if len(raw) >= 2:
                    src_type = raw[1]
                    item_id = raw[2] if len(raw) >= 3 else 0
                    if src_type == 0:
                        label = f"{idx}: (Пусто)"
                        any_resolved = True
                    elif src_type == 1 and 1 <= item_id <= len(fm_labels):
                        fm_title = fm_labels[item_id - 1].split(": ", 1)[-1]
                        label = f"{idx}: FM — {fm_title}"
                        any_resolved = True
                    elif src_type in (7, 9) and item_id in titles:
                        label = f"{idx}: {titles[item_id]}"
                        any_resolved = True
                    elif idx in titles:
                        label = f"{idx}: {titles[idx]}"
                        any_resolved = True
                    elif src_name := FAV_SOURCE_NAMES.get(src_type):
                        label = f"{idx}: {src_name}"
                        any_resolved = True
            except Exception:
                if idx in titles:
                    label = f"{idx}: {titles[idx]}"
                    any_resolved = True

            new_options.append(label)

        if any_resolved:
            self._names_loaded = True
            self._attr_options = new_options
            self.async_write_ha_state()

    @property
    def current_option(self) -> str | None:
        if self._current_index is not None and 0 <= self._current_index < len(self._attr_options):
            return self._attr_options[self._current_index]
        return None

    async def async_select_option(self, option: str) -> None:
        if option in self._attr_options:
            idx = self._attr_options.index(option)
            self._current_index = idx
            await self.coordinator.async_send_alljoyn("SetFavPlay", self._codes[idx])
            self.async_write_ha_state()
            await asyncio.sleep(0.5)
            await self.coordinator.async_request_refresh()
