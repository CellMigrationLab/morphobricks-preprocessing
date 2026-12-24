"""workers_within_memory: together the workers of a brick use at most half of the free memory."""

from __future__ import annotations

import pytest

from morphobricks_preprocessing import workers_within_memory
from morphobricks_preprocessing.run import workers

GIB = 2**30


@pytest.fixture
def computer(monkeypatch):
    """Return a function that sets the free memory (bytes, None: unknown) of an 8-CPU computer."""
    monkeypatch.setattr(workers, "available_cpus", lambda: 8)
    return lambda free: monkeypatch.setattr(workers, "available_memory", lambda: free)


@pytest.mark.parametrize(
    ("images", "free", "each", "most", "count"),
    [
        (27, 16 * GIB, GIB // 4, None, 8),  # the CPUs decide
        (3, 16 * GIB, GIB // 4, None, 3),  # the images decide
        (27, 16 * GIB, GIB // 4, 5, 5),  # fewer wanted
        (27, 16 * GIB, 2 * GIB, None, 4),  # 8 GiB shared by workers of 2 GiB
        (27, 16 * GIB, 100 * GIB, None, 1),  # never none
        (27, GIB // 2, 1, None, 1),  # too little memory to share
        (27, None, 1, None, 1),  # unknown memory
        (0, 16 * GIB, 1, None, 1),
        (27, 16 * GIB, 1, 0, 1),
    ],
)
def test_the_number_of_workers(computer, images, free, each, most, count):
    computer(free)
    found, sentence = workers_within_memory(images, each, most=most)
    assert found == count
    wanted = max(1, min(images, 8 if most is None else most))
    assert bool(sentence) == (count < wanted)
    assert count == 1 or count * each <= free / 2


def test_the_sentence_says_what_memory_allowed(computer):
    computer(16 * GIB)
    assert workers_within_memory(27, 2 * GIB)[1] == (
        "4 workers instead of 8: each needs up to 2.0 GiB, and together they may use half of the "
        "free memory, 8.0 GiB."
    )
    computer(None)
    assert workers_within_memory(27, 2 * GIB)[1] == (
        "1 worker instead of 8: the memory of this computer could not be read."
    )
