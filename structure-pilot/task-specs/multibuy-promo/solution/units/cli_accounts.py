"""CLI commands for customers and promotions."""

from stockroom.customers import add_customer, list_customers, set_tier
from stockroom.dates import parse_date
from stockroom.money import format_money, parse_money
from stockroom.output import CommandResult
from stockroom.promotions import PROMOTION_KINDS, add_promotion, deactivate_promotion, list_promotions
from stockroom.store_schema import store_currency
from stockroom.table_format import render_table
from stockroom.validation import parse_int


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
    if promotion["kind"] == "multibuy":
        return f"{promotion['buy']} for {promotion['pay']} on {promotion['sku']}"
    if promotion["kind"] == "percent":
        return f"{promotion['value']}%"
    return format_money(promotion["value"], currency)


def cmd_promo_add(store: dict, args) -> CommandResult:
    currency = store_currency(store)
    if args.kind == "multibuy" or args.value is None:
        value = None
    elif args.kind == "percent":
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
        sku=args.sku,
        buy=args.buy,
        pay=args.pay,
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
    p.add_argument("--value", help="whole percent, or an amount for fixed")
    p.add_argument("--sku", help="multibuy: the product the deal is on")
    p.add_argument("--buy", type=int, help="multibuy: units in a group")
    p.add_argument("--pay", type=int, help="multibuy: units paid for in each group")
    p.add_argument("--min-subtotal", help="amount the order must reach")
    p.add_argument("--expires", help="last valid day, YYYY-MM-DD")
    p.set_defaults(handler=cmd_promo_add)

    p = promo.add_parser("list", help="list promotion codes")
    p.add_argument("--all", action="store_true", help="include inactive codes")
    p.set_defaults(handler=cmd_promo_list)

    p = promo.add_parser("deactivate", help="stop a promotion code from being used")
    p.add_argument("code")
    p.set_defaults(handler=cmd_promo_deactivate)
