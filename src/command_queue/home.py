import os
from dataclasses import dataclass
from pathlib import Path
from typing import ClassVar, Self


@dataclass(frozen=True)
class Home:
    """
    Directory with the settings, history and connection details of the queue of one user.

    Parameters
    ----------
    directory : Path
        Directory; ``prepare`` creates it.
    """

    ENVIRONMENT_VARIABLE: ClassVar[str] = "COMMAND_QUEUE_HOME"

    directory: Path

    @classmethod
    def locate(cls) -> Self:
        """
        Find the directory of the current user.

        Returns
        -------
        Home
            Directory named by ``COMMAND_QUEUE_HOME``, or ``~/.command-queue``.
        """
        configured: str | None = os.environ.get(cls.ENVIRONMENT_VARIABLE)
        return cls(Path(configured).absolute() if configured else Path.home() / ".command-queue")

    @property
    def settings_path(self) -> Path:
        """
        Settings that differ from the defaults.

        Returns
        -------
        Path
            YAML file, which need not exist.
        """
        return self.directory / "config.yaml"

    @property
    def database_path(self) -> Path:
        """
        Waiting, running and finished commands.

        Returns
        -------
        Path
            SQLite file.
        """
        return self.directory / "jobs.db"

    @property
    def address_path(self) -> Path:
        """
        Where the running server listens.

        Returns
        -------
        Path
            JSON file, which exists while a server runs.
        """
        return self.directory / "server.json"

    @property
    def lock_path(self) -> Path:
        """
        Lock that lets only one server run.

        Returns
        -------
        Path
            File locked by the running server.
        """
        return self.directory / "server.lock"

    @property
    def log_path(self) -> Path:
        """
        Output of the server.

        Returns
        -------
        Path
            Text file.
        """
        return self.directory / "server.log"

    def prepare(self) -> None:
        """Create the directory, readable by its user only, as commands may hold secrets."""
        self.directory.mkdir(mode=0o700, parents=True, exist_ok=True)
