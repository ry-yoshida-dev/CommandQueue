from dataclasses import dataclass
from importlib.resources import files
from pathlib import Path
from typing import ClassVar, Self

import psutil
from dictconfig_handler import DictConfigHandler
from omegaconf import DictConfig, OmegaConf


@dataclass(frozen=True)
class Settings:
    """
    Limits of the queue on this machine; the defaults are in ``config/default.yaml``.

    Parameters
    ----------
    memory_capacity_mb : int | None
        Memory all running commands may be expected to take together; a share of the physical memory when ``None``.
    default_memory_mb : int | None
        Memory expected of a command that has not run before; a share of the physical memory when ``None``.
    max_running_commands : int
        Commands that run at the same time at most.
    retention_days : int
        Days finished commands stay in the history.
    idle_shutdown_seconds : int
        Time without any command after which the server ends.

    Raises
    ------
    ValueError
        If a value is below 1.
    """

    CAPACITY_SHARE: ClassVar[float] = 0.6
    DEFAULT_SHARE: ClassVar[float] = 0.125

    memory_capacity_mb: int | None
    default_memory_mb: int | None
    max_running_commands: int
    retention_days: int
    idle_shutdown_seconds: int

    def __post_init__(self) -> None:
        """Validate the limits."""
        limits: dict[str, int | None] = {
            "memory_capacity_mb": self.memory_capacity_mb,
            "default_memory_mb": self.default_memory_mb,
            "max_running_commands": self.max_running_commands,
            "retention_days": self.retention_days,
            "idle_shutdown_seconds": self.idle_shutdown_seconds,
        }
        for name, value in limits.items():
            if value is not None and value < 1:
                raise ValueError(f"{name} must be at least 1, got {value}.")

    @classmethod
    def load(cls, path: Path) -> Self:
        """
        Read the settings of this machine.

        Parameters
        ----------
        path : Path
            YAML file with the settings that differ from the defaults; it need not exist.

        Returns
        -------
        Settings
            Settings.

        Raises
        ------
        TypeError
            If the file does not hold a mapping.
        """
        default_text: str = files("command_queue").joinpath("config", "default.yaml").read_text(encoding="utf-8")
        merged: DictConfig = OmegaConf.create({"settings": OmegaConf.create(default_text)})
        if path.exists():
            own = OmegaConf.load(path)
            if not isinstance(own, DictConfig):
                raise TypeError(f"{path} must hold a mapping.")
            merged.settings = OmegaConf.merge(OmegaConf.create(default_text), own)
        return DictConfigHandler(merged).build_dataclass(cls, key="settings")

    def resolve_memory_capacity_mb(self) -> int:
        """
        Memory all running commands may be expected to take together.

        Returns
        -------
        int
            The configured memory, or the share of the physical memory, in MB.
        """
        if self.memory_capacity_mb is not None:
            return self.memory_capacity_mb
        return self._share_physical_memory_mb(self.CAPACITY_SHARE)

    def resolve_default_memory_mb(self) -> int:
        """
        Memory expected of a command that has not run before.

        Returns
        -------
        int
            The configured memory, or the share of the physical memory, in MB.
        """
        if self.default_memory_mb is not None:
            return self.default_memory_mb
        return self._share_physical_memory_mb(self.DEFAULT_SHARE)

    @staticmethod
    def _share_physical_memory_mb(share: float) -> int:
        return int(psutil.virtual_memory().total / 2**20 * share)
