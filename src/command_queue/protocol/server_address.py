from typing import ClassVar

from pydantic import BaseModel


class ServerAddress(BaseModel):
    """Where the server of this machine listens, and the token it expects."""

    HOST: ClassVar[str] = "127.0.0.1"

    port: int
    token: str
