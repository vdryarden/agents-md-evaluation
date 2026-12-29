"""Whether a promotion applies to an order, and how much it takes off."""

from datetime import date
from decimal import Decimal

from stockroom.dates import parse_date
from stockroom.errors import ValidationError
from stockroom.rounding import apply_rate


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

    subtotal is what is left after the tier discount; lines are the order lines.
    """
    problem = promotion_problem(promotion, subtotal, today)
    if problem:
        raise ValidationError(f"{promotion['code']}: {problem}")
    if promotion["kind"] == "percent":
        return apply_rate(subtotal, Decimal(promotion["value"]) / 100)
    if promotion["kind"] == "fixed":
        return min(promotion["value"], subtotal)
    if promotion["kind"] == "multibuy":
        return min(multibuy_discount(promotion, lines), subtotal)
    raise ValidationError(f"unknown promotion kind: {promotion['kind']}")


def multibuy_discount(promotion: dict, lines: list[dict]) -> int:
    """buy - pay free units for every full group of buy units of the promotion's SKU."""
    free_units = 0
    unit_price = 0
    for line in lines:
        if line["sku"] == promotion["sku"]:
            free_units += line["qty"] // promotion["buy"] * (promotion["buy"] - promotion["pay"])
            unit_price = line["unit_price"]
    if free_units == 0:
        raise ValidationError(
            f"{promotion['code']}: order needs at least {promotion['buy']} x {promotion['sku']}"
        )
    return free_units * unit_price
