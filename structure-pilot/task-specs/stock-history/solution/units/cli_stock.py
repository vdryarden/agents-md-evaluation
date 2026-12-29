"""CLI commands for stock levels and movements."""

from stockroom.output import CommandResult
from stockroom.products import get_product
from stockroom.stock_history import stock_history
from stockroom.stock_levels import available, iter_levels
from stockroom.stock_moves import adjust_stock, receive_stock, transfer_stock
from stockroom.table_format import render_table


def _level_row(code: str, sku: str, level: dict) -> dict:
    return {
        "warehouse": code,
        "sku": sku,
        "on_hand": level["on_hand"],
        "reserved": level["reserved"],
        "available": available(level),
    }


def cmd_stock_receive(store: dict, args) -> CommandResult:
    level = receive_stock(store, args.warehouse, args.sku, args.qty, note=args.note)
    sku = args.sku.upper()
    return CommandResult(
        _level_row(args.warehouse.upper(), sku, level),
        f"Received {args.qty} x {sku}; on hand {level['on_hand']}",
        changed=True,
    )


def cmd_stock_adjust(store: dict, args) -> CommandResult:
    level = adjust_stock(store, args.warehouse, args.sku, args.delta, args.reason)
    sku = args.sku.upper()
    return CommandResult(
        _level_row(args.warehouse.upper(), sku, level),
        f"Adjusted {sku} by {args.delta:+d}; on hand {level['on_hand']}",
        changed=True,
    )


def cmd_stock_transfer(store: dict, args) -> CommandResult:
    src_level, dst_level = transfer_stock(store, args.sku, args.qty, args.source, args.destination)
    sku = args.sku.upper()
    data = {
        "source": _level_row(args.source.upper(), sku, src_level),
        "destination": _level_row(args.destination.upper(), sku, dst_level),
    }
    text = f"Moved {args.qty} x {sku} from {args.source.upper()} to {args.destination.upper()}"
    return CommandResult(data, text, changed=True)


def cmd_stock_show(store: dict, args) -> CommandResult:
    sku = get_product(store, args.sku)["sku"] if args.sku else None
    rows = [
        _level_row(code, level_sku, level)
        for code, level_sku, level in iter_levels(store, args.warehouse)
        if sku is None or level_sku == sku
    ]
    text = render_table(
        ["Warehouse", "SKU", "On hand", "Reserved", "Available"],
        [[r["warehouse"], r["sku"], r["on_hand"], r["reserved"], r["available"]] for r in rows],
    )
    return CommandResult(rows, text)


def cmd_stock_history(store: dict, args) -> CommandResult:
    entries = stock_history(store, args.sku, warehouse=args.warehouse)
    text = render_table(
        ["#", "At", "Type", "Warehouse", "Change", "On hand"],
        [[e["seq"], e["at"], e["type"], e["warehouse"], f"{e['change']:+d}", e["on_hand"]] for e in entries],
    )
    return CommandResult(entries, text)


def register_stock(sub) -> None:
    """Add the stock commands to the top-level subparsers."""
    stock = sub.add_parser("stock", help="stock levels and movements").add_subparsers(
        dest="action", required=True
    )
    p = stock.add_parser("receive", help="book a delivery into a warehouse")
    p.add_argument("sku")
    p.add_argument("qty", type=int)
    p.add_argument("--warehouse", "-w", required=True)
    p.add_argument("--note")
    p.set_defaults(handler=cmd_stock_receive)

    p = stock.add_parser("adjust", help="correct the on-hand count")
    p.add_argument("sku")
    p.add_argument("delta", type=int, help="units to add (negative to remove)")
    p.add_argument("--warehouse", "-w", required=True)
    p.add_argument("--reason", required=True)
    p.set_defaults(handler=cmd_stock_adjust)

    p = stock.add_parser("transfer", help="move stock between warehouses")
    p.add_argument("sku")
    p.add_argument("qty", type=int)
    p.add_argument("--from", dest="source", required=True)
    p.add_argument("--to", dest="destination", required=True)
    p.set_defaults(handler=cmd_stock_transfer)

    p = stock.add_parser("show", help="stock levels")
    p.add_argument("sku", nargs="?")
    p.add_argument("--warehouse", "-w")
    p.set_defaults(handler=cmd_stock_show)

    p = stock.add_parser("history", help="every change to a product's on-hand count")
    p.add_argument("sku")
    p.add_argument("--warehouse", "-w")
    p.set_defaults(handler=cmd_stock_history)
