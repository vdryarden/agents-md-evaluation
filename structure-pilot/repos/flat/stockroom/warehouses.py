"""Warehouses that hold stock."""

from stockroom.errors import AlreadyExistsError, NotFoundError
from stockroom.ids import normalize_code
from stockroom.regions import normalize_region
from stockroom.validation import require_non_empty


def add_warehouse(store: dict, code: str, name: str, region: str) -> dict:
    code = normalize_code(code, "warehouse")
    if code in store["warehouses"]:
        raise AlreadyExistsError("warehouse", code)
    warehouse = {
        "code": code,
        "name": require_non_empty(name, "name"),
        "region": normalize_region(region),
    }
    store["warehouses"][code] = warehouse
    store["stock"].setdefault(code, {})
    return warehouse


def get_warehouse(store: dict, code: str) -> dict:
    code = normalize_code(code, "warehouse")
    try:
        return store["warehouses"][code]
    except KeyError:
        raise NotFoundError("warehouse", code) from None


def list_warehouses(store: dict) -> list[dict]:
    return [w for _, w in sorted(store["warehouses"].items())]
