"""Shared device for every filament entity."""

from __future__ import annotations

from homeassistant.helpers.device_registry import DeviceInfo
from homeassistant.helpers.entity import Entity

from .const import DOMAIN, NAME, VERSION
from .manager import FilamentManager


class FilamentEntity(Entity):
    """Entity attached to the inventory device."""

    _attr_has_entity_name = True

    def __init__(self, manager: FilamentManager) -> None:
        self.manager = manager
        self._attr_device_info = DeviceInfo(
            identifiers={(DOMAIN, manager.entry.entry_id)},
            name=NAME,
            model="Spool inventory",
            sw_version=VERSION,
        )
