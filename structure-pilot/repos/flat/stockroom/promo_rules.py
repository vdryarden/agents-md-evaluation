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
