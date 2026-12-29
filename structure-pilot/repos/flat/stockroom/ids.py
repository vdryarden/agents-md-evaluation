"""Identifier rules and sequence numbers."""

import re

from stockroom.errors import ValidationError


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
