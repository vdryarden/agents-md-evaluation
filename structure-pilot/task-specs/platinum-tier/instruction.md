We're launching a new top loyalty tier. Add a `platinum` customer tier:

- Platinum customers get a 15% tier discount, applied the same way as the silver and gold discounts.
- Platinum orders ship free with the `standard` carrier, which is also the carrier used when none is given: the quote's `shipping` is 0, while `parcel_weight_g` is still reported as usual. Other carriers (`express`) are charged at their normal rates.
- `platinum` works everywhere a tier is accepted: `customer add --tier platinum`, `customer tier CODE platinum` and `customer list --tier platinum`.

Nothing changes for the existing tiers.
