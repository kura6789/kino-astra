"""Konfiguracja integracji z poziomu UI."""

from __future__ import annotations

import asyncio
from typing import Any

import aiohttp
import voluptuous as vol

from homeassistant.config_entries import (
    ConfigEntry,
    ConfigFlow,
    ConfigFlowResult,
    OptionsFlow,
)
from homeassistant.const import CONF_NAME
from homeassistant.core import callback
from homeassistant.helpers.aiohttp_client import async_get_clientsession

from .const import (
    CONF_CALENDAR,
    CONF_DAYS,
    CONF_URL,
    DEFAULT_CALENDAR,
    DEFAULT_DAYS,
    DEFAULT_NAME,
    DEFAULT_URL,
    DOMAIN,
    HEADERS,
)

DAYS_VALIDATOR = vol.All(vol.Coerce(int), vol.Range(min=1, max=14))


class KinoConfigFlow(ConfigFlow, domain=DOMAIN):
    """Dodawanie integracji."""

    VERSION = 1

    async def async_step_user(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        errors: dict[str, str] = {}

        if user_input is not None:
            url = user_input[CONF_URL].strip()
            await self.async_set_unique_id(url.rstrip("/").lower())
            self._abort_if_unique_id_configured()

            session = async_get_clientsession(self.hass)
            try:
                async with session.get(
                    url, headers=HEADERS, timeout=aiohttp.ClientTimeout(total=20)
                ) as resp:
                    resp.raise_for_status()
            except (aiohttp.ClientError, asyncio.TimeoutError):
                errors["base"] = "cannot_connect"
            else:
                return self.async_create_entry(
                    title=user_input[CONF_NAME],
                    data={
                        CONF_URL: url,
                        CONF_DAYS: user_input[CONF_DAYS],
                        CONF_CALENDAR: user_input[CONF_CALENDAR],
                    },
                )

        schema = vol.Schema(
            {
                vol.Required(CONF_NAME, default=DEFAULT_NAME): str,
                vol.Required(CONF_URL, default=DEFAULT_URL): str,
                vol.Required(CONF_DAYS, default=DEFAULT_DAYS): DAYS_VALIDATOR,
                vol.Required(CONF_CALENDAR, default=DEFAULT_CALENDAR): bool,
            }
        )
        return self.async_show_form(step_id="user", data_schema=schema, errors=errors)

    @staticmethod
    @callback
    def async_get_options_flow(config_entry: ConfigEntry) -> OptionsFlow:
        return KinoOptionsFlow()


class KinoOptionsFlow(OptionsFlow):
    """Zmiana liczby dni do przodu i kalendarza."""

    async def async_step_init(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        if user_input is not None:
            return self.async_create_entry(data=user_input)

        entry = self.config_entry
        days = entry.options.get(CONF_DAYS, entry.data.get(CONF_DAYS, DEFAULT_DAYS))
        calendar = entry.options.get(
            CONF_CALENDAR, entry.data.get(CONF_CALENDAR, DEFAULT_CALENDAR)
        )
        return self.async_show_form(
            step_id="init",
            data_schema=vol.Schema(
                {
                    vol.Required(CONF_DAYS, default=days): DAYS_VALIDATOR,
                    vol.Required(CONF_CALENDAR, default=calendar): bool,
                }
            ),
        )
