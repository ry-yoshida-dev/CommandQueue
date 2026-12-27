from pydantic import BaseModel


class ProcessReport(BaseModel):
    """What the client tells about the process of its command: first that it runs, then how it ended."""

    process_id: int
    exit_code: int | None = None
    peak_memory_mb: int = 0
