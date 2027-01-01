from datetime import UTC, datetime, timedelta

import pytest
from python_queue import JobState

from command_queue import Priority
from command_queue.cli.command_table import CommandTable
from command_queue.protocol import CommandList, CommandView


def build_view(
    state: JobState = JobState.QUEUED,
    *,
    command: str = "pytest",
    memory_mb: int = 128,
    exit_code: int | None = None,
    waited_seconds: float | None = None,
    ran_seconds: float | None = None,
) -> CommandView:
    submitted_at: datetime = datetime.now(UTC) - timedelta(hours=1)
    started_at: datetime | None = None if waited_seconds is None else submitted_at + timedelta(seconds=waited_seconds)
    return CommandView(
        job_id="0123456789",
        arguments=[command],
        directory="/work/Project",
        state=state,
        priority=Priority.NORMAL,
        memory_mb=memory_mb,
        peak_memory_mb=None,
        exit_code=exit_code,
        submitted_at=submitted_at,
        started_at=started_at,
        finished_at=None if started_at is None or ran_seconds is None else started_at + timedelta(seconds=ran_seconds),
    )


def render(*views: CommandView) -> list[str]:
    return CommandTable(CommandList(memory_capacity_mb=1024, commands=list(views))).render().splitlines()


@pytest.mark.parametrize(
    ("state", "exit_code", "text"),
    [
        (JobState.QUEUED, None, "waiting"),
        (JobState.RUNNING, None, "running"),
        (JobState.SUCCEEDED, 0, "exit 0"),
        (JobState.SUCCEEDED, None, "ended"),
        (JobState.FAILED, None, "failed"),
        (JobState.CANCELLED, None, "cancelled"),
    ],
)
def test_state_is_named(state: JobState, exit_code: int | None, text: str) -> None:
    assert f"  {text}  " in render(build_view(state, exit_code=exit_code))[-1]


def test_only_running_commands_hold_memory() -> None:
    views: list[CommandView] = [
        build_view(state, memory_mb=memory_mb)
        for state, memory_mb in ((JobState.RUNNING, 128), (JobState.RUNNING, 256), (JobState.QUEUED, 512))
    ]
    assert render(*views)[0] == "Memory: 384M of 1.0G held by running commands"


def test_columns_start_below_their_headers() -> None:
    lines: list[str] = render(build_view(), build_view(JobState.RUNNING, memory_mb=10240, waited_seconds=1))
    for header in ("STATE", "MEMORY", "COMMAND"):
        column: int = lines[1].index(header)
        assert all(line[column - 1] == " " and line[column] != " " for line in lines[2:])


def test_durations_are_told_in_minutes_and_seconds() -> None:
    cells: list[str] = render(build_view(JobState.SUCCEEDED, waited_seconds=59.4, ran_seconds=65))[-1].split()
    assert cells[-4:-2] == ["59s", "1m05s"]


def test_command_that_has_not_started_has_waited_until_now() -> None:
    cells: list[str] = render(build_view())[-1].split()
    assert cells[-4:-2] in (["60m00s", "-"], ["60m01s", "-"])


@pytest.mark.parametrize(("command", "shown"), [("x" * 80, "x" * 80), ("x" * 81, "x" * 79 + "…")])
def test_long_command_is_cut(command: str, shown: str) -> None:
    assert render(build_view(command=command))[-1].split()[-1] == shown


def test_command_of_several_lines_stays_on_one() -> None:
    assert render(build_view(command="a\nb"))[-1].endswith("'a b'")
