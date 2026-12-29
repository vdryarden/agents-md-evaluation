"""The product catalog."""

from stockroom.categories import normalize_category
from stockroom.errors import AlreadyExistsError, NotFoundError, ValidationError
from stockroom.events import PRODUCT_ADDED, PRODUCT_UPDATED, record_event
from stockroom.ids import normalize_sku
from stockroom.tax_classes import TAX_CLASSES
from stockroom.validation import require_choice, require_non_empty, require_non_negative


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
