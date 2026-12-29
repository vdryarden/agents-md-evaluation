# stockroom

Inventory and orders for a small shop, from the command line. Everything lives in
one JSON store file.

```bash
python -m stockroom init
python -m stockroom warehouse add MAIN --name "Main warehouse" --region CA
python -m stockroom product add MUG-01 --name "Coffee mug" --price 12.50 --weight 350 --category kitchen
python -m stockroom stock receive MUG-01 40 --warehouse MAIN
python -m stockroom customer add ACME --name "Acme Corp" --region NY --tier gold
python -m stockroom order quote --customer ACME --warehouse MAIN --line MUG-01:3
python -m stockroom order create --customer ACME --warehouse MAIN --line MUG-01:3
python -m stockroom order ship SO-00001 --tracking 1Z999
python -m stockroom report sales --by category
```

Global options go before the command: `--store PATH` (default `$STOCKROOM_STORE`,
then `./stockroom.json`) and `--json` for machine-readable output. Amounts are held
in minor units (cents) and shown in the store's currency. Set `STOCKROOM_NOW` to an
ISO timestamp to freeze the clock.

Run `python -m stockroom --help` (or `<command> --help`) for every command.

## Development

Python 3.12+, no dependencies. Run the tests with `python -m pytest`.
