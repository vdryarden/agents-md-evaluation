"""The current time, overridable for reproducible runs.

Set STOCKROOM_NOW to an ISO-8601 timestamp (for example 2026-03-01T09:30:00Z)
to freeze the clock. Tests and demos rely on this.
"""

import os
from datetime import date, datetime, timezone

from stockroom.errors import ValidationError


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
