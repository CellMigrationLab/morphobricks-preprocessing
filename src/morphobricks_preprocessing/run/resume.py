"""Read each file that needs new rows, or resume its staged rows (design v0.4 §1, PP-12).

Every file a run must compute rows for is either **resumed** (its rows staged by an
interrupted run, with the same row key: :mod:`.staging`) or **read**, and its rows staged
as soon as it is read. Whether a file stayed the file the run checked is decided by its
fingerprint (issue #90): its manifest entry records the fingerprint taken when its header
was read (between two fingerprints that must agree), and the file must still have it just
after its pixels are read. A file that changed is never staged or published: it is listed, and the
run stops with ``source_changed_during_run`` (:func:`._changed_sources.changed_issue`). In a
``verify_content`` run the row key also holds the file's content SHA-256, so staged rows are
resumed only for the same content; the content is compared once more right before the commit
(:mod:`.pipeline`), not after each read (owner decision of 22 December 2026).

Files may be read in worker threads, one file per worker (issue #107, :mod:`.workers`): a
worker only reads its file and checks it after the read (:func:`_read_checked`); the calling
thread alone resumes, stages, aggregates (in the sorted order of the files, whatever order the
workers finish in) and reports progress.
"""

from __future__ import annotations

import logging
from collections.abc import Callable, Mapping
from concurrent.futures import ThreadPoolExecutor, as_completed
from dataclasses import dataclass, field, replace
from pathlib import Path

from morphobricks_normalization.records import PlaneRecord

from ..axes import AxisReview
from ..fingerprint import Fingerprint, RowKey, current_fingerprint
from ..image_qc_table import QcRow
from ..manifest import FileEntry, NarrowRange, RunSettings
from ..manifest_volume import VOLUME
from ..plane_errors import image_at_fault
from ..planes import PlaneReadError
from ..small_copy import SmallCopy
from ..stack_sum import sums_compare
from ..validation import ValidationIssue
from ..versions import versions_known
from .image_reads import ImageReads
from .preflight import Preflight
from .rows import ChannelReadError, _read_file, measured_sum
from .spot_stain import SpotStain
from .staging import StagedFile, discard_staged, load_staged, stage_file, staging_key
from .volume_read import mask_identity, read_volume
from .volume_staging import (
    StagedVolume,
    discard_staged_volume,
    from_check,
    load_staged_volumes,
    stage_volume,
    volume_key,
)
from .workers import WorkerPlan, Workers, plan_workers, serial_plan

logger = logging.getLogger(__name__)


@dataclass
class NewRows:
    """The rows of the files a run computed or resumed.

    Attributes
    ----------
    records, narrow
        Their rows and narrow-range checks.
    qc
        The image QC rows of their channel planes (contract §19).
    read
        The files whose pixels were read.
    resumed
        The files whose staged rows were reused.
    failed
        The files whose pixels could not be read.
    failures
        ``{file: what failed}`` for each failed file: every plane and channel that could not
        be measured, with the cause (Spec ADR 0003 HV3), or the file and the cause.
    damaged
        The failed files that are themselves the cause (:func:`..plane_errors.image_at_fault`),
        not the computer: a run leaves them out.
    changed
        The files that changed while the run checked or read them.
    discarded
        ``{file: why}`` for the staged rows not reused.
    workers
        The size of the thread pool the files were read with, ``min(planned, files to read)``
        (its capacity, not a count of the threads used; 1: in the calling thread).
    refused
        ``image_over_max_ram`` when no file was read because one cannot be read within
        ``max_ram`` (:func:`.workers.plan_workers`), else None.
    plan
        The worker plan the files were read with, with why the default read one at a time
        (:attr:`.workers.WorkerPlan.serial_reason`, decision 36); None when nothing was planned.
    volumes
        ``{volume: its staged read check}`` for every volume read or resumed (no rows, Z2).
    light
        ``{file: the small copies of its channels}`` (:mod:`..small_copy`).
    """

    records: list[PlaneRecord] = field(default_factory=list)
    narrow: list[NarrowRange] = field(default_factory=list)
    qc: list[QcRow] = field(default_factory=list)
    read: list[str] = field(default_factory=list)
    resumed: list[str] = field(default_factory=list)
    failed: list[str] = field(default_factory=list)
    failures: dict[str, tuple[str, ...]] = field(default_factory=dict)
    _damaged: list[str] = field(default_factory=list)
    changed: list[str] = field(default_factory=list)
    discarded: dict[str, str] = field(default_factory=dict)
    workers: int = 1
    refused: ValidationIssue | None = None
    plan: WorkerPlan | None = None
    volumes: dict[str, StagedVolume] = field(default_factory=dict)
    light: dict[str, Mapping[str, SmallCopy]] = field(default_factory=dict)


@dataclass(frozen=True)
class FileJob:
    """What a run needs to compute the rows of its files.

    Attributes
    ----------
    pre, review
        The run's preflight and axis review.
    settings
        The run's settings.
    entries
        Every analysed file's manifest entry, as it is now.
    output
        The output folder (holding the staging folder).
    full
        A ``full`` run: no staged row is reused.
    _already_read
        But those of the images this very run read, before it started again without a damaged
        one (:mod:`._damaged_step`): they count as read, not as resumed.
    reads
        What the registration of one image already read of it (:mod:`.image_reads`), or None.
    earlier_stain
        The channel in which the earlier run looked for bright spots, or None.
    stain
        The channel to look for bright spots in; :func:`new_rows` makes it.
    """

    pre: Preflight
    review: AxisReview
    settings: RunSettings
    entries: Mapping[str, FileEntry]
    output: Path
    full: bool
    _already_read: frozenset[str] = frozenset()
    reads: ImageReads | None = None
    earlier_stain: str | None = None
    stain: SpotStain = field(default_factory=lambda: SpotStain({}, ()))


def changed_during_check(job: FileJob) -> list[str]:
    """Return the files whose entry's fingerprint is not the one taken with their header.

    Parameters
    ----------
    job
        The run's files.

    Returns
    -------
    list of str
        The files whose header is not known to describe them as fingerprinted (they
        changed, or went missing, while the run checked them), sorted.
    """
    bound = job.pre.header_fingerprints
    return sorted(
        rel
        for rel, entry in job.entries.items()
        if bound and bound.get(rel) != Fingerprint.recorded(entry)
    )


def new_rows(
    job: FileJob,
    to_read: list[str],
    keep: set[str],
    progress: Callable[[int, int, str], None] | None,
    workers: Workers | None = None,
) -> NewRows:
    """Resume or read every file of ``to_read``, staging the rows of each file read.

    A sample of the files comes first (:class:`.spot_stain.SpotStain`). With one worker (the
    default) each file is resumed or read in turn in the calling thread. With more (issue
    #107), the staged rows are resumed first, then each file left is read in a worker thread
    (:func:`_read_checked`: its read and its post-read checks only), at most
    :func:`.workers.plan_workers` at once; this thread alone stages each file's rows as soon as
    its worker returns, and calls ``progress``. Either way the files read are aggregated in the
    order of ``to_read``. A worker's exception stops the run: the files not yet read are
    cancelled, and the rows already staged are resumed by the next run.

    Parameters
    ----------
    job
        The run's files.
    to_read
        The files that need new rows, sorted.
    keep
        The files whose rows the earlier table gives: staged rows of these are discarded.
    progress
        As :func:`.pipeline.run_experiment`.
    workers
        How many files may be read at once (:class:`.workers.Workers`); None: one.

    Returns
    -------
    NewRows
    """
    job = replace(job, stain=SpotStain(job.entries, to_read, job.earlier_stain if keep else None))
    found = NewRows()
    staged, found.discarded = load_staged(job.output)
    volumes, volumes_discarded = load_staged_volumes(job.output)
    found.discarded.update(volumes_discarded)
    for rel in sorted(set(staged) - set(to_read)):
        found.discarded[rel] = (
            "the table already holds its rows" if rel in keep else "the image is not analysed"
        )
        discard_staged(job.output, rel)
    for rel in sorted(set(volumes) - set(to_read)):
        found.discarded[rel] = "the image is not analysed"
        discard_staged_volume(job.output, rel)
    staged = _by_kind(job, staged, volumes, found)
    workers = workers or Workers()
    # The pixel type once: MetadataReport.dtype looks at every header (O(n) per call).
    dtype = job.pre.metadata.dtype.name
    keys = {rel: _staging_key(job, rel, dtype) for rel in to_read}
    if workers.count == 1:
        found.plan = serial_plan(workers)
        results = {}
        for done, rel in enumerate(job.stain.order):
            if progress is not None:
                progress(done, len(to_read), rel)
            if _resumed(job, rel, keys[rel], staged.get(rel), found):
                job.stain.seen(rel, found.light.get(rel, {}))
            else:
                results[rel] = _taken(job, keys[rel], _read_checked(job, rel))
        _add_all(results, found)
    else:
        _read_in_workers(job, keys, staged, found, (workers, progress))
    if progress is not None:
        progress(len(to_read), len(to_read), "")
    found.resumed.sort()  # the sample was resumed first
    found.light = {rel: job.stain.only(rel, copies) for rel, copies in found.light.items()}
    return found


def _by_kind(
    job: FileJob, rows: dict[str, StagedFile], volumes: dict[str, StagedVolume], found: NewRows
) -> dict[str, StagedFile | StagedVolume]:
    """Keep, per file, the staged form of its kind now; discard the other (a kind changed)."""
    kept: dict[str, StagedFile | StagedVolume] = {}
    for rel in sorted({*rows, *volumes}):
        volume = _is_volume(job, rel)
        if rel in rows and volume:
            found.discarded[rel] = "the image is now read as a volume"
            discard_staged(job.output, rel)
        if rel in volumes and not volume:
            found.discarded[rel] = "the image is now read as a plane image"
            discard_staged_volume(job.output, rel)
        if (volumes if volume else rows).get(rel) is not None:
            kept[rel] = (volumes if volume else rows)[rel]
    return kept


def discard_rows(output: Path, paths: list[str]) -> list[str]:
    """Remove what is staged of images the check before the commit refused; return the images.

    Their pixels may have been read from other content than the one their staged rows are keyed
    by, so a later run must not resume them.
    """
    for rel in paths:
        discard_staged(output, rel)
        discard_staged_volume(output, rel)
    return paths


def _is_volume(job: FileJob, rel: str) -> bool:
    """Return whether a file of the run is a volume (its rows are a read check, Z2)."""
    entry = job.entries.get(rel)
    return entry is not None and entry.image_kind == VOLUME


def _staging_key(job: FileJob, rel: str, dtype: str) -> dict:
    """Return the staging key of one file in this run (``dtype``: the pixel type's name).

    A volume's key also names the read check's algorithm, its masks' fingerprints (A2) and the
    memory limit.
    """
    root = job.pre.discovery.root.as_posix()
    key = staging_key(RowKey.of(job.entries[rel], job.settings, root), dtype)
    if not _is_volume(job, rel):
        return key
    summed = sums_compare(job.entries.values())
    return volume_key(key, mask_identity(job.pre, rel), job.settings.memory_limit, summed)


def _resumed(
    job: FileJob, rel: str, key: dict, earlier: StagedFile | StagedVolume | None, found: NewRows
) -> bool:
    """Resume a file's staged rows (or volume check) when still valid; discard them otherwise.

    The file must still have the fingerprint its entry records (taken with its header in this
    run) and the staged key must be this run's key, which names that fingerprint: a volume
    staged before a change of its file, its masks or the check's algorithm is read again.
    """
    if earlier is None:
        return False
    now = current_fingerprint(job.pre.discovery.root / rel)
    unchanged = now == Fingerprint.recorded(job.entries[rel])
    volume = isinstance(earlier, StagedVolume)
    staged = earlier.key
    left_out = volume and (earlier.pictures_left_out or key.get("summed") and not earlier.light)
    if volume and not left_out:  # complete: the same at any memory limit
        staged = {**staged, "memory_limit": key.get("memory_limit")}
    same = staged == key and versions_known()  # an unknown version equals none
    full = job.full and rel not in job._already_read
    if not full and same and unchanged and volume == _is_volume(job, rel):
        if volume:
            found.volumes[rel] = earlier
            found.light[rel] = earlier.light
        else:
            found.records.extend(earlier.records)
            found.narrow.extend(earlier.narrow)
            found.qc.extend(earlier.qc)
            found.light[rel] = earlier.light
        (found.read if rel in job._already_read else found.resumed).append(rel)
        return True
    found.discarded[rel] = _why_any_discarded(earlier.key, key, full, unchanged)
    (discard_staged_volume if volume else discard_staged)(job.output, rel)
    return False


def _why_any_discarded(staged: dict, now: dict, full: bool, unchanged: bool) -> str:
    """Say why staged rows or a staged volume check are not reused."""
    if "volume_check" not in staged and "volume_check" not in now:
        return _why_discarded(staged, now, full, unchanged)
    if full or not unchanged or "volume_check" not in staged or "volume_check" not in now:
        inner = (staged.get("row_key", staged), now.get("row_key", now))
        if full or not unchanged or inner[0] != inner[1]:
            return _why_discarded(*inner, full, unchanged)
        return "the image is now read as another kind (volume or plane image)"
    if staged["volume_check"] != now["volume_check"]:
        return "its read check was staged by another version"
    if staged.get("masks") != now.get("masks"):
        return "its masks changed since its read check was staged"
    if staged.get("memory_limit") != now.get("memory_limit"):
        return "the memory limit changed since its read check was staged"
    return _why_discarded(staged["row_key"], now["row_key"], full, unchanged)


def _read_in_workers(
    job: FileJob,
    keys: Mapping[str, dict],
    staged: Mapping[str, StagedFile],
    found: NewRows,
    how: tuple[Workers, Callable[[int, int, str], None] | None],
) -> None:
    """Resume the staged files, then read the others in worker threads (issue #107).

    ``progress`` (in ``how``) is called in this thread as each file is done, resumed or
    read, with the number of files done before it. Nothing is read when the plan refuses.
    """
    workers, progress = how
    total, done = len(keys), 0
    pending = []
    for rel in job.stain.order:
        if _resumed(job, rel, keys[rel], staged.get(rel), found):
            job.stain.seen(rel, found.light.get(rel, {}))
            if progress is not None:
                progress(done, total, rel)
            done += 1
        else:
            pending.append(rel)
    mappings = job.review.file_mappings
    plan = plan_workers(workers, job.pre.discovery.root, pending, mappings, job.settings)
    found.refused, found.plan = plan.refused, plan
    if plan.refused is not None or not pending:
        return  # no image read: found.workers stays 1
    # No larger pool than images to read: the number reported is the pool's capacity (the
    # most images read at once), not a count of the distinct threads the pool started.
    found.workers = min(plan.count, len(pending))
    logger.info("Reading %d images with %d workers", len(pending), found.workers)
    results: dict[str, FileRead] = {}
    pool = ThreadPoolExecutor(found.workers, thread_name_prefix="morphobricks-read")
    try:
        futures = {pool.submit(_read_checked, job, rel): rel for rel in pending}
        for future in as_completed(futures):
            result = future.result()  # a worker's exception is raised here, in this thread
            results[result.relative_path] = _taken(job, keys[result.relative_path], result)
            if progress is not None:
                progress(done, total, result.relative_path)
            done += 1
    finally:
        # Files not yet started are cancelled; the ones being read are waited for.
        pool.shutdown(wait=True, cancel_futures=True)
    _add_all(results, found)


READ, FAILED, CHANGED = "read", "failed", "changed"


@dataclass(frozen=True)
class FileRead:
    """What a worker returns for one file (issue #107).

    Attributes
    ----------
    relative_path
        The file.
    status
        ``"read"``, ``"failed"`` (its pixels could not be read) or ``"changed"`` (it changed
        while it was read: never staged or published).
    rows, ranges, qc
        Its rows, narrow-range checks and image QC rows; empty unless read.
    volume
        A volume's read check and pictures, when read (it has no rows).
    failures
        When failed: each plane and channel that could not be measured, with the cause, or
        the file and the cause when it could not be read plane by plane.
    light
        The small copies of its channels (:mod:`..small_copy`); empty unless read.
    damaged
        When failed: whether the file is the cause, not the computer.
    """

    relative_path: str
    status: str
    rows: tuple[PlaneRecord, ...] = ()
    ranges: tuple[NarrowRange, ...] = ()
    failures: tuple[str, ...] = ()
    qc: tuple[QcRow, ...] = ()
    volume: StagedVolume | None = None
    light: Mapping[str, SmallCopy] = field(default_factory=dict)
    _damaged: bool = False


def _read_checked(job: FileJob, rel: str) -> FileRead:
    """Read one file between two fingerprints; change no state of the run (a worker's job).

    An exception other than :class:`..planes.PlaneReadError` stops the run as it is, with a
    note naming the image: from a worker thread, the traceback alone does not say which.
    """
    try:
        return _read_between_fingerprints(job, rel)
    except Exception as exc:
        exc.add_note(f"While reading the image {rel}")
        raise


def _read_between_fingerprints(job: FileJob, rel: str) -> FileRead:
    """Read one file and check that it did not change while it was read."""
    root = job.pre.discovery.root
    # The entry's fingerprint is the one taken with the header: a file changed since then
    # (before or during the read) has another one after the read.
    expected = Fingerprint.recorded(job.entries[rel])
    labels = job.entries[rel].labels
    if _is_volume(job, rel):
        return _read_volume_between(job, rel, expected)
    if job.reads is not None and (known := job.reads.pixels(*_reads_key(job, rel))) is not None:
        return known if current_fingerprint(root / rel) == expected else FileRead(rel, CHANGED)
    try:
        rows, ranges, qc, light = _read_file(
            root / rel,
            rel,
            labels,
            job.review.file_mappings[rel],
            job.settings,
            job.entries[rel].position_id,
            job.entries[rel].channel_ids,
            job.stain.wanted(rel),
        )
    except ChannelReadError as exc:
        logger.warning("Cannot read the planes of %s", rel, exc_info=True)
        return _failed(job, rel, tuple(f.text(rel) for f in exc.failures), image_at_fault(exc))
    except PlaneReadError as exc:
        logger.warning("Cannot read the planes of %s", rel, exc_info=True)
        cause = f"{rel}: {str(exc).replace(str(root / rel), rel)}"
        return _failed(job, rel, (cause,), image_at_fault(exc))
    if current_fingerprint(root / rel) != expected:
        return FileRead(rel, CHANGED)
    found = FileRead(rel, READ, tuple(rows), tuple(ranges), qc=tuple(qc), light=light)
    if job.reads is not None:
        job.reads.keep_pixels(*_reads_key(job, rel), found)
    return found


def _reads_key(job: FileJob, rel: str) -> tuple[RowKey, str]:
    """Return what the rows of the one new image depend on, wherever its copy is.

    Only for :class:`.image_reads.ImageReads`: the pixel type is asked of all images each time.
    """
    return RowKey.of(job.entries[rel], job.settings, ""), job.pre.metadata.dtype.name


def _failed(job: FileJob, rel: str, failures: tuple[str, ...], damaged: bool) -> FileRead:
    """Return a file that could not be read; one that changed meanwhile is changed, not damaged."""
    expected = Fingerprint.recorded(job.entries[rel])
    if damaged and current_fingerprint(job.pre.discovery.root / rel) != expected:
        return FileRead(rel, CHANGED)
    return FileRead(rel, FAILED, failures=failures, _damaged=damaged)


def _read_volume_between(job: FileJob, rel: str, expected: Fingerprint) -> FileRead:
    """Check one volume, and that it did not change while it was read (as a file's rows)."""
    root = job.pre.discovery.root
    mapping, entry = job.review.file_mappings[rel], job.entries[rel]
    key = _staging_key(job, rel, job.pre.metadata.dtype.name)
    how = job.settings.memory_limit, key["summed"]
    check, failure, damaged = read_volume(job.pre, rel, mapping, entry, how)
    if check is None:
        logger.warning("Cannot read the planes of the volume %s: %s", rel, failure)
        return _failed(job, rel, (failure,), damaged)
    if current_fingerprint(root / rel) != expected:
        return FileRead(rel, CHANGED)
    image = job.pre.discovery.root / rel, rel, entry.labels, entry.position_id
    summed = measured_sum(check.sums, image, entry.channel_ids, job.settings, job.stain.wanted(rel))
    volume = from_check(rel, key, check, summed)
    return FileRead(rel, READ, volume=volume, light=volume.light)


def _stage(job: FileJob, key: dict, result: FileRead) -> None:
    """Stage a file read: a volume's check and pictures, or a file's rows."""
    if result.volume is not None:
        stage_volume(job.output, result.volume)
    else:
        stage_file(job.output, key, result.rows, result.ranges, result.qc, result.light)


def _taken(job: FileJob, key: dict, result: FileRead) -> FileRead:
    """Stage a file's rows when it was read, and return what happened."""
    if result.status == READ:
        _stage(job, key, result)
    job.stain.seen(result.relative_path, result.light)
    return result


def _add_all(results: Mapping[str, FileRead], found: NewRows) -> None:
    """Add the files read to ``found``, sorted, whatever order they were read in."""
    for rel in sorted(results):
        _add(results[rel], found)


def _add(result: FileRead, found: NewRows) -> None:
    """Add one file's result to ``found`` (its rows when read, else its name in a list)."""
    rel = result.relative_path
    if result.status == FAILED:
        found.failed.append(rel)
        found.failures[rel] = result.failures
        if result._damaged:
            found._damaged.append(rel)
    elif result.status == CHANGED:
        found.changed.append(rel)
    elif result.volume is not None:
        found.volumes[rel] = result.volume
        found.light[rel] = result.light
        found.read.append(rel)
    else:
        found.records.extend(result.rows)
        found.narrow.extend(result.ranges)
        found.qc.extend(result.qc)
        found.light[rel] = result.light
        found.read.append(rel)


def _why_discarded(staged: dict, now: dict, full: bool, unchanged: bool) -> str:
    """Say why a file's staged rows are not reused (``unchanged``: its fingerprint now)."""
    if full:
        return "a full run reuses no staged row"
    if (
        not unchanged
        or staged.get("row_key", {}).get("fingerprint") != now["row_key"]["fingerprint"]
    ):
        return "the image changed since its rows were staged"
    content = (
        staged.get("row_key", {}).get("content_sha256"),
        now["row_key"].get("content_sha256"),
    )
    if content[0] != content[1]:
        if None in content:
            return "content verification (verify_content) was turned on or off since then"
        return "the image's content (SHA-256) changed since its rows were staged"
    if not versions_known():
        return "the version in use is unknown (not installed), so no staged row is reused"
    if {k: staged.get(k) for k in ("versions", "schema_version")} != {
        k: now[k] for k in ("versions", "schema_version")
    }:
        return "its rows were staged by another version"
    if staged.get("dtype") != now["dtype"]:
        return "the experiment's pixel type changed since its rows were staged"
    limits = (staged.get("row_key", {}).get("block_limit"), now["row_key"].get("block_limit"))
    if limits[0] != limits[1]:
        return "its planes' block layout (the memory limit) changed since its rows were staged"
    return "its axis roles, labels, folder or row settings changed since its rows were staged"
