"""Smoke tests for the Base64 command-line utility."""

import subprocess
import sys
import tempfile
from pathlib import Path


SCRIPT = Path(__file__).with_name("base64-tool.py")


def run(*args, input_bytes=None):
    return subprocess.run(
        [sys.executable, str(SCRIPT), *args],
        input=input_bytes,
        capture_output=True,
        check=False,
    )


def test_encode_and_decode_binary_file():
    with tempfile.TemporaryDirectory() as directory:
        source = Path(directory) / "payload.bin"
        source.write_bytes(b"\x00binary\xffpayload")
        encoded = run("encode", str(source))
        assert encoded.returncode == 0
        decoded = run("decode", input_bytes=encoded.stdout)
        assert decoded.returncode == 0
        assert decoded.stdout == source.read_bytes()


def test_stdin_round_trip():
    encoded = run("encode", input_bytes=b"hello")
    assert encoded.returncode == 0
    assert encoded.stdout == b"aGVsbG8="
    decoded = run("decode", input_bytes=encoded.stdout)
    assert decoded.returncode == 0
    assert decoded.stdout == b"hello"


def test_rejects_invalid_base64():
    result = run("decode", input_bytes=b"not!base64")
    assert result.returncode == 1
    assert b"invalid Base64 input" in result.stderr


def test_decode_accepts_ascii_whitespace():
    result = run("decode", input_bytes=b"Y Q==\r\n")
    assert result.returncode == 0
    assert result.stdout == b"a"


def test_decode_still_rejects_non_whitespace_garbage():
    result = run("decode", input_bytes=b"YQ==!")
    assert result.returncode == 1


def test_decode_accepts_tabs_but_rejects_other_controls():
    tabbed = run("decode", input_bytes=b"Y\tQ==")
    assert tabbed.returncode == 0
    assert tabbed.stdout == b"a"

    for control in (b"\v", b"\f"):
        result = run("decode", input_bytes=b"YQ==" + control)
        assert result.returncode == 1



def test_decode_rejects_invalid_padding_and_non_ascii_whitespace():
    for malformed in (b"YQ=", b"YQ====", b"YQ==\\xc2\\xa0"):
        result = run("decode", input_bytes=malformed)
        assert result.returncode == 1
        assert b"invalid Base64 input" in result.stderr


def test_missing_file_is_reported_cleanly():
    result = run("encode", "/definitely/missing/daily-dev-input.bin")
    assert result.returncode == 1
    assert b"base64-tool:" in result.stderr


if __name__ == "__main__":
    test_encode_and_decode_binary_file()
    test_stdin_round_trip()
    test_rejects_invalid_base64()
    test_decode_accepts_ascii_whitespace()
    test_decode_still_rejects_non_whitespace_garbage()
    test_decode_accepts_tabs_but_rejects_other_controls()
    test_decode_rejects_invalid_padding_and_non_ascii_whitespace()
    test_missing_file_is_reported_cleanly()
    print("base64-tool tests passed")
