from pydantic import BaseModel, Field

from .responses import Response


class ResponseEnvelope(BaseModel):
    """Message from the server."""

    response: Response = Field(discriminator="kind")
