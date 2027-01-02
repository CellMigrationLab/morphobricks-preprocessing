"""The sum of the slices of a Z-stack, measured as a plane image is, for the report page only.

A Z-stack has no row in the tables of a run (Spec ADR 0010 VZ2). While its slices are read, those of
one time point (the middle one) are added up, and the sum goes through the same measures as a plane
image (:func:`.run.rows.measured_planes`). The run keeps what they say in one field of its report,
and :func:`with_sums` gives it to the page, where the checks of plane images read it.

Only in a run whose images are all Z-stacks with one number of slices, as a sum grows with it.
Sharpness is not judged on it: the haze of the other slices hides a blur (made ones of 1.5 to 6
pixels were not found). Pixels at the highest value come from the slices themselves
(:mod:`.slices_and_time`). Pure.
"""

from __future__ import annotations

from collections.abc import Iterable, Mapping, Sequence
from dataclasses import asdict, replace

import numpy as np
from morphobricks_normalization.records import PlaneRecord
from morphobricks_normalization.summaries import ImageSummary, image_summaries

from .image_qc import ImageQc
from .image_qc_table import QcRow
from .intensity import summaries_report
from .manifest_files import FileEntry
from .manifest_volume import VOLUME
from .report_page_model import Findings

FIELD = "stack_sums"
"""The key of the record in ``discovery_report.json``: ``summary`` and ``qc`` by image."""


def sums_compare(files: Iterable[FileEntry]) -> bool:
    """Return whether the sums of a run can stand for its images: all Z-stacks, of one depth."""
    kinds = {(f.image_kind, f.z_count) for f in files}
    return len(kinds) == 1 and kinds.pop()[0] == VOLUME


def sum_data(records: Sequence[PlaneRecord], qc: Sequence[QcRow]) -> dict:
    """Return the values of a sum as JSON data."""
    (summary,) = image_summaries(records)
    rows = [{k: v for k, v in asdict(row).items() if k != "intensity"} for row in qc]
    return {"summary": {**asdict(summary), "dtype": summary.dtype.name}, "qc": rows}


def _summary(data: Mapping) -> ImageSummary:
    listed = {k: tuple(v) if isinstance(v, list) else v for k, v in data.items()}
    return ImageSummary(**{**listed, "dtype": np.dtype(data["dtype"])})


def _row(data: Mapping) -> QcRow:
    reasons = tuple(map(tuple, data["qc"]["reasons"]))
    qc = ImageQc(**{**data["qc"], "reasons": reasons})
    return QcRow(tuple(data["identity"]), data["read_in_blocks"], qc)


def summed(run_report: Mapping | None) -> frozenset[str]:
    """Return the Z-stacks whose sum was measured."""
    return frozenset((run_report or {}).get(FIELD, ()))


def with_sums(
    findings: Findings, qc: Sequence[QcRow], run_report: Mapping | None
) -> tuple[Findings, tuple[QcRow, ...]]:
    """Return the findings and the measures of a page with those of the sums of its Z-stacks."""
    sums = (run_report or {}).get(FIELD, {})
    if not sums or findings.intensity is None:
        return findings, tuple(qc)
    old = findings.intensity
    found = sorted(
        (_summary(of["summary"]) for of in sums.values()),
        key=lambda s: (
            s.condition,
            s.biological_repeat,
            s.technical_repeat,
            s.source_relative_path,
        ),
    )
    new = replace(summaries_report(found, old.settings), limits=old.limits)
    rows = (_row(row) for of in sums.values() for row in of["qc"])
    return replace(findings, intensity=new), tuple(sorted(rows, key=QcRow.order))


__all__ = ["FIELD", "sum_data", "summed", "sums_compare", "with_sums"]
