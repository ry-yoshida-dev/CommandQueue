from datetime import UTC, datetime
from pathlib import Path

import pytest
from python_queue import JobState

from command_queue import Home, MemorySize, Priority
from command_queue.cli import Application
from command_queue.cli.command_table import CommandTable
from command_queue.protocol import CommandList, CommandView
from command_queue.settings import Settings


@pytest.mark.parametrize(("text", "megabytes"), [("512M", 512), ("1.5G", 1536), ("2gb", 2048), ("0.5M", 1)])
def test_memory_size_reads_units(text: str, megabytes: int) -> None:
    assert MemorySize.parse(text).megabytes == megabytes


@pytest.mark.parametrize("text", ["2", "G", "-1G", "0M", "1T"])
def test_memory_size_refuses_other_texts(text: str) -> None:
    with pytest.raises(ValueError, match="memory size"):
        _ = MemorySize.parse(text)


def test_priority_levels_are_ordered_and_reversible() -> None:
    assert Priority.FIRST.level > Priority.NORMAL.level > Priority.LAST.level
    assert [Priority.from_level(priority.level) for priority in Priority] == list(Priority)


def test_settings_default_without_a_file(tmp_path: Path) -> None:
    settings: Settings = Settings.load(tmp_path / "missing.yaml")
    assert settings.memory_capacity_mb is None
    assert settings.resolve_memory_capacity_mb() > settings.resolve_default_memory_mb() > 0


def test_settings_file_overrides_single_values(tmp_path: Path) -> None:
    path: Path = tmp_path / "config.yaml"
    _ = path.write_text("default_memory_mb: 1000\n")
    settings: Settings = Settings.load(path)
    assert settings.resolve_default_memory_mb() == 1000
    assert settings.max_running_commands == 8


def test_settings_file_may_be_empty(tmp_path: Path) -> None:
    path: Path = tmp_path / "config.yaml"
    _ = path.write_text("# nothing yet\n")
    assert Settings.load(path) == Settings.load(tmp_path / "missing.yaml")


@pytest.mark.parametrize(
    "arguments",
    [
        ["run"],
        ["list", "--", "ls"],
        ["run", "--memory", "2", "--", "ls"],
        ["run", "--priority", "highest", "--", "ls"],
        ["list", "--finished", "-1"],
        ["cancel", ""],
        ["prioritize", "", "first"],
        [],
    ],
)
def test_wrong_usage_is_refused(arguments: list[str], tmp_path: Path) -> None:
    with pytest.raises(SystemExit) as error:
        _ = Application(Home(tmp_path)).run(arguments)
    assert error.value.code == 2


def test_table_shows_state_and_memory() -> None:
    now: datetime = datetime.now(UTC)
    view: CommandView = CommandView(
        job_id="0123456789",
        arguments=["pytest", "-k", "a b"],
        directory="/work/Project",
        state=JobState.SUCCEEDED,
        priority=Priority.LAST,
        memory_mb=2048,
        peak_memory_mb=512,
        exit_code=1,
        submitted_at=now,
        started_at=now,
        finished_at=now,
    )
    text: str = CommandTable(CommandList(memory_capacity_mb=9728, commands=[view])).render()
    assert "0 of 9.5G" in text
    assert text.splitlines()[-1].split("  ")[0] == "01234567"
    for part in ("exit 1", "last", "2.0G", "512M", "Project", "pytest -k 'a b'"):
        assert part in text


def test_settings_file_must_hold_a_mapping(tmp_path: Path) -> None:
    path: Path = tmp_path / "config.yaml"
    _ = path.write_text("- 1\n")
    with pytest.raises(TypeError, match="must hold a mapping"):
        _ = Settings.load(path)


@pytest.mark.parametrize(
    "name",
    ["memory_capacity_mb", "default_memory_mb", "max_running_commands", "retention_days", "idle_shutdown_seconds"],
)
def test_settings_refuse_limits_below_one(name: str, tmp_path: Path) -> None:
    path: Path = tmp_path / "config.yaml"
    _ = path.write_text(f"{name}: 1\n")
    _ = Settings.load(path)
    _ = path.write_text(f"{name}: 0\n")
    with pytest.raises(ValueError, match=f"{name} must be at least 1"):
        _ = Settings.load(path)


@pytest.mark.parametrize(("megabytes", "text"), [(1, "1M"), (1023, "1023M"), (1024, "1.0G"), (1536, "1.5G")])
def test_memory_size_is_written_in_the_unit_that_reads_best(megabytes: int, text: str) -> None:
    assert str(MemorySize(megabytes)) == text
