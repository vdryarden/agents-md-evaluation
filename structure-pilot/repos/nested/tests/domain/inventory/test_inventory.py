"""Tests for stockroom.domain.inventory.inventory."""

import pytest

from stockroom.core.foundation import InsufficientStockError
from stockroom.core.persistence.store import empty_store
from stockroom.domain.catalog.catalog import add_product
from stockroom.domain.inventory.inventory import (
    add_warehouse,
    adjust_stock,
    consume,
    get_level,
    receive_stock,
    release,
    reserve,
    set_level,
    transfer_stock,
)


@pytest.fixture
def store():
    store = empty_store()
    add_warehouse(store, "A", "Alpha", "CA")
    add_warehouse(store, "B", "Beta", "NY")
    add_product(store, "SKU-1", "Thing", 100)
    return store


def test_receive_and_adjust(store):
    receive_stock(store, "A", "SKU-1", 10)
    adjust_stock(store, "A", "SKU-1", -4, "damaged")
    assert get_level(store, "A", "SKU-1") == {"on_hand": 6, "reserved": 0}
    assert [e["type"] for e in store["events"]][-2:] == ["stock_received", "stock_adjusted"]


def test_transfer_uses_available_units(store):
    receive_stock(store, "A", "SKU-1", 10)
    store["stock"]["A"]["SKU-1"]["reserved"] = 7
    with pytest.raises(InsufficientStockError):
        transfer_stock(store, "SKU-1", 4, "A", "B")
    transfer_stock(store, "SKU-1", 3, "A", "B")
    assert get_level(store, "B", "SKU-1")["on_hand"] == 3


@pytest.fixture
def stocked():
    stocked = empty_store()
    add_warehouse(stocked, "A", "Alpha", "CA")
    set_level(stocked, "A", "X-1", 5, 0)
    set_level(stocked, "A", "Y-1", 1, 0)
    return stocked


def test_reserve_is_all_or_nothing(stocked):
    with pytest.raises(InsufficientStockError):
        reserve(stocked, "A", [{"sku": "X-1", "qty": 2}, {"sku": "Y-1", "qty": 2}])
    assert get_level(stocked, "A", "X-1")["reserved"] == 0


def test_reserve_release_consume(stocked):
    lines = [{"sku": "X-1", "qty": 2}]
    reserve(stocked, "A", lines)
    assert get_level(stocked, "A", "X-1") == {"on_hand": 5, "reserved": 2}
    release(stocked, "A", lines)
    assert get_level(stocked, "A", "X-1") == {"on_hand": 5, "reserved": 0}
    reserve(stocked, "A", lines)
    consume(stocked, "A", lines)
    assert get_level(stocked, "A", "X-1") == {"on_hand": 3, "reserved": 0}
