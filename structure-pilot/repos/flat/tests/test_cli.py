import json

from stockroom.cli import run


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
