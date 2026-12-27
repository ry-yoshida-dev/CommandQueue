import json
import sys

import psutil
import pytest
from python_queue import JobState
from queue_harness import QueueHarness


def test_cancelling_a_waiting_command_ends_its_client(harness: QueueHarness) -> None:
    _ = harness.launch_blocker("first", "--memory", "256M")
    harness.wait_until(lambda: harness.read_order() == ["first"])
    waiting = harness.launch_blocker("waiting", "--memory", "256M")
    harness.wait_for_submission("waiting")
    view = harness.find("waiting")
    assert view is not None
    assert harness.run("cancel", view.job_id[:8]).returncode == 0
    assert waiting.wait(harness.TIMEOUT_SECONDS) == 125
    assert harness.read_order() == ["first"]


def test_cancelling_a_running_command_ends_its_process(harness: QueueHarness) -> None:
    running = harness.launch_blocker("running")
    harness.wait_until(lambda: harness.read_order() == ["running"])
    view = harness.find("running")
    assert view is not None
    assert harness.run("cancel", view.job_id).returncode == 0
    assert running.wait(harness.TIMEOUT_SECONDS) != 0


def test_waiting_command_of_a_killed_client_is_dropped(harness: QueueHarness) -> None:
    _ = harness.launch_blocker("first", "--memory", "256M")
    harness.wait_until(lambda: harness.read_order() == ["first"])
    waiting = harness.launch_blocker("waiting", "--memory", "256M")
    harness.wait_for_submission("waiting")
    waiting.kill()

    def is_dropped() -> bool:
        view = harness.find("waiting")
        return view is not None and view.state is JobState.CANCELLED

    harness.wait_until(is_dropped)


@pytest.mark.skipif(sys.platform == "win32", reason="Windows ends the command with a client started this way.")
def test_memory_stays_taken_while_the_command_of_a_killed_client_runs(harness: QueueHarness) -> None:
    client = harness.launch_blocker("orphan", "--memory", "256M")
    harness.wait_until(lambda: harness.read_order() == ["orphan"])
    children: list[psutil.Process] = psutil.Process(client.pid).children()
    client.kill()
    _ = client.wait(harness.TIMEOUT_SECONDS)
    next_command = harness.launch_blocker("next", "--memory", "256M")
    assert next_command.stderr is not None
    assert "1 running" in next_command.stderr.readline()
    assert children[0].is_running()
    harness.release()
    harness.wait_until(lambda: harness.read_order() == ["orphan", "next"])


@pytest.mark.skipif(sys.platform == "win32", reason="Windows has no SIGTERM to forward.")
def test_termination_of_the_client_reaches_the_command(harness: QueueHarness) -> None:
    client = harness.launch_blocker("running")
    harness.wait_until(lambda: harness.read_order() == ["running"])
    client.terminate()
    assert client.wait(harness.TIMEOUT_SECONDS) == 143


def test_server_refuses_to_stop_while_a_command_runs(harness: QueueHarness) -> None:
    _ = harness.launch_blocker("running")
    harness.wait_until(lambda: harness.read_order() == ["running"])
    result = harness.run("stop")
    assert result.returncode == 125
    assert "Commands wait or run" in result.stderr


def test_wrong_token_is_rejected(harness: QueueHarness) -> None:
    assert harness.run("list").returncode == 0
    address: dict[str, str | int] = json.loads(harness.home.address_path.read_text())
    genuine: str = harness.home.address_path.read_text()
    _ = harness.home.address_path.write_text(json.dumps({**address, "token": "wrong"}))
    result = harness.run("list")
    _ = harness.home.address_path.write_text(genuine)
    assert result.returncode == 125
    assert "token" in result.stderr
