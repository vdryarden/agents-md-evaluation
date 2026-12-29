The low-stock report (`stockroom report low-stock`) misses products that are about to run out. For example, a warehouse with 40 mugs on hand, 38 of them reserved for open orders, has only 2 mugs left to sell, but the report with the default threshold of 5 doesn't list them.

Fix the report so a stock level is listed when the units still available (on hand minus reserved) are at or below the threshold. Everything else about the report (its options, the fields of each row, the sort order, skipping inactive products) stays the same.
