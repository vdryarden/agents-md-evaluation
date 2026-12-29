"""CLI commands for products and warehouses."""

from pathlib import Path

from stockroom.categories import category_counts
from stockroom.errors import ValidationError
from stockroom.money import format_money, parse_money
from stockroom.output import CommandResult
from stockroom.product_csv import export_products_csv, import_products_csv
from stockroom.products import add_product, get_product, list_products, update_product
from stockroom.store_schema import store_currency
from stockroom.table_format import render_pairs, render_table
from stockroom.tax_classes import TAX_CLASSES
from stockroom.warehouses import add_warehouse, list_warehouses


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
