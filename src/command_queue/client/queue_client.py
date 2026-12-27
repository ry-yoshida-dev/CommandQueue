import os
import shlex
import sys
import time
from typing import ClassVar

from ..home import Home
from ..memory_size import MemorySize
from ..protocol import (
    Cancelled,
    CommandEndRecorded,
    CommandList,
    ListRequest,
    MessageChannel,
    ProcessReport,
    Rejected,
    Request,
    RequestCompleted,
    Response,
    ResponseEnvelope,
    RunRequest,
    Started,
    StopRequest,
    Waiting,
)
from .command_process import CommandProcess
from .connector import Connector
from .request_rejected_error import RequestRejectedError


class QueueClient:
    """Runs commands when the server of this machine permits, and asks it about the queue."""

    CANCELLED_EXIT_CODE: ClassVar[int] = 125
    NOT_FOUND_EXIT_CODE: ClassVar[int] = 127
    MAX_SUBMISSIONS: ClassVar[int] = 3

    def __init__(self, home: Home) -> None:
        """
        Use the server of a user.

        Parameters
        ----------
        home : Home
            Directory of the queue.
        """
        self._connector: Connector = Connector(home)

    def run(self, request: RunRequest) -> int:
        """
        Run a command once its turn has come; notices go to standard error.

        A command started by another one of the queue runs at once: it is part of the memory that one holds, and
        waiting for it could block both forever.

        Parameters
        ----------
        request : RunRequest
            Command, run in the current directory.

        Returns
        -------
        int
            Exit code of the command, or ``CANCELLED_EXIT_CODE`` if it was cancelled before it started.

        Raises
        ------
        RequestRejectedError
            If the server refuses the command.
        ServerStartError
            If the server does not start, or ends again and again.
        """
        outer_job_id: str | None = os.environ.get(CommandProcess.JOB_ENVIRONMENT_VARIABLE)
        if outer_job_id is not None:
            process: CommandProcess | None = self._start(request.arguments, outer_job_id)
            return self.NOT_FOUND_EXIT_CODE if process is None else process.wait()
        for _ in range(self.MAX_SUBMISSIONS):
            with self._connector.open(request) as channel:
                answer: Started | Cancelled | None = self._wait_for_start(channel)
                match answer:
                    case Started():
                        return self._run_started(request, answer.job_id, channel)
                    case Cancelled():
                        self._notify("cancelled while waiting.")
                        return self.CANCELLED_EXIT_CODE
                    case None:
                        self._notify("the server ended; submitting the command again.")
        raise RequestRejectedError("The server ended each time the command was submitted.")

    def list_commands(self, finished_count: int) -> CommandList:
        """
        Read the queue.

        Parameters
        ----------
        finished_count : int
            Most finished commands to include.

        Returns
        -------
        CommandList
            Commands.

        Raises
        ------
        RequestRejectedError
            If the server does not answer with the commands.
        ServerStartError
            If the server does not start.
        """
        with self._connector.open(ListRequest(finished_count=finished_count)) as channel:
            response: Response | None = self._receive(channel)
        if not isinstance(response, CommandList):
            raise RequestRejectedError("The server did not answer.")
        return response

    def change(self, request: Request) -> None:
        """
        Ask the server to change the queue.

        Parameters
        ----------
        request : Request
            Request answered with ``RequestCompleted``.

        Raises
        ------
        RequestRejectedError
            If the server refuses.
        ServerStartError
            If the server does not start.
        """
        with self._connector.open(request) as channel:
            self._expect_done(channel)

    def stop_server(self) -> bool:
        """
        End the server.

        Returns
        -------
        bool
            Whether one ran.

        Raises
        ------
        RequestRejectedError
            If commands wait or run.
        """
        channel: MessageChannel | None = self._connector.open_existing(StopRequest())
        if channel is None:
            return False
        with channel:
            self._expect_done(channel)
        return True

    def _wait_for_start(self, channel: MessageChannel) -> Started | Cancelled | None:
        submitted_at: float = time.monotonic()
        is_waiting: bool = False
        while True:
            response: Response | None = self._receive(channel)
            match response:
                case Waiting():
                    is_waiting = True
                    self._notify(
                        f"waiting for {MemorySize(response.memory_mb)} of memory as {response.job_id[:8]}: "
                        + f"{response.running_count} running, {response.ahead_count} ahead."
                    )
                case Started():
                    if is_waiting:
                        self._notify(f"started after {time.monotonic() - submitted_at:.0f} s.")
                    return response
                case Cancelled() | None:
                    return response
                case CommandEndRecorded() | Rejected() | RequestCompleted() | CommandList():
                    raise RequestRejectedError(f"Unexpected answer of the server: {response.kind}.")

    def _run_started(self, request: RunRequest, job_id: str, channel: MessageChannel) -> int:
        process: CommandProcess | None = self._start(request.arguments, job_id)
        if process is None:
            return self.NOT_FOUND_EXIT_CODE
        _ = channel.send(ProcessReport(process_id=process.process_id))
        exit_code: int = process.wait()
        # The command has run; a server that is gone by now changes nothing about its outcome.
        report: ProcessReport = ProcessReport(
            process_id=process.process_id, exit_code=exit_code, peak_memory_mb=process.measure_peak_memory_mb()
        )
        if channel.send(report):
            response: Response | None = self._receive(channel)
            # Without --memory, the next run of the command is expected to take what this one did.
            is_memory_given: bool = request.memory_mb is not None
            if (
                is_memory_given
                and isinstance(response, CommandEndRecorded)
                and response.peak_memory_mb > response.memory_mb
            ):
                self._notify(
                    f"the command took {MemorySize(response.peak_memory_mb)}, more than the "
                    + f"{MemorySize(response.memory_mb)} given with --memory."
                )
        return exit_code

    def _start(self, arguments: list[str], job_id: str) -> CommandProcess | None:
        try:
            return CommandProcess(arguments, job_id)
        except OSError as error:
            self._notify(f"cannot run {shlex.quote(arguments[0])}: {error.strerror}.")
            return None

    def _expect_done(self, channel: MessageChannel) -> None:
        if not isinstance(self._receive(channel), RequestCompleted):
            raise RequestRejectedError("The server did not answer.")

    @staticmethod
    def _receive(channel: MessageChannel) -> Response | None:
        try:
            envelope: ResponseEnvelope | None = channel.receive(ResponseEnvelope)
        except ValueError as error:
            raise RequestRejectedError("The answer is not valid; client and server may differ.") from error
        if envelope is None:
            return None
        if isinstance(envelope.response, Rejected):
            raise RequestRejectedError(envelope.response.message)
        return envelope.response

    @staticmethod
    def _notify(message: str) -> None:
        print(f"command-queue: {message}", file=sys.stderr, flush=True)
