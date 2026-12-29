"""Customers, loyalty tiers and promotion codes."""

from datetime import date
from decimal import Decimal

from stockroom.core.foundation import (
    AlreadyExistsError,
    NotFoundError,
    ValidationError,
    apply_rate,
    normalize_code,
    normalize_region,
    parse_date,
    require_choice,
    require_non_empty,
    require_non_negative,
    require_positive,
)


# ----------------------------------------------------------------------------
# Customer loyalty tiers and the discount each one gets.
# ----------------------------------------------------------------------------

TIER_DISCOUNTS = {
    "standard": Decimal("0"),
    "silver": Decimal("0.05"),
    "gold": Decimal("0.10"),
}

DEFAULT_TIER = "standard"


def normalize_tier(text: str | None) -> str:
    tier = (text or DEFAULT_TIER).strip().lower()
    return require_choice(tier, TIER_DISCOUNTS, "tier")


def tier_discount_rate(tier: str) -> Decimal:
    """Share of the subtotal taken off for a customer of this tier."""
    return TIER_DISCOUNTS[normalize_tier(tier)]


# ----------------------------------------------------------------------------
# Customers who place orders.
# ----------------------------------------------------------------------------

def add_customer(store: dict, code: str, name: str, region: str, tier: str | None = None) -> dict:
    code = normalize_code(code, "customer")
    if code in store["customers"]:
        raise AlreadyExistsError("customer", code)
    customer = {
        "code": code,
        "name": require_non_empty(name, "name"),
        "region": normalize_region(region),
        "tier": normalize_tier(tier),
    }
    store["customers"][code] = customer
    return customer


def get_customer(store: dict, code: str) -> dict:
    code = normalize_code(code, "customer")
    try:
        return store["customers"][code]
    except KeyError:
        raise NotFoundError("customer", code) from None


def list_customers(store: dict, tier: str | None = None) -> list[dict]:
    wanted = normalize_tier(tier) if tier else None
    return [c for _, c in sorted(store["customers"].items()) if wanted is None or c["tier"] == wanted]


def set_tier(store: dict, code: str, tier: str) -> dict:
    customer = get_customer(store, code)
    customer["tier"] = normalize_tier(tier)
    return customer


# ----------------------------------------------------------------------------
# Promotion codes customers can apply to an order.
#
# Kinds:
#   percent  value is a whole percentage taken off the subtotal (after the tier discount)
#   fixed    value is an amount in minor units taken off, never more than the subtotal
# ----------------------------------------------------------------------------

PROMOTION_KINDS = ("percent", "fixed")


def add_promotion(
    store: dict,
    code: str,
    kind: str,
    value: int,
    min_subtotal: int = 0,
    expires: str | None = None,
) -> dict:
    """Add a promotion. expires is an inclusive YYYY-MM-DD date or None."""
    code = normalize_code(code, "promotion")
    if code in store["promotions"]:
        raise AlreadyExistsError("promotion", code)
    require_choice(kind, PROMOTION_KINDS, "kind")
    require_positive(value, "value")
    if kind == "percent" and value > 100:
        raise ValidationError("a percent promotion cannot exceed 100")
    require_non_negative(min_subtotal, "min_subtotal")
    promotion = {
        "code": code,
        "kind": kind,
        "value": value,
        "min_subtotal": min_subtotal,
        "expires": expires,
        "active": True,
    }
    store["promotions"][code] = promotion
    return promotion


def get_promotion(store: dict, code: str) -> dict:
    code = normalize_code(code, "promotion")
    try:
        return store["promotions"][code]
    except KeyError:
        raise NotFoundError("promotion", code) from None


def list_promotions(store: dict, include_inactive: bool = False) -> list[dict]:
    return [
        p for _, p in sorted(store["promotions"].items()) if include_inactive or p.get("active", True)
    ]


def deactivate_promotion(store: dict, code: str) -> dict:
    promotion = get_promotion(store, code)
    promotion["active"] = False
    return promotion


# ----------------------------------------------------------------------------
# Whether a promotion applies to an order, and how much it takes off.
# ----------------------------------------------------------------------------

def promotion_problem(promotion: dict, subtotal: int, today: date) -> str | None:
    """Why the promotion can't be used, or None if it can."""
    if not promotion.get("active", True):
        return "promotion is no longer active"
    if promotion.get("expires") and today > parse_date(promotion["expires"]):
        return f"promotion expired on {promotion['expires']}"
    if subtotal < promotion.get("min_subtotal", 0):
        return "order is below the promotion's minimum subtotal"
    return None


def promotion_discount(promotion: dict, subtotal: int, lines: list[dict], today: date) -> int:
    """Amount the promotion takes off subtotal. Raises if it does not apply.

    subtotal is what is left after the tier discount; lines are the order lines
    (unused by the current kinds, available to kinds that look at items).
    """
    problem = promotion_problem(promotion, subtotal, today)
    if problem:
        raise ValidationError(f"{promotion['code']}: {problem}")
    if promotion["kind"] == "percent":
        return apply_rate(subtotal, Decimal(promotion["value"]) / 100)
    if promotion["kind"] == "fixed":
        return min(promotion["value"], subtotal)
    raise ValidationError(f"unknown promotion kind: {promotion['kind']}")
