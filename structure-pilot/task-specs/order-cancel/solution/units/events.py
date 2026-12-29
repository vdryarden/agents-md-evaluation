"""Append-only log of everything that changed the store."""

from stockroom.clock import now_iso
from stockroom.ids import next_sequence

STOCK_RECEIVED = "stock_received"
STOCK_ADJUSTED = "stock_adjusted"
STOCK_TRANSFERRED = "stock_transferred"
ORDER_CREATED = "order_created"
ORDER_SHIPPED = "order_shipped"
ORDER_CANCELLED = "order_cancelled"
PRODUCT_ADDED = "product_added"
PRODUCT_UPDATED = "product_updated"


def record_event(store: dict, event_type: str, **data) -> dict:
    """Append an event and return it. data must be JSON-serialisable."""
    event = {
        "seq": next_sequence(store, "event"),
        "at": now_iso(),
        "type": event_type,
        "data": data,
    }
    store.setdefault("events", []).append(event)
    return event


def list_events(store: dict, event_type: str | None = None, limit: int | None = None) -> list[dict]:
    """Events oldest first, optionally of one type, optionally only the last limit."""
    events = [e for e in store.get("events", []) if event_type is None or e["type"] == event_type]
    if limit is not None:
        events = events[-limit:] if limit > 0 else []
    return events
