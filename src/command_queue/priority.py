from enum import Enum


class Priority(Enum):
    """Which waiting commands start first; commands of the same priority start in the order they were submitted."""

    URGENT = "urgent"
    """Before every other waiting command; running commands are not interrupted."""
    NORMAL = "normal"
    """In submission order."""
    BACKGROUND = "background"
    """Only once no other command waits."""

    @property
    def level(self) -> int:
        """
        Priority as the job queue compares it.

        Returns
        -------
        int
            Higher for commands that start earlier.
        """
        match self:
            case Priority.URGENT:
                return 1
            case Priority.NORMAL:
                return 0
            case Priority.BACKGROUND:
                return -1

    @classmethod
    def from_level(cls, level: int) -> "Priority":
        """
        Find the priority of a level.

        Parameters
        ----------
        level : int
            Level of a priority.

        Returns
        -------
        Priority
            Priority with the level.
        """
        return {priority.level: priority for priority in cls}[level]
