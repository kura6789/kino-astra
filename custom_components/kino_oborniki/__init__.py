"""Integracja Kino - repertuar z bilety24.pl."""

from __future__ import annotations

from collections.abc import Callable
from pathlib import Path

from homeassistant.components import frontend, panel_custom
from homeassistant.components.http import StaticPathConfig
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers import entity_registry as er
from homeassistant.helpers.event import async_call_later, async_track_time_change

from .const import (
    CONF_CALENDAR,
    DEFAULT_CALENDAR,
    DOMAIN,
    MAX_RETRIES,
    REFRESH_HOUR,
    REFRESH_MINUTE,
    RETRY_DELAY,
)
from .coordinator import KinoCoordinator
from .views import KinoPosterView

PANEL_URL_PATH = "kino"
STATIC_URL = f"/{DOMAIN}_static/kino-panel.js"
VERSION = "0.3.2"


def _platforms(entry: ConfigEntry) -> list[str]:
    """Kalendarz jest opcjonalny."""
    enabled = entry.options.get(
        CONF_CALENDAR, entry.data.get(CONF_CALENDAR, DEFAULT_CALENDAR)
    )
    return ["sensor", "calendar"] if enabled else ["sensor"]


async def _async_register_panel(hass: HomeAssistant) -> None:
    """Dodaje panel „Kino" do paska bocznego (raz na instancję HA)."""
    state = hass.data.setdefault(DOMAIN, {})
    if not state.get("static"):
        await hass.http.async_register_static_paths(
            [
                StaticPathConfig(
                    STATIC_URL,
                    str(Path(__file__).parent / "frontend" / "kino-panel.js"),
                    False,
                )
            ]
        )
        state["static"] = True
    if not state.get("view"):
        hass.http.register_view(KinoPosterView(state.setdefault("posters", {})))
        state["view"] = True
    if PANEL_URL_PATH in hass.data.get(frontend.DATA_PANELS, {}):
        return
    await panel_custom.async_register_panel(
        hass,
        webcomponent_name="kino-panel",
        frontend_url_path=PANEL_URL_PATH,
        module_url=f"{STATIC_URL}?v={VERSION}",
        sidebar_title="Kino",
        sidebar_icon="mdi:movie-open",
        require_admin=False,
    )


def _setup_daily_refresh(
    hass: HomeAssistant, coordinator: KinoCoordinator
) -> Callable[[], None]:
    """Odświeżanie raz dziennie o 00:05; przy błędzie kilka ponowień co 30 min."""
    retry_cancel: Callable[[], None] | None = None

    async def _refresh(attempt: int = 0) -> None:
        nonlocal retry_cancel
        retry_cancel = None
        await coordinator.async_refresh()
        if not coordinator.last_update_success and attempt < MAX_RETRIES:

            @callback
            def _retry(_now) -> None:
                hass.async_create_task(_refresh(attempt + 1))

            retry_cancel = async_call_later(hass, RETRY_DELAY, _retry)

    @callback
    def _on_time(_now) -> None:
        hass.async_create_task(_refresh())

    cancel_time = async_track_time_change(
        hass, _on_time, hour=REFRESH_HOUR, minute=REFRESH_MINUTE, second=0
    )

    @callback
    def _cancel() -> None:
        cancel_time()
        if retry_cancel:
            retry_cancel()

    return _cancel


async def async_setup_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    """Uruchomienie wpisu konfiguracji."""
    coordinator = KinoCoordinator(hass, entry)
    await coordinator.async_config_entry_first_refresh()
    entry.runtime_data = coordinator

    platforms = _platforms(entry)
    coordinator.platforms = platforms  # do poprawnego wyładowania po zmianie opcji
    if "calendar" not in platforms:
        # kalendarz wyłączony - usuń osierocony wpis z rejestru encji
        registry = er.async_get(hass)
        entity_id = registry.async_get_entity_id(
            "calendar", DOMAIN, f"{entry.entry_id}_calendar"
        )
        if entity_id:
            registry.async_remove(entity_id)

    await _async_register_panel(hass)
    await hass.config_entries.async_forward_entry_setups(entry, platforms)
    entry.async_on_unload(_setup_daily_refresh(hass, coordinator))
    entry.async_on_unload(entry.add_update_listener(_async_reload))
    return True


async def async_unload_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    """Wyładowanie wpisu."""
    unloaded = await hass.config_entries.async_unload_platforms(
        entry, entry.runtime_data.platforms
    )
    if unloaded:
        others = [
            e
            for e in hass.config_entries.async_entries(DOMAIN)
            if e.entry_id != entry.entry_id
        ]
        if not others:
            frontend.async_remove_panel(hass, PANEL_URL_PATH)
    return unloaded


async def _async_reload(hass: HomeAssistant, entry: ConfigEntry) -> None:
    await hass.config_entries.async_reload(entry.entry_id)
