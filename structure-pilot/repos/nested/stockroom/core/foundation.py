"""Foundation: errors, money, rounding, time, dates, identifiers and input validation."""

import os
import re
from datetime import date, datetime, timezone
from decimal import Decimal, ROUND_HALF_UP


# ----------------------------------------------------------------------------
# Exception types raised by stockroom operations.
#
# Every error the CLI should report to the user derives from StockroomError. The
# CLI prints the message to stderr and exits with the error's exit code.
# ----------------------------------------------------------------------------

class StockroomError(Exception):
    """Base class for errors that are reported to the user."""

    exit_code = 2


class NotFoundError(StockroomError):
    """A record (product, warehouse, order, ...) does not exist."""

    def __init__(self, kind: str, key: str) -> None:
        super().__init__(f"{kind} not found: {key}")
        self.kind = kind
        self.key = key


class AlreadyExistsError(StockroomError):
    """A record with the same key already exists."""

    def __init__(self, kind: str, key: str) -> None:
        super().__init__(f"{kind} already exists: {key}")
        self.kind = kind
        self.key = key


class ValidationError(StockroomError):
    """User input is malformed or out of range."""


class InsufficientStockError(StockroomError):
    """A warehouse does not have enough available units of a SKU."""

    def __init__(self, sku: str, warehouse: str, requested: int, available: int) -> None:
        super().__init__(
            f"insufficient stock for {sku} in {warehouse}: "
            f"requested {requested}, available {available}"
        )
        self.sku = sku
        self.warehouse = warehouse
        self.requested = requested
        self.available = available


class InvalidTransitionError(StockroomError):
    """An order cannot move from its current status to the requested one."""

    def __init__(self, order_id: str, current: str, target: str) -> None:
        super().__init__(f"order {order_id} cannot go from {current} to {target}")
        self.order_id = order_id
        self.current = current
        self.target = target


class StoreError(StockroomError):
    """The store file is missing, unreadable or from an unknown schema."""


# ----------------------------------------------------------------------------
# Currencies the store can be configured with.
#
# Amounts are always kept as integers in the currency's minor unit (cents for
# USD). A currency only changes how amounts are parsed and displayed.
# ----------------------------------------------------------------------------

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


# ----------------------------------------------------------------------------
# Parsing and formatting of money amounts held in minor units.
# ----------------------------------------------------------------------------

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


# ----------------------------------------------------------------------------
# Rounding helpers for money arithmetic.
#
# All rates are Decimals and all amounts are integers in minor units. Rounding is
# always half-up (0.5 cent rounds away from zero), the usual rule for invoices.
# ----------------------------------------------------------------------------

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


# ----------------------------------------------------------------------------
# The current time, overridable for reproducible runs.
#
# Set STOCKROOM_NOW to an ISO-8601 timestamp (for example 2026-03-01T09:30:00Z)
# to freeze the clock. Tests and demos rely on this.
# ----------------------------------------------------------------------------

NOW_ENV = "STOCKROOM_NOW"


def now() -> datetime:
    """Current time as an aware UTC datetime."""
    frozen = os.environ.get(NOW_ENV)
    if frozen:
        try:
            value = datetime.fromisoformat(frozen.replace("Z", "+00:00"))
        except ValueError:
            raise ValidationError(f"{NOW_ENV} is not an ISO timestamp: {frozen!r}") from None
        if value.tzinfo is None:
            value = value.replace(tzinfo=timezone.utc)
        return value.astimezone(timezone.utc)
    return datetime.now(timezone.utc)


def now_iso() -> str:
    """Current time as an ISO string with a Z suffix, to the second."""
    return now().replace(microsecond=0).isoformat().replace("+00:00", "Z")


def today() -> date:
    """Current UTC date."""
    return now().date()


# ----------------------------------------------------------------------------
# Date parsing and range checks for reports and promotions.
# ----------------------------------------------------------------------------

def parse_date(text: str, field: str = "date") -> date:
    """Parse YYYY-MM-DD."""
    try:
        return date.fromisoformat(str(text).strip())
    except ValueError:
        raise ValidationError(f"{field} must be YYYY-MM-DD, got {text!r}") from None


def date_of(timestamp: str) -> date:
    """The calendar date (UTC) of an ISO timestamp written by the clock."""
    return datetime.fromisoformat(timestamp.replace("Z", "+00:00")).date()


def in_range(day: date, start: date | None, end: date | None) -> bool:
    """True if day is within [start, end]; either bound may be None (open)."""
    if start is not None and day < start:
        return False
    if end is not None and day > end:
        return False
    return True


def check_range(start: date | None, end: date | None) -> None:
    """Reject a range whose start is after its end."""
    if start is not None and end is not None and start > end:
        raise ValidationError(f"start date {start} is after end date {end}")


# ----------------------------------------------------------------------------
# Identifier rules and sequence numbers.
# ----------------------------------------------------------------------------

_SKU_RE = re.compile(r"^[A-Z0-9][A-Z0-9-]{1,31}$")
_CODE_RE = re.compile(r"^[A-Z0-9][A-Z0-9_-]{0,15}$")


def normalize_sku(text: str) -> str:
    """Upper-case and validate a SKU: 2-32 chars of A-Z, 0-9 and '-'."""
    sku = str(text).strip().upper()
    if not _SKU_RE.match(sku):
        raise ValidationError(f"invalid SKU: {text!r}")
    return sku


def normalize_code(text: str, kind: str) -> str:
    """Upper-case and validate a short code (warehouse, customer, promotion)."""
    code = str(text).strip().upper()
    if not _CODE_RE.match(code):
        raise ValidationError(f"invalid {kind} code: {text!r}")
    return code


def next_sequence(store: dict, name: str) -> int:
    """Increment and return the store's counter called name (first value is 1)."""
    counters = store.setdefault("counters", {})
    counters[name] = counters.get(name, 0) + 1
    return counters[name]


def format_order_id(number: int) -> str:
    """Order ids look like SO-00042."""
    return f"SO-{number:05d}"


# ----------------------------------------------------------------------------
# Small checks for user-supplied values.
# ----------------------------------------------------------------------------

def parse_int(text, field: str) -> int:
    """Parse an integer, with an error that names the field."""
    try:
        return int(str(text).strip())
    except ValueError:
        raise ValidationError(f"{field} must be a whole number, got {text!r}") from None


def require_positive(value: int, field: str) -> int:
    if value <= 0:
        raise ValidationError(f"{field} must be greater than 0, got {value}")
    return value


def require_non_negative(value: int, field: str) -> int:
    if value < 0:
        raise ValidationError(f"{field} must not be negative, got {value}")
    return value


def require_non_empty(text: str, field: str) -> str:
    value = str(text).strip()
    if not value:
        raise ValidationError(f"{field} must not be empty")
    return value


def require_choice(value: str, choices, field: str) -> str:
    if value not in choices:
        allowed = ", ".join(sorted(choices))
        raise ValidationError(f"{field} must be one of {allowed}, got {value!r}")
    return value


# ----------------------------------------------------------------------------
# Regions that warehouses and customers are located in.
# ----------------------------------------------------------------------------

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
