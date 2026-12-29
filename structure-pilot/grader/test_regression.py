"""Existing behaviour that every task must leave intact.

Avoids the behaviours the bug-fix tasks change (tax on discounted orders,
low stock with reservations, CSV fields with commas or quotes).
"""

import json

from conftest import level


def test_regression_init_refuses_to_overwrite(sr):
    sr.fails("init")
    assert sr.run("product", "list") == []


def test_regression_product_add_and_show(shop):
    product = shop.run("product", "show", "mug-01")
    assert product["sku"] == "MUG-01"
    assert product["price"] == 1250
    assert product["category"] == "kitchen"
    assert product["tax_class"] == "standard"
    assert [p["sku"] for p in shop.run("product", "list")] == ["BOOK-01", "LAMP-01", "MUG-01", "TEA-01"]
    assert [p["sku"] for p in shop.run("product", "list", "--category", "food")] == ["TEA-01"]


def test_regression_product_validation(shop):
    shop.fails("product", "add", "MUG-01", "--name", "Dup", "--price", "1")
    shop.fails("product", "add", "X", "--name", "Bad sku", "--price", "1")
    shop.fails("product", "add", "CUP-01", "--name", "Cup", "--price", "1.234")
    assert shop.run("product", "add", "CUP-01", "--name", "Cup", "--price", "$1,234.5")["price"] == 123450
    shop.fails("product", "show", "NOPE-1")


def test_regression_product_update_and_deactivate(shop):
    shop.run("product", "update", "LAMP-01", "--price", "45", "--active", "no")
    assert "LAMP-01" not in [p["sku"] for p in shop.run("product", "list")]
    assert shop.run("product", "show", "LAMP-01")["price"] == 4500
    shop.fails("order", "quote", "-c", "ANNA", "-w", "MAIN", "-l", "LAMP-01:1")


def test_regression_stock_moves(shop):
    shop.run("stock", "adjust", "MUG-01", "-3", "--warehouse", "MAIN", "--reason", "broken")
    assert level(shop, "MAIN", "MUG-01")["on_hand"] == 37
    moved = shop.run("stock", "transfer", "MUG-01", "7", "--from", "MAIN", "--to", "EAST")
    assert moved["source"]["on_hand"] == 30 and moved["destination"]["on_hand"] == 15
    shop.fails("stock", "transfer", "LAMP-01", "4", "--from", "MAIN", "--to", "EAST")
    shop.fails("stock", "adjust", "MUG-01", "0", "--warehouse", "MAIN", "--reason", "noop")
    shop.fails("stock", "receive", "MUG-01", "5", "--warehouse", "NOWHERE")


def test_regression_quote_untaxed_customer(shop):
    q = shop.run("order", "quote", "-c", "ANNA", "-w", "MAIN", "-l", "MUG-01:2", "-l", "BOOK-01:1")
    assert q["subtotal"] == 4900
    assert q["discount"] == 0
    assert q["tax"] == 0
    assert q["parcel_weight_g"] == 50 + 700 + 600
    assert q["shipping"] == 899 + 300  # 2 kg band, leaves CA for OR
    assert q["total"] == 4900 + 1199
    assert [l["sku"] for l in q["lines"]] == ["MUG-01", "BOOK-01"]


def test_regression_quote_carriers_and_merged_lines(shop):
    q = shop.run("order", "quote", "-c", "BEN", "-w", "MAIN", "-l", "TEA-01:1", "-l", "TEA-01:1", "--carrier", "express")
    assert len(q["lines"]) == 1 and q["lines"][0]["qty"] == 2
    assert q["shipping"] == 1299  # same region, no surcharge
    q = shop.run("order", "quote", "-c", "BEN", "-w", "MAIN", "-l", "TEA-01:1", "--carrier", "pickup")
    assert q["shipping"] == 0


def test_regression_tier_discount(shop):
    q = shop.run("order", "quote", "-c", "CARA", "-w", "MAIN", "-l", "MUG-01:4")
    assert q["subtotal"] == 5000
    assert q["tier_discount"] == 500
    assert sum(l["discount"] for l in q["lines"]) == 500


def test_regression_tax_without_discounts(shop):
    shop.run("customer", "add", "DAN", "--name", "Dan", "--region", "TX")
    q = shop.run("order", "quote", "-c", "DAN", "-w", "MAIN", "-l", "MUG-01:3", "-l", "TEA-01:1")
    assert q["tax"] == 234  # 3750 x 6.25% = 234.375; tea is reduced (0%)
    assert q["total"] == 3750 + 600 + q["shipping"] + 234


def test_regression_promotions(shop):
    shop.run("promo", "add", "TENOFF", "--kind", "percent", "--value", "10")
    shop.run("promo", "add", "FIVE", "--kind", "fixed", "--value", "5.00", "--min-subtotal", "30")
    shop.run("promo", "add", "OLD", "--kind", "fixed", "--value", "1", "--expires", "2026-02-28")
    q = shop.run("order", "quote", "-c", "ANNA", "-w", "MAIN", "-l", "MUG-01:2", "--promo", "TENOFF")
    assert q["promotion"] == "TENOFF" and q["promotion_discount"] == 250
    q = shop.run("order", "quote", "-c", "ANNA", "-w", "MAIN", "-l", "MUG-01:3", "--promo", "five")
    assert q["promotion_discount"] == 500
    shop.fails("order", "quote", "-c", "ANNA", "-w", "MAIN", "-l", "MUG-01:2", "--promo", "FIVE")
    shop.fails("order", "quote", "-c", "ANNA", "-w", "MAIN", "-l", "MUG-01:2", "--promo", "OLD")
    shop.fails("promo", "add", "BIG", "--kind", "percent", "--value", "120")
    shop.run("promo", "deactivate", "TENOFF")
    assert [p["code"] for p in shop.run("promo", "list")] == ["FIVE", "OLD"]


def test_regression_order_reserves_and_ships(shop):
    order = shop.run("order", "create", "-c", "ANNA", "-w", "MAIN", "-l", "MUG-01:5", "--reference", "PO-7")
    assert order["id"] == "SO-00001" and order["status"] == "open"
    assert level(shop, "MAIN", "MUG-01") == {"warehouse": "MAIN", "sku": "MUG-01", "on_hand": 40, "reserved": 5, "available": 35}
    shipped = shop.run("order", "ship", "SO-00001", "--tracking", "1Z1")
    assert shipped["status"] == "shipped" and shipped["tracking"] == "1Z1"
    assert level(shop, "MAIN", "MUG-01")["on_hand"] == 35
    assert level(shop, "MAIN", "MUG-01")["reserved"] == 0
    shop.fails("order", "ship", "SO-00001")
    second = shop.run("order", "create", "-c", "BEN", "-w", "EAST", "-l", "MUG-01:1")
    assert second["id"] == "SO-00002"
    assert [o["id"] for o in shop.run("order", "list", "--status", "open")] == ["SO-00002"]
    assert [o["id"] for o in shop.run("order", "list", "--customer", "ANNA")] == ["SO-00001"]


def test_regression_order_needs_stock(shop):
    shop.fails("order", "create", "-c", "ANNA", "-w", "MAIN", "-l", "MUG-01:2", "-l", "LAMP-01:4")
    assert level(shop, "MAIN", "MUG-01")["reserved"] == 0
    assert shop.run("order", "list") == []
    shop.run("order", "create", "-c", "ANNA", "-w", "MAIN", "-l", "LAMP-01:2")
    shop.fails("order", "create", "-c", "ANNA", "-w", "MAIN", "-l", "LAMP-01:2")
    shop.fails("stock", "adjust", "LAMP-01", "-2", "--warehouse", "MAIN", "--reason", "lost")


def test_regression_sales_report(shop):
    shop.run("order", "create", "-c", "ANNA", "-w", "MAIN", "-l", "MUG-01:2", "-l", "BOOK-01:1")
    shop.run("order", "create", "-c", "CARA", "-w", "MAIN", "-l", "MUG-01:4")
    shop.run("order", "create", "-c", "ANNA", "-w", "MAIN", "-l", "TEA-01:1")
    shop.run("order", "ship", "SO-00001", now="2026-03-03T09:00:00Z")
    shop.run("order", "ship", "SO-00002", now="2026-03-05T09:00:00Z")
    report = shop.run("report", "sales")
    assert report["totals"] == {"orders": 2, "units": 7, "revenue": 4900 + 4500}
    assert [(r["key"], r["units"], r["revenue"]) for r in report["rows"]] == [("MUG-01", 6, 2500 + 4500), ("BOOK-01", 1, 2400)]
    by_customer = shop.run("report", "sales", "--by", "customer", "--to", "2026-03-04")
    assert [(r["key"], r["orders"]) for r in by_customer["rows"]] == [("ANNA", 1)]
    by_category = shop.run("report", "sales", "--by", "category", "--from", "2026-03-05", "--to", "2026-03-05")
    assert [r["key"] for r in by_category["rows"]] == ["kitchen"]
    shop.fails("report", "sales", "--from", "2026-03-05", "--to", "2026-03-01")


def test_regression_low_stock_without_orders(shop):
    rows = shop.run("report", "low-stock")
    assert [(r["warehouse"], r["sku"], r["on_hand"]) for r in rows] == [("MAIN", "BOOK-01", 5), ("MAIN", "LAMP-01", 3)]
    rows = shop.run("report", "low-stock", "--threshold", "8", "--warehouse", "EAST")
    assert [(r["warehouse"], r["sku"], r["available"]) for r in rows] == [("EAST", "MUG-01", 8)]
    text = shop.run("report", "low-stock", "--threshold", "0", json_output=False)
    assert "Nothing is low on stock." in text


def test_regression_csv_import_export_simple(shop, tmp_path):
    csv_file = tmp_path / "in.csv"
    csv_file.write_text(
        "sku,name,price,weight_g,category,tax_class\n"
        "PEN-01,Ballpoint pen,1.20,10,Office,\n"
        "MUG-01,Duplicate,1.00,1,x,standard\n"
        "PAD-01,Notepad,3,,office,zero\n"
    )
    result = shop.run("product", "import", csv_file)
    assert result["added"] == ["PEN-01", "PAD-01"]
    assert [e["line"] for e in result["errors"]] == [3]
    assert shop.run("product", "show", "PAD-01")["price"] == 300
    exported = shop.run("product", "export")["csv"].splitlines()
    assert exported[0] == "sku,name,price,weight_g,category,tax_class"
    assert "PEN-01,Ballpoint pen,1.20,10,office,standard" in exported
    shop.run("product", "import", csv_file, "--update")
    assert shop.run("product", "show", "MUG-01")["name"] == "Duplicate"


def test_regression_events_log(shop):
    shop.run("order", "create", "-c", "ANNA", "-w", "MAIN", "-l", "MUG-01:1")
    shop.run("order", "ship", "SO-00001")
    types = [e["type"] for e in shop.run("events")]
    assert types.count("stock_received") == 5
    assert types[-2:] == ["order_created", "order_shipped"]
    shipped = shop.run("events", "--type", "order_shipped")[0]
    assert shipped["data"]["lines"] == [{"sku": "MUG-01", "qty": 1}]
    assert len(shop.run("events", "--limit", "2")) == 2


def test_regression_text_output(shop):
    text = shop.run("order", "quote", "-c", "CARA", "-w", "MAIN", "-l", "MUG-01:1", json_output=False)
    assert "Subtotal:" in text and "Tier discount:" in text and "Total:" in text
    assert "$12.50" in text
    assert "MUG-01" in shop.run("stock", "show", json_output=False)


def test_regression_upgrades_old_store(sr):
    sr.store.write_text(json.dumps({
        "schema_version": 1,
        "products": {"OLD-1": {"sku": "OLD-1", "name": "Old", "price": 100, "weight_g": 0,
                               "category": "general", "tax_class": "standard", "active": True}},
        "warehouses": {"W1": {"code": "W1", "name": "W", "region": "OR"}},
        "stock": {"W1": {"OLD-1": 4}},
        "orders": {},
    }))
    assert sr.run("stock", "show", "OLD-1")[0]["available"] == 4
    sr.run("stock", "receive", "OLD-1", "1", "--warehouse", "W1")
    assert sr.store_data()["schema_version"] == 3
