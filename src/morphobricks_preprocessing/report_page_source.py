"""Where the HTML report's inputs come from (design ``html-report.md`` sections 4 and 5).

One generation, never two:

- :func:`page_inputs` assembles a page's inputs from what a run holds in memory when it
  publishes (its staged manifest, description, report, checks and QC rows);
- :func:`recorded_page_inputs` reads them from the output folder for the mask step, through the
  existing verification (``RunInputs._read``: manifest, histogram table, description and the
  rest), checks ``image_qc.csv`` against the manifest and the table's rows, uses
  ``discovery_report.json`` only when it is the run's report of that manifest, and recomputes
  the intensity and channel identity findings with the recorded settings only under the
  recorded package versions;
- :func:`mask_page` reads the masks' validation states from ``mask_representation.json``.

A record that is missing, of another version or not the recorded one raises
:class:`ReportSourceError`: no page is built from another record.
"""

from __future__ import annotations

import json
import logging
import os
from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass, replace
from pathlib import Path

from .channel_identity import check_channel_identity
from .description import Description
from .discovery_report import REPORT_FILENAME, WRITTEN
from .histogram_parts import PartsUnusable
from .image_qc import QC_VERSION
from .image_qc_record import IMAGE_QC_FILENAME
from .image_qc_table import ImageQcFormatError, QcRow, read_image_qc
from .intensity import IntensityReport, check_intensities
from .manifest import file_sha256
from .manifest_volume import ARTIFACTS_NOT_COMPUTED
from .mask_representation import (
    BINARY,
    BINARY_VALUE_RULE,
    LEGACY_NOTE,
    REPRESENTATION_FILENAME,
    VALUE_RULE,
    file_status,
    predates_value_rule,
    read_checked,
    trusted_folder,
    written_by_older_version,
)
from .mask_rules import MASK_CONTRADICTS_REPRESENTATION as BINARY_CONTRADICTION
from .mask_scan import MASK_REPORT_FILENAME, MaskReport
from .report_page_films import film_paths
from .report_page_groups import pooled_groups, repeat_groups, with_times
from .report_page_listed import listed_findings
from .report_page_model import (
    CHECKED,
    NO_LONGER,
    NOT_CHECKED,
    RECOMPUTED,
    REFUSED,
    UNAVAILABLE,
    Findings,
    MaskFileState,
    MaskPage,
    PageInputs,
    RepeatGroups,
)
from .run.generation import published_path
from .run_inputs import mask_unchanged
from .run_inputs_error import RunInputsError
from .signal_checks import FIELD, with_signal
from .tissue_cores import recorded_cores
from .validation import ValidationIssue
from .versions import other_versions

logger = logging.getLogger(__name__)

PARTS_ERRORS = (PartsUnusable, AttributeError, TypeError, ImportError)
"""What sends the table to the whole read: a table the parts cannot give, or a normalization
internal the parts use that was renamed or changed (``AttributeError``, ``TypeError``,
``ImportError``)."""
RUN_NOTE = (
    "The run's own report is no longer in the output folder (a later folder check or a stopped "
    "run replaced it), so its warnings cannot be shown here; run preprocessing again to see "
    "them."
)
RELATIONSHIPS_AT_RUN = (
    "A page written by a run cannot tell which masks mask_relationships.json was computed "
    "from, so no relationship is shown as this dataset's: run the mask step to see them."
)


RUN_OWN = Path("<the run's own report>")
"""Names the run's in-memory report among the records a run's page uses."""


class ReportSourceError(RuntimeError):
    """Raised when a record the page needs is missing, of another version or changed."""


def page_inputs(
    manifest_path: Path,
    description: Description | None,
    run_report: Mapping,
    findings: Findings,
    rows: tuple[Sequence[QcRow], MaskPage],
    roots: Sequence[str],
    groups: RepeatGroups | None = None,
) -> PageInputs:
    """Return the inputs of a page written by a run, from what it holds in memory.

    ``manifest_path`` is the staged manifest (read back: it is small), ``run_report`` the
    run's report as data with its manifest SHA-256, ``rows`` the QC rows and the masks' states;
    ``groups`` each repeat's pooled pixels, from the run's histogram rows.
    """
    from .manifest import read_manifest

    manifest = read_manifest(manifest_path)
    sha256 = file_sha256(manifest_path)
    qc, masks = rows
    return PageInputs(
        manifest=manifest,
        manifest_sha256=sha256,
        description=description,
        run_report=run_report,
        findings=listed_findings(findings),
        qc_rows=tuple(sorted(qc, key=QcRow.order)),
        masks=masks,
        written_by="the run",
        roots=tuple(roots),
        records_used=_records_used(manifest, sha256, masks, RUN_OWN),
        groups=groups or RepeatGroups(),
    )


def _records_used(
    manifest: object, sha256: str, masks: MaskPage, report: Path | None
) -> tuple[tuple[str, str], ...]:
    """Return ``(file, SHA-256)`` of every record the page is built from.

    ``report`` is the discovery report file whose warnings the page shows, None when it shows
    none, :data:`RUN_OWN` on a page the run writes (its own report, from memory).
    """
    used = [("run_manifest.json", sha256)]
    if manifest.histogram_table_sha256 is not None:  # none when every image is a Z-stack
        used.append(("plane_histograms.parquet", manifest.histogram_table_sha256))
    if manifest.experiment_description is not None:
        used.append(("morphobricks.toml", manifest.experiment_description["sha256"]))
    if manifest.image_qc is not None:
        used.append((IMAGE_QC_FILENAME, manifest.image_qc["sha256"]))
    if manifest.experiment_design_sha256:
        used.append(("experiment_design.csv", manifest.experiment_design_sha256))
    if report == RUN_OWN:  # the run's own report, from memory, written in the same generation
        used.append((REPORT_FILENAME, "this run's own, written with this page"))
    elif report is not None and report.is_file() and not report.is_symlink():
        used.append((REPORT_FILENAME, file_sha256(report)))
    used.append((REPRESENTATION_FILENAME, masks.record_sha256 or "none"))
    if masks.relationships_sha256 is not None:
        used.append((MASK_REPORT_FILENAME, masks.relationships_sha256))
    return tuple(used)


def mask_page(
    manifest: object,
    description: Description | None,
    output: Path,
    *,
    refusals: Sequence[ValidationIssue] | None = None,
    relationships: tuple[MaskReport | None, str] = (None, RELATIONSHIPS_AT_RUN),
    masks_root: str | os.PathLike | None,
    experiment_root: str | os.PathLike | None = None,
) -> MaskPage:
    """Return the states of the masks ``manifest`` records (design section 5).

    ``refusals`` are the mask step's refusals, known only on a page it writes (None
    otherwise); ``relationships`` its report when its inventory is the manifest's, or None
    with why not. ``masks_root`` is the folder the masks are read from now: a recorded check
    stands only for the folder :func:`.mask_representation.trusted_folder` trusts, the rule
    of the consumer gates (#777 review), so the page of a run whose masks folder moved says
    ``not yet checked`` as they do. ``experiment_root`` is the experiment folder read now:
    a masks folder moved together with it keeps its checks, as for the gates.
    """
    recorded = (manifest.masks or {}).get("files", []) if manifest.masks else []
    declared = description.masks if description is not None else {}
    record = _file_sha256(output / REPRESENTATION_FILENAME)
    table = read_checked(output)
    refused = {p: i for i in (refusals or ()) for p in i.paths}
    trusted = trusted_folder(manifest, masks_root, experiment_root)
    files = []
    for entry in recorded:
        if not any(mask.source_type == entry["type"] for mask in declared.values()):
            # Recorded but declared by no mask of the description: never shown as checked.
            why = "no mask of the published description has this source type"
            files.append(
                MaskFileState(entry["type"], entry["path"], entry["image"], NOT_CHECKED, why)
            )
            continue
        for mask_id, mask in sorted(declared.items()):
            if mask.source_type != entry["type"]:
                continue
            state = file_status(
                table, mask_id, mask.source_type, mask.representation, entry, trusted
            )
            message, changed = "", False
            if state == CHECKED and not _unchanged(manifest, entry, (experiment_root, masks_root)):
                state, changed = NO_LONGER, True
            issue = refused.get(entry["path"])
            if state != CHECKED and issue is not None and _concerns(issue, mask.representation):
                state, message, changed = REFUSED, issue.message, False
            elif (
                state != CHECKED
                and _unchanged(manifest, entry, (experiment_root, masks_root))
                and not predates_value_rule(table, mask_id, mask.source_type, mask.representation)
                and written_by_older_version(table, mask_id, entry, mask.source_type)
            ):
                # A v0.11.0 status names no folder: not yet checked (not grandfathered).
                state, message = NOT_CHECKED, LEGACY_NOTE
            elif state != CHECKED:
                # A mask step does not list a deleted file, so its record alone would not say so.
                changed = not _unchanged(manifest, entry, (experiment_root, masks_root))
                stale = changed or _stale(table, mask_id, mask, entry["path"])
                state = NO_LONGER if stale else NOT_CHECKED
            if state == NO_LONGER:
                message = (
                    "the file changed, or is missing, since the run recorded it"
                    if changed
                    else "the check on record is of an earlier file or declaration"
                )
            found = MaskFileState(mask_id, entry["path"], entry["image"], state, message, changed)
            files.append(found)
    report, note = relationships
    return MaskPage(
        declared=tuple(
            (mask_id, m.source_type, m.representation) for mask_id, m in sorted(declared.items())
        ),
        files=tuple(sorted(files, key=lambda f: (f.mask_id, f.path))),
        record_sha256=record,
        written_by_mask_step=refusals is not None,
        relationships=report,
        relationships_note="" if report is not None else note,
        relationships_sha256=(
            None if report is None else _file_sha256(output / MASK_REPORT_FILENAME)
        ),
        cores=recorded_cores(masks_root or (manifest.masks or {}).get("folder"), declared),
    )


def _file_sha256(path: Path) -> str | None:
    """Return the SHA-256 of a plain file; None for a missing one or a link."""
    return file_sha256(path) if path.is_file() and not path.is_symlink() else None


def _unchanged(manifest: object, entry: Mapping, roots: tuple = (None, None)) -> bool:
    """Return True when the mask file still has the fingerprint the run recorded.

    The run's own check (:func:`.run_inputs.mask_unchanged`): an embedded label or a suffix
    mask is checked with its own fingerprint, a masks-folder file under the folder read now.
    ``roots`` are the experiment and masks folders read now; None for either is the one the
    run recorded.
    """
    experiment = roots[0] or manifest.experiment_root
    folder = roots[1] or (manifest.masks or {}).get("folder")
    try:
        return mask_unchanged(entry, Path(experiment), Path(folder) if folder else None)
    except (OSError, KeyError, TypeError, ValueError):
        return False


def _concerns(issue: ValidationIssue, representation: str) -> bool:
    """Return True when a refusal of the mask step applies to a mask of ``representation``.

    A contradiction of the binary representation concerns only masks declared binary; another
    mask type reading the same file is not refused by it.
    """
    return issue.code != BINARY_CONTRADICTION or representation == "binary"


def _stale(table: Mapping, mask_id: str, mask: object, path: str) -> bool:
    """Return True when a validation record exists for the file but no longer applies."""
    found = table.get(mask_id)
    if not isinstance(found, Mapping):
        return False
    if (
        found.get("source_type") != mask.source_type
        or found.get("representation") != mask.representation
        or (mask.representation == BINARY and found.get(VALUE_RULE) != BINARY_VALUE_RULE)
    ):
        return True
    files = found.get("files", ())
    return isinstance(files, list) and any(
        isinstance(f, Mapping) and f.get("path") == path for f in files
    )


def recorded_page_inputs(
    output: Path,
    experiment_root: Path | None,
    masks: tuple[Sequence[ValidationIssue], tuple[MaskReport | None, str]],
    masks_root: str | os.PathLike | None = None,
) -> PageInputs:
    """Return the inputs of a page the mask step writes, from the verified output folder.

    ``masks`` is the step's refusals and its relationships (or None with why not).
    ``masks_root`` is the masks folder the step read (None: the run's recorded one): a
    recorded mask check is shown as ``checked`` only for the folder the consumer gates trust
    (:func:`.mask_representation.trusted_folder`, #777 review).
    The pictures are added by the caller (:func:`.report_page_pictures.read_pictures`).

    The histogram table is read in parts (:func:`.report_page_table.scan_table`, roadmap A3),
    with the same checks and the same results as a whole read; a table the parts cannot give
    (:class:`.histogram_parts.PartsUnusable`) is read whole, as before.

    Raises
    ------
    ReportSourceError
        For a generation that cannot be verified, or an image QC table that is not the
        recorded one or does not match the histogram table's rows.
    """
    output = Path(output).resolve()  # a relative folder would scrub ordinary words
    try:
        return _page_from(output, experiment_root, masks, _in_parts, masks_root)
    except PartsUnusable as exc:
        logger.warning("The mask step reads %s whole, not in parts: %s", output.name, exc)
        return _page_from(output, experiment_root, masks, _whole, masks_root)


def _in_parts(output: Path, experiment_root: Path | None) -> tuple[object, _Rows]:
    """Verify the generation, reading the table in parts; return the inputs and its rows.

    Everything that reads the parts or pools them runs here, the repeats' pools included: any of
    :data:`PARTS_ERRORS`, or any error while pooling, is :class:`.histogram_parts.PartsUnusable`
    (the whole read, which then says it where it says it).
    """
    from .run_inputs import RunInputs

    found = {}

    def reader(table: Path, manifest: object) -> tuple:
        from .report_page_table import scan_table

        wanted = None if _unavailable(manifest) else manifest.intensity_checks
        found["scan"] = scan_table(table, manifest, wanted)
        return ()  # the rows stay in the scan; the inputs carry none

    try:
        inputs = RunInputs._read(output, experiment_root, None, reader)
    except PARTS_ERRORS[1:] as exc:
        raise PartsUnusable(f"{type(exc).__name__}: {exc}") from exc
    if not found:  # a run of volumes only has no table to read in parts (#801)
        return _whole(output, experiment_root)
    scan = found["scan"]
    try:
        groups = None
        if scan.pools is not None:
            groups = replace(
                pooled_groups(scan.pools), times=scan.times, limits=scan.limits, zeros=scan.zeros
            )
    except Exception as exc:  # the whole read's pooling says it, where it says it
        raise PartsUnusable(f"{type(exc).__name__}: {exc}") from exc
    return inputs, _Rows(scan.identities, lambda _: scan.intensity, lambda: groups)


def _whole(output: Path, experiment_root: Path | None) -> tuple[object, _Rows]:
    """Verify the generation, reading the table whole; return the inputs and its rows."""
    from .run_inputs import RunInputs

    inputs = RunInputs._read(output, experiment_root, None)
    records = inputs._records
    identities = [QcRow.identity_of(r, c) for r in records for c in r.channels]
    return inputs, _Rows(
        identities,
        lambda settings: check_intensities(records, settings),
        lambda: with_times(repeat_groups(records), records, film_paths(inputs.manifest.files)),
    )


@dataclass(frozen=True)
class _Rows:
    """What the page takes from the histogram table's rows, however they were read."""

    identities: list
    intensity: Callable[[object], IntensityReport | None]
    groups: Callable[[], RepeatGroups]


def _page_from(
    output: Path,
    experiment_root: Path | None,
    masks: tuple[Sequence[ValidationIssue], tuple[MaskReport | None, str]],
    read: Callable[[Path, Path | None], tuple[object, _Rows]],
    masks_root: str | os.PathLike | None = None,
) -> PageInputs:
    """Return the page's inputs, the generation verified and its table read by ``read``."""
    from .run_inputs_semantic import check_description

    try:
        inputs, rows = read(output, experiment_root)
        description = check_description(output, inputs.manifest)
    except (RunInputsError, OSError, ValueError) as exc:
        raise ReportSourceError(f"the recorded outputs cannot be verified: {exc}") from exc
    sha256 = inputs.manifest_sha256
    manifest = inputs.manifest
    qc = _qc_rows(output, manifest, rows.identities)
    report, note = _run_report(output, sha256)
    findings = _findings(manifest, rows, report)
    refusals, relationships = masks
    mask_states = mask_page(
        manifest,
        description,
        output,
        refusals=refusals,
        relationships=relationships,
        masks_root=inputs.masks_root if masks_root is None else masks_root,
        experiment_root=inputs.experiment_root,
    )
    roots = [str(output), manifest.experiment_root, str((manifest.masks or {}).get("folder") or "")]
    return PageInputs(
        manifest=manifest,
        manifest_sha256=sha256,
        description=description,
        run_report=report,
        run_report_note=note,
        findings=listed_findings(findings),
        qc_rows=qc,
        masks=mask_states,
        written_by="the mask step",
        roots=tuple(r for r in roots if r),
        records_used=_records_used(
            manifest, sha256, mask_states, output / REPORT_FILENAME if report else None
        ),
        groups=_groups(rows, findings),
    )


def _groups(rows: _Rows, findings: Findings) -> RepeatGroups:
    """Pool each repeat only when the checks could be recomputed with the recorded versions."""
    if findings.intensity is None:
        return RepeatGroups(note=f"No pooled values: {findings.reason}")
    return rows.groups()


def _qc_rows(output: Path, manifest: object, identities: list) -> tuple[QcRow, ...]:
    """Return the recorded QC rows, checked against the manifest and the histogram rows."""
    entry = manifest.image_qc
    if entry is None and manifest.statistics_artifacts == ARTIFACTS_NOT_COMPUTED:
        return ()  # a run of volumes only writes no table (ADR 0010 VC1): nothing is missing
    if entry is None:
        raise ReportSourceError("the run manifest records no image QC table")
    if entry["qc_version"] != QC_VERSION:  # the page explains this version's metrics only
        raise ReportSourceError(
            f"{IMAGE_QC_FILENAME} is of QC version {entry['qc_version']}; this version of "
            f"preprocessing explains QC version {QC_VERSION}"
        )
    path = published_path(output, IMAGE_QC_FILENAME, entry["sha256"])
    if not path.is_file() or file_sha256(path) != entry["sha256"]:
        raise ReportSourceError(f"{IMAGE_QC_FILENAME} is not the file the run manifest records")
    try:
        rows = read_image_qc(path)
    except ImageQcFormatError as exc:
        raise ReportSourceError(f"{IMAGE_QC_FILENAME} cannot be read: {exc}") from exc
    # The full identity (position, image, Z, T, labels, path, plane ID and channel), as the
    # reuse of earlier rows checks it (run/reuse.py), not only plane ID and channel.
    keys = sorted(r.identity for r in rows)
    if keys != sorted(identities):
        raise ReportSourceError(
            f"{IMAGE_QC_FILENAME} does not hold one row per channel of each histogram row, "
            "with that row's identity"
        )
    return tuple(sorted(rows, key=QcRow.order))


def _run_report(output: Path, sha256: str) -> tuple[Mapping | None, str]:
    """Return the run's report as data when it names the manifest, else None and why."""
    try:
        data = json.loads((output / REPORT_FILENAME).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None, RUN_NOTE
    if not isinstance(data, dict) or data.get("status") != WRITTEN:
        return None, RUN_NOTE
    if data.get("manifest_sha256") != sha256:
        return None, RUN_NOTE
    return data, ""


def _unavailable(manifest: object) -> Findings | None:
    """Return why the run's findings cannot be recomputed now, or None when they can."""
    differ = other_versions(manifest.versions)
    if manifest.intensity_checks is None or manifest.channel_identity is None:
        return Findings(
            UNAVAILABLE,
            reason="Not shown: the run manifest does not record the limits of the checks.",
        )
    if differ:
        return Findings(
            UNAVAILABLE,
            reason=(
                "Not shown: the run was made with "
                + ", ".join(differ)
                + ", so findings computed now would not be the run's. Run preprocessing again "
                "to see them."
            ),
        )
    return None


def _findings(manifest: object, rows: _Rows, report: Mapping | None) -> Findings:
    """Return the findings recomputed with the recorded settings, under the recorded versions."""
    unavailable = _unavailable(manifest)
    if unavailable is not None:
        return unavailable
    intensity = rows.intensity(manifest.intensity_checks)
    identity = check_channel_identity(intensity.summaries, manifest.channel_identity)
    intensity = with_signal(intensity, (report or {}).get(FIELD))
    return Findings(RECOMPUTED, intensity, identity, defaulted=manifest.intensity_defaulted)


__all__ = [
    "RELATIONSHIPS_AT_RUN",
    "RUN_NOTE",
    "ReportSourceError",
    "mask_page",
    "page_inputs",
    "recorded_page_inputs",
]
