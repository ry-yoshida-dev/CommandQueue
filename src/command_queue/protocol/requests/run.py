from typing import Literal

from pydantic import BaseModel, Field

from ...priority import Priority


class RunRequest(BaseModel):
    """Ask for permission to run a command; the client runs it once the server answers with ``Started``."""

    kind: Literal["run"] = "run"
    arguments: list[str] = Field(min_length=1)
    directory: str
    priority: Priority
    memory_mb: int | None = Field(ge=1)
