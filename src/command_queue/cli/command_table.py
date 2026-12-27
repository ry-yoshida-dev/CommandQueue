import shlex
from datetime import UTC, datetime
from pathlib import Path
from typing import ClassVar

from python_queue import JobState

from ..memory_size import MemorySize
from ..protocol import CommandList, CommandView


class CommandTable:
    """Text table of the commands of the queue."""

    HEADERS: ClassVar[tuple[str, ...]] = ("ID", "STATE", "PRIORITY", "MEMORY", "PEAK", "WAITED", "RAN", "IN", "COMMAND")
    MAX_COMMAND_LENGTH: ClassVar[int] = 80

    def __init__(self, commands: CommandList) -> None:
        """
        Prepare a table.

        Parameters
        ----------
        commands : CommandList
            Commands to show.
        """
        self._commands: CommandList = commands
        self._now: datetime = datetime.now(UTC)

    def render(self) -> str:
        """
        Write the table, headed by the memory in use.

        Returns
        -------
        str
            Text of several lines.
        """
        declared_mb: int = sum(
            command.memory_mb for command in self._commands.commands if command.state is JobState.RUNNING
        )
        declared: str = str(MemorySize(declared_mb)) if declared_mb else "0"
        summary: str = (
            f"Memory: {declared} of {MemorySize(self._commands.memory_capacity_mb)} declared by running commands"
        )
        rows: list[tuple[str, ...]] = [self.HEADERS, *(self._describe(command) for command in self._commands.commands)]
        widths: list[int] = [max(map(len, column)) for column in zip(*rows, strict=True)]
        lines: list[str] = [
            "  ".join(cell.ljust(width) for cell, width in zip(row, widths, strict=True)).rstrip() for row in rows
        ]
        return "\n".join([summary, *lines])

    def _describe(self, command: CommandView) -> tuple[str, ...]:
        text: str = shlex.join(command.arguments).replace("\n", " ")
        if len(text) > self.MAX_COMMAND_LENGTH:
            text = text[: self.MAX_COMMAND_LENGTH - 1] + "…"
        waited_until: datetime = command.started_at or command.finished_at or self._now
        return (
            command.job_id[:8],
            self._describe_state(command),
            command.priority.value,
            str(MemorySize(command.memory_mb)),
            str(MemorySize(command.peak_memory_mb)) if command.peak_memory_mb else "-",
            self._describe_seconds(command.submitted_at, waited_until),
            self._describe_seconds(command.started_at, command.finished_at or self._now) if command.started_at else "-",
            Path(command.directory).name,
            text,
        )

    @staticmethod
    def _describe_state(command: CommandView) -> str:
        match command.state:
            case JobState.QUEUED:
                return "waiting"
            case JobState.RUNNING:
                return "running"
            case JobState.SUCCEEDED:
                return "ended" if command.exit_code is None else f"exit {command.exit_code}"
            case JobState.FAILED:
                return "failed"
            case JobState.CANCELLED:
                return "cancelled"

    @staticmethod
    def _describe_seconds(start: datetime, end: datetime) -> str:
        minutes, seconds = divmod(max(round((end - start).total_seconds()), 0), 60)
        return f"{minutes}m{seconds:02d}s" if minutes else f"{seconds}s"
