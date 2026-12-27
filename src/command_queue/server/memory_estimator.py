from threading import Lock
from typing import ClassVar

from .command_payload import CommandPayload


class MemoryEstimator:
    """Expects a command to take as much memory as earlier runs of the same command in the same directory did."""

    MARGIN: ClassVar[float] = 1.2
    """Runs differ a little, and measurements miss short peaks."""

    def __init__(self, default_mb: int) -> None:
        """
        Start without knowledge of earlier runs.

        Parameters
        ----------
        default_mb : int
            Memory expected of a command that has not run before.
        """
        self._default_mb: int = default_mb
        self._peaks_mb: dict[tuple[str, tuple[str, ...]], int] = {}
        self._lock: Lock = Lock()

    def learn(self, payload: CommandPayload, peak_memory_mb: int) -> None:
        """
        Take note of a run.

        Parameters
        ----------
        payload : CommandPayload
            Command that ran.
        peak_memory_mb : int
            Most memory it held, or 0 if that is unknown.
        """
        if peak_memory_mb < 1:
            return
        key: tuple[str, tuple[str, ...]] = (payload.directory, tuple(payload.arguments))
        with self._lock:
            self._peaks_mb[key] = max(self._peaks_mb.get(key, 0), peak_memory_mb)

    def estimate_mb(self, directory: str, arguments: list[str]) -> int:
        """
        Expect the memory of a command.

        Parameters
        ----------
        directory : str
            Directory the command runs in.
        arguments : list[str]
            Program and its arguments.

        Returns
        -------
        int
            Largest known peak with a margin, or the default for a new command.
        """
        with self._lock:
            peak_mb: int | None = self._peaks_mb.get((directory, tuple(arguments)))
        return self._default_mb if peak_mb is None else round(peak_mb * self.MARGIN) or 1
