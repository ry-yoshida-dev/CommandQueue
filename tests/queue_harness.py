import os
import subprocess
import sys
import time
from collections.abc import Callable
from pathlib import Path

from command_queue import Home
from command_queue.client import QueueClient, RequestRejectedError
from command_queue.protocol import CancelRequest, CommandView


class QueueHarness:
    """A queue of its own with room for two commands of 128 MB, used through the real command line."""

    SETTINGS: str = "memory_capacity_mb: 256\ndefault_memory_mb: 128\nidle_shutdown_seconds: 30\n"
    TIMEOUT_SECONDS: float = 30.0

    def __init__(self, directory: Path) -> None:
        self.directory: Path = directory
        self.home: Home = Home(directory / "home")
        self.home.prepare()
        _ = self.home.settings_path.write_text(self.SETTINGS, encoding="utf-8")
        self.client: QueueClient = QueueClient(self.home)
        self._processes: list[subprocess.Popen[str]] = []

    def build_environment(self) -> dict[str, str]:
        environment: dict[str, str] = {**os.environ, Home.ENVIRONMENT_VARIABLE: str(self.home.directory)}
        # The tests may themselves run as a command of the queue of this machine.
        _ = environment.pop("COMMAND_QUEUE_JOB_ID", None)
        return environment

    def launch(self, *arguments: str) -> subprocess.Popen[str]:
        process: subprocess.Popen[str] = subprocess.Popen(
            [sys.executable, "-m", "command_queue", *arguments],
            cwd=self.directory,
            env=self.build_environment(),
            stdin=subprocess.PIPE,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
        )
        self._processes.append(process)
        return process

    def run(self, *arguments: str, text: str = "") -> subprocess.CompletedProcess[str]:
        process: subprocess.Popen[str] = self.launch(*arguments)
        output, error = process.communicate(text, timeout=self.TIMEOUT_SECONDS)
        return subprocess.CompletedProcess(process.args, process.returncode, output, error)

    def launch_blocker(self, name: str, *options: str) -> subprocess.Popen[str]:
        """Start a command that notes its name in ``order.txt`` and ends once ``release`` exists."""
        code: str = (
            "import pathlib, time\n"
            + f"with open('order.txt', 'a') as file: file.write('{name}\\n')\n"
            + "while not pathlib.Path('release').exists(): time.sleep(0.02)"
        )
        return self.launch("run", *options, "--", sys.executable, "-c", code)

    def release(self) -> None:
        (self.directory / "release").touch()

    def read_order(self) -> list[str]:
        path: Path = self.directory / "order.txt"
        return path.read_text().split() if path.exists() else []

    def list_commands(self) -> list[CommandView]:
        return self.client.list_commands(finished_count=20).commands

    def find(self, name: str) -> CommandView | None:
        return next((view for view in self.list_commands() if f"'{name}\\n'" in view.arguments[-1]), None)

    def wait_for_submission(self, name: str) -> None:
        self.wait_until(lambda: self.find(name) is not None)

    def wait_until(self, condition: Callable[[], bool]) -> None:
        deadline: float = time.monotonic() + self.TIMEOUT_SECONDS
        while not condition():
            if time.monotonic() > deadline:
                raise TimeoutError("The condition did not come true.")
            time.sleep(0.05)

    def shut_down(self) -> None:
        self.release()
        for view in self.list_commands():
            if view.finished_at is None:
                try:
                    self.client.change(CancelRequest(job_id_prefix=view.job_id))
                except RequestRejectedError:
                    # It ended in the meantime.
                    continue
        for process in self._processes:
            _ = process.communicate(timeout=self.TIMEOUT_SECONDS)
        # Asked again until the address is gone: a server that a client launched late may replace the stopped one.
        # Windows cannot delete the directory while a server still has its files open.
        self.wait_until(lambda: self._try_stop() and not self.home.address_path.exists())

    def _try_stop(self) -> bool:
        try:
            _ = self.client.stop_server()
        except RequestRejectedError:
            return False
        return True
