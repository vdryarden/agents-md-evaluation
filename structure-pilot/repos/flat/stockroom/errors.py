"""Exception types raised by stockroom operations.

Every error the CLI should report to the user derives from StockroomError. The
CLI prints the message to stderr and exits with the error's exit code.
"""


class StockroomError(Exception):
    """Base class for errors that are reported to the user."""

    exit_code = 2


class NotFoundError(StockroomError):
    """A record (product, warehouse, order, ...) does not exist."""

    def __init__(self, kind: str, key: str) -> None:
        super().__init__(f"{kind} not found: {key}")
        self.kind = kind
        self.key = key


class AlreadyExistsError(StockroomError):
    """A record with the same key already exists."""

    def __init__(self, kind: str, key: str) -> None:
        super().__init__(f"{kind} already exists: {key}")
        self.kind = kind
        self.key = key


class ValidationError(StockroomError):
    """User input is malformed or out of range."""


class InsufficientStockError(StockroomError):
    """A warehouse does not have enough available units of a SKU."""

    def __init__(self, sku: str, warehouse: str, requested: int, available: int) -> None:
        super().__init__(
            f"insufficient stock for {sku} in {warehouse}: "
            f"requested {requested}, available {available}"
        )
        self.sku = sku
        self.warehouse = warehouse
        self.requested = requested
        self.available = available


class InvalidTransitionError(StockroomError):
    """An order cannot move from its current status to the requested one."""

    def __init__(self, order_id: str, current: str, target: str) -> None:
        super().__init__(f"order {order_id} cannot go from {current} to {target}")
        self.order_id = order_id
        self.current = current
        self.target = target


class StoreError(StockroomError):
    """The store file is missing, unreadable or from an unknown schema."""
