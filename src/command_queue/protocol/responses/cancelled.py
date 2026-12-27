from typing import Literal

from pydantic import BaseModel


class Cancelled(BaseModel):
    """The command was cancelled before it started."""

    kind: Literal["cancelled"] = "cancelled"
