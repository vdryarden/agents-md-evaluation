"""Customers who place orders."""

from stockroom.errors import AlreadyExistsError, NotFoundError
from stockroom.ids import normalize_code
from stockroom.regions import normalize_region
from stockroom.tiers import normalize_tier
from stockroom.validation import require_non_empty


def add_customer(store: dict, code: str, name: str, region: str, tier: str | None = None) -> dict:
    code = normalize_code(code, "customer")
    if code in store["customers"]:
        raise AlreadyExistsError("customer", code)
    customer = {
        "code": code,
        "name": require_non_empty(name, "name"),
        "region": normalize_region(region),
        "tier": normalize_tier(tier),
    }
    store["customers"][code] = customer
    return customer


def get_customer(store: dict, code: str) -> dict:
    code = normalize_code(code, "customer")
    try:
        return store["customers"][code]
    except KeyError:
        raise NotFoundError("customer", code) from None


def list_customers(store: dict, tier: str | None = None) -> list[dict]:
    wanted = normalize_tier(tier) if tier else None
    return [c for _, c in sorted(store["customers"].items()) if wanted is None or c["tier"] == wanted]


def set_tier(store: dict, code: str, tier: str) -> dict:
    customer = get_customer(store, code)
    customer["tier"] = normalize_tier(tier)
    return customer
