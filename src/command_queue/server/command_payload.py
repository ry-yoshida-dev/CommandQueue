from pydantic import BaseModel


class CommandPayload(BaseModel):
    """Command as the job queue stores it."""

    session_id: str
    arguments: list[str]
    directory: str
    memory_mb: int
