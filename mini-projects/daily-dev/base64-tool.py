"""Encode or decode Base64 data from a file or standard input."""

import argparse
import base64
import binascii
from pathlib import Path
import sys


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("mode", choices=("encode", "decode"))
    parser.add_argument("file", nargs="?", help="input file (default: stdin)")
    args = parser.parse_args(argv)

    try:
        data = Path(args.file).read_bytes() if args.file else sys.stdin.buffer.read()
        result = (
            base64.b64encode(data)
            if args.mode == "encode"
            else base64.b64decode(data.translate(None, b" \\t\\r\\n"), validate=True)
        )
    except OSError as error:
        print(f"base64-tool: {error}", file=sys.stderr)
        return 1
    except (binascii.Error, ValueError) as error:
        print(f"base64-tool: invalid Base64 input: {error}", file=sys.stderr)
        return 1

    sys.stdout.buffer.write(result)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
