from argparse import Namespace

from ..memory_size import MemorySize
from ..priority import Priority
from .action import Action


class Arguments(Namespace):
    """Parsed command line; attributes an action does not take are unset."""

    action: Action
    priority: Priority
    memory: MemorySize | None
    finished: int
    id: str
