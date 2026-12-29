from datetime import date

import pytest

from stockroom.customers import add_customer
from stockroom.order_lines import build_lines
from stockroom.pricing import price_lines
from stockroom.products import add_product
from stockroom.promotions import add_promotion
from stockroom.store_schema import empty_store
from stockroom.warehouses import add_warehouse


@pytest.fixture
def store():
    store = empty_store()
    add_warehouse(store, "W", "Main", "OR")
    add_product(store, "A-1", "Ay", 1000, weight_g=100)
    add_product(store, "B-1", "Bee", 250, weight_g=100, tax_class="zero")
    add_customer(store, "C", "Cee", "OR", tier="gold")
    add_customer(store, "T", "Tee", "TX")
    return store


def test_tier_and_promotion_discounts(store):
    add_promotion(store, "P", "fixed", 300)
    lines = build_lines(store, ["A-1:2", "B-1:4"])
    quote = price_lines(store, "C", "W", lines, "P", None, date(2026, 1, 1))
    assert quote.subtotal == 3000
    assert quote.tier_discount == 300
    assert quote.promotion_discount == 300
    assert [l["discount"] for l in quote.lines] == [400, 200]
    assert quote.shipping == 899
    assert quote.total == 3000 - 600 + 899


def test_tax_by_region(store):
    lines = build_lines(store, ["A-1:1", "B-1:1"])
    quote = price_lines(store, "T", "W", lines, None, None, date(2026, 1, 1))
    assert [l["tax"] for l in quote.lines] == [63, 0]  # 1000 x 6.25%, zero-rated
