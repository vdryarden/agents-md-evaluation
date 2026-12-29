"""Pricing engine: tax, shipping, order lines, quotes and the pricing of an order."""

from dataclasses import asdict, dataclass, field
from datetime import date
from decimal import Decimal

from stockroom.core.foundation import (
    ValidationError,
    apply_rate,
    normalize_region,
    normalize_sku,
    parse_int,
    require_choice,
    require_positive,
    split_proportionally,
)
from stockroom.core.persistence.store import store_currency
from stockroom.domain.catalog.catalog import TAX_CLASSES, get_product
from stockroom.domain.inventory.inventory import get_warehouse
from stockroom.domain.sales.accounts import (
    get_customer,
    get_promotion,
    promotion_discount,
    tier_discount_rate,
)


# ----------------------------------------------------------------------------
# Sales tax rates by destination region and tax class.
# ----------------------------------------------------------------------------

TAX_RATES = {
    "CA": {"standard": Decimal("0.0725"), "reduced": Decimal("0.0"), "zero": Decimal("0")},
    "NY": {"standard": Decimal("0.04"), "reduced": Decimal("0.0"), "zero": Decimal("0")},
    "TX": {"standard": Decimal("0.0625"), "reduced": Decimal("0.0"), "zero": Decimal("0")},
    "OR": {"standard": Decimal("0"), "reduced": Decimal("0"), "zero": Decimal("0")},
    "WA": {"standard": Decimal("0.065"), "reduced": Decimal("0.02"), "zero": Decimal("0")},
}


def tax_rate(region: str, tax_class: str) -> Decimal:
    """The rate charged on goods of tax_class shipped to region."""
    region = normalize_region(region)
    require_choice(tax_class, TAX_CLASSES, "tax_class")
    return TAX_RATES[region][tax_class]


# ----------------------------------------------------------------------------
# Computing sales tax on order lines.
# ----------------------------------------------------------------------------

def line_tax(taxable: int, region: str, tax_class: str) -> int:
    """Tax on one line's taxable amount, rounded half-up to minor units."""
    return apply_rate(taxable, tax_rate(region, tax_class))


def tax_by_class(lines: list[dict]) -> dict[str, int]:
    """Total of each line's "tax" grouped by the line's tax class."""
    totals: dict[str, int] = {}
    for line in lines:
        totals[line["tax_class"]] = totals.get(line["tax_class"], 0) + line["tax"]
    return dict(sorted(totals.items()))


# ----------------------------------------------------------------------------
# Carriers and their rate cards.
#
# Each carrier has weight bands: (max grams, price in minor units). The first
# band whose max is >= the parcel weight applies; None means no upper limit.
# Parcels that leave the warehouse's region pay the carrier's zone surcharge.
# ----------------------------------------------------------------------------

CARRIERS = {
    "standard": {
        "bands": [(500, 499), (2000, 899), (5000, 1299), (None, 1999)],
        "zone_surcharge": 300,
    },
    "express": {
        "bands": [(500, 1299), (2000, 1899), (5000, 2599), (None, 3999)],
        "zone_surcharge": 500,
    },
    "pickup": {
        "bands": [(None, 0)],
        "zone_surcharge": 0,
    },
}

DEFAULT_CARRIER = "standard"


# ----------------------------------------------------------------------------
# Shipping cost of an order.
# ----------------------------------------------------------------------------

PACKAGING_WEIGHT_G = 50


def parcel_weight(lines: list[dict]) -> int:
    """Weight in grams of the goods plus packaging."""
    return PACKAGING_WEIGHT_G + sum(line["weight_g"] * line["qty"] for line in lines)


def band_price(carrier: str, weight_g: int) -> int:
    require_choice(carrier, CARRIERS, "carrier")
    for max_g, price in CARRIERS[carrier]["bands"]:
        if max_g is None or weight_g <= max_g:
            return price
    raise AssertionError("rate card has no open-ended band")


def shipping_cost(carrier: str, weight_g: int, origin_region: str, destination_region: str) -> int:
    """Price for one parcel of weight_g from origin to destination."""
    cost = band_price(carrier, weight_g)
    if origin_region != destination_region:
        cost += CARRIERS[carrier]["zone_surcharge"]
    return cost


# ----------------------------------------------------------------------------
# Turning "SKU:QTY" specs into priced order lines.
# ----------------------------------------------------------------------------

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


# ----------------------------------------------------------------------------
# The priced breakdown of an order, shown by `order quote` and stored on orders.
# ----------------------------------------------------------------------------

@dataclass
class Quote:
    """All amounts are in minor units of currency.

    lines carry, besides the product fields, "discount" (their share of the
    order's discounts) and "tax".
    """

    currency: str
    lines: list[dict]
    subtotal: int
    tier_discount: int = 0
    promotion: str | None = None
    promotion_discount: int = 0
    carrier: str = "standard"
    parcel_weight_g: int = 0
    shipping: int = 0
    tax: int = 0
    notes: list[str] = field(default_factory=list)

    @property
    def discount(self) -> int:
        return self.tier_discount + self.promotion_discount

    @property
    def total(self) -> int:
        return self.subtotal - self.discount + self.shipping + self.tax

    def to_dict(self) -> dict:
        data = asdict(self)
        data["discount"] = self.discount
        data["total"] = self.total
        return data


def quote_from_dict(data: dict) -> Quote:
    """Rebuild a Quote stored on an order."""
    fields = {k: v for k, v in data.items() if k not in ("discount", "total")}
    return Quote(**fields)


# ----------------------------------------------------------------------------
# Pricing an order: subtotal, discounts, shipping and tax.
#
# Order of operations:
#   1. subtotal = sum of line amounts
#   2. tier discount = customer's tier rate x subtotal
#   3. promotion discount, computed on what is left after the tier discount
#   4. both discounts are spread over the lines in proportion to their amounts
#   5. tax per line, at the rate for the customer's region and the line's tax class
#   6. shipping for the parcel, from the warehouse's region to the customer's
# ----------------------------------------------------------------------------

def price_lines(
    store: dict,
    customer_code: str,
    warehouse_code: str,
    lines: list[dict],
    promotion_code: str | None,
    carrier: str | None,
    today: date,
) -> Quote:
    """Price already-built order lines for a customer shipping from a warehouse."""
    customer = get_customer(store, customer_code)
    warehouse = get_warehouse(store, warehouse_code)
    carrier = carrier or DEFAULT_CARRIER
    lines = [dict(line) for line in lines]

    subtotal = sum(line["amount"] for line in lines)
    tier_discount = apply_rate(subtotal, tier_discount_rate(customer["tier"]))

    promo_discount = 0
    promo = None
    if promotion_code:
        promo = get_promotion(store, promotion_code)
        promo_discount = promotion_discount(promo, subtotal - tier_discount, lines, today)

    shares = split_proportionally(tier_discount + promo_discount, [line["amount"] for line in lines])
    for line, share in zip(lines, shares):
        line["discount"] = share
        line["tax"] = line_tax(line["amount"], customer["region"], line["tax_class"])

    weight = parcel_weight(lines)
    return Quote(
        currency=store_currency(store),
        lines=lines,
        subtotal=subtotal,
        tier_discount=tier_discount,
        promotion=promo["code"] if promo else None,
        promotion_discount=promo_discount,
        carrier=carrier,
        parcel_weight_g=weight,
        shipping=shipping_cost(carrier, weight, warehouse["region"], customer["region"]),
        tax=sum(line["tax"] for line in lines),
    )
