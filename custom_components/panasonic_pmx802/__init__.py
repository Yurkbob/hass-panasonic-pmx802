"""Инициализация и координатор опроса Panasonic SC-PMX802."""
from __future__ import annotations

import asyncio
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

from .const import (
    CONTROL_ACTIONS,
    DOMAIN,
    EQ_INDEX_MAP,
    PLATFORMS,
    REVERSE_SOURCES,
    SOURCE_CONTROL_BYTES,
)

_LOGGER = logging.getLogger(__name__)


def _parse_fm_info(b64_arg: str) -> tuple[str | None, str | None]:
    """Извлекает частоту (90.80MHz) и RDS-название из ответа GetLatestStatus."""
    if not b64_arg:
        return None, None
    try:
        raw = base64.b64decode(b64_arg)
        text = raw.decode("ascii", errors="ignore")
        freq_match = re.search(r"\d{2,3}\.\d{2}MHz", text)
        if not freq_match:
            return None, None
        freq = freq_match.group(0)
        # Ищем печатный текст RDS после или до частоты (исключая служебные префиксы)
        after = re.sub(r"[\x00-\x1f]+", " ", text[freq_match.end():]).strip()
        before = re.sub(r"[\x00-\x1f]+", " ", text[:freq_match.start()]).strip()
        # Отфильтровываем короткие мусорные байты длиной 1-2 символа
        rds = after if len(after) >= 3 else (before if len(before) >= 3 else None)
        return freq, rds
    except Exception:
        return None, None



class PanasonicCoordinator(DataUpdateCoordinator):
    """Координатор локального опроса и управления центром."""

    def __init__(self, hass: HomeAssistant, host: str) -> None:
        super().__init__(
            hass,
            _LOGGER,
            name=f"{DOMAIN}_{host}",
            update_interval=timedelta(seconds=15),
        )
        self.host = host
        self.session: aiohttp.ClientSession = async_get_clientsession(hass)
        self._lock = asyncio.Lock()

    async def async_send_alljoyn(self, apiname: str, arg: str = "", with_newline: bool = True) -> dict:
        """Отправка команды в мост panaext:set/alljoyn с блокировкой от наложения запросов."""
        async with self._lock:
            payload_arg = f"{arg}\n" if (with_newline and arg != "") else arg
            val_json = json.dumps({"apiname": apiname, "arg": payload_arg}, separators=(",", ":"))
            encoded_val = quote(val_json, safe="")
            url = f"http://{self.host}/api/setData?path=panaext:set/alljoyn&roles=activate&value={encoded_val}"
            async with self.session.get(url, timeout=5) as resp:
                text = await resp.text()
                return json.loads(text)

    async def async_send_control(self, source_name: str, action_name: str) -> bool:
        """Отправка команды транспорта SetControl (play, pause, stop, next, previous)."""
        src_byte = SOURCE_CONTROL_BYTES.get(source_name)
        act_byte = CONTROL_ACTIONS.get(action_name)
        if src_byte is None or act_byte is None:
            return False
        payload = base64.b64encode(bytes([0x02, src_byte, 0x00, act_byte])).decode("ascii")
        resp = await self.async_send_alljoyn("SetControl", payload, with_newline=True)
        return resp.get("result", 0) == 0

    async def _async_update_data(self) -> dict:
        """Щадящий сбор статусов (не перегружает MCU при выключенном центре и при Cast)."""
        prev = self.data or {
            "power": False,
            "source": "Network",
            "fm_freq": None,
            "fm_rds": None,
            "eq": "FLAT",
            "bass": 0,
            "treble": 0,
            "dbass": False,
            "surround": False,
            "dimmer": False,
        }
        try:
            pwr = await self.async_send_alljoyn("GetPower", "", False)
            is_on = pwr.get("arg") == "AQ=="

            # Если центр в Standby — не опрашиваем звуковые регистры
            if not is_on:
                return {**prev, "power": False}

            sel = await self.async_send_alljoyn("GetSelector", "", False)
            source = REVERSE_SOURCES.get(sel.get("arg", ""), "Network")

            # В режиме Network (Chromecast / DLNA) не забиваем шину опросом DSP,
            # чтобы не мешать инициализации и буферизации аудиопотока Cast
            if source == "Network":
                return {
                    **prev,
                    "power": True,
                    "source": source,
                    "fm_freq": None,
                    "fm_rds": None,
                }

            fm_freq, fm_rds = None, None
            if source == "FM":
                latest = await self.async_send_alljoyn("GetLatestStatus", "", False)
                fm_freq, fm_rds = _parse_fm_info(latest.get("arg", ""))
                if not fm_rds and fm_freq and fm_freq == prev.get("fm_freq"):
                    fm_rds = prev.get("fm_rds")


            eq_resp = await self.async_send_alljoyn("GetPresetEQ", "", False)
            snd = await self.async_send_alljoyn("GetSoundStatus", "", False)
            dbass = await self.async_send_alljoyn("GetDBass", "", False)
            surr = await self.async_send_alljoyn("GetSurround", "", False)
            dim = await self.async_send_alljoyn("GetDimmer", "", False)

            eq_mode = prev.get("eq", "FLAT")
            eq_arg = eq_resp.get("arg", "")
            if eq_arg:
                eq_raw = base64.b64decode(eq_arg)
                if len(eq_raw) >= 1:
                    eq_mode = EQ_INDEX_MAP.get(eq_raw[0], "FLAT")

            bass = prev.get("bass", 0)
            treble = prev.get("treble", 0)
            snd_arg = snd.get("arg", "")
            if snd_arg:
                raw = base64.b64decode(snd_arg)
                if len(raw) >= 4:
                    bass = int(raw[2]) - 4
                    treble = int(raw[3]) - 4

            return {
                "power": True,
                "source": source,
                "fm_freq": fm_freq,
                "fm_rds": fm_rds,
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
