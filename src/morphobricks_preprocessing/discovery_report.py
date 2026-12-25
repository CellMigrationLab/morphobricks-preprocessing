"""The run report: what one run (or ``check``) found, checked and did (design v0.4 §4).

The report is written on every run, including runs that stop, to ``discovery_report.json`` and a
readable text version, ``discovery_report.txt``, in the output folder. It has ``status``
(``"stopped"`` or ``"written"``) and the SHA-256 of the manifest it describes. It is for people:
bricks never read it. A brick gets a stopped run's error issues from
:meth:`.run_inputs.RunInputs.open` (``RunStoppedError``, issue #322), whose
:mod:`.run_inputs_stopped` is the one reader of the report for the bricks.

It contains the experiment root (and whether it changed), the conditions, repeats and positions
with image counts; the channels and their names; each image's axes with ``axes_from`` and pixel
sizes with their source (``header``, ``stated`` in ``calibration.csv``, or ``pixels``) for each
role known, or ``"uncalibrated"`` when none is; the calibration file; for a tree of named-axis
copies, its conversion record and the folder the copies were made from; the design and image type;
the mask types with paired, unpaired and ambiguous masks and the images without masks; every
warning and error with its action; and what the mode reused, recomputed and replaced, and why.
Nothing here checks anything: the issues are those the checks gave, with their own severities.
"""

from __future__ import annotations

from collections import Counter
from collections.abc import Iterable, Mapping, Sequence
from dataclasses import dataclass, field, replace
from pathlib import Path
from typing import TYPE_CHECKING

from ._damaged_images import KEY as DAMAGED_KEY
from .chunk_counts import MissingChunks
from .description_unnamed import FIELD as UNNAMED_FIELD
from .description_unnamed import listed_units, text_lines
from .frame_intervals import interval_lines
from .illumination_text import light_lines
from .image_names import position_id
from .recorded_sizes import HEADER, PIXELS, STATED, RecordedSize
from .validation import ValidationIssue, plural
from .z_steps import step_fields, z_step_lines

if TYPE_CHECKING:
    from .axes import AxisReview
    from .design import DesignTable
    from .run.preflight import Preflight
    from .run.recorded import InputChange

REPORT_FILENAME = "discovery_report.json"
REPORT_TEXT_FILENAME = "discovery_report.txt"
REPORT_HTML_FILENAME = "report.html"
"""The report page (``report_page``), written with every completed run's generation."""
REPORT_VERSION = "1"
STOPPED = "stopped"
MISSING_CHUNKS = "missing_chunks"
"""The key, under ``masks``, of the OME-Zarr masks with chunks that have no file (#739)."""
LEFT_OUT = "image_chunks_left_out"
"""The key of the OME-Zarr images' chunks probably left out as empty (#739, pyramid rule)."""
WRITTEN = "written"

_SHOWN = 20
"""Files listed per heading in the text version; the JSON lists every one."""


@dataclass(frozen=True)
class RunOutcome:
    """What a run did with the earlier results, for the report.

    Attributes
    ----------
    step
        ``"run"`` or ``"check"`` (the same step, stopped after the report).
    mode
        ``"restart"`` or ``"full"``; None for ``check``.
    previous_root
        The experiment root the earlier run recorded, or None without an earlier run.
    reused
        Files whose rows were reused.
    recomputed
        ``{file: reason}`` for the files read in this run.
    removed
        Files of the earlier run no longer analysed; their rows are removed.
    replaced
        ``{output file: what happened}`` for the earlier output files replaced or removed.
    changes
        Inputs given that differ from the recorded ones (:class:`.run.recorded.InputChange`).
    resumed
        Files whose rows an interrupted run had staged, reused (design v0.4 §1).
    staged_discarded
        ``{file: why}`` for the staged rows of an interrupted run that were not reused.
    unreadable
        ``{file: what failed}`` for each image whose pixels could not be read, sorted: every
        failed plane, as read (Spec ADR 0003 HV3); ``unreadable_planes`` names 20 per image.
    older
        The earlier versions that computed reused rows (:func:`.versions.older_rows`).
    """

    step: str = "run"
    mode: str | None = None
    previous_root: str | None = None
    reused: tuple[str, ...] = ()
    recomputed: Mapping[str, str] = field(default_factory=dict)
    removed: tuple[str, ...] = ()
    replaced: Mapping[str, str] = field(default_factory=dict)
    changes: tuple[InputChange, ...] = ()
    resumed: tuple[str, ...] = ()
    staged_discarded: Mapping[str, str] = field(default_factory=dict)
    unreadable: Mapping[str, tuple[str, ...]] = field(default_factory=dict)
    older: Mapping[str, str] = field(default_factory=dict)


@dataclass(frozen=True)
class DiscoveryReport:
    """The report of one run, as data (:meth:`to_dict`) and as text (:meth:`text`).

    Attributes
    ----------
    data
        Everything found, as JSON-compatible data, without the status.
    issues
        Every warning and error, errors first.
    outcome
        What the run did with the earlier results.
    status
        ``"stopped"`` (nothing published) or ``"written"``.
    provisional
        True for the report written after the header checks, before the pixels are
        read; the final report replaces it.
    manifest_sha256
        SHA-256 of the manifest published with the report (``"written"`` only).
    """

    data: Mapping[str, object]
    issues: tuple[ValidationIssue, ...] = ()
    outcome: RunOutcome = field(default_factory=RunOutcome)
    status: str = STOPPED
    provisional: bool = False
    manifest_sha256: str | None = None

    def to_dict(self) -> dict:
        """Return the report as JSON-compatible data."""
        outcome = self.outcome
        return {
            "report_version": REPORT_VERSION,
            "step": outcome.step,
            "status": self.status,
            "provisional": self.provisional,
            "manifest_sha256": self.manifest_sha256,
            **self.data,
            "mode": outcome.mode,
            "reused": list(outcome.reused),
            "recomputed": dict(outcome.recomputed),
            "removed": list(outcome.removed),
            "resumed": list(outcome.resumed),
            "staged_discarded": dict(outcome.staged_discarded),
            "replaced": dict(outcome.replaced),
            "input_changes": [change.to_dict() for change in outcome.changes],
            "unreadable_planes": {rel: list(texts) for rel, texts in outcome.unreadable.items()},
            "issues": [_issue_dict(issue) for issue in self.issues],
        }

    def text(self) -> str:
        """Describe the report in plain text."""
        data = self.data
        heading = f"MorphoBricks preprocessing report: {self.outcome.step}, {self.status}"
        lines = [heading + (" (provisional)" if self.provisional else "")]
        if self.manifest_sha256:
            lines.append(f"Run manifest SHA-256: {self.manifest_sha256}")
        lines.append(f"Experiment: {data['experiment_root']}")
        if data.get("experiment_root_changed"):
            lines.append(f"  changed from {self.outcome.previous_root}")
        if data.get("conversion"):
            lines.append(f"  named-axis copies of {data['conversion']['source_root']}")
            if "projection" in data["conversion"]:
                lines.extend(_projection_lines(data["conversion"]["projection"]))
        lines.extend(_folder_lines(data))
        lines.extend(_image_lines(data))
        lines.extend(f"  {line}" for line in left_out_lines(data))
        lines.extend([*interval_lines(data), *z_step_lines(data)])
        lines.extend(light_lines(data))
        lines.extend(_mask_lines(data))
        lines.extend(text_lines(data.get(UNNAMED_FIELD, ())))
        lines.extend(_outcome_lines(self.outcome))
        lines.extend(_issue_lines(self.issues))
        return "\n".join(lines) + "\n"


def build_report(
    pre: Preflight,
    output: Path,
    issues: Sequence[ValidationIssue],
    *,
    review: AxisReview | None = None,
    design: DesignTable | None = None,
    image_type: str | None = None,
    outcome: RunOutcome | None = None,
    unit_records: Sequence[Mapping[str, object]] | None = None,
) -> DiscoveryReport:
    """Build the report of one run from what it found and did.

    Parameters
    ----------
    pre
        The run's preflight (folders, headers, masks).
    output
        The output folder.
    issues
        Every issue of the run.
    review
        The axis review of the roles used, or None when there is none.
    design
        The experiment design, or None.
    image_type
        The image type, or None.
    outcome
        What the run did with the earlier results.
    unit_records
        The manifest's unit records of the run's published description, or None (a run refused
        before its description was read). Their images without header channel names are listed
        under ``images_without_header_channel_names`` (:mod:`.description_unnamed`); the key is
        left out without unit records.

    Returns
    -------
    DiscoveryReport
        With ``status`` ``"stopped"``; the run sets it when it publishes.
    """
    outcome = outcome or RunOutcome()
    root = pre.discovery.root.as_posix()
    data = {
        "experiment_root": root,
        "experiment_root_changed": outcome.previous_root not in (None, root),
        "conversion": _conversion(pre),
        "output_folder": output.as_posix(),
        "masks_folder": _masks_folder(pre),
        "excluded": list(pre._chosen_exclusions),
        "groups": _groups(pre),
        **_channels(pre, review),
        "images": _images(pre, review),
        "calibration": _calibration(pre),
        "design": _design(design),
        "repeat_groups": None if design is None else list(design.groups),
        "image_type": image_type,
        "masks": _masks(pre),
    }
    data |= {DAMAGED_KEY: list(pre._damaged)} if pre._damaged else {}
    if review is not None:  # only with frames or a stack: others are unchanged (#749, #750)
        data |= step_fields(pre, review.file_mappings)
    if unit_records is not None:
        data[UNNAMED_FIELD] = [
            {k: v for k, v in unit.items() if k != "image_type_header_verified"}
            for unit in listed_units(unit_records)
        ]
    ordered = tuple(sorted(issues, key=lambda issue: not issue.is_error))
    return DiscoveryReport(data, ordered, outcome)


def with_left_out(report: DiscoveryReport, left_out: Sequence[MissingChunks]) -> DiscoveryReport:
    """Return ``report`` with the OME-Zarr images' chunks probably left out as empty (#739).

    Under ``image_chunks_left_out``, only when there are some: a complete store's report is
    unchanged.
    """
    if not left_out:
        return report
    data = {**report.data, LEFT_OUT: {m.path: m.to_data() for m in left_out}}
    return replace(report, data=data)


def _conversion(pre: Preflight) -> dict | None:
    """Return the conversion record of a tree of named-axis copies, or None (design §5)."""
    if pre.conversion is None:
        return None
    found = pre.conversion.projection
    data = {
        "record": pre.conversion.record,
        "sha256": pre.conversion.sha256,
        "source_root": pre.conversion.source_root,
    }
    if found is not None:  # the key is left out for copies that are not projected
        data["projection"] = {**found.to_dict(), "summary": found.describe()}
    return data


def _projection_lines(projection: dict) -> list[str]:
    """Return the report lines of projected copies: the method and what masks are paired."""
    lines = [f"  {projection['summary']} of {projection['source_root']}"]
    if projection["masks_paired"]:
        lines.append(
            f"  {len(projection['masks_paired'])} masks are paired with the {projection['method']} "
            "projections (masks_on_projected_images; masks are never projected)"
        )
    return lines


def _issue_dict(issue: ValidationIssue) -> dict:
    """Return one issue as data, with its action."""
    return {
        "code": issue.code,
        "severity": issue.severity.value,
        "message": issue.message,
        "paths": list(issue.paths),
        "action": issue.action,
    }


def _masks_folder(pre: Preflight) -> str | None:
    """Return the masks folder, or None without one."""
    if pre.masks is None or pre.masks.folder is None:
        return None
    return pre.masks.folder.as_posix()


def _groups(pre: Preflight) -> list[dict]:
    """Return one entry per leaf folder: its labels, position identifiers and image count."""
    excluded, groups = set(pre.excluded), []
    for leaf in pre.discovery.leaves:
        kept = [image for image in leaf.images if image not in excluded]
        groups.append(
            {
                "folder": leaf.relative_path,
                "condition": leaf.condition,
                "biological_repeat": leaf.biological_repeat,
                "technical_repeat": leaf.technical_repeat,
                "images": len(kept),
                "positions": [position_id(image) for image in kept],
            }
        )
    return groups


def _channels(pre: Preflight, review: AxisReview | None) -> dict:
    """Return the channel count of the images (None when they differ) and their names."""
    counts = set()
    if review is not None:
        for meta in pre.metadata.files:
            mapping = review.file_mappings.get(meta.relative_path)
            if mapping is not None and meta.readable:
                roles = list(mapping.roles)
                counts.add(meta.shape[roles.index("C")] if "C" in roles else 1)
    names = next((f.channel_names for f in pre.metadata.files if f.channel_names), ())
    return {
        "channels": counts.pop() if len(counts) == 1 else None,
        "channel_names": [name or "" for name in names],
    }


def _images(pre: Preflight, review: AxisReview | None) -> dict[str, dict]:
    """Return each analysed image's axes, roles, ``axes_from`` and pixel sizes."""
    images = {}
    for meta in pre.metadata.files:
        mapping = None if review is None else review.file_mappings.get(meta.relative_path)
        images[meta.relative_path] = {
            "axes": meta.axes,
            "roles": None if mapping is None else mapping.roles_string,
            "axes_from": None if review is None else review.axes_from.get(meta.relative_path),
            "pixel_sizes": _sizes(pre.calibration.sizes.get(meta.relative_path, ())),
        }
    return images


def _sizes(sizes: Sequence[RecordedSize]) -> dict | str:
    """Return the sizes given or stated, by role; ``"uncalibrated"`` when none is known.

    Every known role is kept, whether or not X and Y are both known (#559): a known Z or
    time step is shown even when the pixel size is not. A ``"pixels"`` statement is shown
    with its source and no value: deliberately uncalibrated, as the user stated.
    """
    found = {
        size.role: {"value": size.value, "unit": size.unit, "source": size.source}
        for size in sizes
        if size.source is not None
    }
    return found or "uncalibrated"


def _calibration(pre: Preflight) -> dict:
    """Return the stated calibration: its file's SHA-256 and statements, or none."""
    calibration = pre.calibration.calibration
    return {
        "file": None if pre.calibration.sha256 is None else "calibration.csv",
        "sha256": pre.calibration.sha256,
        "statements": [
            {"target": e.target, "axis": e.axis, "size": e.size, "unit": e.unit}
            for e in (calibration.entries if calibration is not None else ())
        ],
    }


def _design(design: DesignTable | None) -> list[dict] | None:
    """Return the design's rows, or None without a design."""
    if design is None:
        return None
    return [
        {
            "condition": row.condition,
            "biological_repeat": row.biological_repeat,
            "repeat_group": row.repeat_group,
            "confirmed": row.confirmed,
            "control": row.control,
        }
        for row in design.rows
    ]


def _masks(pre: Preflight) -> dict:
    """Return, per mask type, the paired masks and the images without one."""
    if pre.masks is None:
        return {"types": {}, "unpaired": [], "ambiguous": []}
    analysed = [meta.relative_path for meta in pre.metadata.files]
    types = {}
    for mask_type in pre.masks.types:
        have = {mask.image for mask in pre.masks.files if mask.mask_type == mask_type}
        types[mask_type] = {
            "paired": len(have),
            "images_without": [image for image in analysed if image not in have],
        }
    by_code = {issue.code: list(issue.paths) for issue in pre.masks.issues}
    found = {
        "types": types,
        "unpaired": by_code.get("mask_without_image", []),
        "ambiguous": by_code.get("ambiguous_mask", []),
    }
    if pre.masks.missing_chunks:  # only then: a complete store's report is unchanged (#739)
        found[MISSING_CHUNKS] = {m.path: m.to_data() for m in pre.masks.missing_chunks}
    return found


def repeats_text(repeat_groups: Sequence[str] | None) -> str:
    """Return how many biological repeats the run has: its declared repeat groups (issue #456).

    The biological repeats are the repeat groups of the design derived from the published
    description (:attr:`.design.DesignTable.groups`), never the folder labels: the Spec pairs
    biological repeats by ``repeat_group``, and one group can hold folders of different names.
    Without declared groups (no design, as for ``check``, or a design without rows) it says so
    and counts nothing.
    """
    if not repeat_groups:
        return "biological repeats not counted: no repeat groups declared"
    groups = "repeat group" if len(repeat_groups) == 1 else "repeat groups"
    return f"{plural(len(repeat_groups), 'biological repeat')} ({groups})"


def _folder_lines(data: Mapping) -> list[str]:
    """Describe the conditions, repeats and positions."""
    groups = data["groups"]
    conditions = {group["condition"] for group in groups}
    images = sum(group["images"] for group in groups)
    lines = [
        f"{plural(images, 'image')} in {plural(len(conditions), 'condition')}, "
        f"{plural(len(groups), 'folder')}; {repeats_text(data.get('repeat_groups'))}"
        + (f"; {len(data['excluded'])} excluded" if data["excluded"] else "")
    ]
    lines.extend(
        f"  {group['condition']} / {group['biological_repeat']} / "
        f"{group['technical_repeat']}: {plural(group['images'], 'image')}"
        for group in groups
    )
    if data["design"] is not None:
        confirmed = sum(row["confirmed"] for row in data["design"])
        lines.append(f"Design: {confirmed} of {len(data['design'])} repeat rows confirmed")
    if data["image_type"] is not None:
        lines.append(f"Image type: {data['image_type']}")
    return lines


def _image_lines(data: Mapping) -> list[str]:
    """Describe the channels, axes and pixel sizes."""
    names = ", ".join(name or "unnamed" for name in data["channel_names"])
    lines = [f"Channels: {data['channels'] or 'not one number'}" + (f" ({names})" if names else "")]
    images = data["images"].values()
    sources = Counter(image["axes_from"] or "not checked" for image in images)
    lines.append(
        "Axes: " + ", ".join(f"{count} from {how}" for how, count in sorted(sources.items()))
    )
    kinds = Counter(_calibration_kind(image["pixel_sizes"]) for image in images)
    lines.append(
        f"Pixel sizes: {kinds[HEADER]} from the header, {kinds[STATED]} stated, "
        f"{kinds[PIXELS]} measured in pixels as stated, {kinds[None]} uncalibrated"
    )
    lines.extend(_axis_size_line(images, axis) for axis in ("Z", "T") if _with_axis(images, axis))
    statements = data["calibration"]["statements"]
    if data["calibration"]["file"] is not None:
        lines.append(f"  calibration.csv: {plural(len(statements), 'statement')}")
    return lines


def _with_axis(images: Iterable[Mapping], axis: str) -> list[Mapping]:
    """Return the images read with ``axis`` among their roles."""
    return [image for image in images if axis in (image["roles"] or "")]


def _axis_size_line(images: Iterable[Mapping], axis: str) -> str:
    """Count how the Z or T size of the images with that axis is known; the others have none."""
    images = list(images)
    having = _with_axis(images, axis)
    sources = Counter(
        image["pixel_sizes"].get(axis, {}).get("source")
        if isinstance(image["pixel_sizes"], Mapping)
        else None
        for image in having
    )
    name = "Z step" if axis == "Z" else "Time step"
    return (
        f"  {name}: {sources[HEADER]} from the header, {sources[STATED]} stated, "
        f"{sources[PIXELS]} in pixels, {sources[None]} unknown; "
        f"{len(images) - len(having)} without {axis} (no size recorded)"
    )


def _calibration_kind(sizes: Mapping | str) -> str | None:
    """Return how an image's pixel size (X by Y) is known: header, stated, pixels or None.

    None unless both X and Y are known: one known side does not calibrate the plane.
    """
    if not isinstance(sizes, Mapping) or "X" not in sizes or "Y" not in sizes:
        return None
    sources = {sizes["X"]["source"], sizes["Y"]["source"]}
    if PIXELS in sources:
        return PIXELS
    return STATED if STATED in sources else HEADER


def _mask_lines(data: Mapping) -> list[str]:
    """Describe the mask types and the masks that pair with no image or several."""
    masks = data["masks"]
    if not masks["types"] and data["masks_folder"] is None:
        return ["Masks: none"]
    lines = [f"Masks: {plural(len(masks['types']), 'mask type')}"]
    for name, entry in sorted(masks["types"].items()):
        lines.append(
            f"  {name}: {plural(entry['paired'], 'mask')} paired; "
            f"{plural(len(entry['images_without']), 'image')} without one"
        )
    if masks["unpaired"]:
        lines.append(f"  {plural(len(masks['unpaired']), 'mask')} paired with no image")
    if masks["ambiguous"]:
        lines.append(f"  {plural(len(masks['ambiguous']), 'mask')} ambiguous")
    return lines + [f"  {line}" for line in missing_chunk_lines(masks)]


def missing_chunk_lines(masks: Mapping) -> list[str]:
    """Return one line per OME-Zarr mask with chunks that have no file, from the report's data."""
    return [
        MissingChunks.from_data(path, n).text()
        for path, n in sorted(masks.get(MISSING_CHUNKS, {}).items())
    ]


def left_out_lines(data: Mapping) -> list[str]:
    """Return one line per OME-Zarr image with chunks probably left out as empty, from the data."""
    return [
        MissingChunks.from_data(path, n).left_out_text()
        for path, n in sorted(data.get(LEFT_OUT, {}).items())
    ]


def _outcome_lines(outcome: RunOutcome) -> list[str]:
    """Describe what the run reused, recomputed and replaced, and why."""
    if outcome.step != "run":
        return []
    lines = [
        f"Mode: {outcome.mode}. Reused: {plural(len(outcome.reused), 'image')}; "
        f"recomputed: {plural(len(outcome.recomputed), 'image')}; "
        f"removed: {plural(len(outcome.removed), 'image')}"
    ]
    by = "  Reused rows computed by an earlier version:"
    lines.extend(f"{by} {name} {found}" for name, found in outcome.older.items())
    reasons = Counter(outcome.recomputed.values())
    lines.extend(f"  {count} recomputed: {reason}" for reason, count in reasons.most_common())
    if outcome.resumed:
        lines.append(
            f"  Resumed: {plural(len(outcome.resumed), 'image')} whose rows an interrupted "
            "run had staged"
        )
    discarded = Counter(outcome.staged_discarded.values())
    lines.extend(
        f"  {count} staged {'file' if count == 1 else 'files'} not reused: {why}"
        for why, count in discarded.most_common()
    )
    lines.extend(f"  {name}: {what}" for name, what in sorted(outcome.replaced.items()))
    lines.extend(
        f"  Changed {c.name}: {c.recorded} -> {c.given} ({c.effect})" for c in outcome.changes
    )
    for rel, texts in outcome.unreadable.items():
        head = f"  Unreadable: {plural(len(texts), 'failure')} in {rel}"
        lines += [head, *(f"    {text}" for text in texts)]
    return lines


def _issue_lines(issues: Sequence[ValidationIssue]) -> list[str]:
    """List every issue with its action."""
    if not issues:
        return ["Checks: no problems found"]
    errors = sum(issue.is_error for issue in issues)
    lines = [f"Checks: {plural(errors, 'error')}, {plural(len(issues) - errors, 'warning')}"]
    for issue in issues:
        lines.append(f"  [{issue.severity.value}] {issue.code}: {issue.message}")
        lines.extend(f"    {path}" for path in issue.paths[:_SHOWN])
        if len(issue.paths) > _SHOWN:
            lines.append(f"    ... and {len(issue.paths) - _SHOWN} more")
        if issue.action:
            lines.append(f"    Action: {issue.action}")
    return lines
