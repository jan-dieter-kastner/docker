"""Which spool is loaded in the printer."""

from __future__ import annotations

from homeassistant.components.select import SelectEntity
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers.dispatcher import async_dispatcher_connect
from homeassistant.helpers.entity_platform import AddEntitiesCallback

from .const import DOMAIN, SIGNAL_UPDATE
from .entity import FilamentEntity
from .manager import FilamentManager


async def async_setup_entry(
    hass: HomeAssistant,
    entry: ConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    """Create the loaded-spool selector."""
    manager: FilamentManager = hass.data[DOMAIN][entry.entry_id]
    entity = LoadedSpoolSelect(manager)
    async_add_entities([entity])

    @callback
    def _updated() -> None:
        entity.async_write_ha_state()

    entry.async_on_unload(
        async_dispatcher_connect(hass, f"{SIGNAL_UPDATE}_{entry.entry_id}", _updated)
    )


class LoadedSpoolSelect(FilamentEntity, SelectEntity):
    """The spool that print usage is subtracted from."""

    _attr_translation_key = "loaded_spool"
    _attr_icon = "mdi:printer-3d-nozzle"

    def __init__(self, manager: FilamentManager) -> None:
        super().__init__(manager)
        self._attr_unique_id = f"{manager.entry.entry_id}_loaded_spool"
        self._labels: dict[str, str] = {}

    def _rebuild(self) -> None:
        self._labels = {}
        for spool in self.manager.inventory.active_spools():
            view = self.manager.inventory.spool_view(spool)
            product = view["product"]
            label = f"{product['brand']} {product['color']} · {spool['id']}"
            self._labels[label] = spool["id"]

    @property
    def options(self) -> list[str]:
        self._rebuild()
        return list(self._labels)

    @property
    def current_option(self) -> str | None:
        self._rebuild()
        loaded = self.manager.inventory.loaded_spool_id
        for label, spool_id in self._labels.items():
            if spool_id == loaded:
                return label
        return None

    async def async_select_option(self, option: str) -> None:
        spool_id = self._labels.get(option)
        if spool_id is None:
            self._rebuild()
            spool_id = self._labels.get(option)
        if spool_id is None:
            return
        await self.manager.async_set_loaded(spool_id)
