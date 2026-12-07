"""Constants for the Filament Inventory integration."""

from __future__ import annotations

DOMAIN = "filament_inventory"
NAME = "Filament Inventory"
VERSION = "0.1.13"
PANEL_URL = "filament-inventory"
STATIC_URL = "/filament_inventory_static"

CONF_LOW_STOCK_GRAMS = "low_stock_grams"
DEFAULT_LOW_STOCK_GRAMS = 200

CATALOG_BASE_URL = "https://api.openfilamentdatabase.org"
CATALOG_MAX_AGE_HOURS = 24

SIGNAL_UPDATE = f"{DOMAIN}_updated"

SERVICE_SCAN_BARCODE = "scan_barcode"
SERVICE_ADD_SPOOL = "add_spool"
SERVICE_SET_REMAINING = "set_remaining"
SERVICE_USE_FILAMENT = "use_filament"
SERVICE_USE_LENGTH = "use_length"
SERVICE_SET_LOADED = "set_loaded_spool"
SERVICE_ARCHIVE_SPOOL = "archive_spool"
SERVICE_IMPORT_PHOTO = "import_photo_stock"

ATTR_USED_LENGTH = "used_length"

ATTR_BARCODE = "barcode"
ATTR_REMAINING = "remaining_weight"
ATTR_USED = "used_weight"
ATTR_SPOOL_ID = "spool_id"
ATTR_LOCATION = "location"
ATTR_ARCHIVED = "archived"

EVENT_LOW_STOCK = f"{DOMAIN}_low_stock"
EVENT_SPOOL_ADDED = f"{DOMAIN}_spool_added"

ISSUE_CATALOG = "catalog_unavailable"
