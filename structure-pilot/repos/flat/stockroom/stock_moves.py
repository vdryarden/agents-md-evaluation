"""Receiving, adjusting and transferring stock."""

from stockroom.errors import InsufficientStockError, ValidationError
from stockroom.events import STOCK_ADJUSTED, STOCK_RECEIVED, STOCK_TRANSFERRED, record_event
from stockroom.products import get_product
from stockroom.stock_levels import available, get_level, set_level
from stockroom.validation import require_non_empty, require_positive
from stockroom.warehouses import get_warehouse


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
