from decimal import Decimal

from stockroom.rounding import apply_rate, round_half_up, split_proportionally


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
