from typing import Literal

from pydantic import BaseModel


class CommandEndRecorded(BaseModel):
    """The server took note of the end of the command."""

    kind: Literal["finished"] = "finished"
    peak_memory_mb: int
    memory_mb: int
