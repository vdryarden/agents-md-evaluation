"""Reading and writing the store file."""

import json
import os
from pathlib import Path

from stockroom.errors import StoreError
from stockroom.store_schema import upgrade_store


STORE_ENV = "STOCKROOM_STORE"
DEFAULT_STORE_PATH = "stockroom.json"


def resolve_store_path(path: str | None) -> Path:
    """The --store option, else $STOCKROOM_STORE, else ./stockroom.json."""
    return Path(path or os.environ.get(STORE_ENV) or DEFAULT_STORE_PATH)


def load_store(path: Path) -> dict:
    """Load and upgrade the store at path."""
    if not path.exists():
        raise StoreError(f"no store at {path}; run `stockroom init` first")
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except json.JSONDecodeError as exc:
        raise StoreError(f"store {path} is not valid JSON: {exc}") from None
    if not isinstance(data, dict):
        raise StoreError(f"store {path} does not hold a JSON object")
    return upgrade_store(data)


def save_store(path: Path, store: dict) -> None:
    """Write the store atomically: a temp file next to it, then rename."""
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(path.name + ".tmp")
    tmp.write_text(json.dumps(store, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    os.replace(tmp, path)
