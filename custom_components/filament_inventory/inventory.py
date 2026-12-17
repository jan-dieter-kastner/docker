"""Spool inventory that does not depend on Home Assistant."""

from __future__ import annotations

import math
from datetime import datetime, timezone
from typing import Any
from uuid import uuid4

from .catalog import filament_type
from .codes import same_code, spool_code, spool_id_from_code, stored_identifier

MAX_WEIGHT = 20000
MAX_TEXT = 80
TOOLS = ("T0", "T1", "T2", "T3")


class InventoryError(ValueError):
    """Raised when a change does not fit the inventory rules."""


def _now() -> str:
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat()


def _text(value: Any, field: str, required: bool = False) -> str:
    text = "" if value is None else str(value).strip()
    if required and not text:
        raise InventoryError(f"{field} is required")
    if len(text) > MAX_TEXT:
        raise InventoryError(f"{field} is too long")
    return text


def _weight(value: Any, field: str, default: float | None = None) -> float:
    if value is None or value == "":
        if default is None:
            raise InventoryError(f"{field} is required")
        value = default
    try:
        number = float(value)
    except (TypeError, ValueError) as err:
        raise InventoryError(f"{field} must be a number of grams") from err
    if number < 0 or number > MAX_WEIGHT:
        raise InventoryError(f"{field} must be between 0 and {MAX_WEIGHT} grams")
    return round(number, 1)


def _length(value: Any) -> float:
    try:
        number = float(value)
    except (TypeError, ValueError) as err:
        raise InventoryError("used length must be a number of millimeters") from err
    if number < 0 or number > 1_000_000:
        raise InventoryError("used length must be between 0 and 1000000 mm")
    return number


def _diameter(value: Any) -> float:
    if value is None or value == "":
        return 1.75
    try:
        number = float(value)
    except (TypeError, ValueError) as err:
        raise InventoryError("diameter must be a number of millimetres") from err
    if not 0.5 <= number <= 5:
        raise InventoryError("diameter must be between 0.5 and 5 mm")
    return round(number, 2)


def _as_optional_weight(value: Any) -> float | None:
    if value is None or value == "":
        return None
    return _weight(value, "empty spool weight")


def _is_number(value: Any) -> bool:
    try:
        float(value)
    except (TypeError, ValueError):
        return False
    return True


def _numeric_color(value: str) -> bool:
    return value.isdigit() and 1 <= len(value) <= 3


def spool_name(product: dict[str, Any]) -> str:
    """Shelf name. A variant number stays a number, not a second copy of the color."""
    brand = str(product.get("brand") or "").strip()
    line = str(product.get("line") or "").strip()
    color = str(product.get("color") or "").strip()
    variant = str(product.get("variant") or "").strip()
    if variant and color and color.casefold() in line.casefold():
        tail = variant
    elif variant and variant.casefold() not in color.casefold():
        tail = f"{color} {variant}".strip()
    else:
        tail = color or variant
    return " ".join(part for part in (brand, line, tail) if part)


def _hex_color(value: Any) -> str:
    text = _text(value, "color", required=False) or "#9E9E9E"
    if not text.startswith("#"):
        text = f"#{text}"
    if len(text) != 7:
        return "#9E9E9E"
    return text.upper()


class Inventory:
    """Products and the physical spools wound from them."""

    def __init__(self, data: dict[str, Any] | None = None) -> None:
        raw = data or {}
        self.products: dict[str, dict[str, Any]] = dict(raw.get("products") or {})
        self.spools: dict[str, dict[str, Any]] = dict(raw.get("spools") or {})
        self.loaded_spool_id: str | None = raw.get("loaded_spool_id") or None
        stored_tools = raw.get("tool_spools")
        self.tools_initialized = isinstance(stored_tools, dict)
        self.tool_spools: dict[str, str | None] = {tool: None for tool in TOOLS}
        if isinstance(stored_tools, dict):
            for tool in TOOLS:
                value = stored_tools.get(tool) or None
                self.tool_spools[tool] = str(value) if value else None
        job = raw.get("print_job") if isinstance(raw.get("print_job"), dict) else {}
        applied = job.get("applied") if isinstance(job.get("applied"), dict) else {}
        self.print_job: dict[str, Any] = {
            "open": bool(job.get("open")),
            "applied": {str(tool): float(value) for tool, value in applied.items() if _is_number(value)},
        }

    def to_dict(self) -> dict[str, Any]:
        return {
            "products": self.products,
            "spools": self.spools,
            "loaded_spool_id": self.loaded_spool_id,
            "tool_spools": self.tool_spools,
            "print_job": self.print_job,
        }

    def _new_id(self, bucket: dict[str, Any]) -> str:
        while True:
            candidate = uuid4().hex[:8]
            if candidate not in bucket:
                return candidate

    def find_product_by_barcode(self, barcode: str) -> dict[str, Any] | None:
        if not barcode or not str(barcode).strip():
            return None
        for product in self.products.values():
            if same_code(barcode, str(product.get("barcode") or "")):
                return product
            for extra in product.get("codes") or []:
                if same_code(barcode, str(extra)):
                    return product
        return None

    def remember_code(self, product_id: str, raw: str) -> bool:
        """Store one published code on an existing product. Does not add a spool."""
        token = stored_identifier(raw)
        product = self.products.get(product_id)
        if not token or product is None:
            return False
        if same_code(token, str(product.get("barcode") or "")):
            return False
        codes = [str(item) for item in (product.get("codes") or [])]
        if any(same_code(token, item) for item in codes):
            return False
        codes.append(token)
        product["codes"] = codes
        return True

    def add_product(self, fields: dict[str, Any]) -> dict[str, Any]:
        """Create a product, or return the one that already uses this barcode."""
        barcode = _text(fields.get("barcode"), "barcode")
        existing = self.find_product_by_barcode(barcode) if barcode else None
        if existing is not None:
            return existing
        color = _text(fields.get("color"), "color", required=True)
        if _numeric_color(color):
            raise InventoryError("a number is not a color")
        variant = _text(fields.get("variant"), "variant")
        diameter = _diameter(fields.get("diameter"))
        density = fields.get("density")
        try:
            density_value = 1.24 if density in (None, "") else float(density)
        except (TypeError, ValueError) as err:
            raise InventoryError("density must be a number") from err
        product = {
            "id": self._new_id(self.products),
            "barcode": barcode,
            "brand": _text(fields.get("brand"), "brand", required=True),
            "line": _text(fields.get("line"), "line"),
            "material": _text(fields.get("material"), "material", required=True),
            "color": color,
            "color_hex": _hex_color(fields.get("color_hex")),
            "diameter": diameter,
            "nominal_weight": _weight(fields.get("nominal_weight"), "nominal weight"),
            "density": round(density_value, 3),
            "empty_spool_weight": _as_optional_weight(fields.get("empty_spool_weight")),
            "catalog_size_id": _text(fields.get("catalog_size_id"), "catalog id"),
            "source": "catalog" if fields.get("source") == "catalog" else "manual",
        }
        if variant:
            product["variant"] = variant
        self.products[product["id"]] = product
        return product

    def add_spool(
        self,
        product_id: str,
        remaining_weight: Any,
        location: str = "",
        note: str = "",
    ) -> dict[str, Any]:
        if product_id not in self.products:
            raise InventoryError("unknown filament")
        spool = {
            "id": self._new_id(self.spools),
            "product_id": product_id,
            "remaining_weight": _weight(remaining_weight, "remaining weight"),
            "location": _text(location, "location"),
            "note": _text(note, "note"),
            "archived": False,
            "added": _now(),
            "updated": _now(),
        }
        self.spools[spool["id"]] = spool
        return spool

    def get_spool(self, spool_id: str) -> dict[str, Any]:
        spool = self.spools.get((spool_id or "").strip().lower())
        if spool is None:
            raise InventoryError("unknown spool")
        return spool

    def spool_from_code(self, raw: str) -> dict[str, Any] | None:
        spool_id = spool_id_from_code(raw)
        if spool_id is None:
            return None
        return self.spools.get(spool_id)

    def set_remaining(self, spool_id: str, remaining_weight: Any) -> tuple[dict[str, Any], float]:
        spool = self.get_spool(spool_id)
        previous = float(spool["remaining_weight"])
        spool["remaining_weight"] = _weight(remaining_weight, "remaining weight")
        spool["updated"] = _now()
        return spool, previous

    def use_filament(self, spool_id: str, used_weight: Any) -> tuple[dict[str, Any], float]:
        spool = self.get_spool(spool_id)
        previous = float(spool["remaining_weight"])
        used = _weight(used_weight, "used weight")
        spool["remaining_weight"] = round(max(0.0, previous - used), 1)
        spool["updated"] = _now()
        return spool, previous

    def set_archived(self, spool_id: str, archived: bool) -> dict[str, Any]:
        spool = self.get_spool(spool_id)
        spool["archived"] = bool(archived)
        spool["updated"] = _now()
        return spool

    def grams_from_length(self, spool_id: str, length_mm: Any) -> float:
        """Convert extruded millimeters to grams with this spool's diameter and density."""
        spool = self.get_spool(spool_id)
        product = self.products[spool["product_id"]]
        length = _length(length_mm)
        diameter = float(product.get("diameter") or 1.75)
        density = float(product.get("density") or 1.24)
        radius = diameter / 2
        volume_mm3 = math.pi * radius * radius * length
        return round(volume_mm3 * density / 1000, 1)

    def use_length(self, spool_id: str, length_mm: Any) -> tuple[dict[str, Any], float, float]:
        grams = self.grams_from_length(spool_id, length_mm)
        spool, previous = self.use_filament(spool_id, grams)
        return spool, previous, grams

    def active_spool_for_barcode(self, code: str) -> dict[str, Any] | None:
        product = self.find_product_by_barcode(code)
        if product is None:
            return None
        rows = [spool for spool in self.active_spools() if spool["product_id"] == product["id"]]
        if not rows:
            return None
        rows.sort(key=lambda spool: float(spool["remaining_weight"]), reverse=True)
        return rows[0]

    def repair_known_rows(self) -> bool:
        """Correct the two misfiled shelf rows. Weights and every other spool stay."""
        changed = False
        polycarbonate = self.products.get("4ea4e3ff")
        if (
            polycarbonate
            and polycarbonate.get("material") == "PC"
            and str(polycarbonate.get("barcode") or "") == "X00254XZR7"
            and "PLA+" in str(polycarbonate.get("line") or "")
        ):
            polycarbonate["material"] = "PLA"
            changed = True
        rainbow = self.products.get("21ef511f")
        if (
            rainbow
            and str(rainbow.get("barcode") or "") == "X002KF5015"
            and str(rainbow.get("color") or "") == "04"
            and str(rainbow.get("line") or "") == "PLA"
        ):
            sibling = _rainbow_sibling(self, rainbow)
            rainbow["line"] = "PLA Transparent Rainbow"
            rainbow["material"] = "PLA"
            rainbow["color"] = "Transparent Rainbow"
            rainbow["variant"] = "04"
            rainbow["color_hex"] = (sibling or {}).get("color_hex") or "#B8A8C2"
            rainbow["density"] = (sibling or {}).get("density") or 1.22
            changed = True
        return changed

    def preselect_tools(self) -> None:
        """T2 follows SKU 34229. T1 follows SKU 34062 only when that spool exists."""
        graphite = self.active_spool_for_barcode("34229")
        if graphite is not None and not self.tool_spools.get("T2"):
            self.tool_spools["T2"] = graphite["id"]
        speed = self.active_spool_for_barcode("34062")
        if speed is not None and not self.tool_spools.get("T1"):
            self.tool_spools["T1"] = speed["id"]

    def assign_tool(self, tool: str, spool_id: str | None) -> None:
        slot = (tool or "").strip().upper()
        if slot not in TOOLS:
            raise InventoryError("unknown tool")
        if spool_id in (None, ""):
            self.tool_spools[slot] = None
            return
        spool = self.get_spool(str(spool_id))
        if spool.get("archived"):
            raise InventoryError("archived spools cannot be loaded")
        for other in TOOLS:
            if other != slot and self.tool_spools.get(other) == spool["id"]:
                self.tool_spools[other] = None
        self.tool_spools[slot] = spool["id"]

    def update_spool(self, spool_id: str, fields: dict[str, Any]) -> dict[str, Any]:
        """Change the product the shelf groups by, and optionally the grams left."""
        spool = self.get_spool(spool_id)
        product = self.products[spool["product_id"]]
        color = _text(fields.get("color"), "color", required=True)
        if _numeric_color(color):
            raise InventoryError("a number is not a color")
        product["brand"] = _text(fields.get("brand"), "brand", required=True)
        product["material"] = _text(fields.get("material"), "material", required=True)
        product["line"] = _text(fields.get("line"), "line")
        product["color"] = color
        if "remaining_weight" in fields and fields.get("remaining_weight") not in (None, ""):
            spool["remaining_weight"] = _weight(fields.get("remaining_weight"), "remaining weight")
        spool["updated"] = _now()
        return spool

    def tool_views(self) -> list[dict[str, Any]]:
        rows = []
        for tool in TOOLS:
            spool_id = self.tool_spools.get(tool)
            spool = self.spools.get(spool_id) if spool_id else None
            if spool is None or spool.get("archived"):
                rows.append({"tool": tool, "spool_id": None, "spool": None})
                continue
            rows.append({"tool": tool, "spool_id": spool["id"], "spool": self.spool_view(spool)})
        return rows

    def set_loaded(self, spool_id: str | None) -> None:
        if spool_id in (None, ""):
            self.loaded_spool_id = None
            return
        spool = self.get_spool(str(spool_id))
        if spool.get("archived"):
            raise InventoryError("archived spools cannot be loaded")
        self.loaded_spool_id = spool["id"]

    def loaded_spool(self) -> dict[str, Any] | None:
        if not self.loaded_spool_id:
            return None
        spool = self.spools.get(self.loaded_spool_id)
        if spool is None or spool.get("archived"):
            return None
        return spool

    def resolve_spool_id(self, spool_id: str | None) -> str:
        if spool_id:
            return self.get_spool(spool_id)["id"]
        loaded = self.loaded_spool()
        if loaded is None:
            raise InventoryError("choose the loaded spool, or pass a spool id")
        return loaded["id"]

    def set_details(self, spool_id: str, location: Any = None, note: Any = None) -> dict[str, Any]:
        spool = self.get_spool(spool_id)
        if location is not None:
            spool["location"] = _text(location, "location")
        if note is not None:
            spool["note"] = _text(note, "note")
        spool["updated"] = _now()
        return spool

    def active_spools(self) -> list[dict[str, Any]]:
        return [spool for spool in self.spools.values() if not spool.get("archived")]

    def crossed_low(self, previous: float, current: float, threshold: float) -> bool:
        return previous >= threshold > current

    def to_order(self, threshold: float) -> list[dict[str, Any]]:
        """Products with no active spool still heavy enough to print from."""
        grouped: dict[str, list[dict[str, Any]]] = {}
        for spool in self.active_spools():
            grouped.setdefault(spool["product_id"], []).append(spool)
        rows: list[dict[str, Any]] = []
        for product_id, spools in grouped.items():
            fullest = max(float(spool["remaining_weight"]) for spool in spools)
            if fullest >= threshold:
                continue
            product = self.products[product_id]
            rows.append(
                {
                    **self.product_view(product),
                    "remaining_weight": fullest,
                    "spool_count": len(spools),
                }
            )
        rows.sort(key=lambda row: (row["remaining_weight"], row["brand"], row["color"]))
        return rows

    def product_view(self, product: dict[str, Any]) -> dict[str, Any]:
        return {
            "id": product["id"],
            "barcode": product.get("barcode") or "",
            "brand": product.get("brand") or "",
            "line": product.get("line") or "",
            "material": product.get("material") or "",
            "color": product.get("color") or "",
            "variant": product.get("variant") or "",
            "color_hex": product.get("color_hex") or "#9E9E9E",
            "diameter": product.get("diameter") or 1.75,
            "nominal_weight": product.get("nominal_weight") or 0,
            "density": product.get("density") or 1.24,
            "source": product.get("source") or "manual",
            "kind": filament_type(product.get("line") or "", product.get("material") or ""),
        }

    def spool_view(self, spool: dict[str, Any]) -> dict[str, Any]:
        product = self.products[spool["product_id"]]
        nominal = float(product.get("nominal_weight") or 0)
        remaining = float(spool["remaining_weight"])
        percent = round(remaining / nominal * 100, 1) if nominal else None
        return {
            "id": spool["id"],
            "code": spool_code(spool["id"]),
            "remaining_weight": remaining,
            "percent": percent,
            "location": spool.get("location") or "",
            "note": spool.get("note") or "",
            "archived": bool(spool.get("archived")),
            "added": spool.get("added"),
            "updated": spool.get("updated"),
            "product": self.product_view(product),
        }

    def panel_state(self, threshold: float, catalog_count: int, catalog_ready: bool) -> dict[str, Any]:
        active = self.active_spools()
        return {
            "low_stock_grams": threshold,
            "catalog_ready": catalog_ready,
            "catalog_count": catalog_count,
            "totals": {
                "spools": len(active),
                "remaining_grams": round(sum(float(spool["remaining_weight"]) for spool in active), 1),
            },
            "to_order": self.to_order(threshold),
            "loaded_spool_id": self.loaded_spool_id if self.loaded_spool() else None,
            "tools": self.tool_views(),
            "spools": [self.spool_view(spool) for spool in self.spools.values()],
        }


def _rainbow_sibling(inventory: Inventory, rainbow: dict[str, Any]) -> dict[str, Any] | None:
    """The rainbow line already on the shelf, preferring the 03 spool."""
    fallback = None
    for product in inventory.products.values():
        if product.get("id") == rainbow.get("id"):
            continue
        if str(product.get("brand") or "").casefold() != str(rainbow.get("brand") or "sunlu").casefold():
            continue
        if "rainbow" not in str(product.get("line") or "").casefold():
            continue
        fallback = product
        number = str(product.get("variant") or product.get("color") or "").strip()
        if number == "03":
            return product
    return fallback
