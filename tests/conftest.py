from collections.abc import Iterator
from pathlib import Path

import pytest
from queue_harness import QueueHarness


@pytest.fixture
def harness(tmp_path: Path) -> Iterator[QueueHarness]:
    queue: QueueHarness = QueueHarness(tmp_path)
    yield queue
    queue.shut_down()
