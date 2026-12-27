from typing import Literal

from pydantic import BaseModel, Field


class ListRequest(BaseModel):
    """Ask for the unfinished commands and the latest finished ones."""

    kind: Literal["list"] = "list"
    finished_count: int = Field(ge=0)
