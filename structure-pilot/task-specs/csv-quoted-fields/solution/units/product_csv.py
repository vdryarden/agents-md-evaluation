"""CSV import and export of the product catalog.

Columns: sku,name,price,weight_g,category,tax_class. price is a decimal amount
in the store currency ("12.50"); weight_g, category and tax_class may be empty.
"""

import csv
import io

from stockroom.errors import StockroomError, ValidationError
from stockroom.money import format_amount, parse_money
from stockroom.products import add_product, update_product
from stockroom.store_schema import store_currency
from stockroom.validation import parse_int

COLUMNS = ("sku", "name", "price", "weight_g", "category", "tax_class")


def _quote(field: str) -> str:
    if any(ch in field for ch in ',"\n'):
        return '"' + field.replace('"', '""') + '"'
    return field


def export_products_csv(products: list[dict], currency: str) -> str:
    """Render products as CSV text with a header row."""
    lines = [",".join(COLUMNS)]
    for p in products:
        fields = [
            p["sku"],
            p["name"],
            format_amount(p["price"], currency),
            str(p["weight_g"]),
            p["category"],
            p["tax_class"],
        ]
        lines.append(",".join(_quote(f) for f in fields))
    return "\n".join(lines) + "\n"


def _parse_row(values: list[str]) -> dict:
    values = [v.strip() for v in values]
    if len(values) != len(COLUMNS):
        raise ValidationError(f"expected {len(COLUMNS)} columns, got {len(values)}")
    return dict(zip(COLUMNS, values))


def import_products_csv(store: dict, text: str, update_existing: bool = False) -> dict:
    """Add (and optionally update) products from CSV text.

    Returns {"added": [...], "updated": [...], "errors": [{"line": n, "error": msg}]}.
    Rows with errors are skipped; the rest are applied.
    """
    currency = store_currency(store)
    reader = csv.reader(io.StringIO(text))
    header = next(reader, None)
    if not header or [c.strip() for c in header] != list(COLUMNS):
        raise ValidationError("CSV header must be: " + ",".join(COLUMNS))
    result = {"added": [], "updated": [], "errors": []}
    for values in reader:
        number = reader.line_num
        if not any(v.strip() for v in values):
            continue
        try:
            row = _parse_row(values)
            fields = {
                "name": row["name"],
                "price": parse_money(row["price"], currency),
                "weight_g": parse_int(row["weight_g"] or 0, "weight_g"),
                "category": row["category"] or None,
                "tax_class": row["tax_class"] or "standard",
            }
            sku = row["sku"].upper()
            if sku in store["products"]:
                if not update_existing:
                    raise ValidationError(f"product already exists: {sku}")
                update_product(store, sku, **fields)
                result["updated"].append(sku)
            else:
                add_product(store, sku, **fields)
                result["added"].append(sku)
        except StockroomError as exc:
            result["errors"].append({"line": number, "error": str(exc)})
    return result
