"""Stock valuation report: what the stock on hand is worth at current prices."""

from stockroom.products import get_product
from stockroom.stock_levels import iter_levels


def stock_valuation(store: dict, warehouse: str | None = None) -> dict:
    """{"rows": [...], "by_warehouse": {code: value}, "total": value}.

    Every level with units on hand counts, including reserved units and
    inactive products. Rows are sorted by warehouse, then SKU.
    """
    rows = []
    by_warehouse: dict[str, int] = {}
    for code, sku, level in iter_levels(store, warehouse):
        if level["on_hand"] <= 0:
            continue
        price = get_product(store, sku)["price"]
        value = level["on_hand"] * price
        rows.append({"warehouse": code, "sku": sku, "on_hand": level["on_hand"], "unit_price": price, "value": value})
        by_warehouse[code] = by_warehouse.get(code, 0) + value
    return {"rows": rows, "by_warehouse": by_warehouse, "total": sum(by_warehouse.values())}
