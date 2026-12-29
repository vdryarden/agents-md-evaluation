"""Inventory: warehouses, stock levels, stock movements and reservations."""

from stockroom.core.foundation import (
    AlreadyExistsError,
    InsufficientStockError,
    NotFoundError,
    ValidationError,
    normalize_code,
    normalize_region,
    require_non_empty,
    require_positive,
)
from stockroom.core.persistence.store import (
    STOCK_ADJUSTED,
    STOCK_RECEIVED,
    STOCK_TRANSFERRED,
    record_event,
)
from stockroom.domain.catalog.catalog import get_product


# ----------------------------------------------------------------------------
# Warehouses that hold stock.
# ----------------------------------------------------------------------------

def add_warehouse(store: dict, code: str, name: str, region: str) -> dict:
    code = normalize_code(code, "warehouse")
    if code in store["warehouses"]:
        raise AlreadyExistsError("warehouse", code)
    warehouse = {
        "code": code,
        "name": require_non_empty(name, "name"),
        "region": normalize_region(region),
    }
    store["warehouses"][code] = warehouse
    store["stock"].setdefault(code, {})
    return warehouse


def get_warehouse(store: dict, code: str) -> dict:
    code = normalize_code(code, "warehouse")
    try:
        return store["warehouses"][code]
    except KeyError:
        raise NotFoundError("warehouse", code) from None


def list_warehouses(store: dict) -> list[dict]:
    return [w for _, w in sorted(store["warehouses"].items())]


# ----------------------------------------------------------------------------
# Per-warehouse stock levels.
#
# A level has on_hand (units physically in the warehouse) and reserved (units
# promised to open orders). available = on_hand - reserved is what can still be
# sold or moved.
# ----------------------------------------------------------------------------

def get_level(store: dict, warehouse: str, sku: str) -> dict:
    """The level of sku in warehouse; zeros if it was never stocked there."""
    code = get_warehouse(store, warehouse)["code"]
    level = store["stock"].get(code, {}).get(sku)
    return dict(level) if level else {"on_hand": 0, "reserved": 0}


def set_level(store: dict, warehouse: str, sku: str, on_hand: int, reserved: int) -> dict:
    code = get_warehouse(store, warehouse)["code"]
    level = {"on_hand": on_hand, "reserved": reserved}
    store["stock"].setdefault(code, {})[sku] = level
    return level


def available(level: dict) -> int:
    """Units that are neither sold nor reserved."""
    return level["on_hand"] - level["reserved"]


def iter_levels(store: dict, warehouse: str | None = None):
    """Yield (warehouse code, sku, level) sorted by warehouse then SKU."""
    codes = [get_warehouse(store, warehouse)["code"]] if warehouse else sorted(store["stock"])
    for code in codes:
        for sku, level in sorted(store["stock"].get(code, {}).items()):
            yield code, sku, level


def total_on_hand(store: dict, sku: str) -> int:
    """Units of sku on hand across all warehouses."""
    return sum(levels.get(sku, {}).get("on_hand", 0) for levels in store["stock"].values())


# ----------------------------------------------------------------------------
# Receiving, adjusting and transferring stock.
# ----------------------------------------------------------------------------

def receive_stock(store: dict, warehouse: str, sku: str, qty: int, note: str | None = None) -> dict:
    """Add qty units of sku to warehouse (a delivery from a supplier)."""
    sku = get_product(store, sku)["sku"]
    code = get_warehouse(store, warehouse)["code"]
    require_positive(qty, "quantity")
    level = get_level(store, code, sku)
    level = set_level(store, code, sku, level["on_hand"] + qty, level["reserved"])
    record_event(store, STOCK_RECEIVED, warehouse=code, sku=sku, qty=qty, on_hand=level["on_hand"], note=note)
    return level


def adjust_stock(store: dict, warehouse: str, sku: str, delta: int, reason: str) -> dict:
    """Correct on_hand by delta after a count, damage or loss.

    The result may not drop below the units reserved for open orders.
    """
    sku = get_product(store, sku)["sku"]
    code = get_warehouse(store, warehouse)["code"]
    reason = require_non_empty(reason, "reason")
    if delta == 0:
        raise ValidationError("adjustment must not be 0")
    level = get_level(store, code, sku)
    new_on_hand = level["on_hand"] + delta
    if new_on_hand < level["reserved"]:
        raise InsufficientStockError(sku, code, -delta, available(level))
    level = set_level(store, code, sku, new_on_hand, level["reserved"])
    record_event(store, STOCK_ADJUSTED, warehouse=code, sku=sku, delta=delta, on_hand=new_on_hand, reason=reason)
    return level


def transfer_stock(store: dict, sku: str, qty: int, source: str, destination: str) -> tuple[dict, dict]:
    """Move qty available units of sku from source to destination."""
    sku = get_product(store, sku)["sku"]
    src = get_warehouse(store, source)["code"]
    dst = get_warehouse(store, destination)["code"]
    require_positive(qty, "quantity")
    if src == dst:
        raise ValidationError("source and destination are the same warehouse")
    src_level = get_level(store, src, sku)
    if available(src_level) < qty:
        raise InsufficientStockError(sku, src, qty, available(src_level))
    dst_level = get_level(store, dst, sku)
    src_level = set_level(store, src, sku, src_level["on_hand"] - qty, src_level["reserved"])
    dst_level = set_level(store, dst, sku, dst_level["on_hand"] + qty, dst_level["reserved"])
    record_event(
        store,
        STOCK_TRANSFERRED,
        sku=sku,
        qty=qty,
        source=src,
        destination=dst,
        source_on_hand=src_level["on_hand"],
        destination_on_hand=dst_level["on_hand"],
    )
    return src_level, dst_level


# ----------------------------------------------------------------------------
# Reserving stock for open orders and consuming it when they ship.
#
# lines are order lines: dicts with at least "sku" and "qty".
# ----------------------------------------------------------------------------

def check_availability(store: dict, warehouse: str, lines: list[dict]) -> None:
    """Raise InsufficientStockError for the first line the warehouse can't cover."""
    for line in lines:
        level = get_level(store, warehouse, line["sku"])
        if available(level) < line["qty"]:
            raise InsufficientStockError(line["sku"], warehouse, line["qty"], available(level))


def reserve(store: dict, warehouse: str, lines: list[dict]) -> None:
    """Reserve every line, or nothing if any line is short."""
    check_availability(store, warehouse, lines)
    for line in lines:
        level = get_level(store, warehouse, line["sku"])
        set_level(store, warehouse, line["sku"], level["on_hand"], level["reserved"] + line["qty"])


def release(store: dict, warehouse: str, lines: list[dict]) -> None:
    """Undo a reservation: the units become available again."""
    for line in lines:
        level = get_level(store, warehouse, line["sku"])
        set_level(store, warehouse, line["sku"], level["on_hand"], max(0, level["reserved"] - line["qty"]))


def consume(store: dict, warehouse: str, lines: list[dict]) -> None:
    """Shipping: reserved units leave the warehouse."""
    for line in lines:
        level = get_level(store, warehouse, line["sku"])
        set_level(
            store,
            warehouse,
            line["sku"],
            level["on_hand"] - line["qty"],
            max(0, level["reserved"] - line["qty"]),
        )
