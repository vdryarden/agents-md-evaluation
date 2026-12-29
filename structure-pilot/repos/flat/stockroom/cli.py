"""Entry point: parse arguments, run one command against the store, print the result."""

import sys

from stockroom.cli_parser import build_parser
from stockroom.errors import StockroomError
from stockroom.output import CommandResult, emit
from stockroom.store_io import load_store, resolve_store_path, save_store
from stockroom.store_schema import empty_store


def _init(path, args) -> CommandResult:
    if path.exists() and not args.force:
        raise StockroomError(f"a store already exists at {path} (use --force to replace it)")
    store = empty_store(args.currency)
    save_store(path, store)
    return CommandResult({"store": str(path), "currency": args.currency}, f"Created {path}")


def run(argv: list[str]) -> int:
    """Run one command; return the process exit code."""
    args = build_parser().parse_args(argv)
    path = resolve_store_path(args.store)
    try:
        if args.command == "init":
            result = _init(path, args)
        else:
            store = load_store(path)
            result = args.handler(store, args)
            if result.changed:
                save_store(path, store)
    except StockroomError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return exc.exit_code
    emit(result, args.json)
    return 0


def main(argv: list[str] | None = None) -> None:
    sys.exit(run(sys.argv[1:] if argv is None else argv))
