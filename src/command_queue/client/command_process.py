import os
import shutil
import signal
import subprocess
import sys
from types import FrameType
from typing import ClassVar


class CommandProcess:
    """Command run in place of the client: same directory, input and output, and it receives the client's signals."""

    JOB_ENVIRONMENT_VARIABLE: ClassVar[str] = "COMMAND_QUEUE_JOB_ID"
    SIGNAL_EXIT_CODE_OFFSET: ClassVar[int] = 128

    def __init__(self, arguments: list[str], job_id: str) -> None:
        """
        Start the command.

        Parameters
        ----------
        arguments : list[str]
            Program and its arguments.
        job_id : str
            Identifier of the job, which commands started by this one find in their environment.

        Raises
        ------
        OSError
            If the program cannot be started.
        """
        # Replaced before the process exists, so that no signal ends the client alone. The terminal sends SIGINT to
        # the command as well, so the client only has to survive it.
        _ = signal.signal(signal.SIGINT, self._ignore)
        program: str = shutil.which(arguments[0]) or arguments[0]
        self._process: subprocess.Popen[bytes] = subprocess.Popen(
            [program, *arguments[1:]], env={**os.environ, self.JOB_ENVIRONMENT_VARIABLE: job_id}
        )
        _ = signal.signal(signal.SIGTERM, self._forward)
        if sys.platform != "win32":
            _ = signal.signal(signal.SIGHUP, self._forward)

    @property
    def process_id(self) -> int:
        """
        Identifier of the process.

        Returns
        -------
        int
            Identifier.
        """
        return self._process.pid

    def wait(self) -> int:
        """
        Wait for the end of the command.

        Returns
        -------
        int
            Exit code as a shell reports it: 128 plus the signal for a command ended by one.
        """
        code: int = self._process.wait()
        return code if code >= 0 else self.SIGNAL_EXIT_CODE_OFFSET - code

    @staticmethod
    def measure_peak_memory_mb() -> int:
        """
        Largest memory a process of the ended command held at once, as the system recorded it.

        The server measures all processes together but only now and then, so it misses short peaks.

        Returns
        -------
        int
            Memory in MB, or 0 on Windows, which keeps no such record.
        """
        if sys.platform == "win32":
            return 0
        import resource

        # macOS counts bytes, other systems KB.
        units_per_megabyte: int = 2**20 if sys.platform == "darwin" else 2**10
        return round(resource.getrusage(resource.RUSAGE_CHILDREN).ru_maxrss / units_per_megabyte)

    def _forward(self, signal_number: int, _: FrameType | None) -> None:
        self._process.send_signal(signal_number)

    @staticmethod
    def _ignore(_: int, __: FrameType | None) -> None:
        return
