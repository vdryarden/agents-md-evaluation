When a stock count looks wrong, we need to see how it got there. Add a command that lists every change to a product's on-hand count, built from the event log:

```
stockroom stock history SKU [--warehouse CODE]
```

Each entry is one change to the on-hand count of SKU in one warehouse:

- a delivery received into a warehouse: `change` is the quantity received;
- a stock adjustment: `change` is the adjustment (negative for removals);
- a transfer between warehouses: two entries, first the source warehouse (negative `change`), then the destination (positive `change`);
- an order shipping: `change` is minus the quantity of SKU on the order, in the order's warehouse.

Reserving stock for an order (or releasing a reservation) does not change on-hand, so it is not listed. `--warehouse` keeps only that warehouse's entries. An unknown SKU or warehouse fails with exit code 2 and an `error:` message.

With `--json`, print a list in log order (oldest first), each entry shaped like:

```json
{"seq": 12, "at": "2026-03-02T10:00:00Z", "type": "stock_received", "warehouse": "MAIN", "change": 40, "on_hand": 40}
```

`seq`, `at` and `type` are those of the event the change came from, and `on_hand` is that warehouse's on-hand count of SKU right after the change. Without `--json`, print the entries as a table.
