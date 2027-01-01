"""Платформа Media Player для Panasonic SC-PMX802."""
from __future__ import annotations

import asyncio
from datetime import time
import logging

from homeassistant.components.media_player import (
    MediaPlayerEntity,
    MediaPlayerEntityFeature,
    MediaPlayerState,
)
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant, State, callback
from homeassistant.helpers.entity_platform import AddEntitiesCallback
from homeassistant.helpers.event import async_track_state_change_event
from homeassistant.helpers.update_coordinator import CoordinatorEntity
from homeassistant.util import dt as dt_util

from .const import CONF_CAST_ENTITY, CONF_DLNA_ENTITY, DOMAIN, SOURCES

_LOGGER = logging.getLogger(__name__)

ALLJOYN_CONTROL_SOURCES = {"CD", "USB", "Bluetooth", "DAB+"}

def _parse_time_str(val: str, fallback: time) -> time:
    """Преобразует строку 'HH:MM:SS' или 'HH:MM' в объект time."""
    try:
        parts = [int(p) for p in str(val).split(":")]
        return time(parts[0], parts[1], parts[2] if len(parts) > 2 else 0)
    except Exception:
        return fallback

async def async_setup_entry(
    hass: HomeAssistant, entry: ConfigEntry, async_add_entities: AddEntitiesCallback
) -> None:
    coordinator = hass.data[DOMAIN][entry.entry_id]
    dlna_entity = entry.data.get(CONF_DLNA_ENTITY)
    cast_entity = entry.options.get(CONF_CAST_ENTITY) or entry.data.get(CONF_CAST_ENTITY)
    async_add_entities([PanasonicPMX802Player(coordinator, entry, dlna_entity, cast_entity)])

class PanasonicPMX802Player(CoordinatorEntity, MediaPlayerEntity):
    """Единый медиаплеер: AllJoyn + DLNA DMR + Google Cast."""

    _attr_has_entity_name = True
    _attr_name = None
    _attr_source_list = list(SOURCES.keys())

    def __init__(
        self,
        coordinator,
        entry: ConfigEntry,
        dlna_entity: str | None,
        cast_entity: str | None,
    ) -> None:
        super().__init__(coordinator)
        self._entry = entry
        self._dlna_entity = dlna_entity
        self._cast_entity = cast_entity
        self._attr_unique_id = f"{entry.entry_id}_player"
        self._attr_device_info = {
            "identifiers": {(DOMAIN, entry.entry_id)},
            "name": "Panasonic SC-PMX802",
            "manufacturer": "Panasonic",
            "model": "SC-PMX802",
        }

    def _get_active_cast(self) -> State | None:
        """Возвращает состояние сущности Google Cast, если она сейчас воспроизводит контент."""
        if not self._cast_entity:
            return None
        cast = self.hass.states.get(self._cast_entity)
        if cast and cast.state in ("playing", "paused", "buffering"):
            return cast
        return None

    def _get_active_volume_limit(self) -> float | None:
        """Возвращает максимальную громкость (0.0..1.0), если сейчас действует расписание."""
        opts = self._entry.options
        if not opts.get("volume_limit_enabled", False):
            return None

        start_t = _parse_time_str(opts.get("volume_limit_start", "23:00:00"), time(23, 0))
        end_t = _parse_time_str(opts.get("volume_limit_end", "09:00:00"), time(9, 0))
        now_t = dt_util.now().time()

        if start_t <= end_t:
            in_window = start_t <= now_t <= end_t
        else:
            in_window = now_t >= start_t or now_t <= end_t

        if not in_window:
            return None

        pmx_max = int(opts.get("volume_limit_max", 12))
        pmx_max = max(1, min(50, pmx_max))
        return round(pmx_max / 50.0, 2)

    async def async_added_to_hass(self) -> None:
        await super().async_added_to_hass()
        tracked = [e for e in (self._dlna_entity, self._cast_entity) if e]
        if tracked:
            self.async_on_remove(
                async_track_state_change_event(
                    self.hass, tracked, self._handle_subplayer_update
                )
            )

    @callback
    def _handle_subplayer_update(self, event) -> None:
        if (max_vol := self._get_active_volume_limit()) is not None:
            new_state = event.data.get("new_state")
            if new_state is not None:
                cur_vol = new_state.attributes.get("volume_level")
                if isinstance(cur_vol, (int, float)) and cur_vol > max_vol + 0.005:
                    _LOGGER.info(
                        "Громкость %.0f%% превышает ночной лимит %.0f%% — ограничиваем",
                        cur_vol * 100,
                        max_vol * 100,
                    )
                    self.hass.async_create_task(self.async_set_volume_level(max_vol))
        self.async_write_ha_state()

    @property
    def supported_features(self) -> MediaPlayerEntityFeature:
        features = (
            MediaPlayerEntityFeature.TURN_ON
            | MediaPlayerEntityFeature.TURN_OFF
            | MediaPlayerEntityFeature.SELECT_SOURCE
            | MediaPlayerEntityFeature.PLAY
            | MediaPlayerEntityFeature.PAUSE
            | MediaPlayerEntityFeature.STOP
            | MediaPlayerEntityFeature.NEXT_TRACK
            | MediaPlayerEntityFeature.PREVIOUS_TRACK
        )
        if self._dlna_entity or self._cast_entity:
            features |= (
                MediaPlayerEntityFeature.VOLUME_SET
                | MediaPlayerEntityFeature.VOLUME_STEP
                | MediaPlayerEntityFeature.VOLUME_MUTE
                | MediaPlayerEntityFeature.PLAY_MEDIA
            )
        return features

    @property
    def state(self) -> MediaPlayerState:
        if not self.coordinator.data.get("power"):
            return MediaPlayerState.OFF
        if self.coordinator.data.get("source") == "Network":
            if cast := self._get_active_cast():
                return MediaPlayerState(cast.state)
            if self._dlna_entity and (dlna := self.hass.states.get(self._dlna_entity)):
                if dlna.state in ("playing", "paused", "buffering"):
                    return MediaPlayerState(dlna.state)
        return MediaPlayerState.ON

    @property
    def source(self) -> str | None:
        return self.coordinator.data.get("source")

    @property
    def volume_level(self) -> float | None:
        if self._dlna_entity and (dlna := self.hass.states.get(self._dlna_entity)):
            if (vol := dlna.attributes.get("volume_level")) is not None:
                return vol
        if self._cast_entity and (cast := self.hass.states.get(self._cast_entity)):
            return cast.attributes.get("volume_level")
        return None

    @property
    def is_volume_muted(self) -> bool | None:
        if self._dlna_entity and (dlna := self.hass.states.get(self._dlna_entity)):
            if (muted := dlna.attributes.get("is_volume_muted")) is not None:
                return muted
        if self._cast_entity and (cast := self.hass.states.get(self._cast_entity)):
            return cast.attributes.get("is_volume_muted")
        return None
    @property
    def media_title(self) -> str | None:
        if not self.coordinator.data.get("power"):
            return None
        src = self.coordinator.data.get("source")
        if src == "FM":
            rds = self.coordinator.data.get("fm_rds")
            freq = self.coordinator.data.get("fm_freq")
            station = rds or freq
            return f"FM • {station}" if station else "FM"
        if src == "Network":
            if cast := self._get_active_cast():
                title = cast.attributes.get("media_title")
                return f"Chromecast • {title}" if title else "Chromecast"
            if self.coordinator.data.get("net_is_radio"):
                title = self.coordinator.data.get("net_title")
                return f"Internet Radio • {title}" if title else "Internet Radio"
            if self._dlna_entity and (dlna := self.hass.states.get(self._dlna_entity)):
                if dlna.state in ("playing", "paused", "buffering"):
                    if dlna_title := dlna.attributes.get("media_title"):
                        return dlna_title
            return self.coordinator.data.get("net_title") or "Network"
        return src

    @property
    def media_artist(self) -> str | None:
        if not self.coordinator.data.get("power"):
            return None
        src = self.coordinator.data.get("source")
        if src == "FM":
            return self.coordinator.data.get("fm_freq")
        if src == "Network":
            if cast := self._get_active_cast():
                return cast.attributes.get("media_artist") or cast.attributes.get("app_name")
            if not self.coordinator.data.get("net_is_radio"):
                if self._dlna_entity and (dlna := self.hass.states.get(self._dlna_entity)):
                    if dlna.state in ("playing", "paused", "buffering"):
                        return dlna.attributes.get("media_artist")
        return None

    @property
    def media_image_url(self) -> str | None:
        if not self.coordinator.data.get("power"):
            return None
        if self.coordinator.data.get("source") != "Network":
            return None
        if cast := self._get_active_cast():
            return cast.attributes.get("entity_picture")
        if self.coordinator.data.get("net_is_radio"):
            return self.coordinator.data.get("net_icon")
        if self._dlna_entity and (dlna := self.hass.states.get(self._dlna_entity)):
            if dlna.state in ("playing", "paused", "buffering"):
                if dlna_pic := dlna.attributes.get("entity_picture"):
                    return dlna_pic
        return self.coordinator.data.get("net_icon")

    async def async_turn_on(self) -> None:
        await self.coordinator.async_send_alljoyn("SetPower", "AQ==")
        await self.coordinator.async_request_refresh()

    async def async_turn_off(self) -> None:
        await self.coordinator.async_send_alljoyn("SetPower", "AA==")
        await self.coordinator.async_request_refresh()

    async def async_select_source(self, source: str) -> None:
        if code := SOURCES.get(source):
            await self.coordinator.async_send_alljoyn("SetSelector", code)
            await asyncio.sleep(0.5)
            await self.coordinator.async_request_refresh()

    async def async_set_volume_level(self, volume: float) -> None:
        if (max_vol := self._get_active_volume_limit()) is not None and volume > max_vol:
            _LOGGER.debug(
                "Ограничиваем громкость с %.2f до %.2f по расписанию", volume, max_vol
            )
            volume = max_vol
        target = self._dlna_entity or self._cast_entity
        if target:
            await self.hass.services.async_call(
                "media_player", "volume_set", {"entity_id": target, "volume_level": volume}
            )
            self.async_write_ha_state()

    async def async_mute_volume(self, mute: bool) -> None:
        target = self._dlna_entity or self._cast_entity
        if target:
            await self.hass.services.async_call(
                "media_player", "volume_mute", {"entity_id": target, "is_volume_muted": mute}
            )

    def _get_network_control_target(self) -> str | None:
        """Выбирает активный сетевой плеер (Cast или DLNA) для команд транспорта."""
        if self._get_active_cast() and self._cast_entity:
            return self._cast_entity
        return self._dlna_entity

    async def async_media_play_pause(self) -> None:
        src = self.source or "Network"
        if src in ALLJOYN_CONTROL_SOURCES:
            await self.coordinator.async_send_control(src, "play")
        elif target := self._get_network_control_target():
            await self.hass.services.async_call(
                "media_player", "media_play_pause", {"entity_id": target}
            )

    async def async_media_play(self) -> None:
        src = self.source or "Network"
        if src in ALLJOYN_CONTROL_SOURCES:
            await self.coordinator.async_send_control(src, "play")
        elif target := self._get_network_control_target():
            await self.hass.services.async_call("media_player", "media_play", {"entity_id": target})

    async def async_media_pause(self) -> None:
        src = self.source or "Network"
        if src in ALLJOYN_CONTROL_SOURCES:
            await self.coordinator.async_send_control(src, "pause")
        elif target := self._get_network_control_target():
            await self.hass.services.async_call("media_player", "media_pause", {"entity_id": target})

    async def async_media_stop(self) -> None:
        src = self.source or "Network"
        if src in ALLJOYN_CONTROL_SOURCES:
            await self.coordinator.async_send_control(src, "stop")
        elif target := self._get_network_control_target():
            await self.hass.services.async_call("media_player", "media_stop", {"entity_id": target})

    async def _step_fm_preset(self, step: int) -> None:
        """Переключение сохранённых FM-пресетов (1–30) через SetFolderMusicPlay."""
        preset_codes = list(self.coordinator.get_fm_presets().values())
        if not preset_codes:
            return
        new_idx = (self.coordinator.fm_preset_index + step) % len(preset_codes)
        self.coordinator.fm_preset_index = new_idx
        await self.coordinator.async_send_alljoyn("SetFolderMusicPlay", preset_codes[new_idx])
        await asyncio.sleep(0.5)
        await self.coordinator.async_request_refresh()

    async def async_media_next_track(self) -> None:
        src = self.source or "Network"
        if src == "FM":
            await self._step_fm_preset(1)
        elif src in ALLJOYN_CONTROL_SOURCES:
            await self.coordinator.async_send_control(src, "next")
        elif target := self._get_network_control_target():
            await self.hass.services.async_call("media_player", "media_next_track", {"entity_id": target})

    async def async_media_previous_track(self) -> None:
        src = self.source or "Network"
        if src == "FM":
            await self._step_fm_preset(-1)
        elif src in ALLJOYN_CONTROL_SOURCES:
            await self.coordinator.async_send_control(src, "previous")
        elif self._get_active_cast() and self._cast_entity:
            await self.hass.services.async_call(
                "media_player", "media_previous_track", {"entity_id": self._cast_entity}
            )
        elif self._dlna_entity:
            await self.hass.services.async_call(
                "media_player", "media_previous_track", {"entity_id": self._dlna_entity}
            )
            await asyncio.sleep(0.35)
            await self.hass.services.async_call(
                "media_player", "media_previous_track", {"entity_id": self._dlna_entity}
            )

    async def async_play_media(self, media_type: str, media_id: str, **kwargs) -> None:
        target = self._dlna_entity or self._cast_entity
        if target:
            await self.hass.services.async_call(
                "media_player",
                "play_media",
                {"entity_id": target, "media_content_type": media_type, "media_content_id": media_id},
            )
