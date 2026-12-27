import sys
from pathlib import Path

import psutil
from python_queue import JobState
from queue_harness import QueueHarness


def test_clients_that_start_together_share_one_server(harness: QueueHarness) -> None:
    clients = [harness.launch("run", "--", sys.executable, "-c", "print('ok')") for _ in range(4)]
    for client in clients:
        output, _ = client.communicate(timeout=harness.TIMEOUT_SECONDS)
        assert output.strip() == "ok"
    assert len(harness.list_commands()) == 4


def test_waiting_command_survives_a_killed_server(harness: QueueHarness) -> None:
    _ = harness.launch_blocker("first", "--memory", "256M")
    harness.wait_until(lambda: harness.read_order() == ["first"])
    _ = harness.launch_blocker("waiting", "--memory", "256M")
    harness.wait_for_submission("waiting")
    for process in psutil.process_iter(["cmdline", "cwd"]):
        if "command_queue.server" in (process.info["cmdline"] or []) and process.info["cwd"] is not None:
            if Path(process.info["cwd"]).resolve() == harness.home.directory.resolve():
                process.kill()
    harness.wait_until(lambda: harness.read_order() == ["first", "waiting"])


def test_history_survives_a_restart(harness: QueueHarness) -> None:
    assert harness.run("run", "--", sys.executable, "-c", "").returncode == 0
    assert harness.run("stop").returncode == 0
    harness.wait_until(lambda: not harness.home.address_path.exists())
    commands = harness.list_commands()
    assert [command.state for command in commands] == [JobState.SUCCEEDED]


def test_idle_server_ends(harness: QueueHarness) -> None:
    settings: str = harness.SETTINGS.replace("idle_shutdown_seconds: 30", "idle_shutdown_seconds: 1")
    _ = harness.home.settings_path.write_text(settings)
    assert harness.run("list").returncode == 0
    harness.wait_until(lambda: not harness.home.address_path.exists())


def test_invalid_settings_are_reported(harness: QueueHarness) -> None:
    _ = harness.home.settings_path.write_text("max_running_commands: 0\n")
    result = harness.run("list")
    _ = harness.home.settings_path.write_text(harness.SETTINGS)
    assert result.returncode == 125
    assert "max_running_commands must be at least 1" in result.stderr
