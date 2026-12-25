"""Select a value from JSON using an RFC 6901 JSON Pointer."""

import argparse
import json
from pathlib import Path
import sys
from urllib.parse import unquote_to_bytes


def reject_constant(value: str):
    raise ValueError(f"non-standard JSON constant: {value}")


def resolve_pointer(document, pointer: str):
    if pointer.startswith("#"):
        fragment = pointer[1:]
        for index, char in enumerate(fragment):
            if char == "%" and (
                index + 2 >= len(fragment)
                or any(digit not in "0123456789abcdefABCDEF" for digit in fragment[index + 1:index + 3])
            ):
                raise ValueError("invalid percent escape in JSON Pointer fragment")
        try:
            pointer = unquote_to_bytes(fragment).decode("utf-8")
        except UnicodeDecodeError as error:
            raise ValueError("JSON Pointer fragment is not valid UTF-8") from error

    if pointer == "":
        return document
    if not pointer.startswith("/"):
        raise ValueError("JSON Pointer must be empty or start with '/'")

    current = document
    for raw_token in pointer[1:].split("/"):
        index = 0
        while index < len(raw_token):
            if raw_token[index] == "~":
                if index + 1 >= len(raw_token) or raw_token[index + 1] not in "01":
                    raise ValueError("invalid '~' escape in JSON Pointer")
                index += 2
            else:
                index += 1
        token = raw_token.replace("~1", "/").replace("~0", "~")

        if isinstance(current, dict):
            if token not in current:
                raise ValueError(f"object key not found: {token!r}")
            current = current[token]
        elif isinstance(current, list):
            if not token.isascii() or not token.isdecimal():
                raise ValueError(f"invalid array index: {token!r}")
            if len(token) > 1 and token.startswith("0"):
                raise ValueError(f"array index has a leading zero: {token!r}")
            position = int(token)
            if position >= len(current):
                raise ValueError(f"array index out of range: {token!r}")
            current = current[position]
        else:
            raise ValueError(f"cannot traverse into {type(current).__name__}")
    return current


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("pointer", help="RFC 6901 pointer; use '' for the whole document")
    parser.add_argument("file", nargs="?", help="JSON file (default: stdin)")
    args = parser.parse_args(argv)

    try:
        source = Path(args.file).read_text(encoding="utf-8") if args.file else sys.stdin.read()
        document = json.loads(source, parse_constant=reject_constant)
        selected = resolve_pointer(document, args.pointer)
        output = json.dumps(selected, ensure_ascii=False, indent=2, allow_nan=False)
    except (OSError, UnicodeError, json.JSONDecodeError, ValueError, RecursionError) as error:
        print(f"json-pointer: {error}", file=sys.stderr)
        return 1

    print(output)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
