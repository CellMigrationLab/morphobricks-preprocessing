"""What a run writes into its publication folder: the tables and the manifest (contract §9).

:func:`write_generation` writes the histogram table, the image QC table, the experiment design
and the manifest, and returns the manifest's SHA-256; :func:`replaced_files` names the earlier
outputs the run replaces or removes. Moved from :mod:`.pipeline`.
"""

from __future__ import annotations

from collections import Counter
from collections.abc import Iterable, Mapping
from dataclasses import replace
from datetime import UTC, datetime
from pathlib import Path

from morphobricks_normalization.parquet_io import content_sha256, write_plane_histograms
from morphobricks_normalization.table_format import EARLIER_FILENAME, OUTPUT_FILENAME

from ..channel_identity import ChannelIdentityReport
from ..design import DESIGN_FILENAME, write_experiment_design
from ..discovery_report import REPORT_FILENAME, REPORT_TEXT_FILENAME
from ..fov_identity import checked_images
from ..image_qc_record import IMAGE_QC_FILENAME, image_qc_entry
from ..image_qc_table import write_image_qc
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
from ..manifest_versions import MANIFEST_VERSION
from ..manifest_volume import ARTIFACTS_COMPUTED, artifacts_state, compute_checks, z_handling
from ..mask_scan import MASK_REPORT_FILENAME
from .description_run import manifest_entry
from .modes import FULL
from .preflight import Preflight
from .recorded import usable
from .state import RunState
from .steps import Rows

NO_STATISTICS = (
    "every image is a volume: histograms and QC metrics are not computed for volumes, so no "
    "table is written (not computed: volume)"
)
"""Why a run of volumes only removes the earlier tables (Spec ADR 0010 VC1, P99)."""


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

    A volume has no row and no QC row (Spec ADR 0010 VZ2); a run whose images are all volumes
    writes no histogram table and no QC table, and its manifest records both digests and
    ``image_qc`` as null with ``statistics_artifacts`` ``not_computed`` (VC1, VZ29).
    """
    pre, design = run.pre, run.checked.design
    masks, intensity, identity = checks
    described = run.description
    entries = _counted(rows.entries, records)
    state = artifacts_state(entry.image_kind for entry in entries)
    digests: tuple[str | None, str | None] = (None, None)
    qc_entry = None
    if state == ARTIFACTS_COMPUTED:
        table = write_plane_histograms(
            records, staged / OUTPUT_FILENAME, channel_ids=run.checked.channel_ids
        )
        # Both digests (Spec ADR 0008 PQ6): the file's bytes (integrity, compared by RunInputs
        # and reuse) and the content digest of the table as read back and checked (identity).
        digests = (file_sha256(table), content_sha256(table))
        qc_entry = image_qc_entry(file_sha256(write_image_qc(rows.qc, staged / IMAGE_QC_FILENAME)))
    design_sha256 = None
    if design is not None:
        design_sha256 = file_sha256(write_experiment_design(design, staged / DESIGN_FILENAME))
    manifest = RunManifest(
        experiment_root=pre.discovery.root.as_posix(),
        dtype=pre.metadata.dtype.name,
        settings=settings,
        mapping=run.checked.review.mapping,
        files=entries,
        histogram_table_sha256=digests[0],
        histogram_table_content_sha256=digests[1],
        versions=package_versions(),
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
        projection=_projection(pre),
        experiment_description=manifest_entry(described, masks, run.output, len(rows.entries)),
        lab_links=None if run.lab_links is None else run.lab_links.to_dict(),
        image_qc=qc_entry,
        checks=tuple(compute_checks(checked_images(described.description, entries))),
        statistics_artifacts=state,
        z_handling=z_handling(
            (entry.image_kind for entry in entries), (_projection(pre) or {}).get("method")
        ),
        manifest_version=MANIFEST_VERSION,
    )
    manifest = _kept_time(manifest, run.previous[0])
    return file_sha256(write_manifest(manifest, staged / MANIFEST_FILENAME))


def _counted(entries: Mapping[str, FileEntry], records: list) -> tuple[FileEntry, ...]:
    """Return the entries sorted by path, each with exactly its recorded rows (VC3).

    A plane image has one row per time point; a volume none. Any other count is a defect of
    the run, refused before anything is published (never repaired).
    """
    per_file = Counter(record.source_relative_path for record in records)
    for rel, entry in entries.items():
        if per_file[rel] != entry.statistics_rows:
            raise ValueError(
                f"{rel} has {per_file[rel]} histogram rows; its shape and roles give "
                f"{entry.statistics_rows} ({entry.image_kind})"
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


def replaced_files(
    run: RunState, masks: dict | None, entries: Iterable[FileEntry] = ()
) -> dict[str, str]:
    """Return the earlier output files the run replaces or removes, and why.

    ``mask_relationships.json`` is removed when the masks changed since the earlier run
    (or nothing usable records them), and in ``full`` mode, which recomputes every check. The
    histogram and QC tables are removed when every one of ``entries`` (the run's images) is a
    volume: the run writes neither (Spec ADR 0010 VC1).
    """
    names = [
        OUTPUT_FILENAME,
        IMAGE_QC_FILENAME,
        MANIFEST_FILENAME,
        REPORT_FILENAME,
        REPORT_TEXT_FILENAME,
    ]
    if run.checked.design is not None:
        names.append(DESIGN_FILENAME)
    replaced = {name: "replaced" for name in names if name in run.found}
    entries = list(entries)
    if entries and all(entry.volume for entry in entries):
        # VC1 (P99): a run of volumes only writes no table; an earlier one never stays beside it.
        for name in (OUTPUT_FILENAME, IMAGE_QC_FILENAME):
            if name in run.found:
                replaced[name] = f"removed: {NO_STATISTICS}"
    if EARLIER_FILENAME in run.found:
        replaced[EARLIER_FILENAME] = (
            f"removed: a schema version 5 table, replaced by {OUTPUT_FILENAME} (schema version 6)"
        )
    if MASK_REPORT_FILENAME in run.found:
        before = usable(run.previous[0])
        if run.mode == FULL:
            replaced[MASK_REPORT_FILENAME] = "removed: a full run recomputes every check"
        elif before is None or before.masks != masks:
            replaced[MASK_REPORT_FILENAME] = "removed: the masks changed since it was written"
    return replaced
