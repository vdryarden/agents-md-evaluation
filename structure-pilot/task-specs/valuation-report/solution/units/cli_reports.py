"""CLI commands for reports and the event log."""

from stockroom.dates import parse_date
from stockroom.events import list_events
from stockroom.money import format_money
from stockroom.output import CommandResult
from stockroom.report_low_stock import DEFAULT_THRESHOLD, low_stock
from stockroom.report_sales import GROUPINGS, sales_report
from stockroom.report_valuation import stock_valuation
from stockroom.store_schema import store_currency
from stockroom.table_format import render_table


def cmd_report_low_stock(store: dict, args) -> CommandResult:
    rows = low_stock(store, threshold=args.threshold, warehouse=args.warehouse)
    text = render_table(
        ["Warehouse", "SKU", "Name", "On hand", "Reserved", "Available"],
        [[r["warehouse"], r["sku"], r["name"], r["on_hand"], r["reserved"], r["available"]] for r in rows],
        empty="Nothing is low on stock.",
    )
    return CommandResult(rows, text)


def cmd_report_sales(store: dict, args) -> CommandResult:
    start = parse_date(args.start, "--from") if args.start else None
    end = parse_date(args.end, "--to") if args.end else None
    report = sales_report(store, start, end, group_by=args.by)
    currency = store_currency(store)
    rows = [[r["key"], r["orders"], r["units"], format_money(r["revenue"], currency)] for r in report["rows"]]
    totals = report["totals"]
    rows_text = render_table([args.by.capitalize(), "Orders", "Units", "Revenue"], rows, empty="No sales.")
    text = rows_text + f"\n\nTotal: {totals['orders']} orders, {totals['units']} units, " + format_money(
        totals["revenue"], currency
    )
    return CommandResult(report, text)


def cmd_report_valuation(store: dict, args) -> CommandResult:
    report = stock_valuation(store, warehouse=args.warehouse)
    currency = store_currency(store)
    rows = [
        [r["warehouse"], r["sku"], r["on_hand"], format_money(r["unit_price"], currency), format_money(r["value"], currency)]
        for r in report["rows"]
    ]
    table = render_table(["Warehouse", "SKU", "On hand", "Unit price", "Value"], rows, empty="No stock on hand.")
    return CommandResult(report, table + "\n\nTotal: " + format_money(report["total"], currency))


def cmd_events(store: dict, args) -> CommandResult:
    events = list_events(store, event_type=args.type, limit=args.limit)
    rows = [
        [e["seq"], e["at"], e["type"], ", ".join(f"{k}={v}" for k, v in sorted(e["data"].items()) if v is not None)]
        for e in events
    ]
    return CommandResult(events, render_table(["#", "At", "Type", "Details"], rows))


def register_reports(sub) -> None:
    """Add the report and events commands to the top-level subparsers."""
    report = sub.add_parser("report", help="reports").add_subparsers(dest="action", required=True)

    p = report.add_parser("low-stock", help="products at or below a stock threshold")
    p.add_argument("--threshold", type=int, default=DEFAULT_THRESHOLD)
    p.add_argument("--warehouse", "-w")
    p.set_defaults(handler=cmd_report_low_stock)

    p = report.add_parser("sales", help="revenue and units from shipped orders")
    p.add_argument("--from", dest="start", help="first day, YYYY-MM-DD")
    p.add_argument("--to", dest="end", help="last day, YYYY-MM-DD")
    p.add_argument("--by", default="sku", choices=GROUPINGS)
    p.set_defaults(handler=cmd_report_sales)

    p = report.add_parser("valuation", help="value of the stock on hand at current prices")
    p.add_argument("--warehouse", "-w")
    p.set_defaults(handler=cmd_report_valuation)

    p = sub.add_parser("events", help="the change log")
    p.add_argument("--type")
    p.add_argument("--limit", type=int)
    p.set_defaults(handler=cmd_events)
