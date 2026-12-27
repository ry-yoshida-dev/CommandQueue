from typing import Literal

from pydantic import BaseModel, Field


class CancelRequest(BaseModel):
    """Ask to drop a waiting command or end a running one."""

    kind: Literal["cancel"] = "cancel"
    job_id_prefix: str = Field(min_length=1)
