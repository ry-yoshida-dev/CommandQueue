from enum import Enum


class Action(Enum):
    """What the command line asks for."""

    RUN = "run"
    LIST = "list"
    CANCEL = "cancel"
    PRIORITIZE = "prioritize"
    STOP = "stop"
