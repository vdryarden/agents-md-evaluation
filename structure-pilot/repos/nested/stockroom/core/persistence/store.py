"""The store document: its schema, upgrades, file I/O and the event log."""

import json
import os
from pathlib import Path

from stockroom.core.foundation import DEFAULT_CURRENCY, StoreError, next_sequence, now_iso


# ----------------------------------------------------------------------------
# Shape of the store document and upgrades from older versions.
#
# The store is one JSON document. Version history:
#   1  products, warehouses, stock as {warehouse: {sku: on_hand}}, orders
#   2  stock levels became {"on_hand": n, "reserved": n}; customers, promotions
#   3  events log, counters, settings
# ----------------------------------------------------------------------------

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


# ----------------------------------------------------------------------------
# Reading and writing the store file.
# ----------------------------------------------------------------------------

STORE_ENV = "STOCKROOM_STORE"
DEFAULT_STORE_PATH = "stockroom.json"


def resolve_store_path(path: str | None) -> Path:
    """The --store option, else $STOCKROOM_STORE, else ./stockroom.json."""
    return Path(path or os.environ.get(STORE_ENV) or DEFAULT_STORE_PATH)


def load_store(path: Path) -> dict:
    """Load and upgrade the store at path."""
    if not path.exists():
        raise StoreError(f"no store at {path}; run `stockroom init` first")
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except json.JSONDecodeError as exc:
        raise StoreError(f"store {path} is not valid JSON: {exc}") from None
    if not isinstance(data, dict):
        raise StoreError(f"store {path} does not hold a JSON object")
    return upgrade_store(data)


def save_store(path: Path, store: dict) -> None:
    """Write the store atomically: a temp file next to it, then rename."""
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(path.name + ".tmp")
    tmp.write_text(json.dumps(store, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    os.replace(tmp, path)


# ----------------------------------------------------------------------------
# Append-only log of everything that changed the store.
# ----------------------------------------------------------------------------

STOCK_RECEIVED = "stock_received"
STOCK_ADJUSTED = "stock_adjusted"
STOCK_TRANSFERRED = "stock_transferred"
ORDER_CREATED = "order_created"
ORDER_SHIPPED = "order_shipped"
PRODUCT_ADDED = "product_added"
PRODUCT_UPDATED = "product_updated"


def record_event(store: dict, event_type: str, **data) -> dict:
    """Append an event and return it. data must be JSON-serialisable."""
    event = {
        "seq": next_sequence(store, "event"),
        "at": now_iso(),
        "type": event_type,
        "data": data,
    }
    store.setdefault("events", []).append(event)
    return event


def list_events(store: dict, event_type: str | None = None, limit: int | None = None) -> list[dict]:
    """Events oldest first, optionally of one type, optionally only the last limit."""
    events = [e for e in store.get("events", []) if event_type is None or e["type"] == event_type]
    if limit is not None:
        events = events[-limit:] if limit > 0 else []
    return events
