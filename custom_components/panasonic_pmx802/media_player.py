"""Платформа Media Player для Panasonic SC-PMX802."""
from __future__ import annotations

import asyncio
import logging

from homeassistant.components.media_player import (
    MediaPlayerEntity,
    MediaPlayerEntityFeature,
    MediaPlayerState,
)
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers.entity_platform import AddEntitiesCallback
from homeassistant.helpers.event import async_track_state_change_event
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from .const import CONF_DLNA_ENTITY, DOMAIN, FM_PRESETS, SOURCES

_LOGGER = logging.getLogger(__name__)

# Источники, управляемые напрямую через AllJoyn SetControl
ALLJOYN_CONTROL_SOURCES = {"CD", "USB", "Bluetooth", "DAB+"}


async def async_setup_entry(
    hass: HomeAssistant, entry: ConfigEntry, async_add_entities: AddEntitiesCallback
) -> None:
    coordinator = hass.data[DOMAIN][entry.entry_id]
    dlna_entity = entry.data.get(CONF_DLNA_ENTITY)
    async_add_entities([PanasonicPMX802Player(coordinator, entry, dlna_entity)])


class PanasonicPMX802Player(CoordinatorEntity, MediaPlayerEntity):
    """Единый медиаплеер: питание/входы/транспорт от AllJoyn + громкость/поток от DLNA."""

    _attr_has_entity_name = True
    _attr_name = None
    _attr_source_list = list(SOURCES.keys())

    def __init__(self, coordinator, entry: ConfigEntry, dlna_entity: str | None) -> None:
        super().__init__(coordinator)
        self._dlna_entity = dlna_entity
        self._attr_unique_id = f"{entry.entry_id}_player"
        self._attr_device_info = {
            "identifiers": {(DOMAIN, entry.entry_id)},
            "name": "Panasonic SC-PMX802",
            "manufacturer": "Panasonic",
            "model": "SC-PMX802",
        }

    async def async_added_to_hass(self) -> None:
        await super().async_added_to_hass()
        if self._dlna_entity:
            self.async_on_remove(
                async_track_state_change_event(
                    self.hass, [self._dlna_entity], self._handle_dlna_update
                )
            )

    @callback
    def _handle_dlna_update(self, event) -> None:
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
        if self._dlna_entity:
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
            return dlna.attributes.get("volume_level")
        return None

    @property
    def is_volume_muted(self) -> bool | None:
        if self._dlna_entity and (dlna := self.hass.states.get(self._dlna_entity)):
            return dlna.attributes.get("is_volume_muted")
        return None

    @property
    def media_title(self) -> str | None:
        if self.coordinator.data.get("source") == "FM":
            rds = self.coordinator.data.get("fm_rds")
            freq = self.coordinator.data.get("fm_freq")
            return rds or freq or "FM Radio"
        if self._dlna_entity and (dlna := self.hass.states.get(self._dlna_entity)):
            return dlna.attributes.get("media_title")
        return None

    @property
    def media_artist(self) -> str | None:
        if self.coordinator.data.get("source") == "FM":
            return self.coordinator.data.get("fm_freq")
        if self._dlna_entity and (dlna := self.hass.states.get(self._dlna_entity)):
            return dlna.attributes.get("media_artist")
        return None

    @property
    def entity_picture(self) -> str | None:
        if self._dlna_entity and (dlna := self.hass.states.get(self._dlna_entity)):
            return dlna.attributes.get("entity_picture")
        return None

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
        if self._dlna_entity:
            await self.hass.services.async_call(
                "media_player", "volume_set", {"entity_id": self._dlna_entity, "volume_level": volume}
            )

    async def async_mute_volume(self, mute: bool) -> None:
        if self._dlna_entity:
            await self.hass.services.async_call(
                "media_player", "volume_mute", {"entity_id": self._dlna_entity, "is_volume_muted": mute}
            )

    async def async_media_play_pause(self) -> None:
        src = self.source or "Network"
        if src in ALLJOYN_CONTROL_SOURCES:
            await self.coordinator.async_send_control(src, "play")
        elif self._dlna_entity:
            await self.hass.services.async_call(
                "media_player", "media_play_pause", {"entity_id": self._dlna_entity}
            )

    async def async_media_play(self) -> None:
        src = self.source or "Network"
        if src in ALLJOYN_CONTROL_SOURCES:
            await self.coordinator.async_send_control(src, "play")
        elif self._dlna_entity:
            await self.hass.services.async_call("media_player", "media_play", {"entity_id": self._dlna_entity})

    async def async_media_pause(self) -> None:
        src = self.source or "Network"
        if src in ALLJOYN_CONTROL_SOURCES:
            await self.coordinator.async_send_control(src, "pause")
        elif self._dlna_entity:
            await self.hass.services.async_call("media_player", "media_pause", {"entity_id": self._dlna_entity})

    async def async_media_stop(self) -> None:
        src = self.source or "Network"
        if src in ALLJOYN_CONTROL_SOURCES:
            await self.coordinator.async_send_control(src, "stop")
        elif self._dlna_entity:
            await self.hass.services.async_call("media_player", "media_stop", {"entity_id": self._dlna_entity})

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
        elif self._dlna_entity:
            await self.hass.services.async_call("media_player", "media_next_track", {"entity_id": self._dlna_entity})

    async def async_media_previous_track(self) -> None:
        src = self.source or "Network"
        if src == "FM":
            await self._step_fm_preset(-1)
        elif src in ALLJOYN_CONTROL_SOURCES:
            await self.coordinator.async_send_control(src, "previous")
        elif self._dlna_entity:
            await self.hass.services.async_call(
                "media_player", "media_previous_track", {"entity_id": self._dlna_entity}
            )
            await asyncio.sleep(0.35)
            await self.hass.services.async_call(
                "media_player", "media_previous_track", {"entity_id": self._dlna_entity}
            )

    async def async_play_media(self, media_type: str, media_id: str, **kwargs) -> None:
        if self._dlna_entity:
            await self.hass.services.async_call(
                "media_player",
                "play_media",
                {"entity_id": self._dlna_entity, "media_content_type": media_type, "media_content_id": media_id},
            )
