from datetime import datetime

from pydantic import BaseModel
from python_queue import JobState

from ..priority import Priority


class CommandView(BaseModel):
    """Command as shown to people watching the queue."""

    job_id: str
    arguments: list[str]
    directory: str
    state: JobState
    priority: Priority
    memory_mb: int
    peak_memory_mb: int | None
    exit_code: int | None
    submitted_at: datetime
    started_at: datetime | None
    finished_at: datetime | None
