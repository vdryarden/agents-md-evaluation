def test_correct_tier_discount_reduces_tax(shop):
    q = shop.run("order", "quote", "-c", "BEN", "-w", "MAIN", "-l", "MUG-01:4")
    assert q["tier_discount"] == 250
    assert q["lines"][0]["discount"] == 250
    assert q["lines"][0]["tax"] == 344  # 4750 x 7.25% = 344.375
    assert q["tax"] == 344
    assert q["total"] == 5000 - 250 + q["shipping"] + 344


def test_correct_promotion_and_mixed_tax_classes(shop):
    shop.run("customer", "add", "WES", "--name", "Wes", "--region", "WA", "--tier", "gold")
    shop.run("promo", "add", "TEN", "--kind", "fixed", "--value", "10.00")
    q = shop.run("order", "quote", "-c", "WES", "-w", "MAIN",
                 "-l", "LAMP-01:1", "-l", "TEA-01:5", "-l", "BOOK-01:1", "--promo", "TEN")
    # subtotal 3999 + 3000 + 2400 = 9399; tier 940; promo 1000; 1940 split by amount
    assert q["subtotal"] == 9399 and q["discount"] == 1940
    by_sku = {l["sku"]: l for l in q["lines"]}
    assert [by_sku[s]["discount"] for s in ("LAMP-01", "TEA-01", "BOOK-01")] == [826, 619, 495]
    assert by_sku["LAMP-01"]["tax"] == 206  # (3999 - 826) x 6.5% = 206.245
    assert by_sku["TEA-01"]["tax"] == 48    # (3000 - 619) x 2% = 47.62
    assert by_sku["BOOK-01"]["tax"] == 0
    assert q["tax"] == 254
    assert q["total"] == 9399 - 1940 + q["shipping"] + 254


def test_correct_stored_orders_and_no_discount_unchanged(shop):
    order = shop.run("order", "create", "-c", "CARA", "-w", "MAIN", "-l", "MUG-01:2", "-l", "LAMP-01:1")
    quote = order["quote"]
    for line in quote["lines"]:
        assert line["tax"] == round((line["amount"] - line["discount"]) * 0.04 + 1e-9)
    assert quote["tax"] == sum(l["tax"] for l in quote["lines"])
    shop.run("customer", "add", "TOM", "--name", "Tom", "--region", "CA")
    q = shop.run("order", "quote", "-c", "TOM", "-w", "MAIN", "-l", "MUG-01:4")
    assert q["discount"] == 0 and q["tax"] == 363  # 5000 x 7.25% = 362.5
