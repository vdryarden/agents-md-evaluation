"""Reserving stock for open orders and consuming it when they ship.

lines are order lines: dicts with at least "sku" and "qty".
"""

from stockroom.errors import InsufficientStockError
from stockroom.stock_levels import available, get_level, set_level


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
