"""Diagnostics without spool notes or locations."""

from __future__ import annotations

from homeassistant.components.diagnostics import async_redact_data
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant

from .const import DOMAIN
from .manager import FilamentManager

_REDACT = {"note", "location"}


async def async_get_config_entry_diagnostics(hass: HomeAssistant, entry: ConfigEntry) -> dict:
    """Return counts a bug report can include."""
    manager: FilamentManager = hass.data[DOMAIN][entry.entry_id]
    return async_redact_data(
        {
            "entry_id": entry.entry_id,
            "products": len(manager.inventory.products),
            "spools": len(manager.inventory.spools),
            "active_spools": len(manager.inventory.active_spools()),
            "to_order": len(manager.inventory.to_order(manager.low_stock_grams)),
            "catalog_entries": len(manager.catalog),
            "catalog_fetched_at": (
                manager.catalog_fetched_at.isoformat() if manager.catalog_fetched_at else None
            ),
            "low_stock_grams": manager.low_stock_grams,
        },
        _REDACT,
    )
