import pytest

from stockroom.errors import InsufficientStockError
from stockroom.reservations import consume, release, reserve
from stockroom.stock_levels import get_level, set_level
from stockroom.store_schema import empty_store
from stockroom.warehouses import add_warehouse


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
