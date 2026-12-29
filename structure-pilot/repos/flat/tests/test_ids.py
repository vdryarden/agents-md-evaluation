import pytest

from stockroom.errors import ValidationError
from stockroom.ids import format_order_id, next_sequence, normalize_code, normalize_sku


def test_normalize_sku():
    assert normalize_sku(" mug-01 ") == "MUG-01"
    for bad in ("X", "-AB", "A B", "A" * 33):
        with pytest.raises(ValidationError):
            normalize_sku(bad)


def test_normalize_code():
    assert normalize_code("main", "warehouse") == "MAIN"
    with pytest.raises(ValidationError, match="warehouse"):
        normalize_code("no spaces", "warehouse")


def test_sequences():
    store = {}
    assert [next_sequence(store, "order") for _ in range(3)] == [1, 2, 3]
    assert next_sequence(store, "event") == 1
    assert format_order_id(42) == "SO-00042"
