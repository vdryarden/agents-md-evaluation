import pytest

from stockroom.errors import ValidationError
from stockroom.money import format_amount, format_money, parse_money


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
