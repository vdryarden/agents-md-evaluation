"""Reports: low stock and sales."""

from datetime import date

from stockroom.core.foundation import check_range, date_of, in_range, require_choice
from stockroom.domain.catalog.catalog import get_product
from stockroom.domain.inventory.inventory import available, iter_levels
from stockroom.domain.sales.orders.lifecycle import SHIPPED, list_orders


# ----------------------------------------------------------------------------
# Low-stock report: what needs reordering.
# ----------------------------------------------------------------------------

DEFAULT_THRESHOLD = 5


def low_stock(store: dict, threshold: int = DEFAULT_THRESHOLD, warehouse: str | None = None) -> list[dict]:
    """Rows for every active product level at or below threshold units.

    Sorted by warehouse, then SKU.
    """
    rows = []
    for code, sku, level in iter_levels(store, warehouse):
        product = get_product(store, sku)
        if not product.get("active", True):
            continue
        if level["on_hand"] <= threshold:
            rows.append(
                {
                    "warehouse": code,
                    "sku": sku,
                    "name": product["name"],
                    "on_hand": level["on_hand"],
                    "reserved": level["reserved"],
                    "available": available(level),
                }
            )
    return rows


# ----------------------------------------------------------------------------
# Sales report over shipped orders.
#
# Revenue is net of discounts and excludes tax and shipping. An order counts on
# the date it shipped.
# ----------------------------------------------------------------------------

GROUPINGS = ("sku", "category", "customer")


def sales_report(store: dict, start: date | None, end: date | None, group_by: str = "sku") -> dict:
    """{"rows": [{"key", "orders", "units", "revenue"}...], "totals": {...}}.

    Rows are sorted by revenue, highest first, then by key.
    """
    require_choice(group_by, GROUPINGS, "group_by")
    check_range(start, end)
    groups: dict[str, dict] = {}
    order_ids: set[str] = set()
    for order in list_orders(store, status=SHIPPED):
        if not in_range(date_of(order["shipped_at"]), start, end):
            continue
        order_ids.add(order["id"])
        for line in order["quote"]["lines"]:
            key = order["customer"] if group_by == "customer" else line[group_by]
            row = groups.setdefault(key, {"key": key, "orders": set(), "units": 0, "revenue": 0})
            row["orders"].add(order["id"])
            row["units"] += line["qty"]
            row["revenue"] += line["amount"] - line.get("discount", 0)
    rows = [dict(r, orders=len(r["orders"])) for r in groups.values()]
    rows.sort(key=lambda r: (-r["revenue"], r["key"]))
    return {
        "group_by": group_by,
        "start": start.isoformat() if start else None,
        "end": end.isoformat() if end else None,
        "rows": rows,
        "totals": {
            "orders": len(order_ids),
            "units": sum(r["units"] for r in rows),
            "revenue": sum(r["revenue"] for r in rows),
        },
    }
