"""Koordynator pobierający repertuar."""

from __future__ import annotations

import asyncio
import logging
from collections import defaultdict
from datetime import date, timedelta

import aiohttp

from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.helpers.aiohttp_client import async_get_clientsession
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator, UpdateFailed
from homeassistant.util import dt as dt_util

from .const import CONF_DAYS, CONF_URL, DEFAULT_DAYS, DOMAIN, HEADERS, UPDATE_INTERVAL
from .parser import Screening, parse_repertoire

_LOGGER = logging.getLogger(__name__)
TIMEOUT = aiohttp.ClientTimeout(total=20)


class KinoCoordinator(DataUpdateCoordinator[dict[date, list[Screening]]]):
    """Pobiera repertuar na kilka dni do przodu."""

    def __init__(self, hass: HomeAssistant, entry: ConfigEntry) -> None:
        super().__init__(
            hass,
            _LOGGER,
            name=DOMAIN,
            update_interval=UPDATE_INTERVAL,
            config_entry=entry,
        )
        self._url: str = entry.data[CONF_URL]
        self._days: int = entry.options.get(
            CONF_DAYS, entry.data.get(CONF_DAYS, DEFAULT_DAYS)
        )

    async def _fetch_day(self, session: aiohttp.ClientSession, day: date) -> str:
        async with session.get(
            self._url,
            params={"b24_day": day.isoformat()},
            headers=HEADERS,
            timeout=TIMEOUT,
        ) as resp:
            resp.raise_for_status()
            return await resp.text()

    async def _async_update_data(self) -> dict[date, list[Screening]]:
        session = async_get_clientsession(self.hass)
        today = dt_util.now().date()
        found: dict[str, Screening] = {}
        errors = 0
        pages_with_tickets_but_no_match = 0

        for offset in range(self._days):
            day = today + timedelta(days=offset)
            if offset:
                await asyncio.sleep(1)  # nie męczymy serwera
            try:
                html = await self._fetch_day(session, day)
            except (aiohttp.ClientError, asyncio.TimeoutError) as err:
                errors += 1
                _LOGGER.debug("Nie udało się pobrać repertuaru na %s: %s", day, err)
                continue

            items = await self.hass.async_add_executor_job(
                parse_repertoire, html, self._url
            )
            if not items and "kup-bilety" in html:
                pages_with_tickets_but_no_match += 1
            for item in items:
                found[item.ticket_id] = item

        if errors == self._days:
            raise UpdateFailed("Nie można pobrać strony repertuaru")

        if pages_with_tickets_but_no_match:
            _LOGGER.warning(
                "Strona zawiera linki do biletów, ale parser nie rozpoznał żadnego "
                "seansu - prawdopodobnie zmienił się układ strony"
            )

        by_day: dict[date, list[Screening]] = defaultdict(list)
        for item in found.values():
            if item.start.date() >= today:
                by_day[item.start.date()].append(item)
        for items in by_day.values():
            items.sort(key=lambda s: s.start)
        return dict(by_day)
