"""Promotion codes customers can apply to an order.

Kinds:
  percent  value is a whole percentage taken off the subtotal (after the tier discount)
  fixed    value is an amount in minor units taken off, never more than the subtotal
"""

from stockroom.errors import AlreadyExistsError, NotFoundError, ValidationError
from stockroom.ids import normalize_code
from stockroom.validation import require_choice, require_non_negative, require_positive


PROMOTION_KINDS = ("percent", "fixed")


def add_promotion(
    store: dict,
    code: str,
    kind: str,
    value: int,
    min_subtotal: int = 0,
    expires: str | None = None,
) -> dict:
    """Add a promotion. expires is an inclusive YYYY-MM-DD date or None."""
    code = normalize_code(code, "promotion")
    if code in store["promotions"]:
        raise AlreadyExistsError("promotion", code)
    require_choice(kind, PROMOTION_KINDS, "kind")
    require_positive(value, "value")
    if kind == "percent" and value > 100:
        raise ValidationError("a percent promotion cannot exceed 100")
    require_non_negative(min_subtotal, "min_subtotal")
    promotion = {
        "code": code,
        "kind": kind,
        "value": value,
        "min_subtotal": min_subtotal,
        "expires": expires,
        "active": True,
    }
    store["promotions"][code] = promotion
    return promotion


def get_promotion(store: dict, code: str) -> dict:
    code = normalize_code(code, "promotion")
    try:
        return store["promotions"][code]
    except KeyError:
        raise NotFoundError("promotion", code) from None


def list_promotions(store: dict, include_inactive: bool = False) -> list[dict]:
    return [
        p for _, p in sorted(store["promotions"].items()) if include_inactive or p.get("active", True)
    ]


def deactivate_promotion(store: dict, code: str) -> dict:
    promotion = get_promotion(store, code)
    promotion["active"] = False
    return promotion
