import sys
from pathlib import Path

from queue_harness import QueueHarness


def test_keeps_input_output_directory_and_exit_code(harness: QueueHarness) -> None:
    code: str = "import os, sys; print(sys.stdin.read(), os.getcwd()); print('bad', file=sys.stderr); sys.exit(3)"
    result = harness.run("run", "--", sys.executable, "-c", code, text="hello")
    assert result.returncode == 3
    greeting, directory = result.stdout.strip().split(" ", 1)
    assert greeting == "hello"
    assert Path(directory).resolve() == harness.directory.resolve()
    assert result.stderr == "bad\n"


def test_command_separator_reaches_the_command(harness: QueueHarness) -> None:
    result = harness.run("run", "--", sys.executable, "-c", "import sys; print(sys.argv[1:])", "--", "--memory")
    assert result.stdout.strip() == "['--', '--memory']"


def test_missing_program_gives_its_memory_back(harness: QueueHarness) -> None:
    for _ in range(3):
        result = harness.run("run", "--memory", "256M", "--", "no-such-program")
        assert result.returncode == 127
        assert "no-such-program" in result.stderr


def test_nested_command_does_not_wait_for_its_own_memory(harness: QueueHarness) -> None:
    inner: list[str] = [sys.executable, "-m", "command_queue", "run", "--", sys.executable, "-c", "print('inner')"]
    result = harness.run("run", "--memory", "256M", "--", *inner)
    assert result.stdout.strip() == "inner"


def test_reports_memory_above_the_declared(harness: QueueHarness) -> None:
    code: str = "import time; data = b'x' * (300 * 2**20); time.sleep(0.2)"
    result = harness.run("run", "--memory", "128M", "--", sys.executable, "-c", code)
    assert result.returncode == 0
    assert "declare more with --memory" in result.stderr
    peak: int | None = harness.list_commands()[0].peak_memory_mb
    assert peak is not None and peak >= 300
