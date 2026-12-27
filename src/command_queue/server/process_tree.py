from contextlib import suppress
from typing import ClassVar

import psutil


class ProcessTree:
    """Process of a command with all its descendants."""

    TERMINATION_GRACE_SECONDS: ClassVar[float] = 5.0

    def __init__(self, process_id: int) -> None:
        """
        Find a process.

        Parameters
        ----------
        process_id : int
            Identifier of the process.

        Raises
        ------
        psutil.NoSuchProcess
            If the process has ended.
        """
        self._root: psutil.Process = psutil.Process(process_id)

    @property
    def is_running(self) -> bool:
        """
        Whether the process of the command, not a later one with the same identifier, still runs.

        Returns
        -------
        bool
            True until the process ends.
        """
        with suppress(psutil.NoSuchProcess):
            return self._root.is_running() and self._root.status() != psutil.STATUS_ZOMBIE
        return False

    def measure_memory_mb(self) -> int:
        """
        Memory the processes hold now.

        Returns
        -------
        int
            Sum of their resident memory in MB; memory they share counts more than once.
        """
        total_bytes: int = 0
        for process in self._list_processes():
            with suppress(psutil.NoSuchProcess, psutil.AccessDenied):
                total_bytes += process.memory_info().rss
        return round(total_bytes / 2**20)

    def terminate(self) -> None:
        """Ask the processes to end, and kill those that have not after a grace period."""
        processes: list[psutil.Process] = self._list_processes()
        for process in processes:
            with suppress(psutil.NoSuchProcess, psutil.AccessDenied):
                process.terminate()
        _, remaining = psutil.wait_procs(processes, timeout=self.TERMINATION_GRACE_SECONDS)
        for process in remaining:
            with suppress(psutil.NoSuchProcess, psutil.AccessDenied):
                process.kill()

    def _list_processes(self) -> list[psutil.Process]:
        with suppress(psutil.NoSuchProcess, psutil.AccessDenied):
            return [self._root, *self._root.children(recursive=True)]
        return []
