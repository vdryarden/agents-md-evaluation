"""Shipping cost of an order."""

from stockroom.shipping_carriers import CARRIERS
from stockroom.validation import require_choice


PACKAGING_WEIGHT_G = 50


def parcel_weight(lines: list[dict]) -> int:
    """Weight in grams of the goods plus packaging."""
    return PACKAGING_WEIGHT_G + sum(line["weight_g"] * line["qty"] for line in lines)


def band_price(carrier: str, weight_g: int) -> int:
    require_choice(carrier, CARRIERS, "carrier")
    for max_g, price in CARRIERS[carrier]["bands"]:
        if max_g is None or weight_g <= max_g:
            return price
    raise AssertionError("rate card has no open-ended band")


def shipping_cost(carrier: str, weight_g: int, origin_region: str, destination_region: str) -> int:
    """Price for one parcel of weight_g from origin to destination."""
    cost = band_price(carrier, weight_g)
    if origin_region != destination_region:
        cost += CARRIERS[carrier]["zone_surcharge"]
    return cost
