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

from .const import DOMAIN, EQ_INDEX_MAP, FM_PRESETS, PLATFORMS, REVERSE_SOURCES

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

def _match_fm_preset(freq: str | None) -> str | None:
    """Находит название пресета из списка FM_PRESETS по текущей частоте (например 90.80MHz -> 90.8)."""
    if not freq:
        return None
    short_freq = freq.replace("MHz", "")[:4]  # "90.80MHz" -> "90.8"
    for preset_name in FM_PRESETS:
        if short_freq in preset_name:
            return preset_name
    return None

class PanasonicCoordinator(DataUpdateCoordinator):
    """Координатор локального опроса и управления центром."""

    def __init__(self, hass: HomeAssistant, host: str) -> None:
        super().__init__(
            hass,
            _LOGGER,
            name=f"{DOMAIN}_{host}",
            update_interval=timedelta(seconds=10),
        )
        self.host = host
        self.session: aiohttp.ClientSession = async_get_clientsession(hass)

    async def async_send_alljoyn(self, apiname: str, arg: str = "", with_newline: bool = True) -> dict:
        """Отправка команды в мост panaext:set/alljoyn."""
        payload_arg = f"{arg}\n" if (with_newline and arg != "") else arg
        val_json = json.dumps({"apiname": apiname, "arg": payload_arg}, separators=(",", ":"))
        encoded_val = quote(val_json, safe="")
        url = f"http://{self.host}/api/setData?path=panaext:set/alljoyn&roles=activate&value={encoded_val}"
        async with self.session.get(url, timeout=5) as resp:
            text = await resp.text()
            return json.loads(text)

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
            fm_freq, fm_rds, fm_preset = None, None, None
            if source == "FM":
                latest = await self.async_send_alljoyn("GetLatestStatus", "", False)
                fm_freq, fm_rds = _parse_fm_info(latest.get("arg", ""))
                fm_preset = _match_fm_preset(fm_freq)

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
                "fm_preset": fm_preset,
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
