"""Promotion codes customers can apply to an order.

Kinds:
  percent  value is a whole percentage taken off the subtotal (after the tier discount)
  fixed    value is an amount in minor units taken off, never more than the subtotal
  multibuy "buy N, pay for M" on one SKU: for every full group of buy units of
           sku, buy - pay units are free (value is unused)
"""

from stockroom.errors import AlreadyExistsError, NotFoundError, ValidationError
from stockroom.ids import normalize_code
from stockroom.products import get_product
from stockroom.validation import require_choice, require_non_negative, require_positive

PROMOTION_KINDS = ("percent", "fixed", "multibuy")


def add_promotion(
    store: dict,
    code: str,
    kind: str,
    value: int | None,
    min_subtotal: int = 0,
    expires: str | None = None,
    sku: str | None = None,
    buy: int | None = None,
    pay: int | None = None,
) -> dict:
    """Add a promotion. expires is an inclusive YYYY-MM-DD date or None.

    multibuy promotions take sku, buy and pay instead of value.
    """
    code = normalize_code(code, "promotion")
    if code in store["promotions"]:
        raise AlreadyExistsError("promotion", code)
    require_choice(kind, PROMOTION_KINDS, "kind")
    extra = {}
    if kind == "multibuy":
        if sku is None or buy is None or pay is None:
            raise ValidationError("a multibuy promotion needs a SKU, buy and pay")
        require_positive(pay, "pay")
        if buy <= pay:
            raise ValidationError(f"buy must be greater than pay, got buy {buy} and pay {pay}")
        extra = {"sku": get_product(store, sku)["sku"], "buy": buy, "pay": pay}
        value = None
    else:
        if value is None:
            raise ValidationError(f"a {kind} promotion needs a value")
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
        **extra,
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
