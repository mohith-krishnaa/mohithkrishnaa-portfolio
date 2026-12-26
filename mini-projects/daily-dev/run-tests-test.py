"""Smoke tests for run-tests.py timeout handling."""

import argparse
import importlib.util
import io
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path
import subprocess
import tempfile
from unittest.mock import patch


RUNNER_PATH = Path(__file__).with_name("run-tests.py")
spec = importlib.util.spec_from_file_location("daily_dev_runner", RUNNER_PATH)
if spec is None or spec.loader is None:
    raise ImportError(f"could not load {RUNNER_PATH}")

runner = importlib.util.module_from_spec(spec)
spec.loader.exec_module(runner)


def test_parse_timeout_accepts_positive_finite_values() -> None:
    assert runner.parse_timeout("0.25") == 0.25
    assert runner.parse_timeout("30") == 30.0
    assert runner.parse_timeout("1e-3") == 0.001


def test_parse_timeout_rejects_invalid_values() -> None:
    for value in ("0", "-1", "nan", "inf", "1e9999", "not-a-number"):
        try:
            runner.parse_timeout(value)
        except argparse.ArgumentTypeError:
            continue
        raise AssertionError(f"Invalid timeout was accepted: {value}")


def test_runner_records_timeout_and_continues() -> None:
    with tempfile.TemporaryDirectory() as directory:
        root = Path(directory)
        first = root / "a-slow-test.py"
        second = root / "b-quick-test.py"
        first.touch()
        second.touch()

        calls = []

        def fake_run(command, cwd, timeout):
            calls.append((command[1], timeout))
            if command[1] == str(first):
                raise subprocess.TimeoutExpired(command, timeout)
            return subprocess.CompletedProcess(command, 0)

        previous_root = runner.ROOT
        runner.ROOT = root
        output = io.StringIO()
        try:
            with patch.object(runner.subprocess, "run", side_effect=fake_run):
                with redirect_stdout(output):
                    status = runner.main(["--timeout", "0.25"])
        finally:
            runner.ROOT = previous_root

    assert status == 1
    assert calls == [(str(first), 0.25), (str(second), 0.25)]
    assert "[TIMEOUT] a-slow-test.py (>0.25s)" in output.getvalue()
    assert "[PASS] b-quick-test.py" in output.getvalue()
    assert "Failed tests: a-slow-test.py" in output.getvalue()


def test_runner_reports_launch_error_and_continues() -> None:
    with tempfile.TemporaryDirectory() as directory:
        root = Path(directory)
        first = root / "a-unlaunchable-test.py"
        second = root / "b-quick-test.py"
        first.touch()
        second.touch()

        def fake_run(command, cwd, timeout):
            if command[1] == str(first):
                raise OSError("permission denied")
            return subprocess.CompletedProcess(command, 0)

        previous_root = runner.ROOT
        runner.ROOT = root
        output = io.StringIO()
        try:
            with patch.object(runner.subprocess, "run", side_effect=fake_run):
                with redirect_stdout(output):
                    status = runner.main([])
        finally:
            runner.ROOT = previous_root

    assert status == 1
    assert "[ERROR] a-unlaunchable-test.py: could not start (permission denied)" in output.getvalue()
    assert "[PASS] b-quick-test.py" in output.getvalue()
    assert "Failed tests: a-unlaunchable-test.py" in output.getvalue()


def test_runner_reports_nonzero_exit_and_continues() -> None:
    with tempfile.TemporaryDirectory() as directory:
        root = Path(directory)
        first = root / "a-failing-test.py"
        second = root / "b-quick-test.py"
        first.touch()
        second.touch()

        def fake_run(command, cwd, timeout):
            code = 2 if command[1] == str(first) else 0
            return subprocess.CompletedProcess(command, code)

        previous_root = runner.ROOT
        runner.ROOT = root
        output = io.StringIO()
        try:
            with patch.object(runner.subprocess, "run", side_effect=fake_run):
                with redirect_stdout(output):
                    status = runner.main([])
        finally:
            runner.ROOT = previous_root

    assert status == 1
    assert "[FAIL] a-failing-test.py (exit code 2)" in output.getvalue()
    assert "[PASS] b-quick-test.py" in output.getvalue()
    assert "Failed tests: a-failing-test.py" in output.getvalue()


def test_runner_uses_default_timeout() -> None:
    with tempfile.TemporaryDirectory() as directory:
        root = Path(directory)
        test_file = root / "a-quick-test.py"
        test_file.touch()
        observed = []

        def fake_run(command, cwd, timeout):
            observed.append(timeout)
            return subprocess.CompletedProcess(command, 0)

        previous_root = runner.ROOT
        runner.ROOT = root
        try:
            with patch.object(runner.subprocess, "run", side_effect=fake_run):
                status = runner.main([])
        finally:
            runner.ROOT = previous_root

    assert status == 0
    assert observed == [runner.DEFAULT_TIMEOUT]


def test_runner_fails_clearly_when_no_tests_exist() -> None:
    with tempfile.TemporaryDirectory() as directory:
        previous_root = runner.ROOT
        runner.ROOT = Path(directory)
        output = io.StringIO()
        try:
            with redirect_stderr(output):
                status = runner.main([])
        finally:
            runner.ROOT = previous_root

    assert status == 1
    assert output.getvalue().strip() == "No smoke tests found."


def test_runner_rejects_invalid_timeout_at_cli_boundary() -> None:
    output = io.StringIO()
    try:
        with redirect_stderr(output):
            runner.main(["--timeout", "nan"])
    except SystemExit as error:
        assert error.code == 2
    else:
        raise AssertionError("Invalid CLI timeout did not exit")

    assert "timeout must be a finite number greater than zero" in output.getvalue()


def test_runner_discovers_tests_in_sorted_order() -> None:
    with tempfile.TemporaryDirectory() as directory:
        root = Path(directory)
        for name in ("z-last-test.py", "a-first-test.py", "m-middle-test.py"):
            (root / name).touch()

        observed = []

        def fake_run(command, cwd, timeout):
            observed.append(Path(command[1]).name)
            return subprocess.CompletedProcess(command, 0)

        previous_root = runner.ROOT
        runner.ROOT = root
        try:
            with patch.object(runner.subprocess, "run", side_effect=fake_run):
                status = runner.main([])
        finally:
            runner.ROOT = previous_root

    assert status == 0
    assert observed == ["a-first-test.py", "m-middle-test.py", "z-last-test.py"]


test_runner_discovers_tests_in_sorted_order()
test_parse_timeout_accepts_positive_finite_values()
test_parse_timeout_rejects_invalid_values()
test_runner_rejects_invalid_timeout_at_cli_boundary()
test_runner_records_timeout_and_continues()
test_runner_reports_launch_error_and_continues()
test_runner_reports_nonzero_exit_and_continues()
test_runner_fails_clearly_when_no_tests_exist()
test_runner_uses_default_timeout()
print("run-tests.py smoke tests passed")
