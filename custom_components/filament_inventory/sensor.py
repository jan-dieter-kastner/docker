"""Remaining weight and the order list."""

from __future__ import annotations

from homeassistant.components.sensor import SensorDeviceClass, SensorEntity, SensorStateClass
from homeassistant.config_entries import ConfigEntry
from homeassistant.const import UnitOfMass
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
    """Create one sensor per spool plus the shelf totals."""
    manager: FilamentManager = hass.data[DOMAIN][entry.entry_id]
    created: dict[str, SpoolSensor] = {}
    summaries: list[SensorEntity] = [SpoolCountSensor(manager), ToOrderSensor(manager)]

    def _add_missing() -> None:
        fresh = []
        for spool in manager.inventory.active_spools():
            if spool["id"] not in created:
                entity = SpoolSensor(manager, spool["id"])
                created[spool["id"]] = entity
                fresh.append(entity)
        if fresh:
            async_add_entities(fresh)

    _add_missing()
    async_add_entities(summaries)

    @callback
    def _updated() -> None:
        active = {spool["id"] for spool in manager.inventory.active_spools()}
        _add_missing()
        for spool_id in [sid for sid in created if sid not in active]:
            created.pop(spool_id).async_remove()
        for entity in (*summaries, *created.values()):
            entity.async_write_ha_state()

    entry.async_on_unload(
        async_dispatcher_connect(hass, f"{SIGNAL_UPDATE}_{entry.entry_id}", _updated)
    )


class SpoolCountSensor(FilamentEntity, SensorEntity):
    """How many spools are on the shelf."""

    _attr_translation_key = "spool_count"
    _attr_state_class = SensorStateClass.MEASUREMENT
    _attr_icon = "mdi:printer-3d"

    def __init__(self, manager: FilamentManager) -> None:
        super().__init__(manager)
        self._attr_unique_id = f"{manager.entry.entry_id}_spool_count"

    @property
    def native_value(self) -> int:
        return len(self.manager.inventory.active_spools())

    @property
    def extra_state_attributes(self) -> dict:
        active = self.manager.inventory.active_spools()
        return {
            "remaining_grams": round(sum(float(spool["remaining_weight"]) for spool in active), 1)
        }


class ToOrderSensor(FilamentEntity, SensorEntity):
    """Products with no spool still heavy enough to print."""

    _attr_translation_key = "to_order"
    _attr_state_class = SensorStateClass.MEASUREMENT
    _attr_icon = "mdi:cart-outline"

    def __init__(self, manager: FilamentManager) -> None:
        super().__init__(manager)
        self._attr_unique_id = f"{manager.entry.entry_id}_to_order"

    @property
    def native_value(self) -> int:
        return len(self.manager.inventory.to_order(self.manager.low_stock_grams))

    @property
    def extra_state_attributes(self) -> dict:
        return {"products": self.manager.inventory.to_order(self.manager.low_stock_grams)}


class SpoolSensor(FilamentEntity, SensorEntity):
    """Grams left on one spool."""

    _attr_has_entity_name = False
    _attr_device_class = SensorDeviceClass.WEIGHT
    _attr_native_unit_of_measurement = UnitOfMass.GRAMS
    _attr_state_class = SensorStateClass.MEASUREMENT
    _attr_suggested_display_precision = 0
    _attr_icon = "mdi:printer-3d-nozzle"

    def __init__(self, manager: FilamentManager, spool_id: str) -> None:
        super().__init__(manager)
        self.spool_id = spool_id
        self._attr_unique_id = f"{manager.entry.entry_id}_{spool_id}"

    @property
    def name(self) -> str:
        view = self.manager.inventory.spool_view(self.manager.inventory.get_spool(self.spool_id))
        product = view["product"]
        line = f" {product['line']}" if product["line"] else ""
        return f"{product['brand']}{line} {product['color']}"

    @property
    def native_value(self) -> float | None:
        spool = self.manager.inventory.spools.get(self.spool_id)
        if spool is None or spool.get("archived"):
            return None
        return float(spool["remaining_weight"])

    @property
    def extra_state_attributes(self) -> dict:
        view = self.manager.inventory.spool_view(self.manager.inventory.get_spool(self.spool_id))
        product = view["product"]
        return {
            "spool_id": view["id"],
            "code": view["code"],
            "brand": product["brand"],
            "line": product["line"],
            "material": product["material"],
            "color": product["color"],
            "color_hex": product["color_hex"],
            "diameter": product["diameter"],
            "nominal_weight": product["nominal_weight"],
            "percent": view["percent"],
            "location": view["location"],
            "low_stock": float(view["remaining_weight"]) < self.manager.low_stock_grams,
            "loaded": self.manager.inventory.loaded_spool_id == view["id"],
        }
