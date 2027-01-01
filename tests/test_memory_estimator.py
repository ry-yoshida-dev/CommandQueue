from command_queue.server.command_payload import CommandPayload
from command_queue.server.memory_estimator import MemoryEstimator


def describe(directory: str, *arguments: str) -> CommandPayload:
    return CommandPayload(session_id="", arguments=list(arguments), directory=directory, memory_mb=128)


def test_largest_known_peak_counts_with_a_fifth_more() -> None:
    estimator: MemoryEstimator = MemoryEstimator(default_mb=1000)
    for peak_mb in (200, 500, 300):
        estimator.learn(describe("/a", "pytest"), peak_mb)
    assert estimator.estimate_mb("/a", ["pytest"]) == 600


def test_other_directories_and_arguments_are_other_commands() -> None:
    estimator: MemoryEstimator = MemoryEstimator(default_mb=1000)
    estimator.learn(describe("/a", "pytest", "-q"), 500)
    assert estimator.estimate_mb("/b", ["pytest", "-q"]) == 1000
    assert estimator.estimate_mb("/a", ["pytest"]) == 1000


def test_unknown_peak_teaches_nothing() -> None:
    estimator: MemoryEstimator = MemoryEstimator(default_mb=1000)
    estimator.learn(describe("/a", "ls"), 0)
    assert estimator.estimate_mb("/a", ["ls"]) == 1000


def test_smallest_peak_counts() -> None:
    estimator: MemoryEstimator = MemoryEstimator(default_mb=1000)
    estimator.learn(describe("/a", "ls"), 1)
    assert estimator.estimate_mb("/a", ["ls"]) == 1
