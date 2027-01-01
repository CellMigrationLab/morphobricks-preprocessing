"""What a run did: :class:`RunResult` (moved from ``run.py``, PP-3)."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

from morphobricks_normalization.table_format import OUTPUT_FILENAME

from ..channel_identity import ChannelIdentityReport
from ..chunk_counts import MissingChunks
from ..design import (
    DESIGN_FILENAME,
    DesignTable,
)
from ..discovery_report import REPORT_FILENAME
from ..intensity import IntensityReport
from ..manifest import (
    MANIFEST_FILENAME,
)
from ..validation import ValidationIssue, has_errors
from .modes import RESTART
from .recorded import InputChange


@dataclass(frozen=True)
class RunResult:
    """What a run did.

    Attributes
    ----------
    output_folder
        Where the table and manifest are (or would have been) written.
    written
        True if the run succeeded and the output was written.
    issues
        Errors that stopped the run, and warnings, errors first.
    new, changed, unchanged, removed
        Files compared with the earlier run: not in it, modified since, as they
        were, and in it but no longer analysed (deleted, renamed or excluded).
        Without a usable earlier manifest, every file is new.
    read
        Files whose pixels were read in this run.
    resumed
        Files whose rows an interrupted run had staged and this run reused, without
        reading their pixels (design v0.4 §1).
    excluded
        Images the user excluded.
    damaged
        Damaged images the run left out (:mod:`.._damaged_images`): the ``run`` command then ends
        with exit code 3.
    rebuild_reason
        Why every row was recomputed, or None when the earlier table was updated.
    plane_count
        Number of rows in the written table.
    design
        The experiment design written with the table, or None when the run was
        given none.
    image_type
        The image type recorded in the manifest, or None when the run was given
        none.
    intensity
        The intensity checks of the written table (warnings, never errors), or
        None when nothing was written.
    channel_identity
        The channel-identity check of the written table (:mod:`..channel_identity`): whether
        each unit's channels look like the same channels of the other units (warnings, never
        errors, kept apart from ``issues`` like ``intensity``), or None when nothing was written.
    mode
        ``"restart"`` or ``"full"``.
    replaced
        The earlier output files the run replaced or removed (the report says why).
    input_changes
        The inputs given that differ from those the earlier run recorded.
    report_written
        True when the run wrote its report (every run that holds the lock does, also when
        it stops); False when it was refused before (the lock, an output folder inside
        the experiment).
    workers
        The size of the thread pool the images were read with (issue #107):
        ``min(workers planned, images to read)``, the most images read at once and the most
        distinct threads that read them. It is the pool's capacity, not a count of the threads
        used: a pool starts a thread only when no idle one is waiting, so fewer threads may
        have read when reads finish quickly. 1 when the images were read one after another in
        the calling thread, or when none was read. Operational only: in no scientific output,
        only in the execution record ``run_execution.json`` (:mod:`.execution`, decision 51).
    serial_reason
        Why the default read one image at a time (:data:`.workers.SERIAL_REASONS`; decision
        36), else None.
    manifest_sha256
        The SHA-256 of the ``run_manifest.json`` this run published under its lock, or None
        when nothing was written: the generation it wrote (review bw, blocker B2). Another
        route may publish after the lock is released, so the manifest in the folder later is
        not necessarily this one: :func:`.reuse.recorded_generation` tells.
    mask_missing_chunks
        The OME-Zarr masks (label images) with chunks that have no file, which zarr reads as
        the fill value (#739): a line of the summary and the report, never an issue.
    image_chunks_left_out
        The chunks not stored of OME-Zarr images where the next pyramid level gives no sign of
        data: probably left out as empty (#739), a line of the summary and the report, never an
        issue.
    image_bank
        The folder of the image bank, when the run was asked for one and it is complete.
    """

    output_folder: Path
    written: bool
    issues: tuple[ValidationIssue, ...] = ()
    new: tuple[str, ...] = ()
    changed: tuple[str, ...] = ()
    unchanged: tuple[str, ...] = ()
    removed: tuple[str, ...] = ()
    read: tuple[str, ...] = ()
    resumed: tuple[str, ...] = ()
    excluded: tuple[str, ...] = ()
    rebuild_reason: str | None = None
    plane_count: int = 0
    design: DesignTable | None = None
    image_type: str | None = None
    intensity: IntensityReport | None = None
    channel_identity: ChannelIdentityReport | None = None
    mode: str = RESTART
    replaced: tuple[str, ...] = ()
    input_changes: tuple[InputChange, ...] = ()
    report_written: bool = False
    workers: int = 1
    serial_reason: str | None = None
    manifest_sha256: str | None = None
    mask_missing_chunks: tuple[MissingChunks, ...] = ()
    image_chunks_left_out: tuple[MissingChunks, ...] = ()
    damaged: tuple[str, ...] = ()
    image_bank: Path | None = None

    @property
    def ok(self) -> bool:
        """True if no issue blocks processing."""
        return not has_errors(self.issues)

    @property
    def design_path(self) -> Path | None:
        """Location of ``experiment_design.csv``, or None when the run had no design."""
        return self.output_folder / DESIGN_FILENAME if self.design is not None else None

    @property
    def csv_path(self) -> Path:
        """Location of ``plane_histograms.parquet``."""
        return self.output_folder / OUTPUT_FILENAME

    @property
    def report_path(self) -> Path:
        """Location of ``discovery_report.json`` (written on every run that holds the lock)."""
        return self.output_folder / REPORT_FILENAME

    @property
    def reused(self) -> tuple[str, ...]:
        """Files whose rows were reused from the earlier run."""
        return () if self.rebuild_reason else self.unchanged

    @property
    def manifest_path(self) -> Path:
        """Location of ``run_manifest.json``."""
        return self.output_folder / MANIFEST_FILENAME
