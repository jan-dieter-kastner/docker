"""Websocket API used by the inventory panel."""

from __future__ import annotations

import voluptuous as vol

from homeassistant.components import websocket_api
from homeassistant.core import HomeAssistant

from .const import DOMAIN
from .inventory import InventoryError
from .manager import get_manager

_TYPE = vol.Required("type")


def async_register_websocket(hass: HomeAssistant) -> None:
    """Register the panel commands once."""
    if hass.data.get(DOMAIN, {}).get("ws"):
        return
    websocket_api.async_register_command(hass, ws_state)
    websocket_api.async_register_command(hass, ws_scan)
    websocket_api.async_register_command(hass, ws_remember)
    websocket_api.async_register_command(hass, ws_catalog_search)
    websocket_api.async_register_command(hass, ws_add)
    websocket_api.async_register_command(hass, ws_remaining)
    websocket_api.async_register_command(hass, ws_use)
    websocket_api.async_register_command(hass, ws_length)
    websocket_api.async_register_command(hass, ws_archive)
    websocket_api.async_register_command(hass, ws_loaded)
    websocket_api.async_register_command(hass, ws_assign_tool)
    websocket_api.async_register_command(hass, ws_edit)
    websocket_api.async_register_command(hass, ws_check_tools)
    hass.data.setdefault(DOMAIN, {})["ws"] = True


def _manager_or_error(hass, connection, msg):
    manager = get_manager(hass)
    if manager is None:
        connection.send_error(msg["id"], websocket_api.ERR_NOT_FOUND, "Filament inventory is not set up")
    return manager


@websocket_api.websocket_command({_TYPE: "filament_inventory/state"})
@websocket_api.async_response
async def ws_state(hass, connection, msg):
    """Return the whole inventory."""
    manager = _manager_or_error(hass, connection, msg)
    if manager:
        connection.send_result(msg["id"], manager.state())


@websocket_api.websocket_command(
    {
        _TYPE: "filament_inventory/scan",
        vol.Optional("code", default=""): str,
        vol.Optional("text", default=""): str,
    }
)
@websocket_api.async_response
async def ws_scan(hass, connection, msg):
    """Look up a barcode, a spool code, or the words read from a label."""
    manager = _manager_or_error(hass, connection, msg)
    if not manager:
        return
    if not manager.catalog_products:
        await manager.async_refresh_catalog(force=True)
    try:
        connection.send_result(msg["id"], await manager.async_scan(msg.get("code") or "", msg.get("text") or ""))
    except InventoryError as err:
        connection.send_error(msg["id"], websocket_api.ERR_INVALID_FORMAT, str(err))


@websocket_api.websocket_command(
    {
        _TYPE: "filament_inventory/remember",
        vol.Required("product_id"): str,
        vol.Required("code"): str,
        vol.Required("brand"): str,
        vol.Required("material"): str,
    }
)
@websocket_api.async_response
async def ws_remember(hass, connection, msg):
    """Store a scanned code on a confirmed shelf row of the same brand and material."""
    manager = _manager_or_error(hass, connection, msg)
    if not manager:
        return
    try:
        result = await manager.async_remember_label(
            msg["product_id"],
            msg.get("code") or "",
            msg.get("brand") or "",
            msg.get("material") or "",
        )
        connection.send_result(msg["id"], result)
    except InventoryError as err:
        connection.send_error(msg["id"], websocket_api.ERR_INVALID_FORMAT, str(err))


@websocket_api.websocket_command({_TYPE: "filament_inventory/catalog_search", vol.Required("query"): str})
@websocket_api.async_response
async def ws_catalog_search(hass, connection, msg):
    """Search the downloaded catalog by brand and name. Does not scan a code."""
    manager = _manager_or_error(hass, connection, msg)
    if not manager:
        return
    if not manager.catalog_products:
        await manager.async_refresh_catalog(force=True)
    connection.send_result(msg["id"], manager.search_catalog(msg["query"]))


@websocket_api.websocket_command({_TYPE: "filament_inventory/add", vol.Required("spool"): dict})
@websocket_api.async_response
async def ws_add(hass, connection, msg):
    """Add one physical spool."""
    manager = _manager_or_error(hass, connection, msg)
    if not manager:
        return
    try:
        connection.send_result(msg["id"], await manager.async_add_spool(msg["spool"]))
    except InventoryError as err:
        connection.send_error(msg["id"], websocket_api.ERR_INVALID_FORMAT, str(err))


@websocket_api.websocket_command(
    {
        _TYPE: "filament_inventory/remaining",
        vol.Required("spool_id"): str,
        vol.Required("remaining_weight"): vol.Coerce(float),
    }
)
@websocket_api.async_response
async def ws_remaining(hass, connection, msg):
    """Set the grams left on a spool."""
    manager = _manager_or_error(hass, connection, msg)
    if not manager:
        return
    try:
        result = await manager.async_set_remaining(msg["spool_id"], msg["remaining_weight"])
        connection.send_result(msg["id"], result)
    except InventoryError as err:
        connection.send_error(msg["id"], websocket_api.ERR_INVALID_FORMAT, str(err))


@websocket_api.websocket_command(
    {
        _TYPE: "filament_inventory/use",
        vol.Required("spool_id"): str,
        vol.Required("used_weight"): vol.Coerce(float),
    }
)
@websocket_api.async_response
async def ws_use(hass, connection, msg):
    """Subtract grams from a spool."""
    manager = _manager_or_error(hass, connection, msg)
    if not manager:
        return
    try:
        result = await manager.async_use_filament(msg["spool_id"], msg["used_weight"])
        connection.send_result(msg["id"], result)
    except InventoryError as err:
        connection.send_error(msg["id"], websocket_api.ERR_INVALID_FORMAT, str(err))


@websocket_api.websocket_command(
    {
        _TYPE: "filament_inventory/length",
        vol.Optional("spool_id"): str,
        vol.Required("used_length"): vol.Coerce(float),
    }
)
@websocket_api.async_response
async def ws_length(hass, connection, msg):
    """Subtract extruded millimeters, converted with the spool's density."""
    manager = _manager_or_error(hass, connection, msg)
    if not manager:
        return
    try:
        result = await manager.async_use_length(msg.get("spool_id"), msg["used_length"])
        connection.send_result(msg["id"], result)
    except InventoryError as err:
        connection.send_error(msg["id"], websocket_api.ERR_INVALID_FORMAT, str(err))


@websocket_api.websocket_command(
    {
        _TYPE: "filament_inventory/archive",
        vol.Required("spool_id"): str,
        vol.Optional("archived"): bool,
    }
)
@websocket_api.async_response
async def ws_archive(hass, connection, msg):
    """Hide or restore a spool."""
    manager = _manager_or_error(hass, connection, msg)
    if not manager:
        return
    try:
        result = await manager.async_archive(msg["spool_id"], msg.get("archived", True))
        connection.send_result(msg["id"], result)
    except InventoryError as err:
        connection.send_error(msg["id"], websocket_api.ERR_INVALID_FORMAT, str(err))


@websocket_api.websocket_command(
    {
        _TYPE: "filament_inventory/assign_tool",
        vol.Required("tool"): str,
        vol.Optional("spool_id"): str,
    }
)
@websocket_api.async_response
async def ws_assign_tool(hass, connection, msg):
    """Assign one shelf spool to a printer tool. An empty spool clears the slot."""
    manager = _manager_or_error(hass, connection, msg)
    if not manager:
        return
    try:
        result = await manager.async_assign_tool(msg["tool"], msg.get("spool_id") or None)
        connection.send_result(msg["id"], result)
    except InventoryError as err:
        connection.send_error(msg["id"], websocket_api.ERR_INVALID_FORMAT, str(err))


@websocket_api.websocket_command(
    {
        _TYPE: "filament_inventory/edit",
        vol.Required("spool_id"): str,
        vol.Required("spool"): dict,
    }
)
@websocket_api.async_response
async def ws_edit(hass, connection, msg):
    """Update the product a shelf spool uses, and its remaining weight."""
    manager = _manager_or_error(hass, connection, msg)
    if not manager:
        return
    try:
        result = await manager.async_update_spool(msg["spool_id"], msg["spool"])
        connection.send_result(msg["id"], result)
    except InventoryError as err:
        connection.send_error(msg["id"], websocket_api.ERR_INVALID_FORMAT, str(err))


@websocket_api.websocket_command({_TYPE: "filament_inventory/check_tools"})
@websocket_api.async_response
async def ws_check_tools(hass, connection, msg):
    """Post the tool warning. Does not deduct filament."""
    manager = _manager_or_error(hass, connection, msg)
    if not manager:
        return
    result = await manager.async_check_tools()
    connection.send_result(msg["id"], result)


@websocket_api.websocket_command(
    {_TYPE: "filament_inventory/loaded", vol.Optional("spool_id"): str}
)
@websocket_api.async_response
async def ws_loaded(hass, connection, msg):
    """Mark which spool is on the printer."""
    manager = _manager_or_error(hass, connection, msg)
    if not manager:
        return
    try:
        result = await manager.async_set_loaded(msg.get("spool_id") or None)
        connection.send_result(msg["id"], result)
    except InventoryError as err:
        connection.send_error(msg["id"], websocket_api.ERR_INVALID_FORMAT, str(err))
