"""Sensory z repertuarem."""

from __future__ import annotations

from datetime import date, datetime, timedelta
from collections.abc import Callable
from typing import Any

from homeassistant.components.sensor import SensorDeviceClass, SensorEntity
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers.device_registry import DeviceEntryType, DeviceInfo
from homeassistant.helpers.entity_platform import AddEntitiesCallback
from homeassistant.helpers.event import async_track_point_in_time
from homeassistant.helpers.update_coordinator import CoordinatorEntity
from homeassistant.util import dt as dt_util

from .const import DOMAIN
from .coordinator import KinoCoordinator
from .parser import Screening, render_markdown, render_week_markdown
from .views import POSTER_PATH


async def async_setup_entry(
    hass: HomeAssistant, entry: ConfigEntry, async_add_entities: AddEntitiesCallback
) -> None:
    """Dodaje sensory."""
    coordinator: KinoCoordinator = entry.runtime_data
    async_add_entities(
        [
            KinoDaySensor(coordinator, entry, 0, "Dziś", "today"),
            KinoDaySensor(coordinator, entry, 1, "Jutro", "tomorrow"),
            KinoWeekSensor(coordinator, entry),
            KinoNextSensor(coordinator, entry),
        ]
    )


class KinoBaseSensor(CoordinatorEntity[KinoCoordinator], SensorEntity):
    """Wspólna baza sensorów."""

    _attr_has_entity_name = True
    _attr_icon = "mdi:movie-open"
    # duże atrybuty nie trafiają do bazy recordera
    _unrecorded_attributes = frozenset(
        {"screenings", "markdown", "days", "films", "upcoming"}
    )

    def __init__(
        self, coordinator: KinoCoordinator, entry: ConfigEntry, key: str
    ) -> None:
        super().__init__(coordinator)
        self._attr_unique_id = f"{entry.entry_id}_{key}"
        self._attr_device_info = DeviceInfo(
            identifiers={(DOMAIN, entry.entry_id)},
            name=entry.title,
            manufacturer="bilety24.pl",
            entry_type=DeviceEntryType.SERVICE,
        )

    @property
    def _by_day(self) -> dict[date, list[Screening]]:
        return self.coordinator.data or {}


class KinoDaySensor(KinoBaseSensor):
    """Seanse jednego dnia (dziś / jutro)."""

    def __init__(
        self,
        coordinator: KinoCoordinator,
        entry: ConfigEntry,
        offset: int,
        name: str,
        key: str,
    ) -> None:
        super().__init__(coordinator, entry, key)
        self._offset = offset
        self._attr_name = name

    @property
    def _screenings(self) -> list[Screening]:
        day = dt_util.now().date() + timedelta(days=self._offset)
        return self._by_day.get(day, [])

    @property
    def native_value(self) -> int:
        return len(self._screenings)

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        day = dt_util.now().date() + timedelta(days=self._offset)
        return {
            "date": day.isoformat(),
            "screenings": [s.as_dict() for s in self._screenings],
            "markdown": render_markdown(self._screenings),
        }


class KinoWeekSensor(KinoBaseSensor):
    """Cały pobrany zakres dni."""

    _attr_name = "Tydzień"

    def __init__(self, coordinator: KinoCoordinator, entry: ConfigEntry) -> None:
        super().__init__(coordinator, entry, "week")

    @property
    def native_value(self) -> int:
        return sum(len(v) for v in self._by_day.values())

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        return {
            "source": DOMAIN,
            "films": {
                film_id: {
                    **film.as_dict(),
                    # lokalna kopia plakatu, jeśli udało się ją pobrać
                    **(
                        {"poster": f"{POSTER_PATH}/{film_id}"}
                        if film_id in self.coordinator.posters
                        else {}
                    ),
                }
                for film_id, film in self.coordinator.films.items()
            },
            "days": {
                day.isoformat(): [s.as_dict() for s in items]
                for day, items in sorted(self._by_day.items())
            },
            "markdown": render_week_markdown(self._by_day),
        }


class KinoNextSensor(KinoBaseSensor):
    """Najbliższy seans (znacznik czasu)."""

    _attr_name = "Najbliższy seans"
    _attr_device_class = SensorDeviceClass.TIMESTAMP

    def __init__(self, coordinator: KinoCoordinator, entry: ConfigEntry) -> None:
        super().__init__(coordinator, entry, "next")
        self._unsub: Callable[[], None] | None = None

    async def async_added_to_hass(self) -> None:
        await super().async_added_to_hass()
        self._schedule()

    async def async_will_remove_from_hass(self) -> None:
        self._cancel()
        await super().async_will_remove_from_hass()

    def _cancel(self) -> None:
        if self._unsub:
            self._unsub()
            self._unsub = None

    def _schedule(self) -> None:
        """Odśwież stan dokładnie w chwili rozpoczęcia najbliższego seansu."""
        self._cancel()
        upcoming = self._upcoming
        if upcoming:
            when = upcoming[0].start.replace(tzinfo=dt_util.DEFAULT_TIME_ZONE)
            self._unsub = async_track_point_in_time(self.hass, self._fire, when)

    @callback
    def _fire(self, _now: datetime) -> None:
        self._unsub = None
        self.async_write_ha_state()
        self._schedule()

    @callback
    def _handle_coordinator_update(self) -> None:
        super()._handle_coordinator_update()
        self._schedule()

    @property
    def _upcoming(self) -> list[Screening]:
        now = dt_util.now().replace(tzinfo=None)
        items = [s for v in self._by_day.values() for s in v if s.start > now]
        return sorted(items, key=lambda s: s.start)

    @property
    def native_value(self) -> datetime | None:
        upcoming = self._upcoming
        if not upcoming:
            return None
        return upcoming[0].start.replace(tzinfo=dt_util.DEFAULT_TIME_ZONE)

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        upcoming = self._upcoming
        attrs: dict[str, Any] = {"upcoming": [s.as_dict() for s in upcoming[:10]]}
        if upcoming:
            attrs.update(
                title=upcoming[0].title,
                format=upcoming[0].fmt or None,
                url=upcoming[0].url,
            )
        return attrs
