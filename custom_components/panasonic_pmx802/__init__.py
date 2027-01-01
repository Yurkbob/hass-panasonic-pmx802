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
    DEFAULT_FM_LABELS,
    DOMAIN,
    EQ_INDEX_MAP,
    MAX_FM_PRESETS,
    PLATFORMS,
    REVERSE_SOURCES,
    SOURCE_CONTROL_CONFIG,
    build_fm_preset_code,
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
        after = re.sub(r"[\x00-\x1f]+", " ", text[freq_match.end():]).strip()
        before = re.sub(r"[\x00-\x1f]+", " ", text[:freq_match.start()]).strip()
        rds = after if len(after) >= 3 else (before if len(before) >= 3 else None)
        return freq, rds
    except Exception:
        return None, None


class PanasonicCoordinator(DataUpdateCoordinator):
    """Координатор локального опроса и управления центром."""

    def __init__(self, hass: HomeAssistant, entry: ConfigEntry) -> None:
        host = entry.data[CONF_HOST]
        super().__init__(
            hass,
            _LOGGER,
            name=f"{DOMAIN}_{host}",
            update_interval=timedelta(seconds=15),
        )
        self.host = host
        self.entry = entry
        self.session: aiohttp.ClientSession = async_get_clientsession(hass)
        self._lock = asyncio.Lock()
        self.fm_preset_index: int = 0

    def get_fm_presets(self) -> dict[str, str]:
        """Возвращает словарь заполненных FM-пресетов (1..30) с учётом настроек UI."""
        result: dict[str, str] = {}
        opts = self.entry.options
        for idx in range(1, MAX_FM_PRESETS + 1):
            default_label = DEFAULT_FM_LABELS.get(idx, "")
            raw_val = opts[f"fm_{idx}"] if f"fm_{idx}" in opts else default_label
            label = raw_val.strip()
            if not label:
                continue
            if label in result:
                label = f"{idx}: {label}"
            result[label] = build_fm_preset_code(idx)
        return result

    def _try_save_rds_to_preset(self, fm_freq: str | None, fm_rds: str | None) -> None:
        """Если включён auto_rds_names и у пресета указана только частота, дописывает RDS-имя."""
        if not fm_freq or not fm_rds:
            return
        if not self.entry.options.get("auto_rds_names", True):
            return

        clean_rds = re.sub(r"\s+", " ", fm_rds).strip()
        if len(clean_rds) < 3 or not re.search(r"[A-Za-zА-Яа-яЁё]", clean_rds):
            return

        try:
            freq_val = float(fm_freq.replace("MHz", ""))
        except ValueError:
            return

        freq_short = f"{freq_val:.1f}"
        freq_full = f"{freq_val:.2f}"
        opts = dict(self.entry.options)
        updated = False

        for idx in range(1, MAX_FM_PRESETS + 1):
            key = f"fm_{idx}"
            default_label = DEFAULT_FM_LABELS.get(idx, "")
            current_label = (opts[key] if key in opts else default_label).strip()
            if not current_label:
                continue
            if (freq_full in current_label or freq_short in current_label) and re.fullmatch(
                rf"(?:{idx}\s*:\s*)?\d{{2,3}}\.\d{{1,2}}\s*(?:MHz|МГц)?",
                current_label,
                flags=re.IGNORECASE,
            ):
                opts[key] = f"{idx}: {freq_full} MHz — {clean_rds}"
                updated = True

        if updated:
            _LOGGER.info("Автосохранение RDS для FM %s MHz: %s", freq_full, clean_rds)
            self.hass.config_entries.async_update_entry(self.entry, options=opts)

    async def _async_fetch_network_media(self) -> tuple[str | None, str | None, bool]:
        """Считывает название, логотип и признак интернет-радио из player:player/data."""
        url = f"http://{self.host}/api/getData?path=player:player/data&roles=value"
        try:
            async with self.session.get(url, timeout=4) as resp:
                if resp.status != 200:
                    return None, None, False
                data = json.loads(await resp.text())
                if isinstance(data, list) and data:
                    item = data[0]
                    track_roles = item.get("trackRoles", {})
                    media_roles = item.get("mediaRoles", {})
                    meta = track_roles.get("mediaData", {}).get("metaData", {})

                    context_path = str(item.get("contextPath", ""))
                    track_path = str(track_roles.get("path", ""))
                    service_id = str(meta.get("serviceID", ""))
                    is_radio = (
                        "airable" in context_path.lower()
                        or "airable" in track_path.lower()
                        or service_id == "airableRadios"
                    )

                    title = (
                        track_roles.get("title")
                        or meta.get("organization")
                        or media_roles.get("title")
                        or ""
                    ).strip() or None

                    icon = (
                        track_roles.get("icon")
                        or meta.get("icon")
                        or media_roles.get("icon")
                        or ""
                    ).strip() or None

                    return title, icon, is_radio
        except Exception as err:
            _LOGGER.debug("Не удалось получить player:player/data: %s", err)
        return None, None, False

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
        """Отправка команды транспорта SetControl (0x02, src_byte, media_slot, action_byte)."""
        cfg = SOURCE_CONTROL_CONFIG.get(source_name)
        act_byte = CONTROL_ACTIONS.get(action_name)
        if cfg is None or act_byte is None:
            return False
        src_byte, media_slot = cfg
        payload = base64.b64encode(bytes([0x02, src_byte, media_slot, act_byte])).decode("ascii")
        resp = await self.async_send_alljoyn("SetControl", payload, with_newline=True)
        return resp.get("result", 0) == 0

    async def _async_update_data(self) -> dict:
        """Сбор статусов центра (в Standby опрашивается только питание)."""
        prev = self.data or {
            "power": False,
            "source": "Network",
            "fm_freq": None,
            "fm_rds": None,
            "net_title": None,
            "net_icon": None,
            "eq": "FLAT",
            "bass": None,
            "treble": None,
            "dbass": False,
            "surround": False,
            "dimmer": False,
            "remaster": False,
            "net_is_radio": False,
        }
        try:
            pwr = await self.async_send_alljoyn("GetPower", "", False)
            is_on = pwr.get("arg") == "AQ=="

            if not is_on:
                return {**prev, "power": False}

            sel = await self.async_send_alljoyn("GetSelector", "", False)
            source = REVERSE_SOURCES.get(sel.get("arg", ""), "Network")

            fm_freq, fm_rds = None, None
            net_title, net_icon, net_is_radio = None, None, False

            if source == "FM":
                latest = await self.async_send_alljoyn("GetLatestStatus", "", False)
                fm_freq, fm_rds = _parse_fm_info(latest.get("arg", ""))
                if not fm_rds and fm_freq and fm_freq == prev.get("fm_freq"):
                    fm_rds = prev.get("fm_rds")
                if fm_freq and fm_rds:
                    self._try_save_rds_to_preset(fm_freq, fm_rds)
            elif source == "Network":
                net_title, net_icon, net_is_radio = await self._async_fetch_network_media()

            eq_resp = await self.async_send_alljoyn("GetPresetEQ", "", False)
            snd = await self.async_send_alljoyn("GetSoundStatus", "", False)
            dbass = await self.async_send_alljoyn("GetDBass", "", False)
            surr = await self.async_send_alljoyn("GetSurround", "", False)
            dim = await self.async_send_alljoyn("GetDimmer", "", False)
            remaster = await self.async_send_alljoyn("GetRemaster", "", False)

            eq_mode = prev.get("eq", "FLAT")
            eq_arg = eq_resp.get("arg", "")
            if eq_arg:
                eq_raw = base64.b64decode(eq_arg)
                if len(eq_raw) >= 1:
                    eq_mode = EQ_INDEX_MAP.get(eq_raw[0], "FLAT")

            bass = prev.get("bass")
            treble = prev.get("treble")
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
                "net_title": net_title,
                "net_icon": net_icon,
                "eq": eq_mode,
                "bass": bass,
                "treble": treble,
                "dbass": dbass.get("arg") == "AQ==",
                "surround": surr.get("arg") == "AQ==",
                "dimmer": dim.get("arg") == "AQ==",
                "remaster": remaster.get("arg") == "AQ==",
              "net_is_radio": net_is_radio,
            }
        except Exception as err:
            raise UpdateFailed(f"Ошибка связи с Panasonic PMX802: {err}") from err


async def _async_update_listener(hass: HomeAssistant, entry: ConfigEntry) -> None:
    """Перезагружает интеграцию при изменении настроек в UI."""
    await hass.config_entries.async_reload(entry.entry_id)


async def async_setup_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    """Настройка интеграции из UI."""
    coordinator = PanasonicCoordinator(hass, entry)
    await coordinator.async_config_entry_first_refresh()

    hass.data.setdefault(DOMAIN, {})[entry.entry_id] = coordinator
    entry.async_on_unload(entry.add_update_listener(_async_update_listener))
    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)
    return True


async def async_unload_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    """Выгрузка интеграции."""
    unload_ok = await hass.config_entries.async_unload_platforms(entry, PLATFORMS)
    if unload_ok:
        hass.data[DOMAIN].pop(entry.entry_id)
    return unload_ok
