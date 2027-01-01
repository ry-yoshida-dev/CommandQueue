import socket
import stat
import subprocess
import sys

import pytest
from python_queue import JobState
from queue_harness import QueueHarness

from command_queue import Home, Priority
from command_queue.client.connector import Connector
from command_queue.protocol import MessageChannel, Rejected, ResponseEnvelope, RunRequest, ServerAddress


def test_stop_ends_a_running_server_and_starts_none(harness: QueueHarness) -> None:
    result = harness.run("stop")
    assert (result.returncode, result.stdout.strip()) == (0, "No server runs.")
    assert not harness.home.log_path.exists()
    assert harness.run("list").returncode == 0
    result = harness.run("stop")
    assert (result.returncode, result.stdout.strip()) == (0, "Server stopped.")


@pytest.mark.parametrize("arguments", [("cancel", "nothing"), ("prioritize", "nothing", "first")])
def test_unknown_command_cannot_be_changed(harness: QueueHarness, arguments: tuple[str, ...]) -> None:
    result = harness.run(*arguments)
    assert result.returncode == 125
    assert "0 waiting or running commands have an ID starting with 'nothing'" in result.stderr


def test_finished_command_cannot_be_cancelled(harness: QueueHarness) -> None:
    assert harness.run("run", "--", sys.executable, "-c", "").returncode == 0
    job_id: str = harness.list_commands()[0].job_id
    assert harness.run("cancel", job_id).returncode == 125
    assert harness.list_commands()[0].state is JobState.SUCCEEDED


def test_ambiguous_prefix_changes_nothing(harness: QueueHarness) -> None:
    # At least two of 17 hexadecimal identifiers share their first digit.
    request: RunRequest = RunRequest(arguments=["x"], directory="/", priority=Priority.NORMAL, memory_mb=256)
    channels: list[MessageChannel] = [Connector(harness.home).open(request) for _ in range(17)]
    harness.wait_until(lambda: len(harness.list_commands()) == 17)
    digits: list[str] = [view.job_id[0] for view in harness.list_commands()]
    shared: str = next(digit for digit in digits if digits.count(digit) > 1)
    result = harness.run("cancel", shared)
    assert result.returncode == 125
    assert f"{digits.count(shared)} waiting or running commands" in result.stderr
    assert all(view.finished_at is None for view in harness.list_commands())
    for channel in channels:
        channel.close()


def test_list_shows_running_then_waiting_then_latest_finished(harness: QueueHarness) -> None:
    for text in ("old", "new"):
        assert harness.run("run", "--", sys.executable, "-c", f"'{text}'").returncode == 0
    _ = harness.launch_blocker("running", "--memory", "256M")
    harness.wait_until(lambda: harness.read_order() == ["running"])
    for name in ("normal", "first"):
        _ = harness.launch_blocker(name, "--memory", "256M", "--priority", name)
        harness.wait_for_submission(name)
    views = harness.list_commands()
    assert [view.state for view in views] == [
        JobState.RUNNING,
        *[JobState.QUEUED] * 2,
        *[JobState.SUCCEEDED] * 2,
    ]
    assert [view.priority for view in views[1:3]] == [Priority.FIRST, Priority.NORMAL]
    assert [view.arguments[-1] for view in views[3:]] == ["'new'", "'old'"]
    lines: list[str] = harness.run("list", "--finished", "1").stdout.splitlines()
    assert lines[0] == "Memory: 256M of 256M held by running commands"
    assert len(lines) == 2 + 4
    assert lines[-1].startswith(views[3].job_id[:8])


def test_no_more_commands_run_than_the_settings_allow(harness: QueueHarness) -> None:
    _ = harness.home.settings_path.write_text(f"{harness.SETTINGS}max_running_commands: 1\n")
    _ = harness.launch_blocker("one", "--memory", "128M")
    harness.wait_until(lambda: harness.read_order() == ["one"])
    second = harness.launch_blocker("two", "--memory", "128M")
    assert second.stderr is not None
    assert "1 running, 0 ahead" in second.stderr.readline()
    assert harness.read_order() == ["one"]


def test_server_refuses_what_is_no_request(harness: QueueHarness) -> None:
    assert harness.run("list").returncode == 0
    address: ServerAddress = ServerAddress.model_validate_json(harness.home.address_path.read_bytes())
    connection: socket.socket = socket.create_connection((address.HOST, address.port))
    with MessageChannel(connection) as channel:
        connection.sendall(b"GET / HTTP/1.1\n")
        envelope: ResponseEnvelope | None = channel.receive(ResponseEnvelope)
    assert envelope is not None
    assert isinstance(envelope.response, Rejected)
    assert "not valid" in envelope.response.message


def test_second_server_leaves_the_queue_to_the_first(harness: QueueHarness) -> None:
    assert harness.run("list").returncode == 0
    address: str = harness.home.address_path.read_text()
    second: subprocess.CompletedProcess[bytes] = subprocess.run(
        [sys.executable, "-m", "command_queue.server"],
        env=harness.build_environment(),
        capture_output=True,
        timeout=harness.TIMEOUT_SECONDS,
    )
    assert second.returncode == 0
    assert b"Another server runs." in second.stderr
    assert harness.home.address_path.read_text() == address


@pytest.mark.skipif(sys.platform == "win32", reason="Windows has no such permissions.")
def test_only_the_user_can_read_the_token(harness: QueueHarness) -> None:
    assert harness.run("list").returncode == 0
    assert stat.S_IMODE(harness.home.address_path.stat().st_mode) == 0o600
    assert stat.S_IMODE(harness.home.directory.stat().st_mode) == 0o700


def test_home_is_named_by_the_environment(harness: QueueHarness, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.chdir(harness.directory)
    monkeypatch.setenv(Home.ENVIRONMENT_VARIABLE, "elsewhere")
    assert Home.locate().directory.resolve() == harness.directory.resolve() / "elsewhere"
    monkeypatch.delenv(Home.ENVIRONMENT_VARIABLE)
    assert Home.locate().directory.name == ".command-queue"
