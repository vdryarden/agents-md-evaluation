"""Regions that warehouses and customers are located in."""

from stockroom.validation import require_choice


REGIONS = {
    "CA": "California",
    "NY": "New York",
    "TX": "Texas",
    "OR": "Oregon",
    "WA": "Washington",
}


def normalize_region(text: str) -> str:
    """Upper-case a region code and check it is known."""
    region = str(text).strip().upper()
    return require_choice(region, REGIONS, "region")
