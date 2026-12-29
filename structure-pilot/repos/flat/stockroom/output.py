"""What a command returns and how the CLI prints it."""

import json
from dataclasses import dataclass


@dataclass
class CommandResult:
    """data is printed as JSON with --json; text is printed otherwise.

    changed tells the CLI to save the store after the command.
    """

    data: object
    text: str
    changed: bool = False


def to_json(data: object) -> str:
    return json.dumps(data, indent=2, sort_keys=True, ensure_ascii=False)


def emit(result: CommandResult, as_json: bool) -> None:
    print(to_json(result.data) if as_json else result.text)
