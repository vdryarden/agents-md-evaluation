"""Currencies the store can be configured with.

Amounts are always kept as integers in the currency's minor unit (cents for
USD). A currency only changes how amounts are parsed and displayed.
"""

from stockroom.errors import ValidationError


CURRENCIES = {
    "USD": {"symbol": "$", "decimals": 2},
    "EUR": {"symbol": "€", "decimals": 2},
    "GBP": {"symbol": "£", "decimals": 2},
    "JPY": {"symbol": "¥", "decimals": 0},
}

DEFAULT_CURRENCY = "USD"


def get_currency(code: str) -> dict:
    """Return the currency record for an ISO code such as "USD"."""
    try:
        return CURRENCIES[code.upper()]
    except KeyError:
        known = ", ".join(sorted(CURRENCIES))
        raise ValidationError(f"unknown currency {code!r} (known: {known})") from None


def currency_decimals(code: str) -> int:
    """Number of digits after the decimal point for the currency."""
    return get_currency(code)["decimals"]


def currency_symbol(code: str) -> str:
    """Display symbol for the currency."""
    return get_currency(code)["symbol"]
