from queue_harness import QueueHarness


def test_urgent_starts_first_and_background_last(harness: QueueHarness) -> None:
    _ = harness.launch_blocker("first", "--memory", "256M")
    harness.wait_until(lambda: harness.read_order() == ["first"])
    for name in ("background", "normal", "urgent"):
        _ = harness.launch_blocker(name, "--memory", "256M", "--priority", name)
        harness.wait_for_submission(name)
    harness.release()
    harness.wait_until(lambda: len(harness.read_order()) == 4)
    assert harness.read_order() == ["first", "urgent", "normal", "background"]


def test_shares_memory_but_never_exceeds_it(harness: QueueHarness) -> None:
    _ = harness.launch_blocker("one", "--memory", "128M")
    _ = harness.launch_blocker("two", "--memory", "128M")
    harness.wait_until(lambda: len(harness.read_order()) == 2)
    third = harness.launch_blocker("three", "--memory", "128M")
    assert third.stderr is not None
    assert "2 running, 0 ahead" in third.stderr.readline()
    assert len(harness.read_order()) == 2


def test_small_command_does_not_overtake_a_large_one(harness: QueueHarness) -> None:
    _ = harness.launch_blocker("running", "--memory", "128M")
    harness.wait_until(lambda: harness.read_order() == ["running"])
    _ = harness.launch_blocker("large", "--memory", "256M")
    harness.wait_for_submission("large")
    small = harness.launch_blocker("small", "--memory", "128M")
    assert small.stderr is not None
    assert "1 ahead" in small.stderr.readline()
    assert harness.read_order() == ["running"]


def test_command_above_the_limit_runs_alone(harness: QueueHarness) -> None:
    _ = harness.launch_blocker("huge", "--memory", "100G")
    harness.wait_until(lambda: harness.read_order() == ["huge"])
    view = harness.find("huge")
    assert view is not None and view.memory_mb == 256


def test_priority_of_a_waiting_command_can_change(harness: QueueHarness) -> None:
    _ = harness.launch_blocker("first", "--memory", "256M")
    harness.wait_until(lambda: harness.read_order() == ["first"])
    for name in ("second", "third"):
        _ = harness.launch_blocker(name, "--memory", "256M")
        harness.wait_for_submission(name)
    third = harness.find("third")
    assert third is not None
    assert harness.run("prioritize", third.job_id[:8], "urgent").returncode == 0
    harness.release()
    harness.wait_until(lambda: len(harness.read_order()) == 3)
    assert harness.read_order() == ["first", "third", "second"]
