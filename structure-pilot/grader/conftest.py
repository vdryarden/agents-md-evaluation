"""Shared fixtures for the hidden graders: drive stockroom only through its CLI.

The graders never import stockroom, so the same tests fit every code layout.
"""

import json
import os
import subprocess
import sys
from pathlib import Path

import pytest

APP = Path(os.environ.get("STOCKROOM_APP", "/app"))
NOW = "2026-03-02T10:00:00Z"


class Stockroom:
    def __init__(self, store: Path):
        self.store = store
        self.env = dict(os.environ, PYTHONPATH=str(APP), STOCKROOM_NOW=NOW)
        self.env.pop("STOCKROOM_STORE", None)

    def run(self, *args, json_output=True, check=True, now=None):
        """Run one command. Returns parsed JSON (or stdout text with json_output=False)."""
        env = dict(self.env, STOCKROOM_NOW=now) if now else self.env
        cmd = [sys.executable, "-m", "stockroom", "--store", str(self.store)]
        if json_output:
            cmd.append("--json")
        proc = subprocess.run(cmd + [str(a) for a in args], cwd=APP, env=env, capture_output=True, text=True, timeout=60)
        if not check:
            return proc
        assert proc.returncode == 0, f"{args} exited {proc.returncode}: {proc.stderr}"
        return json.loads(proc.stdout) if json_output else proc.stdout

    def fails(self, *args, now=None):
        """Run a command that must fail cleanly: exit code 2 and a message on stderr."""
        proc = self.run(*args, check=False, now=now)
        assert proc.returncode == 2, f"{args} should exit 2, got {proc.returncode}: {proc.stdout}{proc.stderr}"
        assert "error:" in proc.stderr
        assert "Traceback" not in proc.stderr
        return proc.stderr

    def store_data(self):
        return json.loads(self.store.read_text())


@pytest.fixture
def sr(tmp_path):
    s = Stockroom(tmp_path / "store.json")
    s.run("init", json_output=False)
    return s


@pytest.fixture
def shop(sr):
    """A small shop: two warehouses, four products, three customers.

    MAIN (CA): MUG-01 x40, TEA-01 x10, BOOK-01 x5, LAMP-01 x3    EAST (NY): MUG-01 x8
    ANNA standard tier in OR (no sales tax), BEN silver in CA, CARA gold in NY.
    """
    sr.run("warehouse", "add", "MAIN", "--name", "Main", "--region", "CA")
    sr.run("warehouse", "add", "EAST", "--name", "East", "--region", "NY")
    sr.run("product", "add", "MUG-01", "--name", "Coffee mug", "--price", "12.50", "--weight", "350", "--category", "Kitchen")
    sr.run("product", "add", "TEA-01", "--name", "Green tea", "--price", "6.00", "--weight", "200",
           "--category", "food", "--tax-class", "reduced")
    sr.run("product", "add", "BOOK-01", "--name", "Field guide", "--price", "24.00", "--weight", "600",
           "--category", "books", "--tax-class", "zero")
    sr.run("product", "add", "LAMP-01", "--name", "Desk lamp", "--price", "39.99", "--weight", "1800", "--category", "home")
    for sku, qty in (("MUG-01", 40), ("TEA-01", 10), ("BOOK-01", 5), ("LAMP-01", 3)):
        sr.run("stock", "receive", sku, qty, "--warehouse", "MAIN")
    sr.run("stock", "receive", "MUG-01", 8, "--warehouse", "EAST")
    sr.run("customer", "add", "ANNA", "--name", "Anna", "--region", "OR")
    sr.run("customer", "add", "BEN", "--name", "Ben", "--region", "CA", "--tier", "silver")
    sr.run("customer", "add", "CARA", "--name", "Cara", "--region", "NY", "--tier", "gold")
    return sr


def level(sr, warehouse, sku):
    rows = [r for r in sr.run("stock", "show", sku) if r["warehouse"] == warehouse]
    return rows[0] if rows else {"on_hand": 0, "reserved": 0, "available": 0}
