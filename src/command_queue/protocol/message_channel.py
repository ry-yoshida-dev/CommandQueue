import socket
from io import BufferedReader
from threading import Lock
from types import TracebackType
from typing import ClassVar, Self

from pydantic import BaseModel


class MessageChannel:
    """Connection that carries one JSON message per line; several threads may send."""

    MAX_MESSAGE_BYTES: ClassVar[int] = 16 * 2**20

    def __init__(self, connection: socket.socket) -> None:
        """
        Take over a connection.

        Parameters
        ----------
        connection : socket.socket
            Connected socket, closed with the channel.
        """
        self._connection: socket.socket = connection
        self._reader: BufferedReader = connection.makefile("rb")
        self._send_lock: Lock = Lock()

    def send(self, message: BaseModel) -> bool:
        """
        Send a message.

        Parameters
        ----------
        message : BaseModel
            Message.

        Returns
        -------
        bool
            Whether the connection still took it.
        """
        line: bytes = message.model_dump_json().encode() + b"\n"
        try:
            with self._send_lock:
                self._connection.sendall(line)
        except OSError:
            return False
        return True

    def receive[MessageT: BaseModel](self, message_type: type[MessageT]) -> MessageT | None:
        """
        Wait for the next message.

        Parameters
        ----------
        message_type : type[MessageT]
            Expected type.

        Returns
        -------
        MessageT | None
            Message, or ``None`` once the other side is gone.

        Raises
        ------
        ValueError
            If the message is not of the type.
        """
        try:
            line: bytes = self._reader.readline(self.MAX_MESSAGE_BYTES)
        except OSError:
            return None
        if not line.endswith(b"\n"):
            return None
        return message_type.model_validate_json(line)

    def close(self) -> None:
        """Close the connection."""
        self._reader.close()
        self._connection.close()

    def __enter__(self) -> Self:
        return self

    def __exit__(
        self, error_type: type[BaseException] | None, error: BaseException | None, traceback: TracebackType | None
    ) -> None:
        self.close()
