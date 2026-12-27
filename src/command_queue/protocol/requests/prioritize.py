from typing import Literal

from pydantic import BaseModel, Field

from ...priority import Priority


class PrioritizeRequest(BaseModel):
    """Ask to change the priority of a waiting command."""

    kind: Literal["prioritize"] = "prioritize"
    job_id_prefix: str = Field(min_length=1)
    priority: Priority
