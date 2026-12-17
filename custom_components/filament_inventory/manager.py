"""Runtime: catalog cache, inventory storage, and the changes both UIs call."""

from __future__ import annotations

import asyncio
from datetime import datetime, timedelta, timezone
import logging
from typing import Any

from homeassistant.core import HomeAssistant
from homeassistant.helpers.aiohttp_client import async_get_clientsession
from homeassistant.helpers.dispatcher import async_dispatcher_send
from homeassistant.helpers.issue_registry import IssueSeverity, async_create_issue, async_delete_issue
from homeassistant.helpers.storage import Store
from homeassistant.util import dt as dt_util

from .catalog import (
    build_catalog,
    label_consistent,
    merge_snapmaker_articles,
    parse_csv,
    resolve_label,
    search_products,
)
from .const import (
    CATALOG_BASE_URL,
    CATALOG_MAX_AGE_HOURS,
    CONF_LOW_STOCK_GRAMS,
    DEFAULT_LOW_STOCK_GRAMS,
    DOMAIN,
    EVENT_LOW_STOCK,
    EVENT_SPOOL_ADDED,
    ISSUE_CATALOG,
    SIGNAL_UPDATE,
)
from .inventory import Inventory, InventoryError
from .skus import import_photo_stock

_LOGGER = logging.getLogger(__name__)

_CATALOG_FILES = ("brands.csv", "filaments.csv", "variants.csv", "sizes.csv")


class FilamentManager:
    """One inventory and the shared filament catalog."""

    def __init__(self, hass: HomeAssistant, entry) -> None:
        self.hass = hass
        self.entry = entry
        self.inventory = Inventory()
        self._store: Store[dict[str, Any]] = Store(hass, 1, DOMAIN)
        self._catalog_store: Store[dict[str, Any]] = Store(hass, 1, f"{DOMAIN}_catalog")
        self.catalog: dict[str, dict[str, Any]] = {}
        self.catalog_products: list[dict[str, Any]] = []
        self.catalog_fetched_at: datetime | None = None
        self._refresh_lock = asyncio.Lock()
        self._printer = None

    @property
    def low_stock_grams(self) -> float:
        value = self.entry.options.get(CONF_LOW_STOCK_GRAMS, DEFAULT_LOW_STOCK_GRAMS)
        return float(value)

    async def async_load(self) -> None:
        stored = await self._store.async_load()
        self.inventory = Inventory(stored)
        changed = self.inventory.repair_known_rows()
        if not self.inventory.tools_initialized:
            self.inventory.preselect_tools()
            changed = True
        if changed:
            await self._save()
        cached = await self._catalog_store.async_load()
        if cached:
            self.catalog = cached.get("items") or {}
            self.catalog_products = list(cached.get("products") or [])
            raw_fetched = cached.get("fetched_at")
            if raw_fetched:
                self.catalog_fetched_at = dt_util.parse_datetime(raw_fetched)
        self.catalog, self.catalog_products = merge_snapmaker_articles(self.catalog, self.catalog_products)

    def catalog_is_fresh(self) -> bool:
        if not self.catalog_products or self.catalog_fetched_at is None:
            return False
        age = datetime.now(timezone.utc) - self.catalog_fetched_at
        return age < timedelta(hours=CATALOG_MAX_AGE_HOURS)

    async def async_refresh_catalog(self, force: bool = False) -> None:
        """Download the public catalog when the cache is missing or old."""
        async with self._refresh_lock:
            if self.catalog and self.catalog_products and self.catalog_is_fresh() and not force:
                self._clear_catalog_issue()
                return
            try:
                tables = await self._async_download_tables()
                index, products, stats = await self.hass.async_add_executor_job(
                    build_catalog,
                    tables["brands.csv"],
                    tables["filaments.csv"],
                    tables["variants.csv"],
                    tables["sizes.csv"],
                )
                self.catalog, self.catalog_products = merge_snapmaker_articles(index, products)
                self.catalog_fetched_at = datetime.now(timezone.utc).replace(microsecond=0)
                await self._catalog_store.async_save(
                    {
                        "fetched_at": self.catalog_fetched_at.isoformat(),
                        "items": index,
                        "products": products,
                    }
                )
                _LOGGER.debug("Filament catalog ready: %s", stats)
                self._clear_catalog_issue()
            except Exception:
                _LOGGER.exception("Filament catalog download failed")
                if not self.catalog_products:
                    async_create_issue(
                        self.hass,
                        DOMAIN,
                        ISSUE_CATALOG,
                        is_fixable=False,
                        severity=IssueSeverity.WARNING,
                        translation_key=ISSUE_CATALOG,
                    )

    def search_catalog(self, query: str) -> dict[str, Any]:
        """Search the filaments already stored from the last catalog download."""
        return search_products(self.catalog_products, query)

    async def _async_download_tables(self) -> dict[str, list[dict[str, str]]]:
        session = async_get_clientsession(self.hass)
        tables: dict[str, list[dict[str, str]]] = {}
        for name in _CATALOG_FILES:
            url = f"{CATALOG_BASE_URL}/csv/{name}"
            async with session.get(url, timeout=60) as response:
                response.raise_for_status()
                text = await response.text()
            tables[name] = await self.hass.async_add_executor_job(parse_csv, text)
        return tables

    def _clear_catalog_issue(self) -> None:
        async_delete_issue(self.hass, DOMAIN, ISSUE_CATALOG)

    def state(self) -> dict[str, Any]:
        return self.inventory.panel_state(
            self.low_stock_grams,
            catalog_count=len(self.catalog_products) or len(self.catalog),
            catalog_ready=bool(self.catalog_products or self.catalog),
        )

    def _publish(self) -> None:
        async_dispatcher_send(self.hass, f"{SIGNAL_UPDATE}_{self.entry.entry_id}")

    async def _save(self) -> dict[str, Any]:
        await self._store.async_save(self.inventory.to_dict())
        self._publish()
        return self.state()

    async def save_inventory(self) -> dict[str, Any]:
        """Persist baselines and assignments without a weight change."""
        return await self._save()

    def scan(self, raw: str, text: str = "") -> dict[str, Any]:
        """Identify a box label or a spool label. Does not create a spool."""
        code = (raw or "").strip()
        body = (text or "").strip()
        if not code and not body:
            raise InventoryError("barcode is required")
        outcome = resolve_label(self.inventory, self.catalog, self.catalog_products, code, body)
        parsed = outcome.get("parsed") or {}
        status = outcome.get("status")
        read = outcome.get("text") or body

        def finish(**kwargs: Any) -> dict[str, Any]:
            kwargs.setdefault("text", read)
            result = self._result(**kwargs)
            parsed_out = result.get("parsed") or {}
            product = result.get("product") or {}
            _LOGGER.warning(
                "filament scan status=%s code=%s brand=%s material=%s color=%s text=%s",
                result.get("status"),
                str(result.get("scanned_code") or result.get("code") or "")[:48],
                parsed_out.get("brand") or product.get("brand") or "",
                parsed_out.get("material") or product.get("material") or "",
                parsed_out.get("color") or product.get("color") or "",
                " ".join(str(read or "").split())[:80],
            )
            return result

        if status == "spool":
            spool = self.inventory.spools.get(outcome.get("spool_id"))
            if spool is None:
                return finish(status="missing_spool", code=outcome.get("code") or code, parsed=parsed)
            return finish(status="spool", spool=self.inventory.spool_view(spool), parsed=parsed)
        if status == "missing_spool":
            return finish(status="missing_spool", code=outcome.get("code") or code, parsed=parsed)
        if status == "unread":
            return finish(
                status="unread",
                code="",
                matches=[],
                parsed=parsed,
                text_useful=False,
                catalog_ready=bool(self.catalog_products or self.catalog),
            )
        if status == "confirm":
            return finish(
                status="confirm",
                source="label",
                product=outcome.get("product") or {},
                matching_spools=[],
                code=outcome.get("code") or code,
                parsed=parsed,
                grams=parsed.get("grams"),
                questions=outcome.get("questions") or [],
                variant=outcome.get("variant") or "",
                other_colors=[],
                text_useful=bool(outcome.get("text_useful")),
                scanned_code=code,
            )
        if status == "known":
            product = outcome.get("product") or {}
            # A scan must not write the code onto a shelf row. The add button,
            # or an explicit confirm of this same product, does that.
            if outcome.get("source") == "inventory":
                view = self.inventory.product_view(product)
                spools = self._spools_for(product["id"])
            else:
                view = product
                spools = []
            result = finish(
                status="known",
                source=outcome.get("source"),
                product=view,
                matching_spools=spools,
                code=outcome.get("code") or code,
                parsed=parsed,
                grams=parsed.get("grams"),
                corrected_from=outcome.get("corrected_from") or "",
                near_code=outcome.get("near_code") or "",
                near_distance=outcome.get("near_distance"),
                text_useful=bool(outcome.get("text_useful")),
                other_colors=outcome.get("other_colors") or [],
                scanned_code=code,
            )
            return result
        ready = bool(self.catalog_products or self.catalog)
        if status == "candidates":
            return finish(
                status="candidates",
                code=outcome.get("code") or "",
                matches=outcome.get("matches") or [],
                truncated=bool(outcome.get("truncated")),
                parsed=parsed,
                catalog_ready=ready,
                grams=parsed.get("grams"),
                text_useful=bool(outcome.get("text_useful")),
                other_colors=bool(outcome.get("other_colors")),
                alternates=outcome.get("alternates") or [],
                scanned_code=code,
            )
        return finish(
            status="unknown",
            code=outcome.get("code") or "",
            catalog_ready=ready,
            parsed=parsed,
            matches=outcome.get("matches") or [],
            truncated=False,
            grams=parsed.get("grams"),
            near_code=outcome.get("near_code") or "",
            near_distance=outcome.get("near_distance"),
            text_useful=bool(outcome.get("text_useful")),
            scanned_code=code,
        )

    async def async_scan(self, raw: str, text: str = "") -> dict[str, Any]:
        """Look up a label and persist a published code when it belongs to a shelf product."""
        result = self.scan(raw, text)
        if result.pop("_changed", False):
            await self._save()
        return result

    async def async_remember_label(self, product_id: str, raw: str, brand: str, material: str) -> dict[str, Any]:
        """Store a scanned code on a shelf row the user confirmed.

        The row has to be the same brand and polymer as the label. A PETG
        scan cannot be saved onto PLA. This does not add a spool.
        """
        product = self.inventory.products.get(product_id)
        if product is None or not label_consistent(product, brand, material):
            raise InventoryError("that row does not match the label")
        if self.inventory.remember_code(product_id, raw):
            return await self._save()
        return self.state()

    def _result(self, **extra: Any) -> dict[str, Any]:
        payload = self.state()
        payload.update(extra)
        return payload

    def _spools_for(self, product_id: str) -> list[dict[str, Any]]:
        return [
            self.inventory.spool_view(spool)
            for spool in self.inventory.active_spools()
            if spool["product_id"] == product_id
        ]

    async def async_add_spool(self, fields: dict[str, Any]) -> dict[str, Any]:
        product = self.inventory.add_product(fields)
        remaining = fields.get("remaining_weight")
        if remaining is None or remaining == "":
            remaining = product["nominal_weight"]
        spool = self.inventory.add_spool(
            product["id"],
            remaining,
            location=str(fields.get("location") or ""),
            note=str(fields.get("note") or ""),
        )
        state = await self._save()
        self.hass.bus.async_fire(
            EVENT_SPOOL_ADDED,
            {
                "spool_id": spool["id"],
                "brand": product["brand"],
                "material": product["material"],
                "color": product["color"],
                "remaining_weight": spool["remaining_weight"],
            },
        )
        state["status"] = "added"
        state["spool"] = self.inventory.spool_view(spool)
        return state

    async def async_import_photo_stock(self) -> dict[str, Any]:
        """Add the photographed rolls once. A second call does not duplicate them."""
        summary = import_photo_stock(self.inventory)
        if summary["added"]:
            state = await self._save()
        else:
            state = self.state()
        state["added"] = summary["added"]
        state["skipped"] = summary["skipped"]
        state["status"] = "imported"
        return state

    async def async_set_remaining(self, spool_id: str, remaining: Any) -> dict[str, Any]:
        spool, previous = self.inventory.set_remaining(spool_id, remaining)
        return await self._after_weight_change(spool, previous)

    async def async_use_filament(self, spool_id: str | None, used: Any) -> dict[str, Any]:
        resolved = self.inventory.resolve_spool_id(spool_id)
        spool, previous = self.inventory.use_filament(resolved, used)
        return await self._after_weight_change(spool, previous)

    async def async_use_length(self, spool_id: str | None, length_mm: Any) -> dict[str, Any]:
        resolved = self.inventory.resolve_spool_id(spool_id)
        grams = self.inventory.grams_from_length(resolved, length_mm)
        if grams <= 0:
            state = self.state()
            state["status"] = "skipped"
            state["grams"] = 0
            return state
        spool, previous = self.inventory.use_filament(resolved, grams)
        state = await self._after_weight_change(spool, previous)
        state["grams"] = grams
        state["status"] = "used"
        return state

    async def async_set_loaded(self, spool_id: str | None) -> dict[str, Any]:
        self.inventory.set_loaded(spool_id)
        return await self._save()

    async def async_assign_tool(self, tool: str, spool_id: str | None) -> dict[str, Any]:
        self.inventory.assign_tool(tool, spool_id)
        return await self._save()

    async def async_update_spool(self, spool_id: str, fields: dict[str, Any]) -> dict[str, Any]:
        spool = self.inventory.get_spool(spool_id)
        previous = float(spool["remaining_weight"])
        self.inventory.update_spool(spool_id, fields)
        if float(spool["remaining_weight"]) != previous:
            return await self._after_weight_change(spool, previous)
        state = await self._save()
        state["spool"] = self.inventory.spool_view(spool)
        return state

    async def async_check_tools(self) -> dict[str, Any]:
        """Warn about the current tool assignments. Does not change a spool weight."""
        from .printer import PrinterWatch

        watch = self._printer or PrinterWatch(self)
        lines = await watch.notify_mismatches()
        state = self.state()
        state["warnings"] = lines
        return state

    async def async_watch_printer(self) -> None:
        from .printer import PrinterWatch

        if self._printer is not None:
            return
        self._printer = PrinterWatch(self)
        await self._printer.async_start()

    def stop_printer(self) -> None:
        if self._printer is not None:
            self._printer.async_stop()
            self._printer = None

    async def _after_weight_change(self, spool: dict[str, Any], previous: float) -> dict[str, Any]:
        current = float(spool["remaining_weight"])
        state = await self._save()
        threshold = self.low_stock_grams
        if self.inventory.crossed_low(previous, current, threshold):
            product = self.inventory.products[spool["product_id"]]
            self.hass.bus.async_fire(
                EVENT_LOW_STOCK,
                {
                    "spool_id": spool["id"],
                    "brand": product["brand"],
                    "material": product["material"],
                    "color": product["color"],
                    "remaining_weight": current,
                    "threshold": threshold,
                },
            )
        state["spool"] = self.inventory.spool_view(spool)
        return state

    async def async_archive(self, spool_id: str, archived: bool = True) -> dict[str, Any]:
        spool = self.inventory.set_archived(spool_id, archived)
        state = await self._save()
        state["spool"] = self.inventory.spool_view(spool)
        return state

    async def async_set_details(self, spool_id: str, location: Any = None, note: Any = None) -> dict[str, Any]:
        spool = self.inventory.set_details(spool_id, location=location, note=note)
        state = await self._save()
        state["spool"] = self.inventory.spool_view(spool)
        return state


def get_manager(hass: HomeAssistant) -> FilamentManager | None:
    entries = hass.data.get(DOMAIN) or {}
    managers = [item for item in entries.values() if isinstance(item, FilamentManager)]
    return managers[0] if managers else None


def require_manager(hass: HomeAssistant) -> FilamentManager:
    manager = get_manager(hass)
    if manager is None:
        raise InventoryError("Filament inventory is not set up")
    return manager
