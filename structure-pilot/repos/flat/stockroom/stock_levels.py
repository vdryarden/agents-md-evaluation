"""Per-warehouse stock levels.

A level has on_hand (units physically in the warehouse) and reserved (units
promised to open orders). available = on_hand - reserved is what can still be
sold or moved.
"""

from stockroom.warehouses import get_warehouse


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
