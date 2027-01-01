import subprocess
import sys

import psutil
import pytest

from command_queue.server.process_tree import ProcessTree


def launch(code: str) -> subprocess.Popen[bytes]:
    """Start Python code and wait until it has written a line."""
    process: subprocess.Popen[bytes] = subprocess.Popen(
        [sys.executable, "-c", code], stdin=subprocess.PIPE, stdout=subprocess.PIPE
    )
    assert process.stdout is not None
    _ = process.stdout.readline()
    return process


def test_ends_descendants_too() -> None:
    parent: subprocess.Popen[bytes] = launch(
        "import subprocess, sys, time\n"
        + "child = subprocess.Popen([sys.executable, '-c', 'import time; time.sleep(60)'])\n"
        + "print(flush=True); time.sleep(60)"
    )
    tree: ProcessTree = ProcessTree(parent.pid)
    children: list[psutil.Process] = psutil.Process(parent.pid).children(recursive=True)
    assert children
    assert tree.is_running
    tree.terminate()
    _ = parent.communicate(timeout=10)
    _, remaining = psutil.wait_procs(children, timeout=10)
    assert remaining == []
    assert not tree.is_running
    assert tree.measure_memory_mb() == 0


@pytest.mark.skipif(sys.platform == "win32", reason="Windows processes cannot ignore their termination.")
def test_kills_a_process_that_ignores_its_termination(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(ProcessTree, "TERMINATION_GRACE_SECONDS", 0.2)
    process: subprocess.Popen[bytes] = launch(
        "import signal, time; signal.signal(signal.SIGTERM, signal.SIG_IGN); print(flush=True); time.sleep(60)"
    )
    ProcessTree(process.pid).terminate()
    _ = process.communicate(timeout=10)
    assert process.returncode == -9


def test_memory_includes_descendants() -> None:
    hold: str = "data = b'x' * (100 * 2**20)"
    child: str = f"{hold}; print(flush=True); input()"
    parent: subprocess.Popen[bytes] = launch(
        f"import subprocess, sys\n{hold}\n"
        + f"command = [sys.executable, '-c', {child!r}]\n"
        + "child = subprocess.Popen(command, stdin=subprocess.PIPE, stdout=subprocess.PIPE)\n"
        + "child.stdout.readline(); print(flush=True); child.wait()"
    )
    tree: ProcessTree = ProcessTree(parent.pid)
    memory_mb: int = tree.measure_memory_mb()
    tree.terminate()
    _ = parent.communicate(timeout=10)
    assert 200 <= memory_mb < 400


def test_process_that_has_ended_has_no_tree() -> None:
    process: subprocess.Popen[bytes] = launch("print()")
    _ = process.communicate(timeout=10)
    with pytest.raises(psutil.NoSuchProcess):
        _ = ProcessTree(process.pid)
