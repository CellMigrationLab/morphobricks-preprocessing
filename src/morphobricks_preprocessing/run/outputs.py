"""What a run writes into its publication folder: the tables and the manifest (contract §9).

:func:`write_generation` writes the histogram table, the image QC table, the experiment design
and the manifest, and returns the manifest's SHA-256; :func:`replaced_files` names the earlier
outputs the run replaces or removes. Moved from :mod:`.pipeline`.
"""

from __future__ import annotations

from collections import Counter
from collections.abc import Mapping, Sequence
from dataclasses import replace
from datetime import UTC, datetime
from pathlib import Path

from morphobricks_normalization.parquet_io import write_plane_histograms
from morphobricks_normalization.records import PlaneRecord
from morphobricks_normalization.table_format import EARLIER_FILENAME, OUTPUT_FILENAME

from ..channel_identity import ChannelIdentityReport
from ..design import DESIGN_FILENAME, write_experiment_design
from ..discovery_report import REPORT_FILENAME, REPORT_HTML_FILENAME, REPORT_TEXT_FILENAME
from ..fov_identity import checked_images
from ..histogram_parts import checked_content_sha256
from ..image_qc_record import IMAGE_QC_FILENAME, image_qc_entry
from ..image_qc_table import coverage_problem, write_image_qc
from ..intensity import IntensityReport
from ..manifest import (
    MANIFEST_FILENAME,
    FileEntry,
    RunManifest,
    RunSettings,
    file_sha256,
    package_versions,
    write_manifest,
)
from ..manifest_checks import MIXED, compute_checks, mixed_text, uncalibrated_text
from ..manifest_versions import MANIFEST_VERSION
from ..manifest_volume import (
    ARTIFACTS_COMPUTED,
    AXIS_UNCALIBRATED,
    VOLUME,
    artifacts_state,
    z_handling,
)
from ..mask_record import same_masks
from ..mask_scan import MASK_REPORT_FILENAME
from ..validation import ValidationIssue, warning
from .description_run import manifest_entry
from .generation import REMOVABLE
from .modes import FULL
from .preflight import Preflight
from .recorded import usable
from .state import RunState
from .steps import Rows


def write_generation(
    run: RunState,
    rows: Rows,
    settings: RunSettings,
    records: list,
    checks: tuple[dict | None, IntensityReport, ChannelIdentityReport],
    staged: Path,
) -> str:
    """Write the table, design and manifest into the publication folder.

    ``checks`` are the masks entry, the intensity and the channel checks. Returns the manifest's
    SHA-256 (the report, which names it, is written once the images are checked again).
    """
    pre, design, ids = run.pre, run.checked.design, run.checked.channel_ids
    masks, intensity, identity = checks
    described = run.description
    entries = _counted(rows.entries, records)
    kinds = [entry.image_kind for entry in entries]
    projection = _projection(pre)
    tables = _tables(rows, records, ids, staged, artifacts_state(kinds) == ARTIFACTS_COMPUTED)
    design_sha256 = None
    if design is not None:
        design_sha256 = file_sha256(write_experiment_design(design, staged / DESIGN_FILENAME))
    manifest = RunManifest(
        experiment_root=pre.discovery.root.as_posix(),
        dtype=pre.metadata.dtype.name,
        settings=settings,
        mapping=run.checked.review.mapping,
        files=entries,
        # Both digests (Spec ADR 0008 PQ6): the file's bytes (integrity, compared by RunInputs
        # and reuse) and the content digest of the table as read back and checked (identity).
        histogram_table_sha256=tables[0],
        histogram_table_content_sha256=tables[1],
        versions={**package_versions(), **rows.older},
        written_at=datetime.now(UTC).isoformat(timespec="seconds"),
        experiment_design_sha256=design_sha256,
        masks=masks,
        image_type=run.inputs.image_type,
        channels_from_rgb_samples=run.checked.type_review.channels_from_rgb_samples,
        intensity_checks=intensity.settings,
        channel_identity=identity.settings,
        narrow_ranges=tuple(rows.narrow),
        calibration_sha256=pre.calibration.sha256,
        conversion_record_sha256=None if pre.conversion is None else pre.conversion.sha256,
        projection=projection,
        experiment_description=manifest_entry(described, masks, run.output, len(rows.entries)),
        lab_links=None if run.lab_links is None else run.lab_links.to_dict(),
        image_qc=None if tables[2] is None else image_qc_entry(tables[2]),
        ignored_masks=pre.ignored.to_manifest(),
        consumer_check=run.consumer.record,  # Spec ADR 0009; the unchecked form without a pick
        checks=tuple(compute_checks(checked_images(described.description, entries))),
        statistics_artifacts=artifacts_state(kinds),
        z_handling=z_handling(kinds, None if projection is None else projection["method"]),
        manifest_version=MANIFEST_VERSION,
    )
    manifest = _kept_time(manifest, run.previous[0])
    return file_sha256(write_manifest(manifest, staged / MANIFEST_FILENAME))


def _tables(
    rows: Rows, records: list, ids: Sequence[str], staged: Path, computed: bool
) -> tuple[str | None, str | None, str | None]:
    """Write the histogram and image QC tables; return their digests (all None without them).

    A run whose every image is a volume writes neither table (ADR 0010 VC1, VZ2): its
    statistics are ``not_computed``, and the earlier run's tables are removed
    (:func:`replaced_files`, P99).
    """
    if not computed:
        return None, None, None
    table = write_plane_histograms(records, staged / OUTPUT_FILENAME, channel_ids=ids)
    if problem := coverage_problem(rows.qc, records):  # what the reader refuses (ADR 0010 VC3)
        raise ValueError(f"the image QC table {problem}")
    qc_sha256 = file_sha256(write_image_qc(rows.qc, staged / IMAGE_QC_FILENAME))
    return file_sha256(table), checked_content_sha256(table), qc_sha256


def recorded_warnings(run: RunState, rows: Rows) -> list[ValidationIssue]:
    """Return the manifest's own ``checks`` in words, for the run report and summary.

    One warning for the images without a size (Spec ADR 0010 VZ30) and one for a run of plane
    images and volumes (VZ31). They block nothing.
    """
    found = compute_checks(checked_images(run.description.description, rows.entries.values()))
    texts = {AXIS_UNCALIBRATED: uncalibrated_text, MIXED: mixed_text}
    return [_warning(check, *texts[check["code"]](check)) for check in found]


def _warning(check: dict, message: str, action: str) -> ValidationIssue:
    """Return a recorded check as a warning naming its images."""
    return warning(check["code"], message, [i["path"] for i in check["images"]], action)


def _counted(
    entries: Mapping[str, FileEntry], records: Sequence[PlaneRecord]
) -> tuple[FileEntry, ...]:
    """Return the entries sorted by path, each with exactly the rows it records (VC3).

    Any other count is a defect of the run, stopped before anything is published.
    """
    per_file = Counter(record.source_relative_path for record in records)
    for rel, entry in entries.items():
        if per_file[rel] != entry.statistics_rows:
            raise ValueError(
                f"{rel} has {per_file[rel]} histogram rows; its shape and roles give "
                f"{entry.statistics_rows}"
            )
    return tuple(entry for _, entry in sorted(entries.items()))


def _projection(pre: Preflight) -> dict | None:
    """Return the manifest's ``projection`` entry for projected copies, else None."""
    found = None if pre.conversion is None else pre.conversion.projection
    return None if found is None else found.to_dict()


def _kept_time(manifest: RunManifest, earlier: RunManifest | None) -> RunManifest:
    """Return the manifest with the earlier run's ``written_at`` when nothing else changed.

    Later bricks pin the manifest's SHA-256 (CellPatcher, MorphoFeature): a rerun that
    changes nothing must leave its bytes as they were (cross-brick test F10). The report
    still records the rerun.
    """
    if earlier is None or earlier.manifest_version != MANIFEST_VERSION:
        return manifest  # an older manifest is read, never written again (owner decision 10)
    same = replace(manifest, written_at=earlier.written_at)
    return same if same.to_dict() == earlier.to_dict() else manifest


def replaced_files(run: RunState, masks: dict | None, rows: Rows | None = None) -> dict[str, str]:
    """Return the earlier output files the run replaces or removes, and why.

    ``mask_relationships.json`` is removed when the masks changed since the earlier run
    (or nothing usable records them), and in ``full`` mode, which recomputes every check.
    """
    names = [
        OUTPUT_FILENAME,
        IMAGE_QC_FILENAME,
        MANIFEST_FILENAME,
        REPORT_FILENAME,
        REPORT_TEXT_FILENAME,
        REPORT_HTML_FILENAME,
    ]
    if run.checked.design is not None:
        names.append(DESIGN_FILENAME)
    replaced = {name: "replaced" for name in names if name in run.found}
    # No statistics: the earlier tables go (ADR 0010 VC1, P99).
    if rows is not None and _all_volumes(rows):
        for name in (OUTPUT_FILENAME, IMAGE_QC_FILENAME):
            if name in run.found:
                replaced[name] = (
                    "removed: every image of this run is a volume, so no table is written"
                )
    if EARLIER_FILENAME in run.found:
        replaced[EARLIER_FILENAME] = (
            f"removed: a schema version 5 table, replaced by {OUTPUT_FILENAME} (schema version 6)"
        )
    if MASK_REPORT_FILENAME in run.found:
        before = usable(run.previous[0])
        if run.mode == FULL:
            replaced[MASK_REPORT_FILENAME] = "removed: a full run recomputes every check"
        elif before is None or not same_masks(before.masks, masks):
            replaced[MASK_REPORT_FILENAME] = "removed: the masks changed since it was written"
    return replaced


def _all_volumes(rows: Rows) -> bool:
    """Return whether every image the run analyses is a volume (no statistics, VC1)."""
    kinds = [entry.image_kind for entry in rows.entries.values()]
    return bool(kinds) and all(kind == VOLUME for kind in kinds)


def removed_files(replaced: Mapping[str, str]) -> list[str]:
    """Return the output files a publication removes: those :func:`replaced_files` removes."""
    return [name for name in REMOVABLE if replaced.get(name, "").startswith("removed")]
