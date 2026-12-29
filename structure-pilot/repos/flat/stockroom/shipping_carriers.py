"""Carriers and their rate cards.

Each carrier has weight bands: (max grams, price in minor units). The first
band whose max is >= the parcel weight applies; None means no upper limit.
Parcels that leave the warehouse's region pay the carrier's zone surcharge.
"""


CARRIERS = {
    "standard": {
        "bands": [(500, 499), (2000, 899), (5000, 1299), (None, 1999)],
        "zone_surcharge": 300,
    },
    "express": {
        "bands": [(500, 1299), (2000, 1899), (5000, 2599), (None, 3999)],
        "zone_surcharge": 500,
    },
    "pickup": {
        "bands": [(None, 0)],
        "zone_surcharge": 0,
    },
}

DEFAULT_CARRIER = "standard"
