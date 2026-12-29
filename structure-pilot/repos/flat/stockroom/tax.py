"""Computing sales tax on order lines."""

from stockroom.rounding import apply_rate
from stockroom.tax_rates import tax_rate


def line_tax(taxable: int, region: str, tax_class: str) -> int:
    """Tax on one line's taxable amount, rounded half-up to minor units."""
    return apply_rate(taxable, tax_rate(region, tax_class))


def tax_by_class(lines: list[dict]) -> dict[str, int]:
    """Total of each line's "tax" grouped by the line's tax class."""
    totals: dict[str, int] = {}
    for line in lines:
        totals[line["tax_class"]] = totals.get(line["tax_class"], 0) + line["tax"]
    return dict(sorted(totals.items()))
