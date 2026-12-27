from typing import Literal

from pydantic import BaseModel


class StopRequest(BaseModel):
    """Ask the server to end, which it refuses while commands wait or run."""

    kind: Literal["stop"] = "stop"
