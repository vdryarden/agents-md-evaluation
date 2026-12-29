"""Order lifecycle: statuses, creating and looking up orders, and fulfillment."""

from stockroom.core.foundation import (
    InvalidTransitionError,
    NotFoundError,
    ValidationError,
    format_order_id,
    next_sequence,
    now_iso,
    require_choice,
    today,
)
from stockroom.core.persistence.store import ORDER_CREATED, ORDER_SHIPPED, record_event
from stockroom.domain.inventory.inventory import consume, get_warehouse, reserve
from stockroom.domain.sales.accounts import get_customer
from stockroom.domain.sales.pricing.engine import Quote, build_lines, price_lines


# ----------------------------------------------------------------------------
# Order statuses and the moves allowed between them.
#
# open     created; its stock is reserved in the order's warehouse
# shipped  handed to the carrier; its stock has left the warehouse
# ----------------------------------------------------------------------------

OPEN = "open"
SHIPPED = "shipped"

STATUSES = (OPEN, SHIPPED)

TRANSITIONS = {
    OPEN: {SHIPPED},
    SHIPPED: set(),
}


def can_transition(current: str, target: str) -> bool:
    return target in TRANSITIONS.get(current, set())


def transition(order: dict, target: str) -> dict:
    """Move order to target, stamping "<target>_at", or raise."""
    if not can_transition(order["status"], target):
        raise InvalidTransitionError(order["id"], order["status"], target)
    order["status"] = target
    order[f"{target}_at"] = now_iso()
    return order


# ----------------------------------------------------------------------------
# Creating and looking up orders.
# ----------------------------------------------------------------------------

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


# ----------------------------------------------------------------------------
# Shipping orders.
# ----------------------------------------------------------------------------

def ship_order(store: dict, order_id: str, tracking: str | None = None) -> dict:
    """Mark an open order shipped and take its units out of the warehouse."""
    order = get_order(store, order_id)
    transition(order, SHIPPED)
    lines = order_lines(order)
    consume(store, order["warehouse"], lines)
    order["tracking"] = tracking
    record_event(
        store,
        ORDER_SHIPPED,
        order=order["id"],
        warehouse=order["warehouse"],
        lines=[{"sku": line["sku"], "qty": line["qty"]} for line in lines],
        tracking=tracking,
    )
    return order
