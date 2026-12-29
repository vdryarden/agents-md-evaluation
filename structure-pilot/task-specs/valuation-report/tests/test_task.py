def test_correct_valuation_json(shop):
    report = shop.run("report", "valuation")
    assert report["rows"] == [
        {"warehouse": "EAST", "sku": "MUG-01", "on_hand": 8, "unit_price": 1250, "value": 10000},
        {"warehouse": "MAIN", "sku": "BOOK-01", "on_hand": 5, "unit_price": 2400, "value": 12000},
        {"warehouse": "MAIN", "sku": "LAMP-01", "on_hand": 3, "unit_price": 3999, "value": 11997},
        {"warehouse": "MAIN", "sku": "MUG-01", "on_hand": 40, "unit_price": 1250, "value": 50000},
        {"warehouse": "MAIN", "sku": "TEA-01", "on_hand": 10, "unit_price": 600, "value": 6000},
    ]
    assert report["by_warehouse"] == {"EAST": 10000, "MAIN": 79997}
    assert report["total"] == 89997


def test_correct_valuation_filters_and_edge_cases(shop):
    shop.run("stock", "adjust", "BOOK-01", "-5", "--warehouse", "MAIN", "--reason", "sold out")
    shop.run("product", "update", "LAMP-01", "--active", "no", "--price", "40")
    shop.run("order", "create", "-c", "ANNA", "-w", "MAIN", "-l", "TEA-01:4")
    report = shop.run("report", "valuation", "--warehouse", "MAIN")
    assert [(r["sku"], r["on_hand"], r["value"]) for r in report["rows"]] == [
        ("LAMP-01", 3, 12000), ("MUG-01", 40, 50000), ("TEA-01", 10, 6000),
    ]
    assert report["by_warehouse"] == {"MAIN": 68000}
    assert report["total"] == 68000
    shop.run("order", "ship", "SO-00001")
    assert shop.run("report", "valuation", "--warehouse", "MAIN")["total"] == 68000 - 4 * 600
    shop.fails("report", "valuation", "--warehouse", "NOPE")


def test_correct_valuation_text(shop):
    text = shop.run("report", "valuation", json_output=False)
    assert "Total: $899.97" in text
    assert "$500.00" in text and "LAMP-01" in text


def test_correct_valuation_empty_store(sr):
    assert sr.run("report", "valuation") == {"rows": [], "by_warehouse": {}, "total": 0}
