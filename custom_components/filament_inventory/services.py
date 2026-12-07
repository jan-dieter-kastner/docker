"""Actions other integrations and automations can call."""

from __future__ import annotations

import voluptuous as vol

from homeassistant.core import HomeAssistant, ServiceCall, SupportsResponse
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers import config_validation as cv

from .const import (
    ATTR_ARCHIVED,
    ATTR_BARCODE,
    ATTR_LOCATION,
    ATTR_REMAINING,
    ATTR_SPOOL_ID,
    ATTR_USED,
    ATTR_USED_LENGTH,
    DOMAIN,
    SERVICE_ADD_SPOOL,
    SERVICE_ARCHIVE_SPOOL,
    SERVICE_IMPORT_PHOTO,
    SERVICE_SCAN_BARCODE,
    SERVICE_SET_LOADED,
    SERVICE_SET_REMAINING,
    SERVICE_USE_FILAMENT,
    SERVICE_USE_LENGTH,
)
from .inventory import InventoryError

_SPOOL = vol.Schema({vol.Optional(ATTR_SPOOL_ID): cv.string})


def async_setup_services(hass: HomeAssistant) -> None:
    """Register the inventory actions once."""
    if hass.services.has_service(DOMAIN, SERVICE_SCAN_BARCODE):
        return

    def _manager():
        from . import async_service_manager

        return async_service_manager(hass)

    async def _scan(call: ServiceCall):
        try:
            return await _manager().async_scan(call.data[ATTR_BARCODE])
        except InventoryError as err:
            raise HomeAssistantError(str(err)) from err

    async def _add(call: ServiceCall):
        try:
            return await _manager().async_add_spool(dict(call.data))
        except InventoryError as err:
            raise HomeAssistantError(str(err)) from err

    async def _set_remaining(call: ServiceCall):
        try:
            return await _manager().async_set_remaining(
                call.data[ATTR_SPOOL_ID], call.data[ATTR_REMAINING]
            )
        except InventoryError as err:
            raise HomeAssistantError(str(err)) from err

    async def _use(call: ServiceCall):
        try:
            return await _manager().async_use_filament(
                call.data.get(ATTR_SPOOL_ID), call.data[ATTR_USED]
            )
        except InventoryError as err:
            raise HomeAssistantError(str(err)) from err

    async def _use_length(call: ServiceCall):
        try:
            return await _manager().async_use_length(
                call.data.get(ATTR_SPOOL_ID), call.data[ATTR_USED_LENGTH]
            )
        except InventoryError as err:
            raise HomeAssistantError(str(err)) from err

    async def _loaded(call: ServiceCall):
        try:
            return await _manager().async_set_loaded(call.data.get(ATTR_SPOOL_ID) or None)
        except InventoryError as err:
            raise HomeAssistantError(str(err)) from err

    async def _import_photo(call: ServiceCall):
        try:
            return await _manager().async_import_photo_stock()
        except InventoryError as err:
            raise HomeAssistantError(str(err)) from err

    async def _archive(call: ServiceCall):
        try:
            return await _manager().async_archive(
                call.data[ATTR_SPOOL_ID], call.data.get(ATTR_ARCHIVED, True)
            )
        except InventoryError as err:
            raise HomeAssistantError(str(err)) from err

    hass.services.async_register(
        DOMAIN,
        SERVICE_SCAN_BARCODE,
        _scan,
        schema=vol.Schema({vol.Required(ATTR_BARCODE): cv.string}),
        supports_response=SupportsResponse.ONLY,
    )
    hass.services.async_register(
        DOMAIN,
        SERVICE_ADD_SPOOL,
        _add,
        schema=vol.Schema(
            {
                vol.Required("brand"): cv.string,
                vol.Required("material"): cv.string,
                vol.Required("color"): cv.string,
                vol.Required("nominal_weight"): vol.Coerce(float),
                vol.Optional("line"): cv.string,
                vol.Optional("color_hex"): cv.string,
                vol.Optional("diameter"): vol.Coerce(float),
                vol.Optional("density"): vol.Coerce(float),
                vol.Optional(ATTR_BARCODE): cv.string,
                vol.Optional(ATTR_REMAINING): vol.Coerce(float),
                vol.Optional(ATTR_LOCATION): cv.string,
                vol.Optional("note"): cv.string,
                vol.Optional("source"): cv.string,
                vol.Optional("catalog_size_id"): cv.string,
                vol.Optional("empty_spool_weight"): vol.Coerce(float),
            }
        ),
        supports_response=SupportsResponse.ONLY,
    )
    hass.services.async_register(
        DOMAIN,
        SERVICE_SET_REMAINING,
        _set_remaining,
        schema=vol.Schema(
            {
                vol.Required(ATTR_SPOOL_ID): cv.string,
                vol.Required(ATTR_REMAINING): vol.Coerce(float),
            }
        ),
        supports_response=SupportsResponse.OPTIONAL,
    )
    hass.services.async_register(
        DOMAIN,
        SERVICE_USE_FILAMENT,
        _use,
        schema=_SPOOL.extend({vol.Required(ATTR_USED): vol.Coerce(float)}),
        supports_response=SupportsResponse.OPTIONAL,
    )
    hass.services.async_register(
        DOMAIN,
        SERVICE_USE_LENGTH,
        _use_length,
        schema=_SPOOL.extend({vol.Required(ATTR_USED_LENGTH): vol.Coerce(float)}),
        supports_response=SupportsResponse.OPTIONAL,
    )
    hass.services.async_register(
        DOMAIN,
        SERVICE_SET_LOADED,
        _loaded,
        schema=_SPOOL,
        supports_response=SupportsResponse.OPTIONAL,
    )
    hass.services.async_register(
        DOMAIN,
        SERVICE_IMPORT_PHOTO,
        _import_photo,
        schema=vol.Schema({}),
        supports_response=SupportsResponse.ONLY,
    )
    hass.services.async_register(
        DOMAIN,
        SERVICE_ARCHIVE_SPOOL,
        _archive,
        schema=vol.Schema(
            {
                vol.Required(ATTR_SPOOL_ID): cv.string,
                vol.Optional(ATTR_ARCHIVED, default=True): cv.boolean,
            }
        ),
        supports_response=SupportsResponse.OPTIONAL,
    )
