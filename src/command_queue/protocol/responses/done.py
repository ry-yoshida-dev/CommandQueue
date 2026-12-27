from typing import Literal

from pydantic import BaseModel


class Done(BaseModel):
    """The server did what the request asks."""

    kind: Literal["done"] = "done"
