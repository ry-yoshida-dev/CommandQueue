from typing import Literal

from pydantic import BaseModel


class Started(BaseModel):
    """The client may run the command now."""

    kind: Literal["started"] = "started"
    job_id: str
