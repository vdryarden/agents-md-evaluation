"""Shipping orders."""

from stockroom.events import ORDER_SHIPPED, record_event
from stockroom.order_status import SHIPPED, transition
from stockroom.orders import get_order, order_lines
from stockroom.reservations import consume


def ship_order(store: dict, order_id: str, tracking: str | None = None) -> dict:
    """Mark an open order shipped and take its units out of the warehouse."""
    order = get_order(store, order_id)
    transition(order, SHIPPED)
    lines = order_lines(order)
    consume(store, order["warehouse"], lines)
    order["tracking"] = tracking
    record_event(
        store,
        ORDER_SHIPPED,
        order=order["id"],
        warehouse=order["warehouse"],
        lines=[{"sku": line["sku"], "qty": line["qty"]} for line in lines],
        tracking=tracking,
    )
    return order
