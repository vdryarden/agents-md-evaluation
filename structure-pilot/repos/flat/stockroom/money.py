"""Parsing and formatting of money amounts held in minor units."""

import re

from stockroom.currency import DEFAULT_CURRENCY, currency_decimals, currency_symbol
from stockroom.errors import ValidationError


_AMOUNT_RE = re.compile(r"^(\d+)(?:\.(\d+))?$")


def parse_money(text: str, currency: str = DEFAULT_CURRENCY) -> int:
    """Parse a non-negative decimal string such as "12.5" into minor units (1250).

    A leading currency symbol and thousands separators are accepted. More
    fractional digits than the currency allows is an error, not a rounding.
    """
    raw = str(text).strip()
    symbol = currency_symbol(currency)
    if raw.startswith(symbol):
        raw = raw[len(symbol):]
    raw = raw.replace(",", "")
    match = _AMOUNT_RE.match(raw)
    if not match:
        raise ValidationError(f"invalid amount: {text!r}")
    whole, frac = match.group(1), match.group(2) or ""
    decimals = currency_decimals(currency)
    if len(frac) > decimals:
        raise ValidationError(f"too many decimal places for {currency}: {text!r}")
    return int(whole) * 10 ** decimals + int(frac.ljust(decimals, "0") or 0)


def format_amount(minor: int, currency: str = DEFAULT_CURRENCY) -> str:
    """Format minor units as a plain decimal string: 123456 -> "1234.56"."""
    decimals = currency_decimals(currency)
    sign = "-" if minor < 0 else ""
    minor = abs(minor)
    if decimals == 0:
        return f"{sign}{minor}"
    whole, frac = divmod(minor, 10 ** decimals)
    return f"{sign}{whole}.{frac:0{decimals}d}"


def format_money(minor: int, currency: str = DEFAULT_CURRENCY) -> str:
    """Format minor units for display: 123456 -> "$1,234.56", -500 -> "-$5.00"."""
    decimals = currency_decimals(currency)
    sign = "-" if minor < 0 else ""
    minor = abs(minor)
    whole, frac = divmod(minor, 10 ** decimals)
    text = f"{whole:,}"
    if decimals:
        text += f".{frac:0{decimals}d}"
    return f"{sign}{currency_symbol(currency)}{text}"
