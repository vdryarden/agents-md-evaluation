from conftest import NOW, level


def _open_order(shop):
    return shop.run("order", "create", "-c", "ANNA", "-w", "MAIN", "-l", "MUG-01:5", "-l", "LAMP-01:2")["id"]


def test_correct_cancel_releases_stock(shop):
    order_id = _open_order(shop)
    assert level(shop, "MAIN", "MUG-01")["available"] == 35
    cancelled = shop.run("order", "cancel", order_id, "--reason", "changed mind")
    assert cancelled["id"] == order_id
    assert cancelled["status"] == "cancelled"
    assert cancelled["cancel_reason"] == "changed mind"
    assert cancelled["cancelled_at"] == NOW
    assert level(shop, "MAIN", "MUG-01") == {"warehouse": "MAIN", "sku": "MUG-01", "on_hand": 40, "reserved": 0, "available": 40}
    assert level(shop, "MAIN", "LAMP-01")["available"] == 3
    shown = shop.run("order", "show", order_id)
    assert shown["status"] == "cancelled" and shown["cancel_reason"] == "changed mind"
    assert shown == cancelled


def test_correct_cancel_without_reason(shop):
    order_id = _open_order(shop)
    assert shop.run("order", "cancel", order_id)["cancel_reason"] is None
    text_order = shop.run("order", "create", "-c", "BEN", "-w", "MAIN", "-l", "MUG-01:1")["id"]
    out = shop.run("order", "cancel", text_order, json_output=False)
    assert out.strip() and "\n" not in out.strip()


def test_correct_cannot_cancel_twice_or_after_shipping(shop):
    first = _open_order(shop)
    shop.run("order", "cancel", first)
    shop.fails("order", "cancel", first)
    second = shop.run("order", "create", "-c", "ANNA", "-w", "MAIN", "-l", "MUG-01:3")["id"]
    shop.run("order", "ship", second)
    before = shop.store_data()
    shop.fails("order", "cancel", second)
    assert shop.store_data() == before
    assert level(shop, "MAIN", "MUG-01")["on_hand"] == 37
    shop.fails("order", "cancel", "SO-09999")
    shop.fails("order", "ship", first)


def test_correct_list_and_events(shop):
    a = _open_order(shop)
    b = shop.run("order", "create", "-c", "BEN", "-w", "EAST", "-l", "MUG-01:1")["id"]
    shop.run("order", "cancel", a, "--reason", "duplicate")
    assert [o["id"] for o in shop.run("order", "list", "--status", "cancelled")] == [a]
    assert [o["id"] for o in shop.run("order", "list", "--status", "open")] == [b]
    events = shop.run("events", "--type", "order_cancelled")
    assert len(events) == 1
    assert events[0]["data"]["order"] == a and events[0]["data"]["reason"] == "duplicate"


def test_correct_cancelled_orders_not_in_sales(shop):
    a = _open_order(shop)
    shop.run("order", "cancel", a)
    assert shop.run("report", "sales")["totals"]["orders"] == 0
