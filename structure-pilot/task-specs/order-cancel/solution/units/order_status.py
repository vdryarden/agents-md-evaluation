"""Order statuses and the moves allowed between them.

open     created; its stock is reserved in the order's warehouse
shipped  handed to the carrier; its stock has left the warehouse
cancelled  called off before shipping; its reservation was released
"""

from stockroom.clock import now_iso
from stockroom.errors import InvalidTransitionError

OPEN = "open"
SHIPPED = "shipped"
CANCELLED = "cancelled"

STATUSES = (OPEN, SHIPPED, CANCELLED)

TRANSITIONS = {
    OPEN: {SHIPPED, CANCELLED},
    SHIPPED: set(),
    CANCELLED: set(),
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
