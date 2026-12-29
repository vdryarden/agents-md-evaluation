"""Turning "SKU:QTY" specs into priced order lines."""

from stockroom.errors import ValidationError
from stockroom.ids import normalize_sku
from stockroom.products import get_product
from stockroom.validation import parse_int, require_positive


def parse_line_spec(spec: str) -> tuple[str, int]:
    """"ABC-1:3" -> ("ABC-1", 3). A missing quantity means 1."""
    sku, sep, qty = str(spec).partition(":")
    quantity = parse_int(qty, "quantity") if sep else 1
    return normalize_sku(sku), require_positive(quantity, "quantity")


def build_lines(store: dict, specs: list[str]) -> list[dict]:
    """Priced lines, one per SKU (repeated SKUs are merged), in first-seen order."""
    if not specs:
        raise ValidationError("an order needs at least one line")
    quantities: dict[str, int] = {}
    for spec in specs:
        sku, qty = parse_line_spec(spec)
        quantities[sku] = quantities.get(sku, 0) + qty
    lines = []
    for sku, qty in quantities.items():
        product = get_product(store, sku)
        if not product.get("active", True):
            raise ValidationError(f"product {sku} is not for sale")
        lines.append(
            {
                "sku": sku,
                "name": product["name"],
                "qty": qty,
                "unit_price": product["price"],
                "amount": product["price"] * qty,
                "category": product["category"],
                "tax_class": product["tax_class"],
                "weight_g": product["weight_g"],
            }
        )
    return lines
