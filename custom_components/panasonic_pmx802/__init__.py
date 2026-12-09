"""Инициализация и координатор опроса Panasonic SC-PMX802."""
from __future__ import annotations

import base64
from datetime import timedelta
import json
import logging
import re
from urllib.parse import quote

import aiohttp

from homeassistant.config_entries import ConfigEntry
from homeassistant.const import CONF_HOST
from homeassistant.core import HomeAssistant
from homeassistant.helpers.aiohttp_client import async_get_clientsession
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator, UpdateFailed

from .const import DOMAIN, EQ_INDEX_MAP, MAX_FM_PRESETS, PLATFORMS, REVERSE_SOURCES

_LOGGER = logging.getLogger(__name__)


def _parse_fm_info(b64_arg: str) -> tuple[str | None, str | None]:
    """Извлекает частоту (90.80MHz) и RDS-название из ответа AllJoyn."""
    if not b64_arg:
        return None, None
    try:
        raw = base64.b64decode(b64_arg)
        text = raw.decode("ascii", errors="ignore")
        freq_match = re.search(r"\d{2,3}\.\d{2}MHz", text)
        freq = freq_match.group(0) if freq_match else None
        rds = None
        if freq_match:
            tail = re.sub(r"[\x00-\x1f]+", " ", text[freq_match.end():]).strip()
            if tail:
                rds = tail
        return freq, rds
    except Exception:
        return None, None


def _parse_cd_status(b64_arg: str) -> tuple[str, int | None, int | None]:
    """Извлекает состояние ('playing'/'paused'/'idle'), номер трека и позицию из GetLatestStatus."""
    if not b64_arg:
        return "idle", None, None
    try:
        raw = base64.b64decode(b64_arg)
        if len(raw) >= 4:
            state_code = raw[3]
            cd_state = {0: "playing", 1: "paused", 2: "idle"}.get(state_code, "idle")
            track = int(raw[9]) if (len(raw) > 9 and raw[9] > 0) else None
            pos_sec = None
            if len(raw) >= 14:
                pos_sec = int(raw[11]) * 60 + int(raw[13])
            elif len(raw) >= 13:
                pos_sec = int(raw[11]) * 60 + int(raw[12])
            return cd_state, track, pos_sec
    except Exception:
        pass
    return "idle", None, None



def _parse_cd_toc(b64_arg: str) -> int | None:
    """Извлекает общее количество треков на CD из GetTOCinfo."""
    if not b64_arg:
        return None
    try:
        raw = base64.b64decode(b64_arg)
        if len(raw) >= 8 and raw[7] > 0:
            return int(raw[7])
    except Exception:
        pass
    return None


class PanasonicCoordinator(DataUpdateCoordinator):
    """Координатор локального опроса и управления центром."""

    def __init__(self, hass: HomeAssistant, host: str) -> None:
        super().__init__(
            hass,
            _LOGGER,
            name=f"{DOMAIN}_{host}",
            update_interval=timedelta(seconds=5),
        )
        self.host = host
        self.session: aiohttp.ClientSession = async_get_clientsession(hass)
        self._rds_cache: dict[str, str] = {}
        self._raw_presets: dict[int, str] = {}
        self._scan_counter = 0

    async def async_send_alljoyn(self, apiname: str, arg: str = "", with_newline: bool = True) -> dict:
        """Отправка команды в мост panaext:set/alljoyn."""
        payload_arg = f"{arg}\n" if (with_newline and arg != "") else arg
        val_json = json.dumps({"apiname": apiname, "arg": payload_arg}, separators=(",", ":"))
        encoded_val = quote(val_json, safe="")
        url = f"http://{self.host}/api/setData?path=panaext:set/alljoyn&roles=activate&value={encoded_val}"
        async with self.session.get(url, timeout=5) as resp:
            text = await resp.text()
            return json.loads(text)

    async def async_scan_fm_presets(self) -> None:
        """Сканирует ячейки памяти FM (1..30) через GetFolderMusicInfo."""
        found: dict[int, str] = {}
        for idx in range(1, MAX_FM_PRESETS + 1):
            arg_b64 = base64.b64encode(bytes([5, 0, idx])).decode()
            try:
                resp = await self.async_send_alljoyn("GetFolderMusicInfo", arg_b64, True)
                freq, rds = _parse_fm_info(resp.get("arg", ""))
                if freq:
                    found[idx] = freq
                    if rds and freq not in self._rds_cache:
                        self._rds_cache[freq] = rds
            except Exception:
                continue
        if found:
            self._raw_presets = found

    def _build_fm_options(self) -> dict[str, str]:
        """Собирает словарь {'1: 89.50 MHz — Kalina FM': 'AgUAAQ=='}."""
        options: dict[str, str] = {}
        for idx, freq in sorted(self._raw_presets.items()):
            clean_freq = freq.replace("MHz", " MHz")
            rds = self._rds_cache.get(freq)
            label = f"{idx}: {clean_freq} — {rds}" if rds else f"{idx}: {clean_freq}"
            play_b64 = base64.b64encode(bytes([2, 5, 0, idx])).decode()
            options[label] = play_b64
        return options

    async def _async_update_data(self) -> dict:
        """Сбор всех статусов за один цикл."""
        try:
            pwr = await self.async_send_alljoyn("GetPower", "", False)
            sel = await self.async_send_alljoyn("GetSelector", "", False)
            eq_resp = await self.async_send_alljoyn("GetPresetEQ", "", False)
            snd = await self.async_send_alljoyn("GetSoundStatus", "", False)
            dbass = await self.async_send_alljoyn("GetDBass", "", False)
            surr = await self.async_send_alljoyn("GetSurround", "", False)
            dim = await self.async_send_alljoyn("GetDimmer", "", False)

            source = REVERSE_SOURCES.get(sel.get("arg", ""), "Network")

            if not self._raw_presets or (pwr.get("arg") == "AQ==" and self._scan_counter % 12 == 0):
                await self.async_scan_fm_presets()
            self._scan_counter += 1

            fm_freq, fm_rds = None, None
            cd_state, cd_track, cd_total, cd_pos = "idle", None, None, None

            if source == "FM":
                latest = await self.async_send_alljoyn("GetLatestStatus", "", False)
                fm_freq, fm_rds = _parse_fm_info(latest.get("arg", ""))
                if fm_freq and fm_rds:
                    self._rds_cache[fm_freq] = fm_rds
                elif fm_freq and fm_freq in self._rds_cache:
                    fm_rds = self._rds_cache[fm_freq]
            elif source == "CD":
                latest = await self.async_send_alljoyn("GetLatestStatus", "", False)
                cd_state, cd_track, cd_pos = _parse_cd_status(latest.get("arg", ""))
                toc = await self.async_send_alljoyn("GetTOCinfo", "", False)
                cd_total = _parse_cd_toc(toc.get("arg", ""))

            fm_options = self._build_fm_options()
            fm_preset = None
            if fm_freq:
                clean_current = fm_freq.replace("MHz", " MHz")
                for label in fm_options:
                    if clean_current in label:
                        fm_preset = label
                        break

            eq_mode = "FLAT"
            eq_arg = eq_resp.get("arg", "")
            if eq_arg:
                eq_raw = base64.b64decode(eq_arg)
                if len(eq_raw) >= 1:
                    eq_mode = EQ_INDEX_MAP.get(eq_raw[0], "FLAT")

            bass = 0
            treble = 0
            snd_arg = snd.get("arg", "")
            if snd_arg:
                raw = base64.b64decode(snd_arg)
                if len(raw) >= 4:
                    bass = int(raw[2]) - 4
                    treble = int(raw[3]) - 4

            return {
                "power": pwr.get("arg") == "AQ==",
                "source": source,
                "fm_freq": fm_freq,
                "fm_rds": fm_rds,
                "fm_options": fm_options,
                "fm_preset": fm_preset,
                "cd_state": cd_state,
                "cd_track": cd_track,
                "cd_total": cd_total,
                "cd_pos": cd_pos,
                "eq": eq_mode,
                "bass": bass,
                "treble": treble,
                "dbass": dbass.get("arg") == "AQ==",
                "surround": surr.get("arg") == "AQ==",
                "dimmer": dim.get("arg") == "AQ==",
            }
        except Exception as err:
            raise UpdateFailed(f"Ошибка связи с Panasonic PMX802: {err}") from err


async def async_setup_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    """Настройка интеграции из UI."""
    coordinator = PanasonicCoordinator(hass, entry.data[CONF_HOST])
    await coordinator.async_config_entry_first_refresh()

    hass.data.setdefault(DOMAIN, {})[entry.entry_id] = coordinator
    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)
    return True


async def async_unload_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    """Выгрузка интеграции."""
    unload_ok = await hass.config_entries.async_unload_platforms(entry, PLATFORMS)
    if unload_ok:
        hass.data[DOMAIN].pop(entry.entry_id)
    return unload_ok
