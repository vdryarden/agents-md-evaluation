"""Tests for stockroom.core.foundation."""

from decimal import Decimal

import pytest

from stockroom.core.foundation import (
    ValidationError,
    apply_rate,
    format_amount,
    format_money,
    format_order_id,
    next_sequence,
    normalize_code,
    normalize_sku,
    parse_money,
    round_half_up,
    split_proportionally,
)


def test_parse_money():
    assert parse_money("12.5") == 1250
    assert parse_money("$1,234.56") == 123456
    assert parse_money("7") == 700
    assert parse_money("500", "JPY") == 500


def test_parse_money_rejects_bad_input():
    for text in ("", "abc", "-1", "1.234", "1.5.0"):
        with pytest.raises(ValidationError):
            parse_money(text)
    with pytest.raises(ValidationError):
        parse_money("1.5", "JPY")


def test_format_money():
    assert format_money(123456) == "$1,234.56"
    assert format_money(-500) == "-$5.00"
    assert format_money(5, "EUR") == "€0.05"
    assert format_money(1500, "JPY") == "¥1,500"
    assert format_amount(1250) == "12.50"
    assert format_amount(-7) == "-0.07"


def test_round_half_up():
    assert round_half_up(Decimal("2.5")) == 3
    assert round_half_up(Decimal("-2.5")) == -3
    assert round_half_up(Decimal("2.49")) == 2


def test_apply_rate():
    assert apply_rate(1000, Decimal("0.0725")) == 73  # 72.5 rounds up
    assert apply_rate(999, Decimal("0")) == 0


def test_split_proportionally_adds_up():
    assert split_proportionally(100, [1, 1, 1]) == [34, 33, 33]
    assert split_proportionally(10, [5000, 1200]) == [8, 2]
    assert split_proportionally(7, [0, 0]) == [7, 0]
    assert split_proportionally(5, []) == []
    parts = split_proportionally(999, [3, 7, 11, 13])
    assert sum(parts) == 999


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
