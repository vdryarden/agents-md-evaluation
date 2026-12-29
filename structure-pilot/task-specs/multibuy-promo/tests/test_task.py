def _quote(shop, customer, *lines, promo):
    args = ["order", "quote", "-c", customer, "-w", "MAIN"]
    for line in lines:
        args += ["-l", line]
    return shop.run(*args, "--promo", promo)


def test_correct_three_for_two(shop):
    shop.run("promo", "add", "MUG32", "--kind", "multibuy", "--sku", "mug-01", "--buy", "3", "--pay", "2")
    q = _quote(shop, "ANNA", "MUG-01:7", "LAMP-01:1", promo="MUG32")
    assert q["promotion"] == "MUG32"
    assert q["subtotal"] == 7 * 1250 + 3999
    assert q["promotion_discount"] == 2 * 1250
    assert q["discount"] == 2500
    assert q["total"] == q["subtotal"] - 2500 + q["shipping"] + q["tax"]
    q = _quote(shop, "ANNA", "MUG-01:3", promo="MUG32")
    assert q["promotion_discount"] == 1250


def test_correct_larger_groups_and_tier(shop):
    shop.run("promo", "add", "SIX4", "--kind", "multibuy", "--sku", "MUG-01", "--buy", "6", "--pay", "4")
    q = _quote(shop, "ANNA", "MUG-01:13", promo="SIX4")
    assert q["promotion_discount"] == 2 * 2 * 1250
    shop.run("promo", "add", "TEA32", "--kind", "multibuy", "--sku", "TEA-01", "--buy", "3", "--pay", "2")
    q = _quote(shop, "CARA", "TEA-01:3", promo="TEA32")
    assert q["tier_discount"] == 180
    assert q["promotion_discount"] == 600
    shop.run("promo", "add", "TEA20", "--kind", "multibuy", "--sku", "TEA-01", "--buy", "20", "--pay", "1")
    q = _quote(shop, "CARA", "TEA-01:20", promo="TEA20")
    assert q["tier_discount"] == 1200
    assert q["promotion_discount"] == 12000 - 1200  # 19 free teas, capped at what the tier discount left


def test_correct_needs_a_full_group(shop):
    shop.run("promo", "add", "MUG32", "--kind", "multibuy", "--sku", "MUG-01", "--buy", "3", "--pay", "2")
    shop.fails("order", "quote", "-c", "ANNA", "-w", "MAIN", "-l", "MUG-01:2", "-l", "TEA-01:5", "--promo", "MUG32")
    shop.fails("order", "create", "-c", "ANNA", "-w", "MAIN", "-l", "TEA-01:3", "--promo", "MUG32")
    assert shop.run("order", "list") == []
    shop.run("promo", "add", "BIG", "--kind", "multibuy", "--sku", "MUG-01", "--buy", "2", "--pay", "1",
             "--min-subtotal", "100", "--expires", "2026-12-31")
    shop.fails("order", "quote", "-c", "ANNA", "-w", "MAIN", "-l", "MUG-01:2", "--promo", "BIG")
    assert _quote(shop, "ANNA", "MUG-01:8", promo="BIG")["promotion_discount"] == 4 * 1250


def test_correct_validation(shop):
    base = ["promo", "add", "BAD", "--kind", "multibuy"]
    shop.fails(*base, "--sku", "MUG-01", "--buy", "2", "--pay", "2")
    shop.fails(*base, "--sku", "MUG-01", "--buy", "3", "--pay", "0")
    shop.fails(*base, "--sku", "NOPE-01", "--buy", "3", "--pay", "2")
    shop.fails(*base, "--sku", "MUG-01", "--pay", "2")
    shop.fails("promo", "add", "PCT", "--kind", "percent")
    shop.fails("promo", "add", "FIX", "--kind", "fixed")
    assert shop.run("promo", "list") == []


def test_correct_listing(shop):
    shop.run("promo", "add", "MUG32", "--kind", "multibuy", "--sku", "MUG-01", "--buy", "3", "--pay", "2")
    shop.run("promo", "add", "TEN", "--kind", "percent", "--value", "10")
    promos = shop.run("promo", "list")
    multibuy = [p for p in promos if p["code"] == "MUG32"][0]
    assert (multibuy["kind"], multibuy["sku"], multibuy["buy"], multibuy["pay"]) == ("multibuy", "MUG-01", 3, 2)
    assert _quote(shop, "ANNA", "MUG-01:2", promo="TEN")["promotion_discount"] == 250
    text = shop.run("promo", "list", json_output=False)
    assert "MUG32" in text and "MUG-01" in text and "TEN" in text
