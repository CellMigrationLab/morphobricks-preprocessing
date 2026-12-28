"""Decide which rows of an earlier run can be reused (contract §9, plan §7).

Moved from ``run.py`` (PP-3).
"""

from __future__ import annotations

import json
import logging
from collections.abc import Mapping
from dataclasses import replace
from pathlib import Path

from morphobricks_normalization.parquet_io import read_plane_histograms
from morphobricks_normalization.ranges import HistogramSettings
from morphobricks_normalization.records import PlaneRecord
from morphobricks_normalization.table_format import (
    OUTPUT_FILENAME,
    SCHEMA_VERSION,
    PlaneHistogramsError,
)

from ..axes import (
    AxisMapping,
)
from ..discovery import OUTPUT_FOLDER_SUFFIX
from ..discovery_report import REPORT_FILENAME, WRITTEN
from ..histogram_parts import PartsUnusable, record_parts
from ..histogram_pools import compact
from ..image_qc_record import IMAGE_QC_FILENAME, same_metrics
from ..image_qc_table import ImageQcFormatError, QcRow, read_image_qc
from ..manifest import (
    MANIFEST_FILENAME,
    ManifestFormatError,
    RunManifest,
    RunSettings,
    file_sha256,
    read_manifest,
)
from ..manifest_closed import normalization_misfit
from ..manifest_errors import ManifestVersionError
from ..planes import format_bytes
from ..validation import ValidationIssue, error
from ..versions import recompute_reason, restart_text
from .modes import FULL
from .newer_run import newer_run_issues
from .newer_run import older_run_issues as older_run_issues  # for the command line (G8)

logger = logging.getLogger(__name__)


NO_EARLIER_RUN = ""
"""The :func:`recorded_generation` of an output folder without a manifest."""
EARLIER_RUN_CHANGED = "earlier_run_changed"
MANIFEST_NOT_A_FILE = "run_manifest_not_a_file"
NORMALIZATION_MISFIT = "normalization_does_not_fit"
_NOT_A_FILE = "not a file"
"""The :func:`recorded_generation` of a manifest's path that holds no file: never a SHA-256."""


def blocked_run_issues(output: Path) -> list[ValidationIssue]:
    """Refuse a run that could not be published or opened, before anything is read or written.

    Also a folder holding a run made by a newer preprocessing (:mod:`.newer_run`, Spec A14):
    running here would replace it.
    """
    issues = [*manifest_not_a_file_issues(output), *newer_run_issues(output)]
    return [*issues, *_normalization_issues()]


def _normalization_issues() -> list[ValidationIssue]:
    """Refuse an installed normalization whose settings a manifest cannot record."""
    misfit = normalization_misfit()
    if misfit is None:
        return []
    return [
        error(
            NORMALIZATION_MISFIT,
            f"{misfit} No image was read and nothing was written.",
            [],
            "Install morphobricks-preprocessing again: it brings the morphobricks-normalization "
            "it was made for. Then run again.",
        )
    ]


def manifest_not_a_file_issues(output: Path, *, during: bool = False) -> list[ValidationIssue]:
    """Refuse an output folder whose ``run_manifest.json`` is not a file, before any write.

    A run publishes its generation by replacing that file (:mod:`.generation`), which cannot
    replace a folder, and would wait for ever on reading a named pipe (#674); what is there is
    never removed (it is not something this brick writes). Readers take it as an unreadable
    manifest (:func:`.manifest.read_manifest`), as a corrupt one. ``during``: it appeared
    while the run read the images, and stopped its publication.
    """
    path = Path(output) / MANIFEST_FILENAME
    if not _not_a_file(path):
        return []
    what = "a folder" if path.is_dir() else "something that is not a regular file,"
    it = "folder" if path.is_dir() else "item"
    done = "It appeared during the run. Nothing was published."
    done = done if during else "Nothing was read or written."
    return [
        error(
            MANIFEST_NOT_A_FILE,
            f"The output folder holds {what} named {MANIFEST_FILENAME}, where a run records "
            f"its manifest, so no run can be published there. {done}",
            [path.as_posix()],
            f"Move or rename that {it} (preprocessing never writes a {it} of that name), "
            "or choose another output folder, then run again.",
        )
    ]


def _not_a_file(path: Path) -> bool:
    """Return True for a folder, a named pipe or any other thing there that is not a file."""
    return path.exists() and not path.is_file()


def recorded_generation(output: Path) -> str:
    """Return the SHA-256 of the output folder's ``run_manifest.json``, or :data:`NO_EARLIER_RUN`.

    The generation a run's settings were resolved against (review br blocker 3): taken before
    the manifest is read for the plan, and again under the run's lock.
    """
    path = Path(output) / MANIFEST_FILENAME
    if _not_a_file(path):  # never equal to a SHA-256, so a run bound to one is refused
        return _NOT_A_FILE
    try:
        return file_sha256(path)
    except FileNotFoundError:
        return NO_EARLIER_RUN


def earlier_report(output: Path) -> Mapping:
    """Return the report of the run published in ``output``; empty without one of its own.

    Read before a run writes its provisional report there. A report of another manifest, or of a
    run that wrote nothing, is not the published run's.
    """
    try:
        data = json.loads((output / REPORT_FILENAME).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}
    if not isinstance(data, dict) or data.get("status") != WRITTEN:
        return {}
    return data if data.get("manifest_sha256") == recorded_generation(output) else {}


def earlier_run_changed_issue(output: Path) -> ValidationIssue:
    """Return the error of a run whose earlier run changed after its settings were resolved."""
    return error(
        EARLIER_RUN_CHANGED,
        "The earlier run in the output folder changed after this run's settings were resolved "
        "against it (another run published there in between), so the values it would take "
        "over may not be the recorded ones. Nothing was read or written.",
        [Path(output).as_posix()],
        "Plan the run again (plan_preprocessing, or run the command or press Compute "
        "histograms again): its settings are then resolved against the run now recorded.",
    )


def read_previous(output: Path) -> tuple[RunManifest | None, str | None]:
    """Read the earlier run's manifest in the output folder.

    Parameters
    ----------
    output
        The output folder.

    Returns
    -------
    tuple
        ``(manifest, None)``, or ``(None, why there is none)``.
    """
    manifest_path = output / MANIFEST_FILENAME
    if not manifest_path.exists():
        return None, "there is no earlier run in the output folder"
    try:
        return read_manifest(manifest_path), None
    except ManifestVersionError as exc:  # said once, by the folder check (older_run_issues)
        logger.info("%s", exc)
        return None, f"the earlier run is of another version (run manifest version {exc.found})"
    except ManifestFormatError as exc:
        logger.warning("Cannot read %s: %s", manifest_path, exc)
        return None, "the earlier run manifest could not be read"


def experiment_beside(output: Path) -> Path | None:
    """Return the experiment folder whose default output folder ``output`` is, if it is there.

    The default output folder is ``<experiment>_MorphoBricks_Preprocessing`` beside the
    experiment, so before the first run the folder of that name is the experiment. None for an
    output folder of another name, or when no such folder is beside it. The path is written as
    ``output`` is.
    """
    name = output.name.removesuffix(OUTPUT_FOLDER_SUFFIX)
    if name in ("", output.name):
        return None
    beside = output.with_name(name)
    return beside if beside.is_dir() else None


def recorded_experiment_root(
    output: Path | None,
) -> tuple[Path | None, ValidationIssue | None]:
    """Return the experiment folder the run in ``output`` recorded, or why there is none.

    Only a manifest of v0.4.0 or later (version 2) records it usably (design v0.4 §1).

    Parameters
    ----------
    output
        The output folder, resolved, or None when none was given.

    Returns
    -------
    tuple
        ``(experiment folder, None)``, or ``(None, error)``: ``experiment_not_recorded``,
        naming what is missing.
    """
    if output is None:
        why = "neither the experiment folder nor the output folder was given"
        paths: list[str] = []
    else:
        manifest, missing = read_previous(output)
        if manifest is not None:
            return Path(manifest.experiment_root), None
        why = f"the output folder records none: {missing}"
        paths = [output.as_posix()]
    return None, error(
        "experiment_not_recorded",
        f"No experiment folder was given, and {why}.",
        paths,
        "Give the experiment folder, or the output folder (--output) of a run written by this "
        "version, whose manifest records it.",
    )


def _load_previous(
    output: Path,
    previous: tuple[RunManifest | None, str | None],
    settings: RunSettings,
    mapping: AxisMapping,
    dtype: str,
    mode: str,
    blocks_now: bool = False,
) -> tuple[dict[str, list[PlaneRecord]], str | None]:
    """Load the earlier run's rows by file, and say why they cannot be reused.

    ``previous`` is :func:`read_previous`'s answer. In ``full`` mode no row is reused.
    ``blocks_now``: whether this run reads any plane in blocks (see :func:`_settings_changed`).
    """
    if (restart := restart_text()) is not None:
        logger.warning(restart)
    manifest, missing = previous
    table_path = output / OUTPUT_FILENAME
    if manifest is None:
        return {}, missing
    if mode == FULL:
        return {}, "a full run was asked for (mode full)"
    if manifest.schema_version != str(SCHEMA_VERSION):
        return {}, "the earlier table uses a different format version"
    if reason := recompute_reason(manifest.versions):  # never recorded as this version's (#602)
        return {}, reason
    if manifest.dtype != dtype:
        return {}, f"the pixel type changed from {manifest.dtype} to {dtype}"
    blocked = blocks_now or any(f.read_in_blocks for f in manifest.files)
    changed = _settings_changed(manifest.settings, settings, blocked)
    if changed is not None:
        return {}, changed
    if (manifest.mapping.axes, manifest.mapping.roles) != (mapping.axes, mapping.roles):
        return {}, "the axis mapping changed"
    if manifest.histogram_table_sha256 is None:  # all_volumes: the earlier run wrote no table
        return {}, "the earlier run held only Z-stacks, which leave no histogram to reuse"
    if not table_path.exists() or file_sha256(table_path) != manifest.histogram_table_sha256:
        return {}, "the histogram table was changed or replaced after the earlier run"
    try:
        rows = _compact_rows(table_path)
    except PlaneHistogramsError:
        logger.warning("Cannot read %s", table_path, exc_info=True)
        return {}, "the earlier histogram table could not be read"
    by_file: dict[str, list[PlaneRecord]] = {}
    for record in rows:
        by_file.setdefault(record.source_relative_path, []).append(record)
    return by_file, None


def _compact_rows(table: Path) -> list[PlaneRecord]:
    """Return the table's rows, each histogram held as its occupied bins (#77).

    Read in parts, so that the dense histograms are never all in memory; a table that cannot be
    read in parts is read whole, which says why if it is refused.
    """
    try:
        return [compact_row(row) for _, rows in record_parts(table) for row in rows]
    except PartsUnusable:
        return [compact_row(row) for row in read_plane_histograms(table)]


def compact_row(row: PlaneRecord) -> PlaneRecord:
    """Return the row with compact histograms (also a staged row, :mod:`.staging`)."""
    return replace(row, histograms=tuple(map(compact, row.histograms)))


def _load_previous_qc(
    output: Path, manifest: RunManifest, earlier: dict[str, list[PlaneRecord]]
) -> tuple[dict[str, list[QcRow]], str | None]:
    """Load the earlier run's image QC rows by file, and say why they cannot be reused.

    They follow the histogram table's reuse rule (contract §19): the earlier rows are reused
    only with the image QC table the manifest names (its SHA-256), measured by the same
    metric definitions (version and settings), and holding one row for each channel of each
    earlier histogram row, with that row's full identity (position, image, Z, T, labels, path,
    plane ID and channel, not only plane ID and channel); otherwise every row is recomputed,
    with the reason.
    """
    entry, path = manifest.image_qc, output / IMAGE_QC_FILENAME
    if not same_metrics(entry):
        return {}, "the image QC metrics changed since the earlier run"
    if not path.exists() or file_sha256(path) != entry["sha256"]:
        return {}, "the image QC table was changed or replaced after the earlier run"
    try:
        rows = read_image_qc(path)
    except ImageQcFormatError:
        logger.warning("Cannot read %s", path, exc_info=True)
        return {}, "the earlier image QC table could not be read"
    expected = [
        QcRow.identity_of(r, c) for records in earlier.values() for r in records for c in r.channels
    ]
    if sorted(row.identity for row in rows) != sorted(expected):
        return {}, "the earlier image QC table does not match the histogram table"
    by_file: dict[str, list[QcRow]] = {}
    for row in rows:
        by_file.setdefault(row.relative_path, []).append(row)
    return by_file, None


def _settings_changed(before: RunSettings, now: RunSettings, blocked: bool = False) -> str | None:
    """Say which setting that changes every row (or how rows are reused) changed, or None.

    Turning content verification on or off recomputes every row: rows recorded without a
    content SHA-256 cannot be verified, and reuse never changes its rule silently.

    The memory limit changes no histogram row and, for 8- and 16-bit images, no image QC row,
    but it sets the blocks a plane is read in, on which the last digits of a float plane's QC
    metrics can depend (contract §19): another limit recomputes every row when ``blocked``
    (the earlier run or this one reads a plane in blocks). With only whole planes on both
    sides it changes no row.
    """
    if before.bin_count != now.bin_count:
        return f"the bin count changed from {before.bin_count:,} to {now.bin_count:,}"
    if before.histogram != now.histogram:
        was, will = _describe_histogram(before.histogram), _describe_histogram(now.histogram)
        if was == will:
            return "the limit of the histogram range check changed"
        return f"the histogram range changed from {was} to {will}"
    if before.verify_content != now.verify_content:
        state = "turned on" if now.verify_content else "turned off"
        return f"content verification (verify_content) was {state}"
    if blocked and before.memory_limit != now.memory_limit:
        return (
            f"the memory limit changed from {format_bytes(before.memory_limit)} to "
            f"{format_bytes(now.memory_limit)} (the image QC metrics of planes read in blocks "
            "depend on the block layout)"
        )
    return None


def _describe_histogram(settings: HistogramSettings) -> str:
    """Describe the histogram range in words, e.g. ``"robust (0.01-99.99 %)"``."""
    if settings.robust:
        low, high = settings.robust_quantiles
        return f"robust ({low:g}-{high:g} %)"
    return "minimum to maximum"
