from contextlib import suppress
from threading import Condition

import psutil

from ..protocol import Cancelled, CommandEndRecorded, MessageChannel, ProcessReport, ResponseEnvelope, Started, Waiting
from .command_outcome import CommandOutcome
from .process_tree import ProcessTree


class CommandSession:
    """
    One submitted command, shared by the connection of its client and the job that holds its memory.

    The client runs the command itself. The command counts as ended when the client says so or, if the client is gone,
    once the process has ended, so memory in use is never given away.
    """

    def __init__(self, channel: MessageChannel) -> None:
        """
        Follow a command that waits.

        Parameters
        ----------
        channel : MessageChannel
            Connection of the client.
        """
        self._channel: MessageChannel = channel
        self._condition: Condition = Condition()
        self._is_started: bool = False
        self._is_disconnected: bool = False
        self._process_tree: ProcessTree | None = None
        self._exit_code: int | None = None
        self._peak_memory_mb: int = 0

    @property
    def outcome(self) -> CommandOutcome:
        """
        How the command ended.

        Returns
        -------
        CommandOutcome
            Outcome, complete once ``wait_until_ended`` returned True.
        """
        with self._condition:
            return CommandOutcome(exit_code=self._exit_code, peak_memory_mb=self._peak_memory_mb)

    def start(self, job_id: str) -> None:
        """
        Let the client run the command.

        Parameters
        ----------
        job_id : str
            Identifier of the job.
        """
        with self._condition:
            self._is_started = True
            _ = self._channel.send(ResponseEnvelope(response=Started(job_id=job_id)))
            self._condition.notify_all()

    def announce_wait(self, notice: Waiting, delay_seconds: float) -> None:
        """
        Tell the client that its command waits, unless it starts within a moment.

        Parameters
        ----------
        notice : Waiting
            What the command waits for.
        delay_seconds : float
            Length of the moment.
        """
        with self._condition:
            if not self._condition.wait_for(lambda: self._is_started, delay_seconds):
                _ = self._channel.send(ResponseEnvelope(response=notice))

    def announce_cancellation(self) -> None:
        """Tell the client that its command was cancelled, if it had not started."""
        with self._condition:
            if not self._is_started:
                _ = self._channel.send(ResponseEnvelope(response=Cancelled()))

    def announce_end(self, memory_mb: int) -> None:
        """
        Tell the client how much memory its command took.

        Parameters
        ----------
        memory_mb : int
            Memory the command held in the queue.
        """
        with self._condition:
            _ = self._channel.send(
                ResponseEnvelope(response=CommandEndRecorded(peak_memory_mb=self._peak_memory_mb, memory_mb=memory_mb))
            )

    def record(self, report: ProcessReport) -> None:
        """
        Take note of what the client says about the process.

        Parameters
        ----------
        report : ProcessReport
            Report.
        """
        with self._condition:
            if self._process_tree is None:
                # The process of a short command may have ended already.
                with suppress(psutil.NoSuchProcess):
                    self._process_tree = ProcessTree(report.process_id)
            self._exit_code = report.exit_code
            self._peak_memory_mb = max(self._peak_memory_mb, report.peak_memory_mb)
            self._condition.notify_all()

    def disconnect(self) -> None:
        """Take note that the client is gone."""
        with self._condition:
            self._is_disconnected = True
            self._condition.notify_all()

    def wait_until_ended(self, timeout_seconds: float) -> bool:
        """
        Wait for the end of the command and measure its memory.

        Parameters
        ----------
        timeout_seconds : float
            Longest wait.

        Returns
        -------
        bool
            Whether the command ended.
        """
        with self._condition:
            is_ended: bool = self._condition.wait_for(self._is_ended, timeout_seconds)
            tree: ProcessTree | None = self._process_tree
        if tree is not None:
            memory_mb: int = tree.measure_memory_mb()
            with self._condition:
                self._peak_memory_mb = max(self._peak_memory_mb, memory_mb)
        return is_ended

    def terminate(self) -> None:
        """End the process of the command, if it is known yet."""
        with self._condition:
            tree: ProcessTree | None = self._process_tree
        if tree is not None:
            tree.terminate()

    def _is_ended(self) -> bool:
        if self._exit_code is not None:
            return True
        return self._is_disconnected and (self._process_tree is None or not self._process_tree.is_running)
