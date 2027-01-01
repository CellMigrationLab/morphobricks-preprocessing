"""Register one new image of a described experiment as a small run of its own (experimental).

**Experimental:** the function, its refusal codes and the files it writes may change.

While a microscope is still saving images, the experiment's run is refused as soon as an image it
does not record appears (``RUN_FOLDER_UNRECORDED``), and registering the whole folder again takes
longer with every image. :func:`register_field` gives one new image its own experiment folder and
output folder, which later bricks open with ``RunInputs.open`` like any other run. The experiment
is not written to, and its own run is made again, over every image, once acquisition ends.

Nothing is asked or guessed here. The experiment is described and preprocessed first, on the
images already there, and the new image takes over **your published answers**:

- its identity: it is copied to the same relative path, so its condition, repeats and position are
  those of the experiment. Its acquisition folder must be in the published description, or
  planned (:mod:`.added_folders`: the channels of the others), else ``field_not_described``;
- the comparability of its repeat, with the date you confirmed it. You gave that
  answer for the whole repeat, and the small run holds one image of it, so it carries the date
  **provisionally** (owner decision, 22 December 2026), for use during the acquisition only. Its
  record says so (:data:`PROVISIONAL`). The run of the whole experiment is the one to analyse;
- the pixel sizes stated in ``calibration.csv`` that cover it;
- the run's recorded settings (histogram, intensity limits, content verification).

A reference condition is left out, since its folder is not in the small run. The axis roles are the
ones the image's own header names; a plain stack names none, and they must be given (``axes``).

An image the experiment's own run would refuse is refused here too (:mod:`.field_fit`), and so is
one with a plane of only zeros, unless you say that is what was measured (``allow_zero_planes``):
some microscopes make the file first and fill it in later.

``masks`` names the declared mask types the image must have (:mod:`.field_masks`). They are taken
from the masks folder the experiment's run recorded, copied and validated with the image. Without
one of them the image is refused (``field_mask_missing``) and never registered without it.

The checks are the existing ones: this module only composes :func:`.dataset_scan.scan_dataset`,
:func:`.published_answers.reopen`, :func:`.dataset_describe.register_dataset`,
:func:`.dataset_run.preprocess_dataset` and :func:`.dataset_masks.validate_masks`.
"""

from __future__ import annotations

import json
import logging
import os
import shutil
from collections.abc import Iterable, Mapping
from dataclasses import dataclass, replace
from functools import partial
from pathlib import Path

from .added_folders import _PlanError, _planned_answers, _read_plan
from .axes import AxisMapping
from .calibration import Calibration
from .calibration_io import CALIBRATION_FILENAME, write_calibration_file
from .dataset_check import taken_over
from .dataset_describe import register_dataset
from .dataset_masks import check_mask_step
from .dataset_run import PreprocessingPlan, plan_preprocessing, preprocess_dataset, resolve_axes
from .dataset_scan import DatasetScan, scan_dataset
from .discovery import LeafFolder
from .draft_answers import DraftAnswers
from .field_files import FieldRefused, keep_projection, place, stated, unchanged
from .field_fit import experiment_issues, zero_planes
from .field_masks import FieldMasks, check_masks, stated_mask_axes
from .field_source import FieldSource, read_source
from .folder_order import read_order
from .links import is_inside
from .live_checks import LiveMessage
from .live_limits import LeftOut
from .published_answers import published_answers, reopen
from .run import RunResult, preflight
from .run.image_reads import ImageReads
from .run.mask_step import prepare_mask_step
from .run.reuse import read_previous
from .run_request import recorded_values, resolve_run_request
from .settings import COMMON
from .tiff_incomplete import header_values_lost
from .validation import ValidationIssue, has_errors

logger = logging.getLogger(__name__)

FIELD_FILENAME = "registered_field.json"
"""The record beside the small run: which image it holds and whose answers it took over."""
FIELD_FORMAT = 1
PROVISIONAL = (
    "This run holds one image. It carries the date its whole biological repeat was confirmed, for "
    "use during the acquisition only. Analyse the run of the whole experiment."
)
"""Why a registered field is provisional, as its record says (owner decision, 22 December 2026)."""
SETTLE_SECONDS = 2.0
"""How long an image must stay unchanged before it is read, unless the caller says otherwise."""
IMAGES, MASKS, OUTPUT = "experiment", "masks", "preprocessing"
"""The folders of a registered field: its one image, its masks (if any), and its run's output."""


@dataclass(frozen=True)
class RegisteredField:
    """One image registered as a run of its own.

    ``image`` is its path relative to the experiment, there and in the small run;
    ``output_folder`` the folder to open with ``RunInputs.open``; ``record`` the
    :data:`FIELD_FILENAME` written once everything else is; ``run`` the run's own result.
    ``segmented`` is how many seconds Cellpose took to make its masks, None when it made none
    (:class:`.field_session.FieldSession`). ``messages`` and ``left_out`` are what a session with
    messages says of the image: what to know at once, and why your limits leave it out.
    """

    image: str
    output_folder: Path
    record: Path
    run: RunResult
    segmented: float | None = None
    messages: tuple[LiveMessage, ...] = ()
    left_out: tuple[LeftOut, ...] = ()


@dataclass(frozen=True)
class Asked:
    """What a caller says of an image, as :func:`register_field` takes it."""

    axes: AxisMapping | str | None = None
    masks: Iterable[str] = ()
    settle_seconds: float = SETTLE_SECONDS
    allow_zero_planes: bool = False


@dataclass(frozen=True)
class _Wanted:
    """What is registered: the image, its masks (ID -> files in the masks folder), your answers."""

    image: str
    masks: Mapping[str, tuple[str, ...]]
    axes: AxisMapping | str | None
    allow_zero_planes: bool


def experiment_masks(experiment_run: str | os.PathLike[str], masks: Iterable[str]) -> FieldMasks:
    """Return where :func:`register_field` looks for a new image's masks, to wait for them.

    Parameters
    ----------
    experiment_run
        The output folder of the experiment's run, as :func:`register_field` takes it.
    masks
        The mask IDs, as :func:`register_field` takes them.

    Raises
    ------
    FieldRefused
        When the experiment has no usable run, does not declare a mask, or has no masks folder.
    """
    return read_source(Path(experiment_run).resolve()).masks(masks)


def _not_readable(image: str, issues: Iterable[ValidationIssue] = ()) -> FieldRefused:
    """Return the refusal of an image whose header cannot be read whole."""
    return FieldRefused(
        "field_not_readable",
        f"{image} cannot be read whole: it is incomplete or damaged.",
        "Finish saving or copying it, then register it again.",
        issues,
    )


def _inherited(scan: DatasetScan, source: FieldSource, image: str) -> DraftAnswers:
    """Return the published answers for the one image, its repeat's confirmation kept.

    :func:`.published_answers.reopen` takes a repeat's date back when folders left it. Here
    they did not: the image is a described part of the repeat the answer was given for.
    """
    if not scan.ok:
        raise FieldRefused(
            "field_not_accepted",
            f"{image} cannot be described on its own.",
            "Read the issues; each says what to correct.",
            (*scan.issues, *scan.description_issues),
        )
    published = source.described.description
    leaf = scan.discovery.leaves[0]
    if leaf.labels in published_answers(published, "").units:
        answers = reopen(scan.draft, published, source.described.sha256).answers
    elif (answers := _planned(scan, source, leaf)) is None:
        raise FieldRefused(
            "field_not_described",
            f"The acquisition folder of {image} ({' / '.join(leaf.labels)}) is not in the "
            f"published description of {source.output}, and it is not planned.",
            "Add the folder to the experiment's description, then register the image again.",
        )
    repeats = {
        label: replace(answer, confirmed_on=published.repeats[label].confirmed_on)
        if label in published.repeats
        else answer
        for label, answer in answers.repeats.items()
    }
    return replace(answers, base_sha256="absent", repeats=repeats)


def _planned(scan: DatasetScan, source: FieldSource, leaf: LeafFolder) -> DraftAnswers | None:
    """Return the answers of an image in a planned folder (:mod:`.added_folders`), else None."""
    try:
        plan = _read_plan(source.output)
    except _PlanError as error:
        raise FieldRefused("plan_not_readable", str(error), "") from error
    return None if plan is None else _planned_answers(plan, leaf, scan.draft, source.described)


def _state_sizes(source: FieldSource, image: str, output: Path) -> None:
    """Take over the experiment's pixel-size statements that cover the image."""
    stated = () if source.sizes is None else source.sizes.entries
    covering = tuple(entry for entry in stated if entry.covers(image))
    if covering:
        output.mkdir(parents=True, exist_ok=True)
        write_calibration_file(Calibration(covering), output / CALIBRATION_FILENAME)


def _roles(
    image: str,
    images: Path,
    output: Path,
    axes: AxisMapping | str | None,
    reads: ImageReads,
) -> AxisMapping | None:
    """Return the image's axis roles: those given, else those its own header names."""
    pre = preflight(images, output, recorded=reads.headers)  # each header bound to its file
    reads.keep_headers(pre)
    if not all(found.readable for found in pre.metadata.files):
        raise _not_readable(image, pre.metadata.issues)
    if header_values_lost(images / image):  # opens, without its channel names or pixel size
        raise _not_readable(image)
    roles, _, problem = resolve_axes(pre, None, axes)
    if problem is not None:
        raise FieldRefused(
            problem,
            f"{image} does not name its axes, or the roles given do not fit them.",
            "Give axes, one letter per axis of the image (such as CYX).",
        )
    return roles


def _check_fit(
    source: FieldSource, wanted: _Wanted, mapping: AxisMapping, reads: ImageReads
) -> None:
    """Refuse an image that the run of the whole experiment would refuse."""
    image, masks = wanted.image, [path for paths in wanted.masks.values() for path in paths]
    experiment = source.root, source.output, source.recorded, source.described
    issues = experiment_issues(*experiment, image, mapping, masks, reads)
    if issues is None:
        raise FieldRefused(
            "experiment_changed",
            f"No image the run in {source.output} recorded is there unchanged, so {image} cannot "
            "be compared with the experiment.",
            "Preprocess the experiment again, then register the image again.",
        )
    if issues:
        raise FieldRefused(
            "field_does_not_fit",
            f"{image} does not fit the experiment: its run would refuse it. "
            + " ".join(issue.message for issue in issues),
            "Read the issues; compare the image with the experiment's other images.",
            issues,
        )


def _check_saved(path: Path, image: str, mapping: AxisMapping, channels: tuple[str, ...]) -> None:
    """Refuse an image with a plane of only zeros: perhaps not saved yet."""
    empty, count = zero_planes(path, mapping)
    if empty:
        names = ", ".join(channels[c] if c < len(channels) else str(c) for c in empty)
        raise FieldRefused(
            "field_has_empty_planes",
            f"{image}: every pixel is 0 in {count} plane(s), of channel {names}. The microscope "
            "may not have saved them yet.",
            "Register it again once it is saved. If zeros are what was measured, say so with "
            "allow_zero_planes=True.",
        )


def _planned_run(
    source: FieldSource, wanted: _Wanted, folder: Path, roles: AxisMapping | None, reads: ImageReads
) -> PreprocessingPlan:
    """Return the plan of the small run, with the experiment's recorded choices."""
    types = [source.described.description.masks[name].source_type for name in wanted.masks]
    used = taken_over(source.recorded, (), False)
    masks: dict = {
        "masks_folder": folder / MASKS if types else None,
        "mask_axes": stated_mask_axes(source.recorded, types),
    }
    output = folder / OUTPUT
    return plan_preprocessing(
        preflight(folder / IMAGES, output, recorded=reads.headers, **masks),
        output,
        axes=roles,
        missing_as_singleton=used.missing_as_singleton,
        keep_z_stacks=used.keep_z_stacks,
        image_type=source.recorded.image_type,
        **masks,
    )


def _preprocessed(
    source: FieldSource, wanted: _Wanted, plan: PreprocessingPlan, page: bool, reads: ImageReads
) -> RunResult:
    """Check the headers of the image's masks, then preprocess it."""
    if wanted.masks:
        found = plan.preflight.masks.issues
        check_masks(wanted.image, found, not has_errors(found))
    values = recorded_values(replace(plan, recorded=source.recorded, recorded_limits=source.limits))
    request = resolve_run_request(plan, {COMMON: values})
    request = replace(request, mode=replace(request.mode, page=page, reads=reads))
    result = preprocess_dataset(plan, settings=request)
    if not result.written:
        raise FieldRefused(
            "field_not_accepted",
            f"Preprocessing refused {wanted.image}.",
            "Read the issues; an incomplete file must be finished, or saved or copied again.",
            result.issues,
        )
    return result


def _run(source: FieldSource, wanted: _Wanted, folder: Path, reads: ImageReads) -> RunResult:
    """Describe the one image with the experiment's answers, then preprocess it."""
    image, images, output = wanted.image, folder / IMAGES, folder / OUTPUT
    scan = scan_dataset(images, output, folder_order=read_order(source.output))
    answers = _inherited(scan, source, image)
    used = taken_over(source.recorded, (), False)
    roles = _roles(image, images, output, wanted.axes, reads)
    missing = used.missing_as_singleton
    scan = replace(scan, _headers=reads.headers)
    made = register_dataset(scan, answers, axes=roles, missing_as_singleton=missing)
    if not made.published:
        raise FieldRefused(
            "field_does_not_fit",
            f"{image} does not fit the experiment's description. {' '.join(made.blockers)}".strip(),
            "Read the issues; compare the image's channels and axes with the description.",
            made.issues,
        )
    _state_sizes(source, image, output)
    plan = _planned_run(source, wanted, folder, roles, reads)
    review = plan.axis_review
    mapping = None if review is None else review.file_mappings.get(image)
    # Nobody opens the page of one image; a Z-stack's findings are kept in it.
    page, saved = bool(used.keep_z_stacks), None
    reads.findings_later = bool(wanted.masks) and not page
    if mapping is not None:  # else the run refuses its axes, below
        _check_fit(source, wanted, mapping, reads)
        channels = next(iter(answers.units.values())).channels
        if not wanted.allow_zero_planes:
            saved = partial(_check_saved, images / image, image, mapping, channels)
    if saved is not None and page:  # a Z-stack has no statistics to tell it from
        saved()
        saved = None
    try:
        result = _preprocessed(source, wanted, plan, page, reads)
    except Exception:
        if saved is not None:  # said before anything else that is wrong with the image
            saved()
        raise
    if saved is not None and reads.perhaps_empty(image):
        saved()
    if wanted.masks:  # their pixels: only validated masks reach the next brick
        step = replace(prepare_mask_step(images, output, reads=reads), page=page)
        read = check_mask_step(step)
        check_masks(image, read.issues, read.ok)
    return result


def _seen(
    wanted: _Wanted, seen: Mapping[Path, tuple[int, int]], image: Path, masks: Path | None
) -> dict[str, object]:
    """Return the record's entries of the files copied: the image's, and each mask's by its ID."""
    return {
        **stated(seen[image]),
        "masks": {
            name: {"path": paths[0], **stated(seen[masks / paths[0]])}
            for name, paths in wanted.masks.items()
        },
    }


def _record(source: FieldSource, wanted: _Wanted, seen: Mapping[str, object], folder: Path) -> Path:
    """Write which image this is and whose answers it took over, once all else is written."""
    content = {
        "record": "morphobricks-preprocessing registered field",
        "format": FIELD_FORMAT,
        "provisional": True,
        "provisional_because": PROVISIONAL,
        "image": wanted.image,
        **seen,
        "experiment_root": source.root.as_posix(),
        "experiment_run": source.output.as_posix(),
        "description_sha256": source.described.sha256,
        "run_manifest_sha256": source.manifest_sha256,
    }
    path, partial = folder / FIELD_FILENAME, folder / f"{FIELD_FILENAME}.partial"
    text = json.dumps(content, indent=2, ensure_ascii=False) + "\n"
    partial.write_text(text, encoding="utf-8", newline="\n")
    os.replace(partial, path)
    return path


def image_seen(run: Path, image: str, source: FieldSource) -> tuple[int, int] | None:
    """Return the size and modification time an image had for a run, or None when not recorded.

    A small run holds a copy, whose time some drives round, so the record beside it is read: it
    says what the original had. ``source`` is the experiment, whose manifest is already read.
    """
    beside = run.parent / FIELD_FILENAME
    if run.name == OUTPUT and beside.exists():
        try:
            found = json.loads(beside.read_text(encoding="utf-8"))
            return (found["size"], found["mtime_ns"]) if found["image"] == image else None
        except (OSError, ValueError, KeyError, TypeError):  # damaged: it says nothing
            return None
    recorded = source.recorded if run == source.output else read_previous(run)[0]
    entry = None if recorded is None else recorded.file(image)
    return None if entry is None else (entry.size, entry.mtime_ns)


def _new_folder(field_folder: str | os.PathLike, source: FieldSource) -> Path:
    """Create the field's folder, which must not exist, outside the experiment and its run.

    Created in one step, before anything is waited for: of two calls, only one gets it.
    """
    folder = Path(field_folder).resolve()
    if any(is_inside(folder, other) for other in (source.root, source.output)):
        raise FieldRefused(
            "field_folder_inside_experiment",
            f"{folder} is inside the experiment folder or its output folder.",
            "Give a folder outside both.",
        )
    folder.parent.mkdir(parents=True, exist_ok=True)
    try:
        folder.mkdir()
    except FileExistsError:
        raise FieldRefused(
            "field_folder_exists",
            f"{folder} already exists; a registered field is never replaced.",
            f"Open the run in it. If it holds no {FIELD_FILENAME}, another registration is still "
            "running or was cut off; when none is running, delete the folder and register the "
            "image again.",
        ) from None
    return folder


def _remove(folder: Path) -> None:
    """Remove what this call wrote, and its folder unless somebody else put something in it."""
    for name in (IMAGES, MASKS, OUTPUT):
        shutil.rmtree(folder / name, ignore_errors=True)
    try:
        for name in (FIELD_FILENAME, f"{FIELD_FILENAME}.partial"):
            (folder / name).unlink(missing_ok=True)
        if not any(folder.iterdir()):
            folder.rmdir()
    except OSError:  # the refusal that led here is what the caller must see
        logger.warning("Cannot remove %s", folder, exc_info=True)


def register_field(
    image: str | os.PathLike,
    experiment_run: str | os.PathLike,
    field_folder: str | os.PathLike,
    *,
    axes: AxisMapping | str | None = None,
    masks: Iterable[str] = (),
    settle_seconds: float = SETTLE_SECONDS,
    allow_zero_planes: bool = False,
) -> RegisteredField:
    """Register one new image of a described, preprocessed experiment as its own small run.

    **Experimental:** it may change in a later release. The run is
    provisional: it carries the confirmation of a repeat it holds one image of. Use it during the
    acquisition, and the run of the whole experiment for the analysis.

    Parameters
    ----------
    image
        The image, relative to the experiment folder or as a full path inside it. It is copied.
    experiment_run
        The output folder of the experiment's preprocessing run, whose published answers and
        recorded settings the image takes over. It may be older than the image; it is not
        changed.
    field_folder
        A folder that does not exist yet, outside the experiment and its output folder. It gets
        the image (``experiment/``), the run (``preprocessing/``) and
        :data:`FIELD_FILENAME`, written last: a folder without it is not complete.
    axes
        The axis roles, one letter per axis (``"CYX"``), for an image whose header does not name
        its axes. Your statement; without it such an image is refused.
    masks
        The mask IDs the image must have, as the description declares them. Their files are taken
        from the masks folder the experiment's run recorded, copied and validated. A mask that is
        not there yet refuses the image (``field_mask_missing``). Without this, the small run has
        no masks.
    settle_seconds
        The time the image's size and modification date must stay the same before it is read (and
        its masks'). 0
        compares only before and after the copy, for a caller that already waited.
    allow_zero_planes
        True: your statement that planes in which every pixel is 0 are what was measured. By
        default such an image is refused, since it may not be saved completely.

    Returns
    -------
    RegisteredField

    Raises
    ------
    FieldRefused
        When the image is not registered; what this call wrote is then removed. A folder that
        was already there, or that another call made, is never touched.
    """
    source = read_source(Path(experiment_run).resolve())
    wanted = Asked(axes, masks, settle_seconds, allow_zero_planes)
    return register_from(source, image, field_folder, wanted, ImageReads())


def field_path(source: FieldSource, image: str | os.PathLike) -> tuple[Path, str]:
    """Return an image's full path and its path relative to the experiment, or refuse it."""
    path = Path(image)
    path = Path(os.path.abspath(path if path.is_absolute() else source.root / path))
    if not is_inside(path, source.root):  # perhaps given through a link to the experiment
        path = path.parent.resolve() / path.name
    if not is_inside(path, source.root):
        raise FieldRefused(
            "field_outside_experiment",
            f"{path} is not inside the experiment folder {source.root}.",
            "Give an image of the experiment the run was made for.",
        )
    return path, path.relative_to(source.root).as_posix()


def register_from(
    source: FieldSource,
    image: str | os.PathLike,
    field_folder: str | os.PathLike,
    asked: Asked,
    reads: ImageReads,
) -> RegisteredField:
    """Register an image as :func:`register_field`, for an experiment already read.

    ``reads`` holds what was already read of the image, and gets what is read now.
    """
    path, relative = field_path(source, image)
    if relative in source.recorded.settings.exclude:
        raise FieldRefused(
            "field_excluded",
            f"{relative} was excluded from the experiment's run.",
            "Preprocess the experiment again with the image included, if you want it analysed.",
        )
    declared = source.masks(asked.masks)
    found, root = declared.required(relative), declared.folder
    wanted = _Wanted(relative, found, asked.axes, asked.allow_zero_planes)
    folder = _new_folder(field_folder, source)
    files = {path: folder / IMAGES / relative}
    files |= {root / f: folder / MASKS / f for paths in found.values() for f in paths}
    try:
        seen = place(files, asked.settle_seconds)
        keep_projection(source.root, relative, folder / IMAGES)
        result = _run(source, wanted, folder, reads)
        unchanged(seen)
        record = _record(source, wanted, _seen(wanted, seen, path, root), folder)
    except BaseException:  # an interrupt too
        _remove(folder)
        raise
    return RegisteredField(relative, folder / OUTPUT, record, result)


__all__ = [
    "FIELD_FILENAME",
    "FieldRefused",
    "RegisteredField",
    "experiment_masks",
    "register_field",
]
