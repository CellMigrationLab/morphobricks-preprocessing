"""The steps of :func:`.pipeline.run_experiment` before publishing (design v0.4 §1).

The run is one step in this order: discover, header checks, provisional report, stop on
errors, histograms with the pixel checks, dataset-wide checks, final report, publish. This
module holds the header checks (:func:`header_checks`), reading the rows
(:func:`compute_rows`) and what the run did with the earlier rows (:func:`outcome_of`).
"""

from __future__ import annotations

from collections.abc import Callable, Mapping, Sequence
from dataclasses import asdict, dataclass, field, replace
from pathlib import Path

from morphobricks_normalization.records import PlaneRecord

from ..axes import AxisReview
from ..axis_check import confirmation_of
from ..axis_review import review_axes
from ..content_memo import ContentMemo
from ..dataset import check_dataset
from ..design import DesignTable, design_issues, reconcile_design
from ..discovery_report import RunOutcome
from ..fingerprint import unchanged_confirmation
from ..frame_intervals import image_intervals, interval_warnings
from ..image_qc_table import QcRow
from ..image_type import ImageTypeReview, image_type_issues, review_image_type
from ..manifest import FileEntry, NarrowRange, RunManifest, RunSettings
from ..manifest_volume import VOLUME
from ..mask_checks import mask_issues
from ..over_limit_advice import ConvertCommand, with_advice
from ..planes import check_planes
from ..source_content import with_content
from ..tiff_runs import CUT_SHORT
from ..validation import ValidationIssue, error, has_errors, plural
from ..versions import older_rows
from ..window_chunks import check_window_chunks
from ..z_steps import z_step_warnings
from ..zarr_missing import ImageChunks, chunk_warnings, image_chunks
from .check_step import with_copies_refusal
from .entries import Comparison, compare_with_previous, file_entries
from .image_reads import ImageReads
from .modes import FULL
from .phases import CONTENTS
from .preflight import Preflight
from .recorded import ResolvedInputs
from .resume import FileJob, changed_during_check, new_rows
from .reuse import _load_previous, _load_previous_qc
from .rows import _bin_count
from .volume_staging import StagedVolume
from .workers import WorkerPlan, Workers

GLOBAL_CHANNEL_CODES = frozenset({"channel_names_differ", "different_channel_counts"})
"""The folder check's channel comparisons across the whole experiment.

A description states each unit's channels and the header names confirmed for each, so in the
run they are replaced by the per-unit checks (``R_CHANNEL_COUNT_MISMATCH``,
``R_UNIT_NOT_HOMOGENEOUS``, ``R_HEADER_CONTRADICTION``; experiment-v1 section 4.3 and 8):
units may list different channels from Stage 3 (S3.3)."""


@dataclass(frozen=True)
class Checked:
    """The header checks of a run.

    Attributes
    ----------
    review, type_review
        The axis and image-type reviews; None when no axis roles were given or recorded.
    design
        The derived design brought up to date with the folders, or None.
    issues
        Every issue found so far.
    bins
        Bins per plane, or None when the pixel type is unknown.
    channels
        Each image's canonical channel IDs in source order, its unit's confirmed list
        (:func:`..channel_plan.file_channel_ids`); empty until the published description is
        checked (:func:`.description_run.with_channels`).
    channel_ids
        Every channel ID the description declares, sorted: the table's header IDs.
    image_chunks
        The OME-Zarr images with chunks that are not stored (#739).
    """

    review: AxisReview | None
    type_review: ImageTypeReview | None
    design: DesignTable | None
    issues: list[ValidationIssue] = field(default_factory=list)
    bins: int | None = None
    channels: Mapping[str, tuple[str, ...]] = field(default_factory=dict)
    channel_ids: tuple[str, ...] = ()
    image_chunks: tuple[ImageChunks, ...] = ()


def header_checks(
    pre: Preflight,
    inputs: ResolvedInputs,
    output: Path,
    design: DesignTable | None,
    memory_limit: int,
) -> Checked:
    """Check everything that needs no pixel: folders, axes, image type, design, masks.

    Parameters
    ----------
    pre
        The run's preflight.
    inputs
        The run's resolved inputs.
    output
        The run's output folder, named in the conversion a large image is told to need.
    design
        The design derived from the published description, or None. With one, the
        experiment-wide channel checks the description replaces with per-unit ones
        (:data:`GLOBAL_CHANNEL_CODES`; units may list different channels from Stage 3, S3.3)
        are left out before the bin count and the plane checks are decided, so a different
        channel count between units never skips them.
    memory_limit
        Working-memory limit per plane, in bytes.

    Returns
    -------
    Checked
    """
    if inputs.mapping is None:
        return Checked(None, None, design, [*pre.issues, _no_roles_issue()])
    root = pre.discovery.root
    # A plain stack changed since its roles were confirmed is not covered (audit 2 B-1).
    mapping = unchanged_confirmation(inputs.mapping, root)
    review = review_axes(
        pre.metadata,
        mapping,
        missing_as_singleton=inputs.missing_as_singleton,
        keep_z_stacks=inputs.keep_z_stacks,
    )
    review = with_copies_refusal(pre, review)
    type_review = review_image_type(pre.metadata, review)
    dataset, design_problems = pre.dataset, []
    if design is not None:
        design = reconcile_design(design, pre.dataset.repeats)
        design_problems = design_issues(design)
        if not design.rows and has_errors([*pre.discovery.issues, *pre.exclusion_issues]):
            design_problems = []  # such as no_images: it already says why no folder is left
        dataset = check_dataset(pre.discovery, design.repeat_groups(), excluded=pre.excluded)
    issues = [
        *pre.discovery.issues,
        *pre.exclusion_issues,
        *review.combined_issues(pre.metadata),
        *image_type_issues(inputs.image_type, type_review),
        *design_problems,
        *dataset.issues,
        *(mask_issues(pre.masks, pre.metadata, review) if pre.masks is not None else ()),
        *(pre.conversion.issues if pre.conversion is not None else ()),
    ]
    if design is not None:
        issues = [issue for issue in issues if issue.code not in GLOBAL_CHANNEL_CODES]
    bins = _bins(pre, inputs, issues)
    if not has_errors(issues):
        issues.extend(_plane_issues(pre, inputs, output, review, bins, memory_limit))
        # Chunks too large for a later brick's windows are named before the run (v0.10.1).
        issues.extend(check_window_chunks(root, review, memory_limit=memory_limit))
    # OME-Zarr chunks with no file, read as the fill value: counted, never refused (#739).
    chunks = () if has_errors(issues) else image_chunks(root, review)
    issues.extend(chunk_warnings(chunks))
    # The time between frames compared within and between conditions: never refused (#749).
    leaves, files = pre.discovery.leaves, pre.metadata.files
    issues.extend(interval_warnings(image_intervals(files, leaves, review.file_mappings)))
    issues.extend(z_step_warnings(pre, review.file_mappings))  # and the Z steps (#750)
    return Checked(review, type_review, design, issues, bins, image_chunks=chunks)


def _plane_issues(
    pre: Preflight,
    inputs: ResolvedInputs,
    output: Path,
    review: AxisReview,
    bins: int | None,
    memory_limit: int,
) -> list[ValidationIssue]:
    """Return the plane checks' issues, naming the conversion that makes large images fit."""
    root = pre.discovery.root
    command = ConvertCommand(
        root,
        confirmation_of(inputs.mapping)[0].roles_string,
        output,
        pre._chosen_exclusions,  # convert names a damaged image itself
        inputs.missing_as_singleton,
    )
    how = {"bin_count": bins, "histogram_settings": inputs.histogram_settings}
    found = check_planes(root, review, memory_limit=memory_limit, **how)
    return with_advice(found, root, review.file_mappings, command, memory_limit, **how)


def _bins(pre: Preflight, inputs: ResolvedInputs, issues: list[ValidationIssue]) -> int | None:
    """Return the bins per plane, adding ``invalid_bin_count`` to ``issues`` when refused.

    A bin count recorded for another pixel type is not reused: the new type's default is.
    """
    dtype = pre.metadata.dtype
    if dtype is None or has_errors(issues):
        return None
    asked = inputs.bin_count
    if inputs.bins_recorded_for not in (None, dtype.name):
        asked = None
    bins, bin_issue = _bin_count(dtype, asked)
    issues.extend(bin_issue)
    return bins


def _no_roles_issue() -> ValidationIssue:
    """Return the error for a run given no axis roles, with none recorded."""
    return error(
        "axes_not_confirmed",
        "No axis roles were given, and the output folder holds no earlier run that records them.",
        action="Confirm the role of each axis (the CLI: give --axes; 'check' prints the "
        "suggested value).",
    )


@dataclass(frozen=True)
class Reporting:
    """Who is told what :func:`compute_rows` does: before the first read, and each read.

    Attributes
    ----------
    reading
        As :func:`.pipeline.run_experiment`'s ``progress``: each image read.
    checking
        As :attr:`.modes.RunMode.checking`: here the phase :data:`.phases.CONTENTS`, each
        image's content SHA-256 in a ``verify_content`` run.
    memo
        As :attr:`.modes.RunMode.memo`: the SHA-256s one notebook press already took.
    reads
        As :attr:`.modes.RunMode.reads`: what was already read of the image.
    _already_read
        The images this very run read and staged before it started again without a damaged one
        (:mod:`._damaged_step`): their rows are taken from there, in a ``full`` run too.
    earlier_stain
        The channel in which the earlier run looked for bright spots (:mod:`.spot_stain`).
    """

    reading: Callable[[int, int, str], None] | None = None
    checking: Callable[[str, int, int, str], None] | None = None
    memo: ContentMemo | None = None
    _already_read: frozenset[str] = frozenset()
    reads: ImageReads | None = None
    earlier_stain: str | None = None

    @property
    def known(self) -> tuple[frozenset[str], ImageReads | None, str | None]:
        """What is known of the images already, as :class:`.resume.FileJob` takes it."""
        return self._already_read, self.reads, self.earlier_stain

    def contents(self, done: int, total: int, path: str) -> None:
        """Report the content SHA-256 of image ``done`` of ``total`` (phase ``contents``)."""
        if self.checking is not None:
            self.checking(CONTENTS, done, total, path)


@dataclass(frozen=True)
class Rows:
    """The rows of a run, and which files were read and why.

    Attributes
    ----------
    records, narrow
        The table's rows and the channel planes whose range check failed.
    qc
        The image QC row of every channel of every row (contract §19).
    found
        The files compared with the earlier run's.
    read
        The files whose pixels were read in this run.
    reason
        Why every row was recomputed, or None.
    failed
        Files whose pixels could not be read.
    failures
        ``{file: what failed}`` for each failed file (:attr:`.resume.NewRows.failures`).
    damaged
        The failed files that are themselves the cause (:attr:`.resume.NewRows._damaged`).
    entries
        The manifest entry of every analysed file, as it is now.
    resumed
        The files whose rows an interrupted run had staged, reused (design v0.4 §1).
    changed
        The files that changed while the run checked or read them (issue #90).
    discarded
        ``{file: why}`` for the staged rows not reused.
    workers
        The size of the thread pool the files were read with (issue #107; its capacity, not a
        count of the threads used; operational only).
    refused
        ``image_over_max_ram`` when nothing was read for ``max_ram``, else None.
    plan
        The worker plan the files were read with (:attr:`.resume.NewRows.plan`), or None.
    volumes
        ``{volume: its read check and pictures}`` (:attr:`.resume.NewRows.volumes`, Z2).
    light
        ``{file: the small copies of its channels}`` of the files read or resumed
        (:mod:`..small_copy`).
    older
        The oldest versions that computed the kept rows, when not this one's
        (:func:`..versions.older_rows`), as the manifest records them.
    """

    records: list[PlaneRecord]
    narrow: list[NarrowRange]
    found: Comparison
    read: tuple[str, ...]
    reason: str | None
    failed: tuple[str, ...] = ()
    failures: Mapping[str, tuple[str, ...]] = field(default_factory=dict)
    _damaged: tuple[str, ...] = ()
    entries: dict[str, FileEntry] = field(default_factory=dict)
    resumed: tuple[str, ...] = ()
    changed: tuple[str, ...] = ()
    discarded: Mapping[str, str] = field(default_factory=dict)
    workers: int = 1
    refused: ValidationIssue | None = None
    qc: list[QcRow] = field(default_factory=list)
    plan: WorkerPlan | None = None
    volumes: Mapping[str, StagedVolume] = field(default_factory=dict)
    light: Mapping[str, Mapping] = field(default_factory=dict)
    older: Mapping[str, str] = field(default_factory=dict)


def compute_rows(
    pre: Preflight,
    checked: Checked,
    settings: RunSettings,
    output: Path,
    previous: tuple[RunManifest | None, str | None],
    mode: str,
    reporting: Reporting,
    workers: Workers | None = None,
) -> Rows:
    """Reuse the earlier rows that can be reused, resume staged rows, and read the rest.

    Parameters
    ----------
    pre
        The run's preflight.
    checked
        Its header checks (without errors).
    settings
        The run's settings.
    output
        The output folder.
    previous
        :func:`.reuse.read_previous`'s answer.
    mode
        ``"restart"`` or ``"full"``.
    reporting
        Who is told of each content SHA-256 and each read (:class:`Reporting`).
    workers
        How many files may be read at once (:class:`.workers.Workers`); None: one.

    Returns
    -------
    Rows
    """
    review, root = checked.review, pre.discovery.root
    dtype = pre.metadata.dtype.name
    in_blocks = {p for i in checked.issues if i.code == "planes_read_in_blocks" for p in i.paths}
    earlier, reason = _load_previous(
        output, previous, settings, review.mapping, dtype, mode, bool(in_blocks)
    )
    earlier_qc: dict[str, list[QcRow]] = {}
    if reason is None:  # the image QC table follows the histogram table's reuse rule
        earlier_qc, reason = _load_previous_qc(output, previous[0], earlier)
    entries = file_entries(pre, review, root, in_blocks, checked.channels)
    # Strict reuse: each image's content SHA-256 joins its row key; an unreadable one fails.
    # Each image read whole (minutes on Google Drive): reported, before the first read.
    entries, unhashed = (
        with_content(entries, root, reporting.contents, reporting.memo)
        if settings.verify_content
        else (entries, [])
    )
    found = compare_with_previous(entries, previous[0], earlier, reason is not None, settings, root)
    records: list[PlaneRecord] = []
    narrow: list[NarrowRange] = []
    qc: list[QcRow] = []
    # A volume has no rows to keep: every new run reads every plane of it again (owner, Z2).
    volumes = {rel for rel, entry in entries.items() if entry.image_kind == VOLUME}
    for rel in [rel for rel in found.unchanged if rel not in volumes] if not reason else ():
        records.extend(earlier[rel])
        qc.extend(earlier_qc.get(rel, ()))
        # Kept rows keep the range checks they were written with.
        narrow.extend(entry for entry in previous[0].narrow_ranges if entry.relative_path == rel)
    job = FileJob(pre, review, settings, entries, output, mode == FULL, *reporting.known)
    changed = changed_during_check(job)
    to_read = [
        rel
        for rel in sorted(
            {
                *found.new,
                *found.changed,
                *(found.unchanged if reason else volumes & {*found.unchanged}),
            }
        )
        if rel not in changed and rel not in unhashed
    ]
    kept = set(found.unchanged) - volumes if not reason else set()
    new = new_rows(job, to_read, kept, reporting.reading, workers)
    return Rows(
        [*records, *new.records],
        [*narrow, *new.narrow],
        found,
        tuple(new.read),
        reason,
        tuple(sorted({*unhashed, *new.failed})),
        {**{rel: (f"{rel}: {UNHASHED}",) for rel in unhashed}, **new.failures},
        _damaged=tuple(sorted(new._damaged)),
        entries=entries,
        resumed=tuple(new.resumed),
        changed=tuple(sorted({*changed, *new.changed})),
        discarded=dict(sorted(new.discarded.items())),
        workers=new.workers,
        refused=new.refused,
        qc=[*qc, *new.qc],
        plan=new.plan,
        volumes=dict(sorted(new.volumes.items())),
        light=new.light,
        older=older_rows(previous[0].versions) if kept else {},
    )


UNHASHED = "its content could not be read to take its SHA-256"
"""Why an image whose content could not be hashed is ``unreadable_planes``."""

FAILURES_SHOWN = 20
"""The most failed planes of one image the ``unreadable_planes`` message names (owner decision
of 17 November 2026); the run report lists every one (``unreadable_planes`` of the report)."""


def _image_failures(rel: str, texts: tuple[str, ...]) -> list[str]:
    """Return the first :data:`FAILURES_SHOWN` failures of one image, then how many more.

    What to do about a file cut short is said once, after the last page named missing.
    """
    shown = list(texts[:FAILURES_SHOWN])
    cut = [i for i, text in enumerate(shown) if text.endswith(CUT_SHORT)]
    for i in cut[:-1]:
        shown[i] = shown[i].removesuffix(CUT_SHORT).removesuffix(".")
    if len(texts) > FAILURES_SHOWN:
        shown.append(f"and {len(texts) - FAILURES_SHOWN} more in {rel}")
    return shown


def unreadable_issue(
    failed: tuple[str, ...], failures: Mapping[str, tuple[str, ...]] | None = None
) -> ValidationIssue:
    """Return the error naming the files whose pixels could not be read.

    Parameters
    ----------
    failed
        The files, sorted.
    failures
        ``{file: what failed}``: each failed plane (T, Z and C index, channel ID) and the
        cause (Spec ADR 0003 HV3), named in the message in the order of ``failed``: at most
        :data:`FAILURES_SHOWN` per image, followed by ``and N more in <image>``. The run
        report lists every one (:attr:`..discovery_report.RunOutcome.unreadable`).

    Returns
    -------
    ValidationIssue
        ``unreadable_planes``: no table of the run is written.
    """
    found = [text for rel in failed for text in _image_failures(rel, (failures or {}).get(rel, ()))]
    capped = any(len((failures or {}).get(rel, ())) > FAILURES_SHOWN for rel in failed)
    listed = " The run report lists every failed plane." if capped else ""
    detail = f" What failed: {'; '.join(found)}.{listed}" if found else ""
    return error(
        "unreadable_planes",
        f"The pixel data of {plural(len(failed), 'image')} could not be read, although "
        "the file headers could. The files may be damaged or incomplete. A channel that "
        "cannot be measured fails the whole table, so no plane_histograms.parquet is written."
        f"{detail}",
        failed,
        "Export the images again, or exclude them from the run to continue without them.",
    )


def _first_outcome(mode: str, earlier: RunManifest | None, changes: Sequence) -> RunOutcome:
    """Return a run's outcome before any image is read: its mode, earlier root, input changes."""
    root = None if earlier is None else Path(earlier.experiment_root).as_posix()
    return RunOutcome(step="run", mode=mode, previous_root=root, changes=changes)


def outcome_of(rows: Rows | None, base: RunOutcome) -> RunOutcome:
    """Return what the run did with the earlier rows: reused, recomputed and why, removed.

    Parameters
    ----------
    rows
        The run's rows, or None when it stopped before reading.
    base
        The outcome so far (step, mode, earlier root, input changes).

    Returns
    -------
    RunOutcome
    """
    if rows is None:
        return base
    found = rows.found
    why = {rel: "new since the earlier run" for rel in found.new}
    why.update({rel: "changed since the earlier run" for rel in found.changed})
    recomputed = {rel: rows.reason or why.get(rel, "") for rel in rows.read}
    reused = () if rows.reason else found.unchanged
    return replace(
        base,
        reused=reused,
        recomputed=recomputed,
        removed=found.removed,
        resumed=rows.resumed,
        staged_discarded=rows.discarded,
        unreadable={rel: tuple(rows.failures.get(rel, ())) for rel in rows.failed},
        older=rows.older,
    )


def counts(rows: Rows | None) -> dict:
    """Return the :class:`.result.RunResult` fields that come from the rows."""
    if rows is None:
        return {}
    return {
        **asdict(rows.found),
        "rebuild_reason": rows.reason,
        "read": rows.read,
        "resumed": rows.resumed,
        "workers": rows.workers,
        "serial_reason": None if rows.plan is None else rows.plan.serial_reason,
    }
