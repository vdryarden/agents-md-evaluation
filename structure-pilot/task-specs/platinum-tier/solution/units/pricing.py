"""Pricing an order: subtotal, discounts, shipping and tax.

Order of operations:
  1. subtotal = sum of line amounts
  2. tier discount = customer's tier rate x subtotal
  3. promotion discount, computed on what is left after the tier discount
  4. both discounts are spread over the lines in proportion to their amounts
  5. tax per line, at the rate for the customer's region and the line's tax class
  6. shipping for the parcel, from the warehouse's region to the customer's
     (free if the customer's tier ships free with the carrier)
"""

from datetime import date

from stockroom.customers import get_customer
from stockroom.promo_rules import promotion_discount
from stockroom.promotions import get_promotion
from stockroom.quote import Quote
from stockroom.rounding import apply_rate, split_proportionally
from stockroom.shipping import parcel_weight, shipping_cost
from stockroom.shipping_carriers import DEFAULT_CARRIER
from stockroom.store_schema import store_currency
from stockroom.tax import line_tax
from stockroom.tiers import ships_free, tier_discount_rate
from stockroom.warehouses import get_warehouse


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
    if ships_free(customer["tier"], carrier):
        shipping = 0
    else:
        shipping = shipping_cost(carrier, weight, warehouse["region"], customer["region"])
    return Quote(
        currency=store_currency(store),
        lines=lines,
        subtotal=subtotal,
        tier_discount=tier_discount,
        promotion=promo["code"] if promo else None,
        promotion_discount=promo_discount,
        carrier=carrier,
        parcel_weight_g=weight,
        shipping=shipping,
        tax=sum(line["tax"] for line in lines),
    )
