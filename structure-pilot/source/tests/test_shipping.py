from stockroom.shipping import band_price, parcel_weight, shipping_cost


def test_parcel_weight_includes_packaging():
    assert parcel_weight([{"weight_g": 100, "qty": 3}]) == 350


def test_bands():
    assert band_price("standard", 500) == 499
    assert band_price("standard", 501) == 899
    assert band_price("standard", 99999) == 1999
    assert band_price("pickup", 10**6) == 0


def test_zone_surcharge():
    assert shipping_cost("express", 400, "CA", "CA") == 1299
    assert shipping_cost("express", 400, "CA", "NY") == 1799
