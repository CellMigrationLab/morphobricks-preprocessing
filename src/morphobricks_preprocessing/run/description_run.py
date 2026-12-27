"""A run with a published ``morphobricks.toml`` (Stage 1 design section 3, "Run").

``run_experiment`` reads the published description under the output folder's lock, with the
strict reader, on the exact bytes it hashes. Every run needs one: without it the run is refused
(``A_DESCRIPTION_REQUIRED``, :mod:`..required_description`). The run:

- stops, with the Spec's own code and a plain message, when the file is not valid, its
  records file cannot be read, the units declare different image types
  (``R_HETEROGENEOUS_LAYOUT_NOT_ENABLED``, the run's only refusal then: no header check
  follows, issue #321; different channel lists are accepted from Stage 3,
  S3.3, and checked per unit) or the description contradicts the folder
  or the image headers (the physical ``R_*`` checks, :mod:`..physical_check`);
- records in its manifest the file's SHA-256, the section digests, which units' image type was
  checked against a header, the status of every declared mask file, and the publication
  records, copied unchanged (:mod:`..description_record`).

It reads no mask pixels: a mask file is ``checked`` only when the mask step recorded it
(:mod:`..mask_representation`), else ``not yet checked`` (experiment-v1 section 4.5a).
"""

from __future__ import annotations

import stat
from collections.abc import Callable, Iterable, Mapping
from dataclasses import astuple, dataclass, replace
from pathlib import Path

from ..channel_order import header_order_issues
from ..channel_plan import declared_channel_ids, file_channel_ids
from ..description import Description, DescriptionError, description_from_bytes
from ..description_file import (
    DESCRIPTION_FILENAME,
    RECORDS_FILENAME,
    read_file_bytes,
    sha256_hex,
)
from ..description_layouts import declared_layouts, is_heterogeneous
from ..description_record import description_record, unit_records
from ..description_run_text import (
    coverage_issues,
    heterogeneous_issue,
    physical_issues,
    reader_issue,
)
from ..design import DesignTable
from ..design_derive import derive_design
from ..fast_layout import CHANNEL_COUNT
from ..image_type import declared_image_type
from ..lab_links import LabLinks, repeat_code_issues
from ..mask_record import without_content
from ..mask_representation import NOT_CHECKED, file_status, read_checked
from ..physical_check import CHANNEL_COUNT_MISMATCH, PhysicalReport, check_physical
from ..required_description import description_required_issue
from ..unit_consistency import declared_type_issues
from ..validation import ValidationIssue, error
from .description_file import RecordsFileError, read_records
from .preflight import Preflight
from .steps import GLOBAL_CHANNEL_CODES, Checked


@dataclass(frozen=True)
class RunDescription:
    """The published description a run works with, as read."""

    description: Description
    sha256: str
    records: tuple[dict, ...]
    physical: PhysicalReport | None = None
    """The physical checks' report; None when they could not run (no confirmed axis roles)."""


def load_description(output: Path) -> tuple[RunDescription | None, list[ValidationIssue]]:
    """Read the output folder's published description and records, or say why not.

    Returns
    -------
    tuple
        ``(None, [])`` when there is no published file (the ``describe`` command drafts one
        then; every run refuses it, :func:`checked_description`); ``(None, errors)`` when it,
        or its records, cannot be used; else the description and no issue.
    """
    try:
        data = read_file_bytes(output / DESCRIPTION_FILENAME)
        if data is None:
            return None, []
        description = description_from_bytes(data)
        records = read_records(output)
    except DescriptionError as exc:
        return None, [reader_issue(item) for item in exc.issues]
    except RecordsFileError as exc:  # the Spec code and its E_RECORDS_* reasons, kept
        reasons = ", ".join(sorted(exc.reasons))
        message = f"The records file of the experiment description is refused ({reasons}): {exc}."
        return None, [error(exc.code, message, (), "Fix or remove the records file.")]
    except OSError as exc:
        return None, [_unreadable_issue(output, exc)]
    return RunDescription(description, sha256_hex(data), records), []


def _unreadable_issue(output: Path, exc: OSError) -> ValidationIssue:
    """Return ``description_unreadable``, naming a folder at a file's path in words (#673).

    A folder named ``morphobricks.toml`` or ``morphobricks.records.jsonl`` is said to be one,
    as ``run_manifest_not_a_file`` says it of the manifest, never as ``[Errno 21]``.
    """
    folders = [
        path
        for path in (output / DESCRIPTION_FILENAME, output / RECORDS_FILENAME)
        if _is_folder(path)
    ]
    if not folders or not _concerns(exc, folders):
        message = f"The experiment description or its records file cannot be read: {exc}."
        return error("description_unreadable", message, (), "Fix or remove the file.")
    names = " and ".join(path.name for path in folders)
    what = "is a folder, not a file" if len(folders) == 1 else "are folders, not files"
    message = f"{names} in the output folder {what}, so the experiment description cannot be read."
    return error(
        "description_unreadable",
        message,
        [path.as_posix() for path in folders],
        f"Move or rename {'that folder' if len(folders) == 1 else 'those folders'} "
        "(preprocessing never writes a folder of that name), or choose another output folder, "
        "then try again.",
    )


def _is_folder(path: Path) -> bool:
    """Return whether ``path`` itself is a folder, never raising (a refused ``stat`` is False)."""
    try:
        return stat.S_ISDIR(path.lstat().st_mode)
    except OSError:
        return False


def _concerns(exc: OSError, folders: list[Path]) -> bool:
    """Return whether ``exc`` is about one of ``folders``, so no other error is hidden (#673)."""
    if not isinstance(exc.filename, str | Path):  # none, or a descriptor: a read of a folder
        return True
    return any(Path(exc.filename) == path for path in folders)


def layout_refusal(found: RunDescription | None) -> ValidationIssue | None:
    """Return ``R_HETEROGENEOUS_LAYOUT_NOT_ENABLED`` when the units declare different image types.

    Decided from the description alone, after preflight has read and bound every header
    (``bind_headers=True``) but before any header check and before any pixel is read (issue
    #334; Spec PR #49's "before any image is read" for P04(b) holds for pixels only). The run
    ends its checks with this one refusal (issue #321): no header check follows, whose findings
    would only be consequences of the layouts. None without a description or with one image
    type.
    """
    if found is None:
        return None
    layouts = declared_layouts(found.description)
    return heterogeneous_issue(layouts) if is_heterogeneous(layouts) else None


def run_checks(
    output: Path,
    pre: Preflight,
    loaded: tuple[RunDescription | None, list[ValidationIssue]],
    header: Callable[[DesignTable | None], Checked],
    links: LabLinks | None,
) -> tuple[Checked, RunDescription | None]:
    """Return the run's checks before any pixel is read, and its published description.

    The design is the description's (experiment-v1 section 11), never a file read back. With
    units of different image types (:func:`layout_refusal`) the checks end there:
    ``R_HETEROGENEOUS_LAYOUT_NOT_ENABLED`` is the only issue and ``header`` (the header
    checks given the design, :func:`.steps.header_checks`) is never called (issue #321). Else
    the header checks, :func:`described_checks` and the repeat codes of ``links`` against the
    description (:func:`..lab_links.repeat_code_issues`).
    """
    design = None if loaded[0] is None else derive_design(loaded[0].description)
    refused = layout_refusal(loaded[0])
    if refused is not None:
        return Checked(None, None, design, [refused]), loaded[0]
    checked, described = described_checks(output, pre, header(design), loaded)
    checked.issues.extend(repeat_code_issues(links, described and described.description))
    return checked, described


def check_description(
    found: RunDescription, pre: Preflight, roles: Mapping | None
) -> tuple[RunDescription, list[ValidationIssue]]:
    """Return the description with its physical report, and every refusal that applies.

    Also the warning about channels that the headers name in another order
    (:func:`..channel_order.header_order_issues`).

    The layouts are checked first: with units of different image types the run stops with
    ``R_HETEROGENEOUS_LAYOUT_NOT_ENABLED`` and the physical checks do not run. Units with
    different channel lists of one image type are accepted (Stage 3, S3.3): each image is
    checked against its own unit (``R_CHANNEL_COUNT_MISMATCH``, ``R_UNIT_NOT_HOMOGENEOUS``,
    ``R_HEADER_CONTRADICTION``). The folder's
    pixel-type and dimension checks apply per declared image type
    (:func:`..unit_consistency.declared_type_issues`), so units of different image types
    never produce ``mixed_dtypes`` or ``inconsistent_dimensions`` between them. The physical
    checks need the confirmed axis roles; without them they are not run (the run stops on
    the missing roles anyway) and the report is None, never a pass.

    Parameters
    ----------
    found
        The description read.
    pre
        The run's preflight.
    roles
        The confirmed roles of each axis by relative path (``AxisReview.file_mappings``), or
        None when no axis roles were confirmed.
    """
    layouts = declared_layouts(found.description)
    units = declared_type_issues(found.description, pre)
    if is_heterogeneous(layouts):
        return found, [heterogeneous_issue(layouts), *units]
    order = header_order_issues(
        found.description, pre.discovery, pre.metadata.files, set(pre.excluded)
    )
    if roles is None:
        return found, [*units, *order]
    masks = pre.masks
    report = check_physical(
        found.description,
        pre.discovery,
        pre.metadata.files,
        excluded=pre.excluded,
        roles={path: mapping.roles for path, mapping in roles.items()},
        mask_types=None if masks is None else masks.types,
    )
    refused = physical_issues(report.issues)  # an error about the headers says it already
    return replace(found, physical=report), [*units, *(refused or order)]


def header_counts(description: Description, pre: Preflight) -> list[ValidationIssue]:
    """Return the run's refusals that the headers show without confirmed axis roles (``check``).

    They are the images whose header names every axis and states another number of channels than
    the description, and the acquisitions whose images are all left out (damaged or excluded).
    Everything else needs the roles, and stays the run's.
    """
    if is_heterogeneous(declared_layouts(description)):
        return []  # the run's only refusal then
    report = check_physical(
        description, pre.discovery, pre.metadata.files, excluded=pre.excluded, roles={}
    )
    kept = []
    for issue in report.issues:
        counts = tuple(item for item in issue.contradictions if item.kind == CHANNEL_COUNT)
        if counts:
            kept.append(replace(issue, contradictions=counts, override_fits=False))
        elif issue.code == CHANNEL_COUNT_MISMATCH or issue.left_out:
            kept.append(issue)
    return physical_issues(kept)


def published_image_type(output: Path) -> str | None:
    """Return ``"rgb"`` when the output folder's description declares every acquisition ``rgb``.

    The suggestion of ``check`` and ``run`` then follows the user's declaration where the
    headers cannot say colour (OME-Zarr images, :func:`..image_type.declared_image_type`).
    None without a readable published description.
    """
    found, _ = load_description(output.resolve())
    return declared_image_type(None if found is None else found.description)


GLOBAL_UNIT_CODES = frozenset({"mixed_dtypes", "inconsistent_dimensions"})
"""The folder checks that compare pixel types and dimensions across the whole experiment.

A description declares each unit's ``image_type``; they are replaced by the same checks per
declared image type (:func:`..unit_consistency.declared_type_issues`; the axis review checks the
arrangement of dimensions). Units of different image types are then refused as a layout
(``R_HETEROGENEOUS_LAYOUT_NOT_ENABLED``, still refused), not by these."""


def without_global_channel_checks(issues: Iterable[ValidationIssue]) -> list[ValidationIssue]:
    """Return ``issues`` without the experiment-wide checks a description replaces.

    These are the channel checks (:data:`GLOBAL_CHANNEL_CODES`) and the pixel-type and
    dimension checks of every image of the experiment (``mixed_dtypes``,
    ``inconsistent_dimensions``), which :func:`check_description` makes per declared image
    type.
    """
    dropped = GLOBAL_CHANNEL_CODES | GLOBAL_UNIT_CODES
    return [issue for issue in issues if issue.code not in dropped]


def described_preflight(pre: Preflight, *, with_roles: bool = False) -> Preflight:
    """Return the preflight without the experiment-wide comparisons a description replaces.

    ``check`` reads no pixel and, without ``--axes``, has no confirmed axis role, so it cannot
    run the description's physical checks; it leaves out only the checks that compare images
    **across** folders (``channel_names_differ``, ``mixed_dtypes``, ``inconsistent_dimensions``),
    which the run replaces by the description's per-unit and per-type checks (units with
    different channel lists, Stage 3 S3.3). ``different_channel_counts`` compares the
    images of one folder: the run refuses that too (``R_UNIT_NOT_HOMOGENEOUS``), so it stays,
    except ``with_roles``: the physical checks are then made and say it, as in the run.
    """
    replaced = GLOBAL_CHANNEL_CODES | GLOBAL_UNIT_CODES
    if not with_roles:
        replaced -= {"different_channel_counts"}

    def kept(issues: Iterable[ValidationIssue]) -> tuple[ValidationIssue, ...]:
        return tuple(issue for issue in issues if issue.code not in replaced)

    return replace(
        pre,
        metadata=replace(pre.metadata, issues=kept(pre.metadata.issues)),
        dataset=replace(pre.dataset, issues=kept(pre.dataset.issues)),
    )


def checked_description(
    output: Path,
    pre: Preflight,
    checked: Checked,
    loaded: tuple[RunDescription | None, list[ValidationIssue]],
) -> RunDescription | None:
    """Check the published description, add every refusal to ``checked.issues``, return it.

    ``loaded`` is :func:`load_description`'s answer, read under the output folder's lock.
    Returns None when there is none (``A_DESCRIPTION_REQUIRED``) or it cannot be used; the
    refusal is then in ``checked.issues``.
    """
    found, problems = loaded
    checked.issues.extend(problems)
    if found is None:
        if not problems:  # removed since the run started
            checked.issues.append(description_required_issue(output))
        return None
    checked.issues[:] = without_global_channel_checks(checked.issues)
    roles = None if checked.review is None else checked.review.file_mappings
    found, refused = check_description(found, pre, roles)
    checked.issues.extend(refused)
    return found


def described_checks(
    output: Path,
    pre: Preflight,
    checked: Checked,
    loaded: tuple[RunDescription | None, list[ValidationIssue]],
) -> tuple[Checked, RunDescription | None]:
    """Check the published description and give the run each image's channel IDs.

    :func:`checked_description`, then (with a description) :func:`with_channels` and the
    warnings about channels that not every repeat has in full (``partial_channel_coverage``,
    ``channel_missing_from_repeats``; :func:`..description_run_text.coverage_issues`). A
    description whose units declare different image types never gets here: the run stops on
    :func:`layout_refusal` first.
    """
    described = checked_description(output, pre, checked, loaded)
    if described is None:
        return checked, None
    checked = with_channels(checked, described.description, pre)
    checked.issues.extend(coverage_issues(described.description))
    return checked, described


def with_channels(checked: Checked, description: Description, pre: Preflight) -> Checked:
    """Return ``checked`` with each image's channel IDs and the declared channel IDs.

    Each image's channels are its unit's confirmed list (Stage 3, S3.3); the issues list is
    the same object, so refusals added to it later are kept.
    """
    images = ((leaf.labels, image) for leaf in pre.discovery.leaves for image in leaf.images)
    return replace(
        checked,
        channels=file_channel_ids(description, images),
        channel_ids=declared_channel_ids(description),
    )


def mask_records(
    description: Description, masks: Mapping | None, output: Path, images: int
) -> dict[str, dict]:
    """Return each declared mask with its files, their status and how complete it is.

    Parameters
    ----------
    description
        The published description.
    masks
        The manifest's ``masks`` entry (:func:`..mask_record.mask_manifest`), or None.
    output
        The output folder, whose ``mask_representation.json`` says what was checked.
    images
        The number of images of the run.
    """
    table = read_checked(output)
    recorded = () if masks is None else without_content(masks)["files"]  # once, in ``masks``
    out: dict[str, dict] = {}
    for mask_id, mask in sorted(description.masks.items()):
        files = []
        for entry in (e for e in recorded if e["type"] == mask.source_type):
            folder = (masks or {}).get("folder")
            state = file_status(
                table, mask_id, mask.source_type, mask.representation, entry, folder
            )
            files.append({**entry, "status": state})
        files.sort(key=lambda item: item["path"])
        done = bool(files) and all(f["status"] != NOT_CHECKED for f in files)
        out[mask_id] = {
            "source_type": mask.source_type,
            "representation": mask.representation,
            "status": "checked" if done else NOT_CHECKED,
            "images_with_masks": len({f["image"] for f in files}),
            "images": images,
            "files": files,
        }
    return out


def unit_entries(found: RunDescription) -> list[dict[str, object]]:
    """Return the manifest's unit records: image type verification and override, unnamed images."""
    report = found.physical
    if report is None:
        return unit_records(found.description, {})
    verified = {astuple(k): v for k, v in report.image_type_verified.items()}
    unnamed = {astuple(k): v for k, v in report.unnamed.items()}
    overridden = {astuple(k): v for k, v in report.image_type_overridden.items()}
    uses = {astuple(k): v for k, v in report.override_images.items()}
    fast = {astuple(k): v for k, v in report.fast_images.items()}
    return unit_records(found.description, verified, unnamed, overridden, uses, fast)


def manifest_entry(
    found: RunDescription, masks: Mapping | None, output: Path, images: int
) -> dict[str, object]:
    """Return the manifest's ``experiment_description`` entry of a run."""
    return description_record(
        found.description,
        found.sha256,
        unit_entries(found),
        mask_records(found.description, masks, output, images),
        found.records,
    )
