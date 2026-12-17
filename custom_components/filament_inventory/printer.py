"""Snapmaker U1 tool slots. Deduction uses each tool's lifetime meter, not the job counter."""

from __future__ import annotations

from typing import Any

from .catalog import filament_type
from .codes import same_code
from .inventory import TOOLS

PRINT_STATE = "sensor.buro_printerbitch_print_state"
SLOT_FILAMENT = {
    "T0": "sensor.buro_printerbitch_t0_filament",
    "T1": "sensor.buro_printerbitch_t1_filament",
    "T2": "sensor.buro_printerbitch_t2_filament",
    "T3": "sensor.buro_printerbitch_t3_filament",
}
SLOT_METERS = {
    "T0": "sensor.buro_printerbitch_t0_filament_total",
    "T1": "sensor.buro_printerbitch_t1_filament_total",
    "T2": "sensor.buro_printerbitch_t2_filament_total",
    "T3": "sensor.buro_printerbitch_t3_filament_total",
}
NOTIFY_ID = "filament_inventory_print"
# Ignore float dust. Half a millimeter of meter noise is not a job.
_METER_EPSILON = 0.0005


def meter_deltas(applied: dict[str, Any], current: dict[str, Any]) -> dict[str, float]:
    """Meters gained since the stored baseline. A missing reading is skipped."""
    deltas: dict[str, float] = {}
    for tool in TOOLS:
        start = applied.get(tool)
        now = current.get(tool)
        if start is None or now is None:
            continue
        delta = float(now) - float(start)
        if delta > _METER_EPSILON:
            deltas[tool] = delta
    return deltas


def next_applied(applied: dict[str, Any], current: dict[str, Any]) -> dict[str, float | None]:
    """Baseline after this reading. A missing meter keeps the previous baseline."""
    stored: dict[str, float | None] = {}
    for tool in TOOLS:
        if current.get(tool) is None:
            stored[tool] = applied.get(tool)
        else:
            stored[tool] = float(current[tool])
    return stored


def deduction_plan(deltas: dict[str, float], assignments: dict[str, str | None]) -> list[dict[str, Any]]:
    """One length per tool that moved and has a shelf spool. Unassigned tools are skipped."""
    plan = []
    for tool, meters in deltas.items():
        spool_id = assignments.get(tool)
        if not spool_id:
            continue
        plan.append(
            {
                "tool": tool,
                "spool_id": spool_id,
                "length_mm": round(float(meters) * 1000, 1),
            }
        )
    return plan


def _slot_kind(material: str, name: str) -> str:
    text = " ".join(part for part in (material, name) if part)
    text = text.replace("Generic", "").replace("generic", "")
    return filament_type(text, text)


def slot_disagrees(slot: dict[str, Any], product: dict[str, Any]) -> bool:
    """True when the loaded slot's SKU or material is not the assigned spool."""
    sku = str(slot.get("sku") or "").strip()
    codes = [str(product.get("barcode") or "")]
    codes.extend(str(item) for item in (product.get("codes") or []))
    if sku:
        return not any(same_code(sku, code) for code in codes if code)
    kind = _slot_kind(str(slot.get("material") or ""), str(slot.get("name") or ""))
    spool_kind = filament_type(str(product.get("line") or ""), str(product.get("material") or ""))
    if not str(slot.get("material") or "").strip() and not str(slot.get("name") or "").strip():
        return False
    return kind.casefold() != spool_kind.casefold()


def warning_lines(
    inventory: Any,
    slots: dict[str, dict[str, Any]],
    low_grams: float,
) -> list[str]:
    """Low spool or a slot that does not match its assignment. Unassigned slots stay quiet."""
    lines: list[str] = []
    for tool in TOOLS:
        spool_id = inventory.tool_spools.get(tool)
        if not spool_id:
            continue
        spool = inventory.spools.get(spool_id)
        if spool is None or spool.get("archived"):
            lines.append(f"{tool}: die zugeordnete Rolle liegt nicht mehr im Regal.")
            continue
        product = inventory.products.get(spool["product_id"]) or {}
        slot = slots.get(tool) or {}
        grams = float(spool["remaining_weight"])
        if slot_disagrees(slot, product):
            loaded = slot.get("sku") or slot.get("material") or slot.get("name") or "unbekannt"
            name = " ".join(
                part for part in (product.get("brand"), product.get("line"), product.get("color")) if part
            )
            lines.append(f"{tool}: der Drucker meldet {loaded}, zugeordnet ist {name}.")
        if grams < low_grams:
            lines.append(f"{tool}: noch {grams:g} g, unter {low_grams:g} g.")
    return lines


def read_meters(states: Any) -> dict[str, float | None]:
    """Lifetime meters. ``states`` is a Home Assistant state machine or a mapping."""
    reading: dict[str, float | None] = {}
    for tool, entity_id in SLOT_METERS.items():
        state = states.get(entity_id) if states is not None else None
        reading[tool] = _meter_state(state)
    return reading


def read_slots(states: Any) -> dict[str, dict[str, Any]]:
    slots: dict[str, dict[str, Any]] = {}
    for tool, entity_id in SLOT_FILAMENT.items():
        state = states.get(entity_id) if states is not None else None
        slots[tool] = _slot_state(state)
    return slots


def _meter_state(state: Any) -> float | None:
    if state is None:
        return None
    raw = getattr(state, "state", state)
    if isinstance(raw, dict):
        raw = raw.get("state")
    if raw in (None, "", "unknown", "unavailable"):
        return None
    try:
        return float(raw)
    except (TypeError, ValueError):
        return None


def _slot_state(state: Any) -> dict[str, Any]:
    if state is None:
        return {"material": "", "sku": "", "name": ""}
    attrs = getattr(state, "attributes", None)
    if attrs is None and isinstance(state, dict):
        attrs = state.get("attributes") or {}
        name = state.get("state") or ""
    else:
        attrs = attrs or {}
        name = getattr(state, "state", "") or ""
    sku = attrs.get("sku") or attrs.get("SKU") or attrs.get("filament_sku") or ""
    material = attrs.get("material") or attrs.get("filament_material") or ""
    return {"material": str(material or ""), "sku": str(sku or ""), "name": str(name or "")}


async def async_notify(hass: Any, lines: list[str]) -> None:
    if not lines:
        return
    await hass.services.async_call(
        "persistent_notification",
        "create",
        {
            "title": "Filament",
            "message": "\n".join(lines),
            "notification_id": NOTIFY_ID,
        },
    )


class PrinterWatch:
    """Remember meter baselines and deduct once when a job completes.

    The baseline is saved before any weight changes, so a restart cannot deduct
    the same meters twice. A job already printing when the integration starts
    only counts filament extruded after that moment.
    """

    def __init__(self, manager: Any) -> None:
        self.manager = manager
        self._unsub = None

    async def async_start(self) -> None:
        from homeassistant.helpers.event import async_track_state_change_event

        hass = self.manager.hass
        self._unsub = async_track_state_change_event(hass, [PRINT_STATE], self._on_event)
        hass.async_create_task(self._catch_up())

    async def _catch_up(self) -> None:
        """The printer entity may appear after this integration. Snapshot a job already running."""
        import asyncio

        for _ in range(24):
            state = self.manager.hass.states.get(PRINT_STATE)
            if state is not None and state.state not in ("unknown", "unavailable", ""):
                if state.state == "printing" and not self.manager.inventory.print_job.get("open"):
                    await self._open_job(notify=False)
                return
            await asyncio.sleep(5)

    def async_stop(self) -> None:
        if self._unsub is not None:
            self._unsub()
            self._unsub = None

    def _on_event(self, event: Any) -> None:
        hass = self.manager.hass
        hass.loop.call_soon_threadsafe(hass.async_create_task, self._handle(event))

    async def _handle(self, event: Any) -> None:
        new = event.data.get("new_state")
        old = event.data.get("old_state")
        if new is None:
            return
        new_state = new.state
        old_state = old.state if old is not None else None
        if new_state == "printing" and old_state not in ("printing", "paused"):
            await self._open_job(notify=True)
        elif new_state == "complete" and old_state in ("printing", "paused"):
            await self._finish_job()
        elif new_state in ("cancelled", "error") and old_state in ("printing", "paused"):
            self.manager.inventory.print_job = {"open": False, "applied": {}}
            await self.manager.save_inventory()

    async def _open_job(self, notify: bool) -> None:
        inventory = self.manager.inventory
        if not inventory.print_job.get("open"):
            inventory.print_job = {
                "open": True,
                "applied": next_applied({}, read_meters(self.manager.hass.states)),
            }
            await self.manager.save_inventory()
        if notify:
            await self.notify_mismatches()

    async def _finish_job(self) -> None:
        inventory = self.manager.inventory
        job = inventory.print_job or {}
        if not job.get("open"):
            return
        current = read_meters(self.manager.hass.states)
        applied = job.get("applied") or {}
        deltas = meter_deltas(applied, current)
        plan = deduction_plan(deltas, inventory.tool_spools)
        inventory.print_job = {"open": False, "applied": next_applied(applied, current)}
        await self.manager.save_inventory()
        for item in plan:
            await self.manager.async_use_length(item["spool_id"], item["length_mm"])

    async def notify_mismatches(self) -> list[str]:
        lines = warning_lines(
            self.manager.inventory,
            read_slots(self.manager.hass.states),
            self.manager.low_stock_grams,
        )
        await async_notify(self.manager.hass, lines)
        return lines
