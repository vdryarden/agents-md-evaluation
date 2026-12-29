"""Creating and looking up orders."""

from stockroom.clock import now_iso, today
from stockroom.customers import get_customer
from stockroom.errors import NotFoundError, ValidationError
from stockroom.events import ORDER_CREATED, record_event
from stockroom.ids import format_order_id, next_sequence
from stockroom.order_lines import build_lines
from stockroom.order_status import OPEN, STATUSES
from stockroom.pricing import price_lines
from stockroom.quote import Quote
from stockroom.reservations import reserve
from stockroom.validation import require_choice
from stockroom.warehouses import get_warehouse


def quote_order(
    store: dict,
    customer: str,
    warehouse: str,
    specs: list[str],
    promotion: str | None = None,
    carrier: str | None = None,
) -> Quote:
    """Price an order without creating it or touching stock."""
    lines = build_lines(store, specs)
    return price_lines(store, customer, warehouse, lines, promotion, carrier, today())


def create_order(
    store: dict,
    customer: str,
    warehouse: str,
    specs: list[str],
    promotion: str | None = None,
    carrier: str | None = None,
    reference: str | None = None,
) -> dict:
    """Price an order, reserve its stock and save it as open."""
    customer_code = get_customer(store, customer)["code"]
    warehouse_code = get_warehouse(store, warehouse)["code"]
    quote = quote_order(store, customer_code, warehouse_code, specs, promotion, carrier)
    reserve(store, warehouse_code, quote.lines)
    order_id = format_order_id(next_sequence(store, "order"))
    order = {
        "id": order_id,
        "customer": customer_code,
        "warehouse": warehouse_code,
        "status": OPEN,
        "created_at": now_iso(),
        "reference": reference,
        "quote": quote.to_dict(),
    }
    store["orders"][order_id] = order
    record_event(store, ORDER_CREATED, order=order_id, customer=customer_code, total=quote.total)
    return order


def get_order(store: dict, order_id: str) -> dict:
    key = str(order_id).strip().upper()
    try:
        return store["orders"][key]
    except KeyError:
        raise NotFoundError("order", key) from None


def list_orders(store: dict, status: str | None = None, customer: str | None = None) -> list[dict]:
    """Orders in id order, optionally filtered by status and customer."""
    if status:
        require_choice(status, STATUSES, "status")
    if customer:
        customer = get_customer(store, customer)["code"]
    return [
        o
        for _, o in sorted(store["orders"].items())
        if (status is None or o["status"] == status) and (customer is None or o["customer"] == customer)
    ]


def order_lines(order: dict) -> list[dict]:
    """The priced lines stored on an order."""
    lines = order["quote"]["lines"]
    if not lines:
        raise ValidationError(f"order {order['id']} has no lines")
    return lines
