from typing import Literal

from pydantic import BaseModel


class RequestCompleted(BaseModel):
    """The server did what the request asks."""

    kind: Literal["done"] = "done"
