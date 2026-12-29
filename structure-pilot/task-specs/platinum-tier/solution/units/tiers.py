"""Customer loyalty tiers: the discount each one gets, and other perks."""

from decimal import Decimal

from stockroom.validation import require_choice

TIER_DISCOUNTS = {
    "standard": Decimal("0"),
    "silver": Decimal("0.05"),
    "gold": Decimal("0.10"),
    "platinum": Decimal("0.15"),
}

# Tiers that ship free, and the carriers the perk covers.
FREE_SHIPPING = {
    "platinum": ("standard",),
}

DEFAULT_TIER = "standard"


def normalize_tier(text: str | None) -> str:
    tier = (text or DEFAULT_TIER).strip().lower()
    return require_choice(tier, TIER_DISCOUNTS, "tier")


def tier_discount_rate(tier: str) -> Decimal:
    """Share of the subtotal taken off for a customer of this tier."""
    return TIER_DISCOUNTS[normalize_tier(tier)]


def ships_free(tier: str, carrier: str) -> bool:
    """True if this tier's orders ship free with this carrier."""
    return carrier in FREE_SHIPPING.get(normalize_tier(tier), ())
