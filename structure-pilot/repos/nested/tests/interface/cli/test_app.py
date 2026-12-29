"""Tests for stockroom.interface.cli.app."""

import json

from stockroom.interface.cli.app import render_pairs, render_table, run


def test_render_table_aligns_numbers_right():
    text = render_table(["Name", "Qty"], [["mug", 3], ["teapot", 12]])
    assert text.splitlines() == ["Name    Qty", "------  ---", "mug       3", "teapot   12"]
    assert render_table(["A"], [], empty="nothing") == "nothing"


def test_render_pairs():
    assert render_pairs([("A", 1), ("Long", 2)]) == "A:    1\nLong: 2"


def test_end_to_end(tmp_path, capsys, monkeypatch):
    monkeypatch.setenv("STOCKROOM_NOW", "2026-03-02T10:00:00Z")
    store = str(tmp_path / "s.json")

    def cli(*args):
        code = run(["--store", store, "--json", *args])
        out = capsys.readouterr().out
        assert code == 0, out
        return json.loads(out)

    cli("init")
    cli("warehouse", "add", "W", "--name", "Main", "--region", "OR")
    cli("product", "add", "A-1", "--name", "Ay", "--price", "2.00")
    cli("stock", "receive", "A-1", "5", "--warehouse", "W")
    cli("customer", "add", "C", "--name", "Cee", "--region", "OR")
    order = cli("order", "create", "--customer", "C", "--warehouse", "W", "--line", "A-1:2")
    assert order["quote"]["total"] == 400 + 499
    cli("order", "ship", order["id"])
    assert cli("stock", "show", "A-1")[0]["on_hand"] == 3


def test_errors_exit_2(tmp_path, capsys):
    assert run(["--store", str(tmp_path / "missing.json"), "product", "list"]) == 2
    assert "run `stockroom init` first" in capsys.readouterr().err
