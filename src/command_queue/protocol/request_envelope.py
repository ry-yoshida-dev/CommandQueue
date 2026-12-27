from pydantic import BaseModel, Field

from .requests import Request


class RequestEnvelope(BaseModel):
    """First message of a connection: a request with the token that proves the client may read the user's files."""

    token: str
    request: Request = Field(discriminator="kind")
