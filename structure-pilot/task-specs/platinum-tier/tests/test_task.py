def test_correct_platinum_discount_and_free_shipping(shop):
    shop.run("customer", "add", "PIA", "--name", "Pia", "--region", "OR", "--tier", "Platinum")
    q = shop.run("order", "quote", "-c", "PIA", "-w", "MAIN", "-l", "MUG-01:4")
    assert q["subtotal"] == 5000
    assert q["tier_discount"] == 750
    assert q["shipping"] == 0
    assert q["parcel_weight_g"] == 50 + 4 * 350
    assert q["total"] == 5000 - 750 + q["tax"]
    q = shop.run("order", "quote", "-c", "PIA", "-w", "MAIN", "-l", "MUG-01:4", "--carrier", "standard")
    assert q["shipping"] == 0


def test_correct_express_still_charged(shop):
    shop.run("customer", "add", "PIA", "--name", "Pia", "--region", "OR", "--tier", "platinum")
    q = shop.run("order", "quote", "-c", "PIA", "-w", "MAIN", "-l", "MUG-01:1", "--carrier", "express")
    assert q["shipping"] == 1299 + 500
    assert q["tier_discount"] == 188  # 15% of 12.50 = 1.875, rounded half-up


def test_correct_tier_commands(shop):
    shop.run("customer", "add", "PIA", "--name", "Pia", "--region", "NY", "--tier", "platinum")
    shop.run("customer", "tier", "ANNA", "platinum")
    assert [c["code"] for c in shop.run("customer", "list", "--tier", "platinum")] == ["ANNA", "PIA"]
    order = shop.run("order", "create", "-c", "ANNA", "-w", "MAIN", "-l", "LAMP-01:1")
    assert order["quote"]["shipping"] == 0
    assert order["quote"]["tier_discount"] == 600
    text = shop.run("customer", "list", json_output=False)
    assert "platinum" in text


def test_correct_other_tiers_unchanged(shop):
    q = shop.run("order", "quote", "-c", "CARA", "-w", "MAIN", "-l", "MUG-01:4")
    assert q["tier_discount"] == 500 and q["shipping"] == 899 + 300
    shop.fails("customer", "add", "X1", "--name", "X", "--region", "OR", "--tier", "diamond")
