"""Cancelling orders before they ship."""

from stockroom.events import ORDER_CANCELLED, record_event
from stockroom.order_status import CANCELLED, transition
from stockroom.orders import get_order, order_lines
from stockroom.reservations import release


def cancel_order(store: dict, order_id: str, reason: str | None = None) -> dict:
    """Cancel an open order and release the stock reserved for it."""
    order = get_order(store, order_id)
    transition(order, CANCELLED)
    release(store, order["warehouse"], order_lines(order))
    order["cancel_reason"] = reason
    record_event(store, ORDER_CANCELLED, order=order["id"], reason=reason)
    return order
