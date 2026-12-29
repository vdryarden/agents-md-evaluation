import pytest

from stockroom.core.foundation import AlreadyExistsError, ValidationError
from stockroom.core.persistence.store import empty_store
from stockroom.domain.catalog.catalog import add_product, list_products, update_product


def test_add_and_list():
    store = empty_store()
    add_product(store, "b-2", "Bee", 100, category="Home & Garden")
    add_product(store, "A-1", "Ay", 50)
    assert [p["sku"] for p in list_products(store)] == ["A-1", "B-2"]
    assert store["products"]["B-2"]["category"] == "home-garden"
    with pytest.raises(AlreadyExistsError):
        add_product(store, "A-1", "Again", 1)


def test_update():
    store = empty_store()
    add_product(store, "A-1", "Ay", 50)
    update_product(store, "A-1", price=75, active=False)
    assert store["products"]["A-1"]["price"] == 75
    assert list_products(store) == []
    with pytest.raises(ValidationError):
        update_product(store, "A-1", barcode="123")
    with pytest.raises(ValidationError):
        update_product(store, "A-1", tax_class="luxury")
