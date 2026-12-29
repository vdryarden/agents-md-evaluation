"""The priced breakdown of an order, shown by `order quote` and stored on orders."""

from dataclasses import asdict, dataclass, field


@dataclass
class Quote:
    """All amounts are in minor units of currency.

    lines carry, besides the product fields, "discount" (their share of the
    order's discounts) and "tax".
    """

    currency: str
    lines: list[dict]
    subtotal: int
    tier_discount: int = 0
    promotion: str | None = None
    promotion_discount: int = 0
    carrier: str = "standard"
    parcel_weight_g: int = 0
    shipping: int = 0
    tax: int = 0
    notes: list[str] = field(default_factory=list)

    @property
    def discount(self) -> int:
        return self.tier_discount + self.promotion_discount

    @property
    def total(self) -> int:
        return self.subtotal - self.discount + self.shipping + self.tax

    def to_dict(self) -> dict:
        data = asdict(self)
        data["discount"] = self.discount
        data["total"] = self.total
        return data


def quote_from_dict(data: dict) -> Quote:
    """Rebuild a Quote stored on an order."""
    fields = {k: v for k, v in data.items() if k not in ("discount", "total")}
    return Quote(**fields)
