"""The stockroom command line: global options and every subcommand."""

import argparse

from stockroom.cli_accounts import register_accounts
from stockroom.cli_catalog import register_catalog
from stockroom.cli_orders import register_orders
from stockroom.cli_reports import register_reports
from stockroom.cli_stock import register_stock
from stockroom.currency import CURRENCIES, DEFAULT_CURRENCY


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="stockroom", description="Inventory and orders for a small shop.")
    parser.add_argument("--store", help="store file (default: $STOCKROOM_STORE or ./stockroom.json)")
    parser.add_argument("--json", action="store_true", help="print machine-readable JSON")
    sub = parser.add_subparsers(dest="command", required=True)

    p = sub.add_parser("init", help="create an empty store")
    p.add_argument("--currency", default=DEFAULT_CURRENCY, choices=sorted(CURRENCIES))
    p.add_argument("--force", action="store_true", help="replace an existing store")

    register_catalog(sub)
    register_stock(sub)
    register_accounts(sub)
    register_orders(sub)
    register_reports(sub)
    return parser
