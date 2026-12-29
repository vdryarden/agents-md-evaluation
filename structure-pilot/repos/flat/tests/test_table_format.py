from stockroom.table_format import render_pairs, render_table


def test_render_table_aligns_numbers_right():
    text = render_table(["Name", "Qty"], [["mug", 3], ["teapot", 12]])
    assert text.splitlines() == ["Name    Qty", "------  ---", "mug       3", "teapot   12"]
    assert render_table(["A"], [], empty="nothing") == "nothing"


def test_render_pairs():
    assert render_pairs([("A", 1), ("Long", 2)]) == "A:    1\nLong: 2"
