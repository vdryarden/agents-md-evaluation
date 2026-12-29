import pytest

from stockroom.errors import InsufficientStockError
from stockroom.products import add_product
from stockroom.stock_levels import get_level
from stockroom.stock_moves import adjust_stock, receive_stock, transfer_stock
from stockroom.store_schema import empty_store
from stockroom.warehouses import add_warehouse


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
