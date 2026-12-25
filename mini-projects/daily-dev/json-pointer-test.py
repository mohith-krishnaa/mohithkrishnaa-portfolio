"""Smoke tests for JSON Pointer selection."""

import subprocess
import sys
import tempfile
from pathlib import Path


SCRIPT = Path(__file__).with_name("json-pointer.py")


def run(pointer, data, *extra):
    return subprocess.run(
        [sys.executable, str(SCRIPT), pointer, *extra],
        input=data,
        text=True,
        capture_output=True,
        check=False,
    )


def test_object_and_array_selection():
    result = run("/users/1/name", '{"users":[{"name":"A"},{"name":"B"}]}')
    assert result.returncode == 0
    assert result.stdout == '"B"\n'


def test_escaped_tokens_and_root_pointer():
    result = run("/a~1b/~0key", '{"a/b":{"~key":42}}')
    assert result.returncode == 0
    assert result.stdout == "42\n"
    root = run("", '{"ok":true}')
    assert root.returncode == 0
    assert json_equivalent(root.stdout, {"ok": True})


def test_rejects_bad_pointer_and_missing_values():
    invalid_pointers = (
        "users/0", "/missing", "/items/01", "/items/-",
        "/items/+1", "/items/١", "/bad~2escape",
    )
    for pointer in invalid_pointers:
        result = run(pointer, '{"items":[1]}')
        assert result.returncode == 1
        assert "json-pointer:" in result.stderr
        assert "Traceback" not in result.stderr


def test_reads_file_and_rejects_nonstandard_constant():
    with tempfile.TemporaryDirectory() as directory:
        source = Path(directory) / "data.json"
        source.write_text('{"value":7}', encoding="utf-8")
        result = subprocess.run(
            [sys.executable, str(SCRIPT), "/value", str(source)],
            text=True,
            capture_output=True,
            check=False,
        )
        assert result.returncode == 0
        assert result.stdout == "7\n"
    invalid = run("", '{"value":NaN}')
    assert invalid.returncode == 1


def json_equivalent(text, expected):
    import json
    return json.loads(text) == expected


def test_deeply_nested_json_fails_cleanly():
    deeply_nested = "[" * 2000 + "0" + "]" * 2000
    result = run("", deeply_nested)
    assert result.returncode == 1
    assert "json-pointer:" in result.stderr
    assert "Traceback" not in result.stderr


def test_uri_fragment_form():
    result = run("#/a~1b", '{"a/b":"fragment value"}')
    assert result.returncode == 0
    assert result.stdout == '"fragment value"\n'
    unicode_result = run("#/%E2%9C%93", '{"✓":true}')
    assert unicode_result.returncode == 0
    assert unicode_result.stdout == "true\n"


def test_rejects_malformed_uri_fragment():
    for pointer in ("#/%", "#/%GG", "#/%FF"):
        result = run(pointer, '{"key":1}')
        assert result.returncode == 1
        assert "json-pointer:" in result.stderr
        assert "Traceback" not in result.stderr



def test_deeply_nested_output_fails_cleanly():
    nested = "[" * 950 + "0" + "]" * 950
    result = run("", nested)
    assert result.returncode == 1
    assert "json-pointer:" in result.stderr
    assert "Traceback" not in result.stderr

if __name__ == "__main__":
    test_object_and_array_selection()
    test_escaped_tokens_and_root_pointer()
    test_rejects_bad_pointer_and_missing_values()
    test_reads_file_and_rejects_nonstandard_constant()
    test_deeply_nested_json_fails_cleanly()
    test_uri_fragment_form()
    test_rejects_malformed_uri_fragment()
    test_deeply_nested_output_fails_cleanly()
    print("json-pointer tests passed")
