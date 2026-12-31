"""Мастер настройки и параметров (Options Flow) для Panasonic SC-PMX802."""
from __future__ import annotations

import base64
import json
import logging
import re
from typing import Any
from urllib.parse import quote
import voluptuous as vol

from homeassistant import config_entries
from homeassistant.const import CONF_HOST
from homeassistant.core import HomeAssistant, callback
from homeassistant.data_entry_flow import FlowResult
from homeassistant.helpers.aiohttp_client import async_get_clientsession
from homeassistant.helpers.selector import (
    EntitySelector,
    EntitySelectorConfig,
    NumberSelector,
    NumberSelectorConfig,
    NumberSelectorMode,
    TimeSelector,
)

from .const import CONF_DLNA_ENTITY, DEFAULT_FM_LABELS, DOMAIN, MAX_FM_PRESETS

_LOGGER = logging.getLogger(__name__)

async def _async_validate_connection(hass: HomeAssistant, host: str) -> bool:
    """Проверяет доступность Panasonic PMX-802 по указанному IP через GetPower."""
    session = async_get_clientsession(hass)
    val_json = json.dumps({"apiname": "GetPower", "arg": ""}, separators=(",", ":"))
    url = f"http://{host}/api/setData?path=panaext:set/alljoyn&roles=activate&value={quote(val_json, safe='')}"
    try:
        async with session.get(url, timeout=5) as resp:
            if resp.status != 200:
                return False
            data = json.loads(await resp.text())
            return isinstance(data, dict) and "result" in data
    except Exception as err:
        _LOGGER.debug("Ошибка проверки подключения к %s: %s", host, err)
        return False

class PanasonicConfigFlow(config_entries.ConfigFlow, domain=DOMAIN):
    """Первичная настройка интеграции с проверкой подключения."""

    VERSION = 1

    async def async_step_user(
        self, user_input: dict[str, Any] | None = None
    ) -> FlowResult:
        errors: dict[str, str] = {}

        if user_input is not None:
            host = user_input[CONF_HOST].strip()
            user_input[CONF_HOST] = host

            await self.async_set_unique_id(host)
            self._abort_if_unique_id_configured()

            if await _async_validate_connection(self.hass, host):
                return self.async_create_entry(
                    title=f"Panasonic SC-PMX802 ({host})",
                    data=user_input,
                )
            errors["base"] = "cannot_connect"

        schema = vol.Schema(
            {
                vol.Required(CONF_HOST): str,
                vol.Optional(CONF_DLNA_ENTITY): EntitySelector(
                    EntitySelectorConfig(domain="media_player")
                ),
            }
        )
        return self.async_show_form(step_id="user", data_schema=schema, errors=errors)

    @staticmethod
    @callback
    def async_get_options_flow(
        config_entry: config_entries.ConfigEntry,
    ) -> PanasonicOptionsFlow:
        """Возвращает обработчик настроек (кнопка «Настроить» в карточке интеграции)."""
        return PanasonicOptionsFlow(config_entry)

class PanasonicOptionsFlow(config_entries.OptionsFlow):
    """Настройка ограничения громкости, 30 FM-пресетов, чтения частот и авто-RDS."""

    def __init__(self, config_entry: config_entries.ConfigEntry) -> None:
        self._config_entry = config_entry
        self._prefill: dict[str, Any] | None = None

    async def _async_read_fm_from_device(self) -> dict[str, str]:
        """Считывает сохранённые FM-пресеты (1–30) из памяти PMX-802 через GetFolderMusicInfo."""
        coordinator = self.hass.data.get(DOMAIN, {}).get(self._config_entry.entry_id)
        if coordinator is None:
            return {}

        fetched: dict[str, str] = {}
        for slot in range(1, MAX_FM_PRESETS + 1):
            payload = base64.b64encode(bytes([0x05, 0x00, slot])).decode("ascii")
            try:
                resp = await coordinator.async_send_alljoyn(
                    "GetFolderMusicInfo", payload, with_newline=False
                )
                arg = resp.get("arg", "")
                if not arg:
                    continue
                raw = base64.b64decode(arg)
                text = raw.decode("ascii", errors="ignore")
                freq_match = re.search(r"\d{2,3}\.\d{2}MHz", text)
                if freq_match and not freq_match.group(0).startswith("0"):
                    clean_freq = freq_match.group(0).replace("MHz", " MHz")
                    fetched[f"fm_{slot}"] = f"{slot}: {clean_freq}"
            except Exception as err:
                _LOGGER.debug("Ошибка чтения FM-пресета %s: %s", slot, err)

        return fetched

    async def async_step_init(
        self, user_input: dict[str, Any] | None = None
    ) -> FlowResult:
        if user_input is not None:
            if user_input.pop("fetch_from_device", False):
                fetched = await self._async_read_fm_from_device()
                self._prefill = dict(user_input)
                if fetched:
                    for i in range(1, MAX_FM_PRESETS + 1):
                        self._prefill[f"fm_{i}"] = ""
                    self._prefill.update(fetched)
                return self.async_show_form(
                    step_id="init",
                    data_schema=self._build_schema(),
                )

            return self.async_create_entry(title="", data=user_input)

        return self.async_show_form(
            step_id="init",
            data_schema=self._build_schema(),
        )

    def _build_schema(self) -> vol.Schema:
        """Формирует схему полей формы."""
        source_data = (
            self._prefill if self._prefill is not None else self._config_entry.options
        )
        fields: dict[Any, Any] = {
            vol.Optional(
                "volume_limit_enabled",
                default=source_data.get("volume_limit_enabled", False),
            ): bool,
            vol.Optional(
                "volume_limit_start",
                default=source_data.get("volume_limit_start", "23:00:00"),
            ): TimeSelector(),
            vol.Optional(
                "volume_limit_end",
                default=source_data.get("volume_limit_end", "09:00:00"),
            ): TimeSelector(),
            vol.Optional(
                "volume_limit_max",
                default=source_data.get("volume_limit_max", 12),
            ): NumberSelector(
                NumberSelectorConfig(
                    min=1,
                    max=50,
                    step=1,
                    mode=NumberSelectorMode.SLIDER,
                )
            ),
            vol.Optional("fetch_from_device", default=False): bool,
            vol.Optional(
                "auto_rds_names", default=source_data.get("auto_rds_names", True)
            ): bool,
        }
        for idx in range(1, MAX_FM_PRESETS + 1):
            key = f"fm_{idx}"
            default_val = DEFAULT_FM_LABELS.get(idx, "") if self._prefill is None else ""
            saved_val = source_data.get(key, default_val)
            fields[vol.Optional(key, default=saved_val)] = str

        return vol.Schema(fields)
