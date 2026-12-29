"""Small checks for user-supplied values."""

from stockroom.errors import ValidationError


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
