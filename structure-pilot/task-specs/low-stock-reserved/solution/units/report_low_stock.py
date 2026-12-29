"""Low-stock report: what needs reordering."""

from stockroom.products import get_product
from stockroom.stock_levels import available, iter_levels

DEFAULT_THRESHOLD = 5


def low_stock(store: dict, threshold: int = DEFAULT_THRESHOLD, warehouse: str | None = None) -> list[dict]:
    """Rows for every active product level with at most threshold units available.

    Sorted by warehouse, then SKU.
    """
    rows = []
    for code, sku, level in iter_levels(store, warehouse):
        product = get_product(store, sku)
        if not product.get("active", True):
            continue
        if available(level) <= threshold:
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
