from conftest import NOW


def _strip(entries):
    return [(e["type"], e["warehouse"], e["change"], e["on_hand"]) for e in entries]


def test_correct_history_of_all_change_kinds(shop):
    shop.run("stock", "adjust", "MUG-01", "-2", "--warehouse", "MAIN", "--reason", "chipped")
    shop.run("stock", "transfer", "MUG-01", "10", "--from", "MAIN", "--to", "EAST")
    order = shop.run("order", "create", "-c", "ANNA", "-w", "EAST", "-l", "MUG-01:3", "-l", "MUG-01:1")
    shop.run("order", "create", "-c", "BEN", "-w", "MAIN", "-l", "MUG-01:5")  # reserved only
    shop.run("order", "ship", order["id"], now="2026-03-04T08:00:00Z")
    history = shop.run("stock", "history", "mug-01")
    assert _strip(history) == [
        ("stock_received", "MAIN", 40, 40),
        ("stock_received", "EAST", 8, 8),
        ("stock_adjusted", "MAIN", -2, 38),
        ("stock_transferred", "MAIN", -10, 28),
        ("stock_transferred", "EAST", 10, 18),
        ("order_shipped", "EAST", -4, 14),
    ]
    seqs = [e["seq"] for e in history]
    assert seqs == sorted(seqs) and seqs[3] == seqs[4]
    events = {e["seq"]: e for e in shop.run("events")}
    for entry in history:
        assert events[entry["seq"]]["type"] == entry["type"]
    assert history[0]["at"] == NOW
    assert history[-1]["at"] == "2026-03-04T08:00:00Z"


def test_correct_history_filters(shop):
    shop.run("stock", "transfer", "MUG-01", "5", "--from", "MAIN", "--to", "EAST")
    assert _strip(shop.run("stock", "history", "MUG-01", "--warehouse", "east")) == [
        ("stock_received", "EAST", 8, 8),
        ("stock_transferred", "EAST", 5, 13),
    ]
    assert _strip(shop.run("stock", "history", "TEA-01")) == [("stock_received", "MAIN", 10, 10)]
    shop.run("product", "add", "NEW-01", "--name", "New", "--price", "1")
    assert shop.run("stock", "history", "NEW-01") == []
    shop.fails("stock", "history", "NOPE-01")
    shop.fails("stock", "history", "MUG-01", "--warehouse", "NOWHERE")


def test_correct_history_text(shop):
    shop.run("stock", "adjust", "LAMP-01", "-1", "--warehouse", "MAIN", "--reason", "display model")
    text = shop.run("stock", "history", "LAMP-01", json_output=False)
    assert "stock_adjusted" in text and "stock_received" in text
    assert "-1" in text
