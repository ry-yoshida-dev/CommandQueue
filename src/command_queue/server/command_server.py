import hmac
import logging
import os
import secrets
import socket
import time
from contextlib import suppress
from pathlib import Path
from threading import Event, Lock, Thread
from typing import ClassVar

from filelock import BaseFileLock, FileLock, Timeout
from python_queue import SqliteJobStore

from ..home import Home
from ..protocol import (
    CancelRequest,
    ListRequest,
    MessageChannel,
    PrioritizeRequest,
    ProcessReport,
    Rejected,
    Request,
    RequestCompleted,
    RequestEnvelope,
    Response,
    ResponseEnvelope,
    RunRequest,
    ServerAddress,
    StopRequest,
)
from ..settings import Settings
from .command_board import CommandBoard

LOGGER: logging.Logger = logging.getLogger(__name__)


class CommandServer:
    """
    Process that shares out the memory of this machine among the commands of all its clients.

    It listens on the loopback interface only and expects the token it writes to the home directory. A lock lets only
    one server run; it ends with the process, however that ends.
    """

    ACCEPT_TIMEOUT_SECONDS: ClassVar[float] = 0.5
    LOCK_POLL_SECONDS: ClassVar[float] = 0.05

    def __init__(self, home: Home, settings: Settings) -> None:
        """
        Prepare the server.

        Parameters
        ----------
        home : Home
            Directory of the database and the address.
        settings : Settings
            Limits of this machine.
        """
        self._home: Home = home
        self._settings: Settings = settings
        self._token: str = secrets.token_hex(32)
        self._stop_event: Event = Event()
        self._connection_count: int = 0
        self._connection_lock: Lock = Lock()

    def serve(self) -> None:
        """Serve until asked to stop or idle for too long; return at once if another server runs."""
        lock: BaseFileLock = FileLock(self._home.lock_path)
        if not self._acquire(lock):
            LOGGER.info("Another server runs.")
            return
        try:
            self._serve_alone()
        finally:
            lock.release()

    def _acquire(self, lock: BaseFileLock) -> bool:
        while True:
            with suppress(Timeout):
                _ = lock.acquire(blocking=False)
                return True
            # The holder writes its address once it listens, and removes it before it gives the lock back.
            if self._home.address_path.exists():
                return False
            time.sleep(self.LOCK_POLL_SECONDS)

    def _serve_alone(self) -> None:
        with SqliteJobStore(self._home.database_path) as store:
            board: CommandBoard = CommandBoard(store, self._settings)
            board.start()
            try:
                with socket.create_server((ServerAddress.HOST, 0)) as listener:
                    listener.settimeout(self.ACCEPT_TIMEOUT_SECONDS)
                    port: int = listener.getsockname()[1]
                    self._write_address(ServerAddress(port=port, token=self._token))
                    LOGGER.info("Listening on port %s.", port)
                    try:
                        self._accept_connections(listener, board)
                    finally:
                        self._home.address_path.unlink(missing_ok=True)
            finally:
                board.stop()
        LOGGER.info("Stopped.")

    def _accept_connections(self, listener: socket.socket, board: CommandBoard) -> None:
        last_active_at: float = time.monotonic()
        while not self._stop_event.is_set():
            # An accept that times out is how the loop gets to look at the clock.
            with suppress(TimeoutError):
                connection, _ = listener.accept()
                connection.settimeout(None)
                with self._connection_lock:
                    self._connection_count += 1
                Thread(target=self._handle, args=(connection, board), name="connection", daemon=True).start()
            with self._connection_lock:
                is_connected: bool = self._connection_count > 0
            if is_connected:
                last_active_at = time.monotonic()
            elif time.monotonic() - last_active_at >= self._settings.idle_shutdown_seconds:
                if board.is_idle:
                    return
                last_active_at = time.monotonic()

    def _handle(self, connection: socket.socket, board: CommandBoard) -> None:
        try:
            with MessageChannel(connection) as channel:
                try:
                    envelope: RequestEnvelope | None = channel.receive(RequestEnvelope)
                except ValueError:
                    self._answer(channel, Rejected(message="The request is not valid; client and server may differ."))
                    return
                if envelope is None:
                    return
                if not hmac.compare_digest(envelope.token.encode(), self._token.encode()):
                    self._answer(channel, Rejected(message="The token is wrong."))
                    return
                self._serve_request(envelope.request, channel, board)
        except Exception:
            LOGGER.exception("A connection failed.")
        finally:
            with self._connection_lock:
                self._connection_count -= 1

    def _serve_request(self, request: Request, channel: MessageChannel, board: CommandBoard) -> None:
        match request:
            case RunRequest():
                self._follow_command(request, channel, board)
            case ListRequest():
                self._answer(channel, board.list_commands(request.finished_count))
            case CancelRequest():
                try:
                    board.cancel(request.job_id_prefix)
                except LookupError as error:
                    self._answer(channel, Rejected(message=str(error)))
                    return
                self._answer(channel, RequestCompleted())
            case PrioritizeRequest():
                try:
                    board.prioritize(request.job_id_prefix, request.priority)
                except LookupError as error:
                    self._answer(channel, Rejected(message=str(error)))
                    return
                self._answer(channel, RequestCompleted())
            case StopRequest():
                if board.is_idle:
                    self._answer(channel, RequestCompleted())
                    self._stop_event.set()
                else:
                    self._answer(channel, Rejected(message="Commands wait or run; try again once they ended."))

    def _follow_command(self, request: RunRequest, channel: MessageChannel, board: CommandBoard) -> None:
        session, job_id = board.open_session(request, channel)
        try:
            while (report := channel.receive(ProcessReport)) is not None:
                session.record(report)
        finally:
            session.disconnect()
            board.abandon(job_id)

    @staticmethod
    def _answer(channel: MessageChannel, response: Response) -> None:
        _ = channel.send(ResponseEnvelope(response=response))

    def _write_address(self, address: ServerAddress) -> None:
        temporary_path: Path = self._home.address_path.with_suffix(".tmp")
        temporary_path.unlink(missing_ok=True)
        # Created unreadable to others, as the token lets its reader queue and cancel commands.
        descriptor: int = os.open(temporary_path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
        with os.fdopen(descriptor, "w", encoding="utf-8") as file:
            _ = file.write(address.model_dump_json())
        _ = temporary_path.replace(self._home.address_path)
