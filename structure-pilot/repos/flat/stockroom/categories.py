"""Product categories: free-form names normalised to slugs."""

import re


DEFAULT_CATEGORY = "general"


def normalize_category(text: str | None) -> str:
    """"  Home & Garden " -> "home-garden". Empty means the default category."""
    if text is None or not str(text).strip():
        return DEFAULT_CATEGORY
    slug = re.sub(r"[^a-z0-9]+", "-", str(text).lower()).strip("-")
    return slug or DEFAULT_CATEGORY


def category_counts(store: dict) -> dict[str, int]:
    """Number of active products in each category, sorted by category."""
    counts: dict[str, int] = {}
    for product in store["products"].values():
        if product.get("active", True):
            counts[product["category"]] = counts.get(product["category"], 0) + 1
    return dict(sorted(counts.items()))
