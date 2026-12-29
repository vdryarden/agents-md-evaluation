"""Customer loyalty tiers and the discount each one gets."""

from decimal import Decimal

from stockroom.validation import require_choice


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
