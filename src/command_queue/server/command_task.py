from collections.abc import Mapping
from typing import ClassVar, override

from python_queue import JobContext, PydanticSerializer, Serializer, Task

from .command_outcome import CommandOutcome
from .command_payload import CommandPayload
from .command_session import CommandSession


class CommandTask(Task[CommandPayload, CommandOutcome, None]):
    """
    Holds memory while the client of a command runs it.

    The job queue ties resources to a task, not to a job, so there is one task per amount of memory.
    """

    MEMORY_RESOURCE: ClassVar[str] = "memory"
    POLL_SECONDS: ClassVar[float] = 0.5

    def __init__(self, memory_blocks: int, sessions: Mapping[str, CommandSession]) -> None:
        """
        Describe commands that need the same memory.

        Parameters
        ----------
        memory_blocks : int
            Units of the memory resource each command holds.
        sessions : Mapping[str, CommandSession]
            Sessions of the submitted commands by identifier.
        """
        self._memory_blocks: int = memory_blocks
        self._sessions: Mapping[str, CommandSession] = sessions

    @property
    @override
    def name(self) -> str:
        """Name with the amount of memory."""
        return f"command-{self._memory_blocks}"

    @property
    @override
    def payload_serializer(self) -> Serializer[CommandPayload]:
        """Serializer of commands."""
        return PydanticSerializer(CommandPayload)

    @property
    @override
    def result_serializer(self) -> Serializer[CommandOutcome]:
        """Serializer of outcomes."""
        return PydanticSerializer(CommandOutcome)

    @property
    @override
    def resources(self) -> Mapping[str, int]:
        """Memory each command holds."""
        return {self.MEMORY_RESOURCE: self._memory_blocks}

    @override
    def run(self, payload: CommandPayload, context: JobContext[CommandPayload, None]) -> CommandOutcome:
        """
        Let the client run its command and wait for the end.

        Parameters
        ----------
        payload : CommandPayload
            Command.
        context : JobContext[CommandPayload, None]
            Stop requests, which end the command.

        Returns
        -------
        CommandOutcome
            Exit code and peak memory.
        """
        session: CommandSession = self._sessions[payload.session_id]
        session.start(context.job_id)
        while not session.wait_until_ended(self.POLL_SECONDS):
            if context.is_stop_requested:
                session.terminate()
        session.announce_end(payload.memory_mb)
        return session.outcome
