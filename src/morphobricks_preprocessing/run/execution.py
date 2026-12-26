"""The run's execution record, ``run_execution.json``: how the images were read (decision 51).

Owner decisions 36 and 51 of 7 December 2026: the number of images read at once, the memory
cap, the memory figure the default cap is taken from and why the default read one image at a
time are written beside the manifest, in a record of their own. They are operational: the
same images give byte-identical outputs with any number of workers (:mod:`.workers`), so the
record is not in ``run_manifest.json`` and takes no part in any manifest digest or value identity.
The same record keeps the run's report limits (:mod:`..report_limits`, owner, 26 December 2026):
what the page names, never a value. Only these are read again, by a page made later and by the next
run of this brick; no other brick reads the record. It belongs to the generation whose manifest it
names (``manifest_sha256``). Every generation a run publishes writes one (only the run's
publication writes generations with rows), so none is left stale today; should one ever be,
:func:`read_execution` gives None for it (owner decision 57).
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import TYPE_CHECKING, Any

from .._io import file_sha256, write_text_atomic
from ..manifest import MANIFEST_FILENAME
from ..report_limits import KEY, ReportLimits
from .modes import AUTO
from .workers import SERIAL_REASONS, Workers

if TYPE_CHECKING:
    from .steps import Rows

EXECUTION_FILENAME = "run_execution.json"
"""The execution record of a generation, published with it (never in the manifest)."""
EXECUTION_VERSION = "1"
DEFAULT, GIVEN = "default", "given"


def execution_record(workers: Workers, rows: Rows, limits: ReportLimits) -> dict[str, Any]:
    """Return the execution record of one run (without its manifest digest).

    Parameters
    ----------
    workers
        The run's :class:`.workers.Workers` (the default's carries its memory basis).
    rows
        What the run computed: the worker plan the images were read with (None: no image needed
        a plan), the number of images read at once and the images read.
    limits
        The run's report limits.
    """
    plan = rows.plan
    reason = None if plan is None else plan.serial_reason
    return {
        "workers_chosen": DEFAULT if workers.default else workers.count,
        "workers": rows.workers,
        "images_read": len(rows.read),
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
        KEY: limits.to_dict(),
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
    """Return the execution record of the generation in ``folder``, or None.

    None when there is none, or when it names another manifest than the one in place: it then
    describes an earlier generation (owner decision 57).
    """
    path = Path(folder) / EXECUTION_FILENAME
    manifest = Path(folder) / MANIFEST_FILENAME
    if not path.is_file() or not manifest.is_file():
        return None
    record = json.loads(path.read_text(encoding="utf-8"))
    return record if record.get("manifest_sha256") == file_sha256(manifest) else None


def recorded_limits(folder: Path) -> ReportLimits | None:
    """Return the report limits the generation in ``folder`` recorded; None without them.

    A record that cannot be read, or holds other limits, records none.
    """
    try:
        return ReportLimits.from_dict((read_execution(folder) or {}).get(KEY))
    except (OSError, ValueError):
        return None


__all__ = [
    "EXECUTION_FILENAME",
    "EXECUTION_VERSION",
    "execution_record",
    "read_execution",
    "recorded_limits",
    "write_execution",
]
