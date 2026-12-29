Marketing wants "3 for 2" style deals. Add a new promotion kind, `multibuy`, created like this:

```
stockroom promo add CODE --kind multibuy --sku SKU --buy 3 --pay 2 [--min-subtotal AMOUNT] [--expires DATE]
```

- A multibuy code applies to one product. For every full group of `--buy` units of that SKU in the order, the customer pays for only `--pay` of them at the product's unit price. So with 3 for 2 on a 12.50 mug, 7 mugs get 2 groups x 1 free mug = 25.00 off.
- The discount is the order's promotion discount, like the other kinds: it is computed after the tier discount and can never be more than what is left of the subtotal after the tier discount. `--min-subtotal` and `--expires` work as they do for other kinds.
- Using the code on an order without at least one full group of that SKU is an error, in the same way as using a code below its minimum subtotal.
- `--value` is not used by multibuy codes. It is still required for `percent` and `fixed` codes; leaving it out for those must fail with exit code 2 and an `error:` message.
- Validation: the SKU must be an existing product, and `--buy` and `--pay` are whole numbers with `--buy` greater than `--pay` and `--pay` at least 1. Breaking any of these fails with exit code 2 and an `error:` message.
- The promotion as printed by `promo list --json` has `"kind": "multibuy"` and the fields `sku`, `buy` and `pay`. `promo list` without `--json` must still work and show the SKU of multibuy codes.
