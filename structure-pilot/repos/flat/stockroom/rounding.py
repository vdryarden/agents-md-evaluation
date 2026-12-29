"""Rounding helpers for money arithmetic.

All rates are Decimals and all amounts are integers in minor units. Rounding is
always half-up (0.5 cent rounds away from zero), the usual rule for invoices.
"""

from decimal import Decimal, ROUND_HALF_UP


def round_half_up(value: Decimal) -> int:
    """Round a Decimal to the nearest integer, halves away from zero."""
    return int(Decimal(value).quantize(Decimal(1), rounding=ROUND_HALF_UP))


def apply_rate(amount: int, rate: Decimal) -> int:
    """Return amount * rate, rounded half-up to whole minor units."""
    return round_half_up(Decimal(amount) * Decimal(rate))


def split_proportionally(total: int, weights: list[int]) -> list[int]:
    """Split an integer total into parts proportional to weights.

    Uses the largest-remainder method, so the parts always add up to exactly
    total. Ties go to the earlier weight. All-zero weights get nothing except
    the first part, which takes the whole total.
    """
    if not weights:
        return []
    weight_sum = sum(weights)
    if weight_sum == 0:
        return [total] + [0] * (len(weights) - 1)
    exact = [Decimal(total) * w / weight_sum for w in weights]
    parts = [int(x) for x in exact]
    remainder = total - sum(parts)
    order = sorted(range(len(weights)), key=lambda i: (-(exact[i] - parts[i]), i))
    for i in order[:remainder]:
        parts[i] += 1
    return parts
