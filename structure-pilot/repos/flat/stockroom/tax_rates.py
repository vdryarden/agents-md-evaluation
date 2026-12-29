"""Sales tax rates by destination region and tax class."""

from decimal import Decimal

from stockroom.regions import normalize_region
from stockroom.tax_classes import TAX_CLASSES
from stockroom.validation import require_choice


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
