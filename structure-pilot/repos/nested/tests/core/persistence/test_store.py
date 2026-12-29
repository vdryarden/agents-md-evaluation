import pytest

from stockroom.core.foundation import StoreError
from stockroom.core.persistence.store import (
    SCHEMA_VERSION,
    empty_store,
    store_currency,
    upgrade_store,
)


def test_empty_store():
    store = empty_store("EUR")
    assert store["schema_version"] == SCHEMA_VERSION
    assert store_currency(store) == "EUR"


def test_upgrade_from_version_1():
    store = upgrade_store({"products": {}, "warehouses": {}, "stock": {"W": {"A1": 3}}, "orders": {"SO-00007": {}}})
    assert store["schema_version"] == SCHEMA_VERSION
    assert store["stock"]["W"]["A1"] == {"on_hand": 3, "reserved": 0}
    assert store["counters"]["order"] == 7
    assert store["events"] == []


def test_rejects_newer_schema():
    with pytest.raises(StoreError):
        upgrade_store({"schema_version": SCHEMA_VERSION + 1})
