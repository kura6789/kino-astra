"""Integracja Kino - repertuar z bilety24.pl."""

from __future__ import annotations

from pathlib import Path

from homeassistant.components import frontend, panel_custom
from homeassistant.components.http import StaticPathConfig
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant

from .const import DOMAIN
from .coordinator import KinoCoordinator

PLATFORMS = ["sensor", "calendar"]

PANEL_URL_PATH = "kino"
STATIC_URL = f"/{DOMAIN}_static/kino-panel.js"
VERSION = "0.2.0"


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


async def async_setup_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    """Uruchomienie wpisu konfiguracji."""
    coordinator = KinoCoordinator(hass, entry)
    await coordinator.async_config_entry_first_refresh()
    entry.runtime_data = coordinator

    await _async_register_panel(hass)
    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)
    entry.async_on_unload(entry.add_update_listener(_async_reload))
    return True


async def async_unload_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    """Wyładowanie wpisu."""
    unloaded = await hass.config_entries.async_unload_platforms(entry, PLATFORMS)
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
