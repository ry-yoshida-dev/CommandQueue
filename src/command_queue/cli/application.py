import argparse
import sys
from collections.abc import Sequence
from pathlib import Path
from typing import ClassVar

from ..client import QueueClient, RequestRejectedError, ServerStartError
from ..home import Home
from ..memory_size import MemorySize
from ..priority import Priority
from ..protocol import CancelRequest, PrioritizeRequest, RunRequest
from .action import Action
from .arguments import Arguments
from .command_table import CommandTable


class Application:
    """The ``command-queue`` command."""

    COMMAND_SEPARATOR: ClassVar[str] = "--"
    FAILURE_EXIT_CODE: ClassVar[int] = 125
    INTERRUPT_EXIT_CODE: ClassVar[int] = 130

    def __init__(self, home: Home) -> None:
        """
        Prepare the application.

        Parameters
        ----------
        home : Home
            Directory of the queue.
        """
        self._home: Home = home
        self._client: QueueClient = QueueClient(home)
        self._parser: argparse.ArgumentParser = self._build_parser()

    def run(self, arguments: Sequence[str]) -> int:
        """
        Do what the arguments ask.

        Parameters
        ----------
        arguments : Sequence[str]
            Arguments after the program name.

        Returns
        -------
        int
            Exit code: that of the command for ``run``; 125 if the queue itself failed.
        """
        own, command = self._split(list(arguments))
        parsed: Arguments = self._parser.parse_args(own, namespace=Arguments())
        parsed.action = Action(parsed.action)
        if (parsed.action is Action.RUN) != bool(command):
            self._parser.error("'run', and only 'run', takes a command after '--'")
        try:
            return self._dispatch(parsed, command)
        except (RequestRejectedError, ServerStartError) as error:
            print(f"command-queue: {error}", file=sys.stderr)
            return self.FAILURE_EXIT_CODE
        except KeyboardInterrupt:
            return self.INTERRUPT_EXIT_CODE

    def _dispatch(self, parsed: Arguments, command: list[str]) -> int:
        match parsed.action:
            case Action.RUN:
                return self._client.run(
                    RunRequest(
                        arguments=command,
                        directory=str(Path.cwd()),
                        priority=parsed.priority,
                        memory_mb=None if parsed.memory is None else parsed.memory.megabytes,
                    )
                )
            case Action.LIST:
                print(CommandTable(self._client.list_commands(parsed.finished)).render())
            case Action.CANCEL:
                self._client.change(CancelRequest(job_id_prefix=parsed.id))
            case Action.PRIORITIZE:
                self._client.change(PrioritizeRequest(job_id_prefix=parsed.id, priority=parsed.priority))
            case Action.STOP:
                print("Server stopped." if self._client.stop_server() else "No server runs.")
        return 0

    def _split(self, arguments: list[str]) -> tuple[list[str], list[str]]:
        if self.COMMAND_SEPARATOR not in arguments:
            return arguments, []
        index: int = arguments.index(self.COMMAND_SEPARATOR)
        return arguments[:index], arguments[index + 1 :]

    @staticmethod
    def _parse_memory(text: str) -> MemorySize:
        try:
            return MemorySize.parse(text)
        except ValueError as error:
            raise argparse.ArgumentTypeError(str(error)) from error

    @staticmethod
    def _parse_count(text: str) -> int:
        if not text.isdecimal():
            raise argparse.ArgumentTypeError(f"expected a whole number, got {text!r}")
        return int(text)

    @staticmethod
    def _parse_id(text: str) -> str:
        if not text:
            raise argparse.ArgumentTypeError("expected an ID, got nothing")
        return text

    def _build_parser(self) -> argparse.ArgumentParser:
        parser: argparse.ArgumentParser = argparse.ArgumentParser(
            prog="command-queue",
            description="Run heavy commands of this machine in priority order within a shared memory limit.",
            epilog=f"Settings are read from {self._home.settings_path} when the server starts.",
        )
        actions = parser.add_subparsers(dest="action", required=True, metavar="ACTION")
        priorities: str = "first: before all others; normal: in order; last: only when no other waits"

        run: argparse.ArgumentParser = actions.add_parser(
            Action.RUN.value,
            help="run a command once its turn has come",
            usage="command-queue run [--priority PRIORITY] [--memory SIZE] -- COMMAND [ARGUMENT ...]",
            description="Wait for the turn of a command, then run it here. Its input, output and exit code are kept; "
            + "notices go to standard error. A command that takes more memory than the limit runs alone.",
        )
        _ = run.add_argument("--priority", type=Priority, default=Priority.NORMAL, help=priorities)
        _ = run.add_argument(
            "--memory",
            type=self._parse_memory,
            metavar="SIZE",
            help="memory it takes, e.g. 4G; by default as earlier runs",
        )

        list_parser: argparse.ArgumentParser = actions.add_parser(
            Action.LIST.value, help="show running, waiting and finished commands"
        )
        _ = list_parser.add_argument(
            "--finished",
            type=self._parse_count,
            metavar="COUNT",
            default=10,
            help="most finished commands (default: 10)",
        )

        cancel: argparse.ArgumentParser = actions.add_parser(
            Action.CANCEL.value, help="drop a waiting command or end a running one"
        )
        _ = cancel.add_argument("id", type=self._parse_id, help="ID, or the start of it, from 'list'")

        prioritize: argparse.ArgumentParser = actions.add_parser(
            Action.PRIORITIZE.value, help="change the priority of a waiting command"
        )
        _ = prioritize.add_argument("id", type=self._parse_id, help="ID, or the start of it, from 'list'")
        _ = prioritize.add_argument("priority", type=Priority, help=priorities)

        _ = actions.add_parser(Action.STOP.value, help="end the server, e.g. to read changed settings")
        return parser
