"""Tax classes a product can belong to."""


TAX_CLASSES = ("standard", "reduced", "zero")

TAX_CLASS_DESCRIPTIONS = {
    "standard": "taxed at the region's full rate",
    "reduced": "groceries and other goods taxed at the region's reduced rate",
    "zero": "never taxed",
}
