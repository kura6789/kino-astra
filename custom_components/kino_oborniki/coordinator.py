"""Koordynator pobierający repertuar."""

from __future__ import annotations

import asyncio
import logging
from collections import defaultdict
from datetime import date, timedelta
from urllib.parse import urljoin

import aiohttp

from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.helpers.aiohttp_client import async_get_clientsession
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator, UpdateFailed
from homeassistant.util import dt as dt_util

from .const import CONF_DAYS, CONF_URL, DEFAULT_DAYS, DOMAIN, HEADERS
from .parser import FilmInfo, Screening, parse_event_page, parse_repertoire

_LOGGER = logging.getLogger(__name__)
TIMEOUT = aiohttp.ClientTimeout(total=20)
MAX_POSTER_BYTES = 3 * 1024 * 1024


class KinoCoordinator(DataUpdateCoordinator[dict[date, list[Screening]]]):
    """Pobiera repertuar na kilka dni do przodu."""

    def __init__(self, hass: HomeAssistant, entry: ConfigEntry) -> None:
        super().__init__(
            hass,
            _LOGGER,
            name=DOMAIN,
            update_interval=None,  # odświeżanie planuje __init__.py (00:05)
            config_entry=entry,
        )
        self._url: str = entry.data[CONF_URL]
        self._days: int = entry.options.get(
            CONF_DAYS, entry.data.get(CONF_DAYS, DEFAULT_DAYS)
        )
        # id wydarzenia -> plakat i opis (pamięć podręczna do restartu HA)
        self.films: dict[str, FilmInfo] = {}
        self.platforms: list[str] = []
        # id wydarzenia -> (bajty, content-type); wspólne dla widoku HTTP z plakatami
        self.posters: dict[str, tuple[bytes, str]] = hass.data.setdefault(
            DOMAIN, {}
        ).setdefault("posters", {})

    async def _fetch_day(self, session: aiohttp.ClientSession, day: date) -> str:
        async with session.get(
            self._url,
            params={"b24_day": day.isoformat()},
            headers=HEADERS,
            timeout=TIMEOUT,
        ) as resp:
            resp.raise_for_status()
            return await resp.text()

    async def _fetch_films(
        self, session: aiohttp.ClientSession, event_ids: set[str]
    ) -> None:
        """Dociąga plakat i opis filmów, których jeszcze nie mamy."""
        for event_id in sorted(event_ids - self.films.keys()):
            await asyncio.sleep(1)
            page_url = urljoin(self._url, f"/wydarzenie/?id={event_id}")
            try:
                async with session.get(
                    page_url, headers=HEADERS, timeout=TIMEOUT
                ) as resp:
                    resp.raise_for_status()
                    html = await resp.text()
            except (aiohttp.ClientError, asyncio.TimeoutError) as err:
                _LOGGER.debug("Nie udało się pobrać filmu %s: %s", event_id, err)
                continue
            self.films[event_id] = await self.hass.async_add_executor_job(
                parse_event_page, html, page_url
            )

    async def _fetch_posters(self, session: aiohttp.ClientSession) -> None:
        """Pobiera plakaty ze strony kina (z jej Refererem) i trzyma w pamięci."""
        headers = {**HEADERS, "Referer": self._url, "Accept": "image/*"}
        for event_id, info in list(self.films.items()):
            if not info.poster or event_id in self.posters:
                continue
            await asyncio.sleep(0.5)
            try:
                async with session.get(
                    info.poster, headers=headers, timeout=TIMEOUT
                ) as resp:
                    resp.raise_for_status()
                    content_type = resp.headers.get("Content-Type", "")
                    if not content_type.startswith("image/"):
                        _LOGGER.warning(
                            "Plakat %s: nieoczekiwany typ %s", info.poster, content_type
                        )
                        continue
                    if (resp.content_length or 0) > MAX_POSTER_BYTES:
                        continue
                    data = await resp.read()
            except (aiohttp.ClientError, asyncio.TimeoutError) as err:
                _LOGGER.warning("Nie udało się pobrać plakatu %s: %s", info.poster, err)
                continue
            if len(data) <= MAX_POSTER_BYTES:
                self.posters[event_id] = (data, content_type)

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

        await self._fetch_films(
            session, {s.event_id for s in found.values() if s.event_id}
        )
        await self._fetch_posters(session)

        by_day: dict[date, list[Screening]] = defaultdict(list)
        for item in found.values():
            if item.start.date() >= today:
                by_day[item.start.date()].append(item)
        for items in by_day.values():
            items.sort(key=lambda s: s.start)
        return dict(by_day)
