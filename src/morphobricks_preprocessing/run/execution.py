"""The run's execution record, ``run_execution.json``: how the images were read (decision 51).

Owner decisions 36 and 51 of 7 December 2026: the number of images read at once, the memory
cap, the memory figure the default cap is taken from and why the default read one image at a
time are written beside the manifest, in a record of their own. They are operational: the
same images give byte-identical outputs with any number of workers (:mod:`.workers`), so the
record is not in ``run_manifest.json``, takes no part in any manifest digest or value identity,
and is not read by any later run or brick. It names the manifest of its generation
(``manifest_sha256``): a record whose digest is not the manifest in place describes an earlier
generation (a later step that publishes without reading images writes none).
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from .._io import write_text_atomic
from .modes import AUTO
from .workers import SERIAL_REASONS, WorkerPlan, Workers

EXECUTION_FILENAME = "run_execution.json"
"""The execution record of a generation, published with it (never in the manifest)."""
EXECUTION_VERSION = "1"
DEFAULT, GIVEN = "default", "given"


def execution_record(
    workers: Workers, plan: WorkerPlan | None, pool: int, read: int
) -> dict[str, Any]:
    """Return the execution record of one run (without its manifest digest).

    Parameters
    ----------
    workers
        The run's :class:`.workers.Workers` (the default's carries its memory basis).
    plan
        The worker plan the images were read with (None: no image needed a plan).
    pool
        The number of images read at once (:attr:`.steps.Rows.workers`).
    read
        The number of images read.
    """
    reason = None if plan is None else plan.serial_reason
    return {
        "workers_chosen": DEFAULT if workers.default else workers.count,
        "workers": pool,
        "images_read": read,
        "max_ram": workers.max_ram,
        "max_ram_source": None
        if workers.max_ram is None
        else (DEFAULT if workers.default else GIVEN),
        "auto_without_cap": workers.count == AUTO and workers.max_ram is None,
        "memory_basis": workers.basis,
        "memory_measured": workers.measured,
        "serial_reason": reason,
        "serial_reason_text": None if reason is None else SERIAL_REASONS[reason],
        "images_over_cap": [] if plan is None else list(plan.over),
        "largest_estimate": None if plan is None else plan.largest,
    }


def write_execution(record: dict[str, Any], manifest_sha256: str, folder: Path) -> Path:
    """Write ``record`` with its generation's manifest digest to ``folder``, atomically."""
    whole = {
        "execution_version": EXECUTION_VERSION,
        "manifest_sha256": manifest_sha256,
        **record,
    }
    text = json.dumps(whole, indent=2, ensure_ascii=False) + "\n"
    return write_text_atomic(Path(folder) / EXECUTION_FILENAME, text)


def read_execution(folder: Path) -> dict[str, Any] | None:
    """Return the execution record in ``folder``, or None when there is none."""
    path = Path(folder) / EXECUTION_FILENAME
    if not path.exists():
        return None
    return json.loads(path.read_text(encoding="utf-8"))


__all__ = [
    "EXECUTION_FILENAME",
    "EXECUTION_VERSION",
    "execution_record",
    "read_execution",
    "write_execution",
]
