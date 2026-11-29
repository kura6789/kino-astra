"""Kalendarz z seansami - widoczny od razu w panelu bocznym „Kalendarz"."""

from __future__ import annotations

from datetime import datetime, timedelta

from homeassistant.components.calendar import CalendarEntity, CalendarEvent
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.helpers.device_registry import DeviceEntryType, DeviceInfo
from homeassistant.helpers.entity_platform import AddEntitiesCallback
from homeassistant.helpers.update_coordinator import CoordinatorEntity
from homeassistant.util import dt as dt_util

from .const import DOMAIN
from .coordinator import KinoCoordinator
from .parser import Screening

DEFAULT_LENGTH = timedelta(hours=2)


async def async_setup_entry(
    hass: HomeAssistant, entry: ConfigEntry, async_add_entities: AddEntitiesCallback
) -> None:
    """Dodaje kalendarz."""
    async_add_entities([KinoCalendar(entry.runtime_data, entry)])


def _to_event(item: Screening) -> CalendarEvent:
    tz = dt_util.DEFAULT_TIME_ZONE
    start = item.start.replace(tzinfo=tz)
    end = (item.end or item.start + DEFAULT_LENGTH).replace(tzinfo=tz)
    summary = f"{item.title} ({item.fmt})" if item.fmt else item.title
    return CalendarEvent(
        start=start,
        end=end,
        summary=summary,
        description=f"Bilety: {item.url}",
        location=item.place or None,
    )


class KinoCalendar(CoordinatorEntity[KinoCoordinator], CalendarEntity):
    """Seanse jako wydarzenia kalendarza."""

    _attr_has_entity_name = True
    _attr_name = "Repertuar"
    _attr_icon = "mdi:movie-open"

    def __init__(self, coordinator: KinoCoordinator, entry: ConfigEntry) -> None:
        super().__init__(coordinator)
        self._attr_unique_id = f"{entry.entry_id}_calendar"
        self._attr_device_info = DeviceInfo(
            identifiers={(DOMAIN, entry.entry_id)},
            name=entry.title,
            manufacturer="bilety24.pl",
            entry_type=DeviceEntryType.SERVICE,
        )

    def _all(self) -> list[Screening]:
        items = [s for v in (self.coordinator.data or {}).values() for s in v]
        return sorted(items, key=lambda s: s.start)

    @property
    def event(self) -> CalendarEvent | None:
        """Trwający lub najbliższy seans."""
        now = dt_util.now().replace(tzinfo=None)
        for item in self._all():
            if (item.end or item.start + DEFAULT_LENGTH) > now:
                return _to_event(item)
        return None

    async def async_get_events(
        self, hass: HomeAssistant, start_date: datetime, end_date: datetime
    ) -> list[CalendarEvent]:
        """Seanse w podanym zakresie."""
        events = []
        for item in self._all():
            event = _to_event(item)
            if event.start < end_date and event.end > start_date:
                events.append(event)
        return events
