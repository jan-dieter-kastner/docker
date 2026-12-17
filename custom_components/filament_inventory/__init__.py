"""Filament Inventory for Home Assistant."""

from __future__ import annotations

from pathlib import Path

from homeassistant.components import frontend, panel_custom, websocket_api
from homeassistant.components.http import StaticPathConfig
from homeassistant.config_entries import ConfigEntry
from homeassistant.const import Platform
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers.typing import ConfigType

from .const import DOMAIN, PANEL_URL, STATIC_URL, VERSION
from .inventory import InventoryError
from .manager import FilamentManager, get_manager
from .services import async_setup_services
from .websocket import async_register_websocket

PLATFORMS = [Platform.SENSOR, Platform.SELECT]
_STATIC_KEY = "static_registered"


async def async_setup(hass: HomeAssistant, config: ConfigType) -> bool:
    """Register actions and the sidebar page once."""
    hass.data.setdefault(DOMAIN, {})
    async_setup_services(hass)
    async_register_websocket(hass)
    await _async_register_static(hass)
    return True


async def async_setup_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    """Load the inventory and expose it to Home Assistant."""
    manager = FilamentManager(hass, entry)
    await manager.async_load()
    hass.data.setdefault(DOMAIN, {})[entry.entry_id] = manager
    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)
    await _async_register_panel(hass)
    entry.async_on_unload(entry.add_update_listener(_async_reload))
    entry.async_on_unload(manager.stop_printer)
    await manager.async_watch_printer()
    hass.async_create_task(manager.async_refresh_catalog())
    return True


async def async_unload_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    """Remove the inventory."""
    unloaded = await hass.config_entries.async_unload_platforms(entry, PLATFORMS)
    if unloaded:
        hass.data[DOMAIN].pop(entry.entry_id, None)
        if get_manager(hass) is None:
            _async_remove_panel(hass)
    return unloaded


async def _async_reload(hass: HomeAssistant, entry: ConfigEntry) -> None:
    await hass.config_entries.async_reload(entry.entry_id)


async def _async_register_static(hass: HomeAssistant) -> None:
    if hass.data[DOMAIN].get(_STATIC_KEY):
        return
    panel_dir = Path(__file__).parent / "panel"
    await hass.http.async_register_static_paths(
        [StaticPathConfig(STATIC_URL, str(panel_dir), cache_headers=False)]
    )
    hass.data[DOMAIN][_STATIC_KEY] = True
    _async_try_register_card(hass)


def _async_try_register_card(hass: HomeAssistant) -> None:
    """Add the dashboard card when Lovelace stores its resources."""
    lovelace = hass.data.get("lovelace")
    resources = getattr(lovelace, "resources", None)
    if resources is None:
        return
    url = f"{STATIC_URL}/panel.js?v={VERSION}"
    try:
        existing = resources.async_items()
    except Exception:  # noqa: BLE001 - Lovelace resource API differs by mode
        return
    if any(str(item.get("url", "")).startswith(STATIC_URL) for item in existing):
        return
    hass.async_create_task(resources.async_create_item({"res_type": "module", "url": url}))


def _async_remove_panel(hass: HomeAssistant) -> None:
    """Remove the sidebar panel when it is already registered."""
    if frontend.async_panel_exists(hass, PANEL_URL):
        frontend.async_remove_panel(hass, PANEL_URL)


async def _async_register_panel(hass: HomeAssistant) -> None:
    _async_remove_panel(hass)
    await panel_custom.async_register_panel(
        hass,
        webcomponent_name="filament-inventory-panel",
        frontend_url_path=PANEL_URL,
        sidebar_title="Filament",
        sidebar_icon="mdi:printer-3d-nozzle",
        module_url=f"{STATIC_URL}/panel.js?v={VERSION}",
        embed_iframe=False,
        require_admin=False,
        config={},
    )


def async_service_manager(hass: HomeAssistant) -> FilamentManager:
    """Return the inventory or a Home Assistant error."""
    try:
        manager = get_manager(hass)
        if manager is None:
            raise InventoryError("Filament inventory is not set up")
        return manager
    except InventoryError as err:
        raise HomeAssistantError(str(err)) from err


__all__ = ["async_service_manager", "websocket_api"]
