from pydantic import BaseModel


class CommandOutcome(BaseModel):
    """How a command ended; the exit code is unknown when its client ended first."""

    exit_code: int | None
    peak_memory_mb: int
