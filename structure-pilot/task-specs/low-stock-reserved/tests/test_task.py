def test_correct_reserved_stock_counts_as_gone(shop):
    shop.run("order", "create", "-c", "ANNA", "-w", "MAIN", "-l", "MUG-01:38")
    rows = shop.run("report", "low-stock")
    mug = [r for r in rows if r["sku"] == "MUG-01"]
    assert mug == [{"warehouse": "MAIN", "sku": "MUG-01", "name": "Coffee mug", "on_hand": 40, "reserved": 38, "available": 2}]
    assert [(r["warehouse"], r["sku"]) for r in rows] == [("MAIN", "BOOK-01"), ("MAIN", "LAMP-01"), ("MAIN", "MUG-01")]


def test_correct_threshold_uses_available(shop):
    shop.run("order", "create", "-c", "ANNA", "-w", "MAIN", "-l", "TEA-01:3")
    assert [r["sku"] for r in shop.run("report", "low-stock", "--threshold", "7", "--warehouse", "MAIN")] == [
        "BOOK-01", "LAMP-01", "TEA-01"]
    assert [r["sku"] for r in shop.run("report", "low-stock", "--threshold", "6", "--warehouse", "MAIN")] == [
        "BOOK-01", "LAMP-01"]
    shop.run("order", "create", "-c", "ANNA", "-w", "EAST", "-l", "MUG-01:6")
    assert [(r["warehouse"], r["available"]) for r in shop.run("report", "low-stock", "--warehouse", "EAST")] == [("EAST", 2)]
    shop.run("product", "update", "MUG-01", "--active", "no")
    assert shop.run("report", "low-stock", "--warehouse", "EAST") == []


def test_correct_text_report(shop):
    shop.run("order", "create", "-c", "ANNA", "-w", "MAIN", "-l", "MUG-01:36")
    text = shop.run("report", "low-stock", "--threshold", "4", json_output=False)
    assert "MUG-01" in text and "LAMP-01" in text and "BOOK-01" not in text
