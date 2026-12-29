"""History of a SKU's on-hand count, rebuilt from the event log."""

from stockroom.events import ORDER_SHIPPED, STOCK_ADJUSTED, STOCK_RECEIVED, STOCK_TRANSFERRED, list_events
from stockroom.products import get_product
from stockroom.warehouses import get_warehouse


def _changes(event: dict, sku: str):
    """(warehouse, change) pairs that the event made to sku's on-hand count."""
    data = event["data"]
    if event["type"] == STOCK_RECEIVED and data["sku"] == sku:
        yield data["warehouse"], data["qty"]
    elif event["type"] == STOCK_ADJUSTED and data["sku"] == sku:
        yield data["warehouse"], data["delta"]
    elif event["type"] == STOCK_TRANSFERRED and data["sku"] == sku:
        yield data["source"], -data["qty"]
        yield data["destination"], data["qty"]
    elif event["type"] == ORDER_SHIPPED:
        qty = sum(line["qty"] for line in data["lines"] if line["sku"] == sku)
        if qty:
            yield data["warehouse"], -qty


def stock_history(store: dict, sku: str, warehouse: str | None = None) -> list[dict]:
    """Every change to sku's on-hand count, oldest first, with the running count."""
    sku = get_product(store, sku)["sku"]
    only = get_warehouse(store, warehouse)["code"] if warehouse else None
    running: dict[str, int] = {}
    entries = []
    for event in list_events(store):
        for code, change in _changes(event, sku):
            running[code] = running.get(code, 0) + change
            if only is None or code == only:
                entries.append(
                    {
                        "seq": event["seq"],
                        "at": event["at"],
                        "type": event["type"],
                        "warehouse": code,
                        "change": change,
                        "on_hand": running[code],
                    }
                )
    return entries
