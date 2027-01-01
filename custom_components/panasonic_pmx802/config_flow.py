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
from homeassistant.helpers import device_registry as dr, entity_registry as er
from homeassistant.helpers.aiohttp_client import async_get_clientsession
from homeassistant.helpers.selector import (
    EntitySelector,
    EntitySelectorConfig,
    NumberSelector,
    NumberSelectorConfig,
    NumberSelectorMode,
    TimeSelector,
)

from .const import (
    CONF_CAST_ENTITY,
    CONF_DLNA_ENTITY,
    DEFAULT_FM_LABELS,
    DOMAIN,
    MAX_FM_PRESETS,
)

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


def _discover_related_entities(
    hass: HomeAssistant, host: str
) -> tuple[str | None, str | None]:
    """Ищет связанные сущности dlna_dmr и cast по IP-адресу или имени Panasonic/PMX802."""
    ent_reg = er.async_get(hass)
    dev_reg = dr.async_get(hass)

    dlna_by_ip: str | None = None
    cast_by_ip: str | None = None
    dlna_by_name: str | None = None
    cast_by_name: str | None = None

    matching_entry_ids: set[str] = set()
    for entry in hass.config_entries.async_entries():
        if entry.domain not in ("dlna_dmr", "cast"):
            continue
        blob = json.dumps(
            {"data": dict(entry.data), "options": dict(entry.options)}, default=str
        )
        if host in blob:
            matching_entry_ids.add(entry.entry_id)

    for entity in ent_reg.entities.values():
        if entity.domain != "media_player" or entity.disabled_by is not None:
            continue

        if entity.config_entry_id in matching_entry_ids:
            if entity.platform == "dlna_dmr" and not dlna_by_ip:
                dlna_by_ip = entity.entity_id
            elif entity.platform == "cast" and not cast_by_ip:
                cast_by_ip = entity.entity_id

        if entity.platform in ("dlna_dmr", "cast"):
            device = dev_reg.async_get(entity.device_id) if entity.device_id else None
            dev_text = " ".join(
                str(x)
                for x in (
                    entity.entity_id,
                    entity.original_name,
                    device.name if device else "",
                    device.model if device else "",
                    device.manufacturer if device else "",
                )
                if x
            ).lower()
            if "pmx802" in dev_text or "panasonic" in dev_text:
                if entity.platform == "dlna_dmr" and not dlna_by_name:
                    dlna_by_name = entity.entity_id
                elif entity.platform == "cast" and not cast_by_name:
                    cast_by_name = entity.entity_id

    return (dlna_by_ip or dlna_by_name), (cast_by_ip or cast_by_name)


class PanasonicConfigFlow(config_entries.ConfigFlow, domain=DOMAIN):
    """Первичная настройка интеграции с проверкой подключения и автопоиском сущностей."""

    VERSION = 1

    def __init__(self) -> None:
        self._host: str = ""

    async def async_step_user(
        self, user_input: dict[str, Any] | None = None
    ) -> FlowResult:
        errors: dict[str, str] = {}

        if user_input is not None:
            host = user_input[CONF_HOST].strip()
            await self.async_set_unique_id(host)
            self._abort_if_unique_id_configured()

            if await _async_validate_connection(self.hass, host):
                self._host = host
                return await self.async_step_entities()
            errors["base"] = "cannot_connect"

        schema = vol.Schema({vol.Required(CONF_HOST): str})
        return self.async_show_form(step_id="user", data_schema=schema, errors=errors)

    async def async_step_entities(
        self, user_input: dict[str, Any] | None = None
    ) -> FlowResult:
        """Второй шаг: автоподстановка найденных DLNA и Google Cast плееров."""
        if user_input is not None:
            data = {CONF_HOST: self._host, **user_input}
            return self.async_create_entry(
                title=f"Panasonic SC-PMX802 ({self._host})",
                data=data,
            )

        detected_dlna, detected_cast = _discover_related_entities(self.hass, self._host)

        dlna_key = (
            vol.Optional(CONF_DLNA_ENTITY, default=detected_dlna)
            if detected_dlna
            else vol.Optional(CONF_DLNA_ENTITY)
        )
        cast_key = (
            vol.Optional(CONF_CAST_ENTITY, default=detected_cast)
            if detected_cast
            else vol.Optional(CONF_CAST_ENTITY)
        )

        schema = vol.Schema(
            {
                dlna_key: EntitySelector(EntitySelectorConfig(domain="media_player")),
                cast_key: EntitySelector(EntitySelectorConfig(domain="media_player")),
            }
        )
        return self.async_show_form(step_id="entities", data_schema=schema)

    @staticmethod
    @callback
    def async_get_options_flow(
        config_entry: config_entries.ConfigEntry,
    ) -> PanasonicOptionsFlow:
        """Возвращает обработчик настроек (кнопка «Настроить» в карточке интеграции)."""
        return PanasonicOptionsFlow(config_entry)
class PanasonicOptionsFlow(config_entries.OptionsFlow):
    """Настройка Cast, ограничения громкости, 30 FM-пресетов, чтения частот и авто-RDS."""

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
        default_cast = source_data.get(
            CONF_CAST_ENTITY, self._config_entry.data.get(CONF_CAST_ENTITY)
        )
        cast_key = (
            vol.Optional(CONF_CAST_ENTITY, default=default_cast)
            if default_cast
            else vol.Optional(CONF_CAST_ENTITY)
        )

        fields: dict[Any, Any] = {
            cast_key: EntitySelector(EntitySelectorConfig(domain="media_player")),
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
