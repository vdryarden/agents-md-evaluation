"""Shape of the store document and upgrades from older versions.

The store is one JSON document. Version history:
  1  products, warehouses, stock as {warehouse: {sku: on_hand}}, orders
  2  stock levels became {"on_hand": n, "reserved": n}; customers, promotions
  3  events log, counters, settings
"""

from stockroom.currency import DEFAULT_CURRENCY
from stockroom.errors import StoreError


SCHEMA_VERSION = 3


def empty_store(currency: str = DEFAULT_CURRENCY) -> dict:
    """A new, empty store at the current schema version."""
    return {
        "schema_version": SCHEMA_VERSION,
        "settings": {"currency": currency},
        "products": {},
        "warehouses": {},
        "stock": {},
        "customers": {},
        "promotions": {},
        "orders": {},
        "events": [],
        "counters": {},
    }


def _upgrade_1_to_2(store: dict) -> None:
    for levels in store.get("stock", {}).values():
        for sku, on_hand in list(levels.items()):
            if isinstance(on_hand, int):
                levels[sku] = {"on_hand": on_hand, "reserved": 0}
    store.setdefault("customers", {})
    store.setdefault("promotions", {})


def _upgrade_2_to_3(store: dict) -> None:
    store.setdefault("events", [])
    store.setdefault("settings", {"currency": DEFAULT_CURRENCY})
    orders = store.get("orders", {})
    numbers = [int(oid.split("-")[1]) for oid in orders if oid.startswith("SO-")]
    store.setdefault("counters", {"order": max(numbers, default=0)})


_UPGRADES = {1: _upgrade_1_to_2, 2: _upgrade_2_to_3}


def upgrade_store(store: dict) -> dict:
    """Bring a loaded store up to SCHEMA_VERSION in place and return it."""
    version = store.get("schema_version", 1)
    if version > SCHEMA_VERSION:
        raise StoreError(
            f"store schema {version} is newer than this stockroom ({SCHEMA_VERSION})"
        )
    while version < SCHEMA_VERSION:
        _UPGRADES[version](store)
        version += 1
        store["schema_version"] = version
    for key, value in empty_store().items():
        store.setdefault(key, value)
    return store


def store_currency(store: dict) -> str:
    """The currency all amounts in this store are held in."""
    return store.get("settings", {}).get("currency", DEFAULT_CURRENCY)
