Customers sometimes call off an order before it ships, and right now there is no way to record that. Add a command to cancel an open order:

```
stockroom order cancel ORDER_ID [--reason TEXT]
```

- Only open orders can be cancelled. Cancelling an order that has shipped or is already cancelled must fail the way other invalid commands do (exit code 2, an `error:` message on stderr) and change nothing.
- Cancelling releases the order's reserved stock, so those units become available again in its warehouse. On-hand counts don't change.
- The order's status becomes `cancelled`. The order also records `cancelled_at` (the current time, in the same format as `created_at`) and `cancel_reason` (the `--reason` text, or `null` if none was given).
- `order list --status cancelled` lists cancelled orders.
- The event log gets an `order_cancelled` event whose data has `order` (the order id) and `reason`.
- With `--json`, the command prints the cancelled order in the same shape as `order show --json`. Without it, print a one-line confirmation.
