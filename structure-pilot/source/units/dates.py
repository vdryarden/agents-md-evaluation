"""Date parsing and range checks for reports and promotions."""

from datetime import date, datetime

from stockroom.errors import ValidationError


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
