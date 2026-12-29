from datetime import date

from stockroom.core.persistence.store import empty_store
from stockroom.reporting.reports import sales_report


def _order(oid, customer, shipped_at, lines, status="shipped"):
    return {
        "id": oid,
        "customer": customer,
        "status": status,
        "shipped_at": shipped_at,
        "quote": {"lines": lines},
    }


def test_groups_and_dates():
    store = empty_store()
    line = {"sku": "A-1", "category": "x", "qty": 2, "amount": 1000, "discount": 100}
    store["orders"] = {
        "SO-00001": _order("SO-00001", "C1", "2026-01-05T10:00:00Z", [line]),
        "SO-00002": _order("SO-00002", "C2", "2026-01-09T10:00:00Z", [dict(line, sku="B-1")]),
        "SO-00003": _order("SO-00003", "C2", None, [line], status="open"),
    }
    report = sales_report(store, date(2026, 1, 1), date(2026, 1, 5))
    assert report["totals"] == {"orders": 1, "units": 2, "revenue": 900}
    report = sales_report(store, None, None, group_by="customer")
    assert [r["key"] for r in report["rows"]] == ["C1", "C2"]
