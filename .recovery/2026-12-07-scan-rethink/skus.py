"""Photographed Snapmaker and Sunlu rolls.

Brown kraft cartons are Snapmaker. Blue retail cartons are Sunlu.
Snapmaker prints a 5-digit SKU and no barcode, so those SKUs are article
numbers in the lookup index. The same rows are in ``panel/skus.json``.
The import helper still adds one spool per row; lookup does not.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

_TABLE = Path(__file__).parent / "panel" / "skus.json"

KRAFT_LINES = frozenset(
    {
        "SnapSpeed PLA",
        "PLA Silk",
        "Matte PLA",
        "PLA Translucent",
        "Glow PLA",
        "PLA-CF",
        "ABS",
        "PETG HF",
    }
)


def load_photo_skus() -> list[dict[str, Any]]:
    """Return the photographed rolls, with the brand forced by carton color."""
    rows = json.loads(_TABLE.read_text(encoding="utf-8"))
    return [_with_brand(row) for row in rows]


def _with_brand(row: dict[str, Any]) -> dict[str, Any]:
    item = dict(row)
    item["brand"] = brand_for(item)
    return item


def brand_for(row: dict[str, Any]) -> str:
    """Kraft boxes are Snapmaker. Blue retail boxes are Sunlu."""
    carton = str(row.get("carton") or "")
    sku = str(row.get("sku") or "")
    line = str(row.get("line") or "")
    if carton == "blue":
        return "Sunlu"
    if carton == "kraft" or sku.isdigit() or line in KRAFT_LINES:
        return "Snapmaker"
    stored = str(row.get("brand") or "")
    if stored in ("Snapmaker", "Sunlu"):
        return stored
    return "Snapmaker"


def article_records() -> list[dict[str, Any]]:
    """Snapmaker SKUs shipped as catalog article numbers.

    Any Snapmaker owner can resolve these. A public catalog row with no
    barcode still misses a photographed 34xxx, so the number lives here.
    """
    records: list[dict[str, Any]] = []
    for row in load_photo_skus():
        if brand_for(row) != "Snapmaker":
            continue
        sku = str(row.get("sku") or "")
        if not (len(sku) == 5 and sku.isdigit() and sku.startswith("34")):
            continue
        product = as_product(row)
        product["source"] = "catalog"
        records.append(product)
    return records


def as_product(row: dict[str, Any]) -> dict[str, Any]:
    """Catalog-shaped product for one photographed SKU."""
    item = _with_brand(row)
    return {
        "barcode": str(item["sku"]),
        "brand": item["brand"],
        "line": item.get("line") or "",
        "material": item.get("material") or "",
        "color": item.get("color") or "",
        "color_hex": item.get("color_hex") or "#9E9E9E",
        "diameter": float(item.get("diameter") or 1.75),
        "nominal_weight": float(item.get("nominal_weight") or 1000),
        "density": float(item.get("density") or 1.24),
        "empty_spool_weight": None,
        "catalog_size_id": "",
        "source": "manual",
    }


def import_photo_stock(inventory) -> dict[str, list[str]]:
    """Add one spool per photographed SKU. A second run adds nothing."""
    added: list[str] = []
    skipped: list[str] = []
    for row in load_photo_skus():
        sku = str(row["sku"])
        existing = inventory.find_product_by_barcode(sku)
        if existing is not None and any(
            spool["product_id"] == existing["id"] for spool in inventory.spools.values()
        ):
            skipped.append(sku)
            continue
        product = inventory.add_product(as_product(row))
        inventory.add_spool(
            product["id"],
            row.get("remaining_weight", product["nominal_weight"]),
            note=str(row.get("note") or ""),
        )
        added.append(sku)
    return {"added": added, "skipped": skipped}
