from typing import Literal

from pydantic import BaseModel


class Rejected(BaseModel):
    """The server cannot do what the request asks."""

    kind: Literal["rejected"] = "rejected"
    message: str
