import json
import signal
import socket
import sys
from collections.abc import Callable
from pathlib import Path

import pytest
from python_queue import JobState
from queue_harness import QueueHarness
from stub_server import StubServer

from command_queue import Home, Priority
from command_queue.client import QueueClient, RequestRejectedError
from command_queue.protocol import RunRequest


@pytest.fixture
def home(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Home:
    # The tests may themselves run as a command of the queue of this machine.
    monkeypatch.delenv("COMMAND_QUEUE_JOB_ID", raising=False)
    return Home(tmp_path)


def reply(kind: str) -> Callable[[socket.socket], None]:
    line: bytes = json.dumps({"response": {"kind": kind}}).encode() + b"\n"
    return lambda connection: connection.sendall(line)


def request_run() -> RunRequest:
    return RunRequest(arguments=["no-such-program"], directory="/", priority=Priority.NORMAL, memory_mb=None)


def test_command_is_submitted_three_times_to_a_server_that_keeps_ending(home: Home) -> None:
    server: StubServer = StubServer(home, lambda _: None)
    with pytest.raises(RequestRejectedError, match="each time"):
        _ = QueueClient(home).run(request_run())
    server.close()
    assert server.request_count == 3


def test_answer_that_does_not_belong_to_the_request_is_refused(home: Home) -> None:
    server: StubServer = StubServer(home, reply("done"))
    client: QueueClient = QueueClient(home)
    with pytest.raises(RequestRejectedError, match="Unexpected answer"):
        _ = client.run(request_run())
    with pytest.raises(RequestRejectedError, match="did not answer"):
        _ = client.list_commands(1)
    server.close()


def test_answer_of_another_version_is_refused(home: Home) -> None:
    server: StubServer = StubServer(home, reply("unheard-of"))
    with pytest.raises(RequestRejectedError, match="client and server may differ"):
        _ = QueueClient(home).list_commands(1)
    server.close()


def test_server_that_ends_without_an_answer_is_reported(home: Home) -> None:
    server: StubServer = StubServer(home, lambda _: None)
    with pytest.raises(RequestRejectedError, match="did not answer"):
        _ = QueueClient(home).stop_server()
    server.close()


def test_command_of_another_command_runs_without_a_server(home: Home, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("COMMAND_QUEUE_JOB_ID", "outer")
    assert QueueClient(home).run(request_run()) == 127
    assert list(home.directory.iterdir()) == []


@pytest.mark.skipif(sys.platform == "win32", reason="Windows cannot send SIGINT to one process.")
def test_interrupted_client_drops_its_waiting_command(harness: QueueHarness) -> None:
    _ = harness.launch_blocker("first", "--memory", "256M")
    harness.wait_until(lambda: harness.read_order() == ["first"])
    waiting = harness.launch_blocker("waiting", "--memory", "256M")
    harness.wait_for_submission("waiting")
    waiting.send_signal(signal.SIGINT)
    assert waiting.wait(harness.TIMEOUT_SECONDS) == 130

    def is_dropped() -> bool:
        view = harness.find("waiting")
        return view is not None and view.state is JobState.CANCELLED

    harness.wait_until(is_dropped)


@pytest.mark.skipif(sys.platform == "win32", reason="Windows cannot send SIGINT to one process.")
def test_interrupted_client_waits_for_the_running_command(harness: QueueHarness) -> None:
    client = harness.launch_blocker("running")
    harness.wait_until(lambda: harness.read_order() == ["running"])
    client.send_signal(signal.SIGINT)
    harness.release()
    assert client.wait(harness.TIMEOUT_SECONDS) == 0
