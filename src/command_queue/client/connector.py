import os
import socket
import subprocess
import sys
import time
from contextlib import suppress
from typing import ClassVar

from ..home import Home
from ..protocol import MessageChannel, Request, RequestEnvelope, ServerAddress
from .server_start_error import ServerStartError


class Connector:
    """Opens connections to the server of this machine and starts it when none runs."""

    START_TIMEOUT_SECONDS: ClassVar[float] = 20.0
    POLL_SECONDS: ClassVar[float] = 0.05
    LOG_TAIL_CHARACTERS: ClassVar[int] = 2000

    def __init__(self, home: Home) -> None:
        """
        Use the server of a user.

        Parameters
        ----------
        home : Home
            Directory where the server writes its address.
        """
        self._home: Home = home

    def open(self, request: Request) -> MessageChannel:
        """
        Send a request, starting the server if needed.

        Parameters
        ----------
        request : Request
            Request.

        Returns
        -------
        MessageChannel
            Connection on which the server answers.

        Raises
        ------
        ServerStartError
            If the server does not start.
        """
        channel: MessageChannel | None = self.open_existing(request)
        if channel is not None:
            return channel
        self._home.prepare()
        process: subprocess.Popen[bytes] = self._launch()
        deadline: float = time.monotonic() + self.START_TIMEOUT_SECONDS
        while time.monotonic() < deadline:
            # Looked at before connecting: a server ends well when it finds another one, which then answers.
            exit_code: int | None = process.poll()
            channel = self.open_existing(request)
            if channel is not None:
                return channel
            if exit_code == 0:
                # The other one was about to end.
                process = self._launch()
            elif exit_code is not None:
                break
            time.sleep(self.POLL_SECONDS)
        log: str = self._home.log_path.read_text(encoding="utf-8", errors="replace")
        raise ServerStartError(
            f"The server did not start. End of {self._home.log_path}:\n{log[-self.LOG_TAIL_CHARACTERS :]}"
        )

    def open_existing(self, request: Request) -> MessageChannel | None:
        """
        Send a request if a server runs.

        Parameters
        ----------
        request : Request
            Request.

        Returns
        -------
        MessageChannel | None
            Connection on which the server answers, or ``None`` if no server runs.
        """
        # A server that ends removes its address and stops listening at any moment.
        with suppress(OSError):
            address: ServerAddress = ServerAddress.model_validate_json(self._home.address_path.read_bytes())
            channel: MessageChannel = MessageChannel(socket.create_connection((address.HOST, address.port)))
            if channel.send(RequestEnvelope(token=address.token, request=request)):
                return channel
            channel.close()
        return None

    def _launch(self) -> subprocess.Popen[bytes]:
        command: list[str] = [sys.executable, "-m", "command_queue.server"]
        environment: dict[str, str] = {**os.environ, Home.ENVIRONMENT_VARIABLE: str(self._home.directory)}
        with self._home.log_path.open("ab") as log:
            # Detached, as the server outlives the command, and often the terminal, that started it.
            if sys.platform == "win32":
                return subprocess.Popen(
                    command,
                    cwd=self._home.directory,
                    env=environment,
                    stdin=subprocess.DEVNULL,
                    stdout=log,
                    stderr=log,
                    creationflags=subprocess.CREATE_NO_WINDOW | subprocess.CREATE_NEW_PROCESS_GROUP,
                )
            return subprocess.Popen(
                command,
                cwd=self._home.directory,
                env=environment,
                stdin=subprocess.DEVNULL,
                stdout=log,
                stderr=log,
                start_new_session=True,
            )
