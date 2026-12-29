"""The product catalog: tax classes, categories, products and CSV import/export."""

import re

from stockroom.core.foundation import (
    AlreadyExistsError,
    NotFoundError,
    StockroomError,
    ValidationError,
    format_amount,
    normalize_sku,
    parse_int,
    parse_money,
    require_choice,
    require_non_empty,
    require_non_negative,
)
from stockroom.core.persistence.store import (
    PRODUCT_ADDED,
    PRODUCT_UPDATED,
    record_event,
    store_currency,
)


# ----------------------------------------------------------------------------
# Tax classes a product can belong to.
# ----------------------------------------------------------------------------

TAX_CLASSES = ("standard", "reduced", "zero")

TAX_CLASS_DESCRIPTIONS = {
    "standard": "taxed at the region's full rate",
    "reduced": "groceries and other goods taxed at the region's reduced rate",
    "zero": "never taxed",
}


# ----------------------------------------------------------------------------
# Product categories: free-form names normalised to slugs.
# ----------------------------------------------------------------------------

DEFAULT_CATEGORY = "general"


def normalize_category(text: str | None) -> str:
    """"  Home & Garden " -> "home-garden". Empty means the default category."""
    if text is None or not str(text).strip():
        return DEFAULT_CATEGORY
    slug = re.sub(r"[^a-z0-9]+", "-", str(text).lower()).strip("-")
    return slug or DEFAULT_CATEGORY


def category_counts(store: dict) -> dict[str, int]:
    """Number of active products in each category, sorted by category."""
    counts: dict[str, int] = {}
    for product in store["products"].values():
        if product.get("active", True):
            counts[product["category"]] = counts.get(product["category"], 0) + 1
    return dict(sorted(counts.items()))


# ----------------------------------------------------------------------------
# The product catalog.
# ----------------------------------------------------------------------------

UPDATABLE_FIELDS = ("name", "price", "weight_g", "category", "tax_class", "active")


def _check_fields(name: str, price: int, weight_g: int, tax_class: str) -> None:
    require_non_empty(name, "name")
    require_non_negative(price, "price")
    require_non_negative(weight_g, "weight_g")
    require_choice(tax_class, TAX_CLASSES, "tax_class")


def add_product(
    store: dict,
    sku: str,
    name: str,
    price: int,
    weight_g: int = 0,
    category: str | None = None,
    tax_class: str = "standard",
) -> dict:
    """Add a product. price is in minor units."""
    sku = normalize_sku(sku)
    if sku in store["products"]:
        raise AlreadyExistsError("product", sku)
    _check_fields(name, price, weight_g, tax_class)
    product = {
        "sku": sku,
        "name": name.strip(),
        "price": price,
        "weight_g": weight_g,
        "category": normalize_category(category),
        "tax_class": tax_class,
        "active": True,
    }
    store["products"][sku] = product
    record_event(store, PRODUCT_ADDED, sku=sku)
    return product


def get_product(store: dict, sku: str) -> dict:
    sku = normalize_sku(sku)
    try:
        return store["products"][sku]
    except KeyError:
        raise NotFoundError("product", sku) from None


def list_products(store: dict, category: str | None = None, include_inactive: bool = False) -> list[dict]:
    """Products sorted by SKU."""
    wanted = normalize_category(category) if category else None
    return [
        p
        for _, p in sorted(store["products"].items())
        if (include_inactive or p.get("active", True)) and (wanted is None or p["category"] == wanted)
    ]


def update_product(store: dict, sku: str, **changes) -> dict:
    """Change some fields of a product. Unknown fields are an error."""
    product = get_product(store, sku)
    unknown = set(changes) - set(UPDATABLE_FIELDS)
    if unknown:
        raise ValidationError(f"cannot update {', '.join(sorted(unknown))}")
    updated = dict(product, **{k: v for k, v in changes.items() if v is not None})
    if "category" in changes and changes["category"] is not None:
        updated["category"] = normalize_category(changes["category"])
    _check_fields(updated["name"], updated["price"], updated["weight_g"], updated["tax_class"])
    store["products"][product["sku"]] = updated
    record_event(store, PRODUCT_UPDATED, sku=product["sku"], fields=sorted(k for k, v in changes.items() if v is not None))
    return updated


# ----------------------------------------------------------------------------
# CSV import and export of the product catalog.
#
# Columns: sku,name,price,weight_g,category,tax_class. price is a decimal amount
# in the store currency ("12.50"); weight_g, category and tax_class may be empty.
# ----------------------------------------------------------------------------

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


def _parse_row(line: str) -> dict:
    values = [v.strip() for v in line.split(",")]
    if len(values) != len(COLUMNS):
        raise ValidationError(f"expected {len(COLUMNS)} columns, got {len(values)}")
    return dict(zip(COLUMNS, values))


def import_products_csv(store: dict, text: str, update_existing: bool = False) -> dict:
    """Add (and optionally update) products from CSV text.

    Returns {"added": [...], "updated": [...], "errors": [{"line": n, "error": msg}]}.
    Rows with errors are skipped; the rest are applied.
    """
    currency = store_currency(store)
    lines = text.splitlines()
    if not lines or [c.strip() for c in lines[0].split(",")] != list(COLUMNS):
        raise ValidationError("CSV header must be: " + ",".join(COLUMNS))
    result = {"added": [], "updated": [], "errors": []}
    for number, line in enumerate(lines[1:], start=2):
        if not line.strip():
            continue
        try:
            row = _parse_row(line)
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
