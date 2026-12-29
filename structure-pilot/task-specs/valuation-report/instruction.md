Our accountant wants to know what the stock we hold is worth. Add a report:

```
stockroom report valuation [--warehouse CODE]
```

It values every stock level with units on hand at the product's current price (on hand x price). Levels with nothing on hand are left out; inactive products are included, since we still hold them. Reserved units count, because they are still in the warehouse. `--warehouse` limits the report to one warehouse.

With `--json` it prints:

```json
{
  "rows": [
    {"warehouse": "MAIN", "sku": "MUG-01", "on_hand": 40, "unit_price": 1250, "value": 50000}
  ],
  "by_warehouse": {"MAIN": 50000},
  "total": 50000
}
```

Amounts are in minor units, like everywhere else. Rows are sorted by warehouse, then SKU. `by_warehouse` has one entry per warehouse that appears in the rows.

Without `--json`, print a table of the rows (amounts formatted as money, like other reports) followed by a line `Total: <amount>`, for example `Total: $500.00`.
