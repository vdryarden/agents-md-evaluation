"""CLI commands for quoting, creating and shipping orders."""

from stockroom.cancellation import cancel_order
from stockroom.fulfillment import ship_order
from stockroom.money import format_money
from stockroom.order_status import STATUSES
from stockroom.orders import create_order, get_order, list_orders, quote_order
from stockroom.output import CommandResult
from stockroom.quote import Quote, quote_from_dict
from stockroom.shipping_carriers import CARRIERS
from stockroom.table_format import render_pairs, render_table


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


def cmd_order_cancel(store: dict, args) -> CommandResult:
    order = cancel_order(store, args.order_id, reason=args.reason)
    return CommandResult(order, f"Cancelled {order['id']}", changed=True)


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

    p = order.add_parser("cancel", help="cancel an open order and release its stock")
    p.add_argument("order_id")
    p.add_argument("--reason")
    p.set_defaults(handler=cmd_order_cancel)
