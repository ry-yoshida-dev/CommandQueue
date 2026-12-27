from typing import Literal

from pydantic import BaseModel

from ..command_view import CommandView


class CommandList(BaseModel):
    """Running commands, then waiting ones in the order they will start, then finished ones, latest first."""

    kind: Literal["command_list"] = "command_list"
    memory_capacity_mb: int
    commands: list[CommandView]
