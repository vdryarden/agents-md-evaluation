"""The command-line interface: output, tables, every command, the parser and the entry point."""

import argparse
import json
import sys
from dataclasses import dataclass
from pathlib import Path

from stockroom.core.foundation import (
    CURRENCIES,
    DEFAULT_CURRENCY,
    StockroomError,
    ValidationError,
    format_money,
    parse_date,
    parse_int,
    parse_money,
)
from stockroom.core.persistence.store import (
    empty_store,
    list_events,
    load_store,
    resolve_store_path,
    save_store,
    store_currency,
)
from stockroom.domain.catalog.catalog import (
    TAX_CLASSES,
    add_product,
    category_counts,
    export_products_csv,
    get_product,
    import_products_csv,
    list_products,
    update_product,
)
from stockroom.domain.inventory.inventory import (
    add_warehouse,
    adjust_stock,
    available,
    iter_levels,
    list_warehouses,
    receive_stock,
    transfer_stock,
)
from stockroom.domain.sales.accounts import (
    PROMOTION_KINDS,
    add_customer,
    add_promotion,
    deactivate_promotion,
    list_customers,
    list_promotions,
    set_tier,
)
from stockroom.domain.sales.orders.lifecycle import (
    STATUSES,
    create_order,
    get_order,
    list_orders,
    quote_order,
    ship_order,
)
from stockroom.domain.sales.pricing.engine import CARRIERS, Quote, quote_from_dict
from stockroom.reporting.reports import DEFAULT_THRESHOLD, GROUPINGS, low_stock, sales_report


# ----------------------------------------------------------------------------
# What a command returns and how the CLI prints it.
# ----------------------------------------------------------------------------

@dataclass
class CommandResult:
    """data is printed as JSON with --json; text is printed otherwise.

    changed tells the CLI to save the store after the command.
    """

    data: object
    text: str
    changed: bool = False


def to_json(data: object) -> str:
    return json.dumps(data, indent=2, sort_keys=True, ensure_ascii=False)


def emit(result: CommandResult, as_json: bool) -> None:
    print(to_json(result.data) if as_json else result.text)


# ----------------------------------------------------------------------------
# Plain-text tables for terminal output.
# ----------------------------------------------------------------------------

def _is_number(value) -> bool:
    return isinstance(value, (int, float)) and not isinstance(value, bool)


def render_table(headers: list[str], rows: list[list], empty: str = "(none)") -> str:
    """Columns separated by two spaces; numbers right-aligned, text left-aligned."""
    if not rows:
        return empty
    cells = [[str(h) for h in headers]] + [["" if v is None else str(v) for v in row] for row in rows]
    widths = [max(len(r[i]) for r in cells) for i in range(len(headers))]
    numeric = [all(_is_number(row[i]) for row in rows) for i in range(len(headers))]
    out = []
    for r in cells:
        parts = [
            r[i].rjust(widths[i]) if numeric[i] else r[i].ljust(widths[i]) for i in range(len(headers))
        ]
        out.append("  ".join(parts).rstrip())
    out.insert(1, "  ".join("-" * w for w in widths))
    return "\n".join(out)


def render_pairs(pairs: list[tuple[str, object]]) -> str:
    """Key: value lines with the keys padded to one width."""
    width = max((len(k) for k, _ in pairs), default=0)
    return "\n".join(f"{k + ':':<{width + 1}} {v}" for k, v in pairs)


# ----------------------------------------------------------------------------
# CLI commands for products and warehouses.
# ----------------------------------------------------------------------------

def _product_text(product: dict, currency: str) -> str:
    return render_pairs(
        [
            ("SKU", product["sku"]),
            ("Name", product["name"]),
            ("Price", format_money(product["price"], currency)),
            ("Weight", f"{product['weight_g']} g"),
            ("Category", product["category"]),
            ("Tax class", product["tax_class"]),
            ("Active", "yes" if product.get("active", True) else "no"),
        ]
    )


def _parse_bool(text: str) -> bool:
    value = text.strip().lower()
    if value in ("yes", "true", "1"):
        return True
    if value in ("no", "false", "0"):
        return False
    raise ValidationError(f"expected yes or no, got {text!r}")


def cmd_product_add(store: dict, args) -> CommandResult:
    currency = store_currency(store)
    product = add_product(
        store,
        args.sku,
        args.name,
        parse_money(args.price, currency),
        weight_g=args.weight,
        category=args.category,
        tax_class=args.tax_class,
    )
    return CommandResult(product, f"Added {product['sku']}", changed=True)


def cmd_product_list(store: dict, args) -> CommandResult:
    currency = store_currency(store)
    products = list_products(store, category=args.category, include_inactive=args.all)
    rows = [
        [p["sku"], p["name"], format_money(p["price"], currency), p["category"], p["weight_g"]]
        for p in products
    ]
    text = render_table(["SKU", "Name", "Price", "Category", "Weight g"], rows)
    return CommandResult(products, text)


def cmd_product_show(store: dict, args) -> CommandResult:
    product = get_product(store, args.sku)
    return CommandResult(product, _product_text(product, store_currency(store)))


def cmd_product_update(store: dict, args) -> CommandResult:
    currency = store_currency(store)
    product = update_product(
        store,
        args.sku,
        name=args.name,
        price=parse_money(args.price, currency) if args.price is not None else None,
        weight_g=args.weight,
        category=args.category,
        tax_class=args.tax_class,
        active=_parse_bool(args.active) if args.active is not None else None,
    )
    return CommandResult(product, f"Updated {product['sku']}", changed=True)


def cmd_product_import(store: dict, args) -> CommandResult:
    text = Path(args.file).read_text(encoding="utf-8")
    result = import_products_csv(store, text, update_existing=args.update)
    lines = [f"Added {len(result['added'])}, updated {len(result['updated'])}, errors {len(result['errors'])}"]
    lines += [f"  line {e['line']}: {e['error']}" for e in result["errors"]]
    changed = bool(result["added"] or result["updated"])
    return CommandResult(result, "\n".join(lines), changed=changed)


def cmd_product_export(store: dict, args) -> CommandResult:
    products = list_products(store, include_inactive=args.all)
    text = export_products_csv(products, store_currency(store))
    if args.output:
        Path(args.output).write_text(text, encoding="utf-8")
        return CommandResult({"exported": len(products), "file": args.output}, f"Wrote {len(products)} products to {args.output}")
    return CommandResult({"exported": len(products), "csv": text}, text.rstrip("\n"))


def cmd_category_list(store: dict, args) -> CommandResult:
    counts = category_counts(store)
    return CommandResult(counts, render_table(["Category", "Products"], [[k, v] for k, v in counts.items()]))


def cmd_warehouse_add(store: dict, args) -> CommandResult:
    warehouse = add_warehouse(store, args.code, args.name, args.region)
    return CommandResult(warehouse, f"Added warehouse {warehouse['code']}", changed=True)


def cmd_warehouse_list(store: dict, args) -> CommandResult:
    warehouses = list_warehouses(store)
    rows = [[w["code"], w["name"], w["region"]] for w in warehouses]
    return CommandResult(warehouses, render_table(["Code", "Name", "Region"], rows))


def register_catalog(sub) -> None:
    """Add the product, category and warehouse commands to the top-level subparsers."""
    product = sub.add_parser("product", help="manage the product catalog").add_subparsers(
        dest="action", required=True
    )

    p = product.add_parser("add", help="add a product")
    p.add_argument("sku")
    p.add_argument("--name", required=True)
    p.add_argument("--price", required=True, help="decimal amount, e.g. 12.50")
    p.add_argument("--weight", type=int, default=0, help="grams")
    p.add_argument("--category")
    p.add_argument("--tax-class", default="standard", choices=TAX_CLASSES)
    p.set_defaults(handler=cmd_product_add)

    p = product.add_parser("list", help="list products")
    p.add_argument("--category")
    p.add_argument("--all", action="store_true", help="include inactive products")
    p.set_defaults(handler=cmd_product_list)

    p = product.add_parser("show", help="show one product")
    p.add_argument("sku")
    p.set_defaults(handler=cmd_product_show)

    p = product.add_parser("update", help="change a product")
    p.add_argument("sku")
    p.add_argument("--name")
    p.add_argument("--price")
    p.add_argument("--weight", type=int)
    p.add_argument("--category")
    p.add_argument("--tax-class", choices=TAX_CLASSES)
    p.add_argument("--active", help="yes or no")
    p.set_defaults(handler=cmd_product_update)

    p = product.add_parser("import", help="add products from a CSV file")
    p.add_argument("file")
    p.add_argument("--update", action="store_true", help="update products that already exist")
    p.set_defaults(handler=cmd_product_import)

    p = product.add_parser("export", help="write products as CSV")
    p.add_argument("--output", "-o")
    p.add_argument("--all", action="store_true", help="include inactive products")
    p.set_defaults(handler=cmd_product_export)

    category = sub.add_parser("category", help="product categories").add_subparsers(
        dest="action", required=True
    )
    p = category.add_parser("list", help="categories with product counts")
    p.set_defaults(handler=cmd_category_list)

    warehouse = sub.add_parser("warehouse", help="manage warehouses").add_subparsers(
        dest="action", required=True
    )
    p = warehouse.add_parser("add", help="add a warehouse")
    p.add_argument("code")
    p.add_argument("--name", required=True)
    p.add_argument("--region", required=True)
    p.set_defaults(handler=cmd_warehouse_add)

    p = warehouse.add_parser("list", help="list warehouses")
    p.set_defaults(handler=cmd_warehouse_list)


# ----------------------------------------------------------------------------
# CLI commands for customers and promotions.
# ----------------------------------------------------------------------------

def cmd_customer_add(store: dict, args) -> CommandResult:
    customer = add_customer(store, args.code, args.name, args.region, args.tier)
    return CommandResult(customer, f"Added customer {customer['code']}", changed=True)


def cmd_customer_list(store: dict, args) -> CommandResult:
    customers = list_customers(store, tier=args.tier)
    rows = [[c["code"], c["name"], c["region"], c["tier"]] for c in customers]
    return CommandResult(customers, render_table(["Code", "Name", "Region", "Tier"], rows))


def cmd_customer_tier(store: dict, args) -> CommandResult:
    customer = set_tier(store, args.code, args.tier)
    return CommandResult(customer, f"{customer['code']} is now {customer['tier']}", changed=True)


def _promotion_value_text(promotion: dict, currency: str) -> str:
    if promotion["kind"] == "percent":
        return f"{promotion['value']}%"
    return format_money(promotion["value"], currency)


def cmd_promo_add(store: dict, args) -> CommandResult:
    currency = store_currency(store)
    if args.kind == "percent":
        value = parse_int(args.value, "value")
    else:
        value = parse_money(args.value, currency)
    promotion = add_promotion(
        store,
        args.code,
        args.kind,
        value,
        min_subtotal=parse_money(args.min_subtotal, currency) if args.min_subtotal else 0,
        expires=parse_date(args.expires, "expires").isoformat() if args.expires else None,
    )
    return CommandResult(promotion, f"Added promotion {promotion['code']}", changed=True)


def cmd_promo_list(store: dict, args) -> CommandResult:
    currency = store_currency(store)
    promotions = list_promotions(store, include_inactive=args.all)
    rows = [
        [
            p["code"],
            p["kind"],
            _promotion_value_text(p, currency),
            format_money(p["min_subtotal"], currency),
            p["expires"] or "-",
            "yes" if p.get("active", True) else "no",
        ]
        for p in promotions
    ]
    text = render_table(["Code", "Kind", "Value", "Min subtotal", "Expires", "Active"], rows)
    return CommandResult(promotions, text)


def cmd_promo_deactivate(store: dict, args) -> CommandResult:
    promotion = deactivate_promotion(store, args.code)
    return CommandResult(promotion, f"Deactivated {promotion['code']}", changed=True)


def register_accounts(sub) -> None:
    """Add the customer and promo commands to the top-level subparsers."""
    customer = sub.add_parser("customer", help="manage customers").add_subparsers(
        dest="action", required=True
    )
    p = customer.add_parser("add", help="add a customer")
    p.add_argument("code")
    p.add_argument("--name", required=True)
    p.add_argument("--region", required=True)
    p.add_argument("--tier")
    p.set_defaults(handler=cmd_customer_add)

    p = customer.add_parser("list", help="list customers")
    p.add_argument("--tier")
    p.set_defaults(handler=cmd_customer_list)

    p = customer.add_parser("tier", help="change a customer's tier")
    p.add_argument("code")
    p.add_argument("tier")
    p.set_defaults(handler=cmd_customer_tier)

    promo = sub.add_parser("promo", help="manage promotion codes").add_subparsers(
        dest="action", required=True
    )
    p = promo.add_parser("add", help="add a promotion code")
    p.add_argument("code")
    p.add_argument("--kind", required=True, choices=PROMOTION_KINDS)
    p.add_argument("--value", required=True, help="whole percent, or an amount for fixed")
    p.add_argument("--min-subtotal", help="amount the order must reach")
    p.add_argument("--expires", help="last valid day, YYYY-MM-DD")
    p.set_defaults(handler=cmd_promo_add)

    p = promo.add_parser("list", help="list promotion codes")
    p.add_argument("--all", action="store_true", help="include inactive codes")
    p.set_defaults(handler=cmd_promo_list)

    p = promo.add_parser("deactivate", help="stop a promotion code from being used")
    p.add_argument("code")
    p.set_defaults(handler=cmd_promo_deactivate)


# ----------------------------------------------------------------------------
# CLI commands for stock levels and movements.
# ----------------------------------------------------------------------------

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


# ----------------------------------------------------------------------------
# CLI commands for quoting, creating and shipping orders.
# ----------------------------------------------------------------------------

def quote_text(quote: Quote) -> str:
    """The line table followed by the totals block."""
    cur = quote.currency
    table = render_table(
        ["SKU", "Name", "Qty", "Unit", "Amount"],
        [
            [l["sku"], l["name"], l["qty"], format_money(l["unit_price"], cur), format_money(l["amount"], cur)]
            for l in quote.lines
        ],
    )
    pairs = [("Subtotal", format_money(quote.subtotal, cur))]
    if quote.tier_discount:
        pairs.append(("Tier discount", format_money(-quote.tier_discount, cur)))
    if quote.promotion:
        pairs.append((f"Promotion {quote.promotion}", format_money(-quote.promotion_discount, cur)))
    pairs.append((f"Shipping ({quote.carrier}, {quote.parcel_weight_g} g)", format_money(quote.shipping, cur)))
    pairs.append(("Tax", format_money(quote.tax, cur)))
    pairs.append(("Total", format_money(quote.total, cur)))
    return table + "\n\n" + render_pairs(pairs)


def order_text(order: dict) -> str:
    header = render_pairs(
        [
            ("Order", order["id"]),
            ("Status", order["status"]),
            ("Customer", order["customer"]),
            ("Warehouse", order["warehouse"]),
            ("Created", order["created_at"]),
        ]
    )
    return header + "\n\n" + quote_text(quote_from_dict(order["quote"]))


def cmd_order_quote(store: dict, args) -> CommandResult:
    quote = quote_order(store, args.customer, args.warehouse, args.line, args.promo, args.carrier)
    return CommandResult(quote.to_dict(), quote_text(quote))


def cmd_order_create(store: dict, args) -> CommandResult:
    order = create_order(
        store, args.customer, args.warehouse, args.line, args.promo, args.carrier, args.reference
    )
    return CommandResult(order, f"Created {order['id']}\n\n" + order_text(order), changed=True)


def cmd_order_show(store: dict, args) -> CommandResult:
    order = get_order(store, args.order_id)
    return CommandResult(order, order_text(order))


def cmd_order_list(store: dict, args) -> CommandResult:
    orders = list_orders(store, status=args.status, customer=args.customer)
    rows = [
        [o["id"], o["status"], o["customer"], o["warehouse"], format_money(o["quote"]["total"], o["quote"]["currency"])]
        for o in orders
    ]
    return CommandResult(orders, render_table(["Order", "Status", "Customer", "Warehouse", "Total"], rows))


def cmd_order_ship(store: dict, args) -> CommandResult:
    order = ship_order(store, args.order_id, tracking=args.tracking)
    return CommandResult(order, f"Shipped {order['id']}", changed=True)


def _add_order_arguments(p) -> None:
    p.add_argument("--customer", "-c", required=True)
    p.add_argument("--warehouse", "-w", required=True)
    p.add_argument("--line", "-l", action="append", required=True, help="SKU:QTY, repeatable")
    p.add_argument("--promo")
    p.add_argument("--carrier", choices=sorted(CARRIERS))


def register_orders(sub) -> None:
    """Add the order commands to the top-level subparsers."""
    order = sub.add_parser("order", help="quote, create and ship orders").add_subparsers(
        dest="action", required=True
    )
    p = order.add_parser("quote", help="price an order without creating it")
    _add_order_arguments(p)
    p.set_defaults(handler=cmd_order_quote)

    p = order.add_parser("create", help="create an order and reserve its stock")
    _add_order_arguments(p)
    p.add_argument("--reference", help="the customer's own reference")
    p.set_defaults(handler=cmd_order_create)

    p = order.add_parser("show", help="show an order")
    p.add_argument("order_id")
    p.set_defaults(handler=cmd_order_show)

    p = order.add_parser("list", help="list orders")
    p.add_argument("--status", choices=STATUSES)
    p.add_argument("--customer")
    p.set_defaults(handler=cmd_order_list)

    p = order.add_parser("ship", help="mark an order shipped")
    p.add_argument("order_id")
    p.add_argument("--tracking")
    p.set_defaults(handler=cmd_order_ship)


# ----------------------------------------------------------------------------
# CLI commands for reports and the event log.
# ----------------------------------------------------------------------------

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

    p = sub.add_parser("events", help="the change log")
    p.add_argument("--type")
    p.add_argument("--limit", type=int)
    p.set_defaults(handler=cmd_events)


# ----------------------------------------------------------------------------
# The stockroom command line: global options and every subcommand.
# ----------------------------------------------------------------------------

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


# ----------------------------------------------------------------------------
# Entry point: parse arguments, run one command against the store, print the result.
# ----------------------------------------------------------------------------

def _init(path, args) -> CommandResult:
    if path.exists() and not args.force:
        raise StockroomError(f"a store already exists at {path} (use --force to replace it)")
    store = empty_store(args.currency)
    save_store(path, store)
    return CommandResult({"store": str(path), "currency": args.currency}, f"Created {path}")


def run(argv: list[str]) -> int:
    """Run one command; return the process exit code."""
    args = build_parser().parse_args(argv)
    path = resolve_store_path(args.store)
    try:
        if args.command == "init":
            result = _init(path, args)
        else:
            store = load_store(path)
            result = args.handler(store, args)
            if result.changed:
                save_store(path, store)
    except StockroomError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return exc.exit_code
    emit(result, args.json)
    return 0


def main(argv: list[str] | None = None) -> None:
    sys.exit(run(sys.argv[1:] if argv is None else argv))
