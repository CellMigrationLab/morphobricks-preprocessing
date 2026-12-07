"""One memory figure for every route of a route test (decision 51).

Every route then plans the same default workers and cap, so their execution records
(``run_execution.json``) are compared too, not masked.
"""

import pytest


@pytest.fixture(autouse=True)
def same_memory(monkeypatch):
    """Make every route see 16 GiB of available memory (not the physical figure)."""
    from morphobricks_preprocessing.run import workers

    monkeypatch.setattr(workers, "available_memory", lambda: 16 * 2**30)
    monkeypatch.setattr(workers, "memory_is_physical", lambda: False)
