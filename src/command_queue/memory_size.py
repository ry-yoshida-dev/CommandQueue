import math
import re
from dataclasses import dataclass
from typing import ClassVar, Self


@dataclass(frozen=True)
class MemorySize:
    """
    Amount of memory as people write it, e.g. ``512M`` or ``1.5G``.

    Parameters
    ----------
    megabytes : int
        Amount in MB of 1024 * 1024 bytes.

    Raises
    ------
    ValueError
        If the amount is below 1 MB.
    """

    MEGABYTES_PER_GIGABYTE: ClassVar[int] = 1024

    megabytes: int

    def __post_init__(self) -> None:
        """Validate the amount."""
        if self.megabytes < 1:
            raise ValueError(f"A memory size must be at least 1 MB, got {self.megabytes} MB.")

    @classmethod
    def parse(cls, text: str) -> Self:
        """
        Read an amount with its unit.

        Parameters
        ----------
        text : str
            Number followed by ``M`` or ``G``.

        Returns
        -------
        MemorySize
            Amount, rounded up to whole MB.

        Raises
        ------
        ValueError
            If the text is not such an amount.
        """
        match: re.Match[str] | None = re.fullmatch(r"(\d+(?:\.\d+)?)([MG])B?", text.strip().upper())
        if match is None:
            raise ValueError(f"A memory size is a number followed by M or G, e.g. 512M or 1.5G, got {text!r}.")
        factor: int = cls.MEGABYTES_PER_GIGABYTE if match[2] == "G" else 1
        return cls(math.ceil(float(match[1]) * factor))

    def __str__(self) -> str:
        """Write the amount in the unit that reads best."""
        if self.megabytes < self.MEGABYTES_PER_GIGABYTE:
            return f"{self.megabytes}M"
        return f"{self.megabytes / self.MEGABYTES_PER_GIGABYTE:.1f}G"
