from typing import Literal

from pydantic import BaseModel


class Waiting(BaseModel):
    """The command cannot start yet."""

    kind: Literal["waiting"] = "waiting"
    job_id: str
    ahead_count: int
    running_count: int
    memory_mb: int
