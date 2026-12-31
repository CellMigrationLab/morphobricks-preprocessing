"""Describe, register masks, preprocess and check them in one call, in a new folder.

What :func:`.dataset_open_image.prepare_open_image` and :func:`.dataset_folder.prepare_folder`
share. It holds no rule of its own: :func:`prepare_run` calls
:func:`.dataset_describe.register_dataset`, :func:`.dataset_masks.register_masks`,
:func:`.dataset_run.preprocess_dataset` and the mask check in their usual order, and turns what
any of them refuses into one :class:`NotPrepared`.
"""

from __future__ import annotations

import os
import shutil
from collections.abc import Callable, Iterable, Iterator
from contextlib import contextmanager
from dataclasses import dataclass, replace
from pathlib import Path

from .dataset_describe import DescribeRefused, FastStatements, register_dataset
from .dataset_masks import MasksNotRegistered, check_mask_step, register_masks
from .dataset_run import plan_preprocessing, preprocess_dataset
from .dataset_scan import DatasetScan
from .mask_declare import MaskDeclaration
from .mask_scan import MaskReport
from .run import RunResult
from .run.mask_step import prepare_mask_step
from .run_request import resolve_run_request
from .validation import StepRefused, ValidationIssue, warning

NO_OBJECTS = "no_objects"
"""The warning of masks in which every pixel is background."""
ONE_NUMBER = "one_number_for_all"
"""The warning of object masks that hold one number only: true and false, saved as 1 and 0."""


class NotPrepared(StepRefused):
    """Nothing was prepared, and nothing was kept.

    ``str()`` is the text to show: why, then what to do. ``code`` is stable, ``message`` and
    ``action`` are its two parts, and ``issues`` are what the checks found, when they refused.
    """


def refused(code: str, what: str, action: str, issues: Iterable[ValidationIssue]) -> NotPrepared:
    """Return the refusal of checks that found errors, with the words of each."""
    errors = [issue for issue in issues if issue.is_error]
    said = " ".join(f"{e.message} {e.action}".strip() for e in errors)
    return NotPrepared(code, f"{what} {said}".strip(), action, issues)


def chosen_folder(output: str | os.PathLike | None) -> Path:
    """Return the folder to save in, or refuse an empty answer."""
    if output is None or not os.fspath(output):
        raise NotPrepared(
            "no_output_folder",
            "No folder was chosen for the result.",
            "Choose the folder to save the result in.",
        )
    return Path(output).resolve()


def free_folder(parent: Path, name: str) -> Path:
    """Return the first of ``name``, ``name_2``, ``name_3``, ... that is not in ``parent`` yet."""
    path, number = parent / name, 1
    while os.path.lexists(path):
        number += 1
        path = parent / f"{name}_{number}"
    return path


@contextmanager
def new_folder(folder: Path) -> Iterator[Path]:
    """Make a folder that is not there yet, and remove it when the work in it fails.

    Of two calls at once only one gets the folder; an interrupt removes it too.
    """
    try:
        folder.parent.mkdir(parents=True, exist_ok=True)
        folder.mkdir()
    except FileExistsError:
        raise NotPrepared(
            "folder_just_made",
            f"{folder} was made by another program a moment ago, or a file has the name of one of "
            "its folders.",
            "Try again, or choose another folder for the result.",
        ) from None
    except OSError as error:
        raise NotPrepared(
            "output_not_writable",
            f"The result cannot be saved in {folder.parent}: {error.strerror or error}.",
            "Choose a folder you can write to.",
        ) from error
    try:
        yield folder
    except BaseException:
        shutil.rmtree(folder, ignore_errors=True)
        raise


@dataclass(frozen=True)
class Prepared:
    """A run and every warning made on the way to it."""

    run: RunResult
    warnings: tuple[ValidationIssue, ...]


def _described(scan: DatasetScan, statements: FastStatements) -> tuple[ValidationIssue, ...]:
    """Publish the description; return its warnings."""
    try:
        made = register_dataset(scan, statements)
    except DescribeRefused as error:
        issues = (*scan.issues, *scan.description_issues)
        raise refused("not_described", error.message, "", issues) from error
    if not made.published:
        why = " ".join((*made.blockers, *made.unchecked, made.refusal or ""))
        what = f"The images do not fit your answers. {why}".strip()
        raise refused("not_described", what, "Correct the answers or the images.", made.issues)
    return made.warnings


def prepare_run(
    scan: DatasetScan,
    statements: FastStatements,
    masks_folder: Path | None,
    masks: Iterable[MaskDeclaration],
    *,
    progress: Callable[[int, int, str], None] | None = None,
    page: bool = True,
) -> Prepared:
    """Make the run of a scanned folder that has no description yet, with its masks checked.

    Parameters
    ----------
    scan
        The folder and its output folder (:func:`.dataset_scan.scan_dataset`).
    statements
        The user's answers, as :func:`.dataset_describe.register_dataset` takes them.
    masks_folder, masks
        The masks folder and what each of its mask types is; None and nothing without masks.
    progress
        As in :func:`.dataset_run.preprocess_dataset`.
    page
        False: without the report page (:attr:`.run.modes.RunMode.page`).

    Raises
    ------
    NotPrepared
        When any step refuses. What was written is the caller's to remove (:func:`new_folder`).
    """
    output, masks = scan.output_folder, tuple(masks)
    found = list(_described(scan, statements))
    if masks:
        try:
            register_masks(output, masks, masks_folder=masks_folder)
        except MasksNotRegistered as error:
            raise NotPrepared(
                "masks_not_usable", f"The masks cannot be used: {error}", "Correct the masks."
            ) from error
    plan = plan_preprocessing(
        scan.experiment, output, axes=statements.axes, masks_folder=masks_folder if masks else False
    )
    if not plan.ready:
        raise NotPrepared("not_ready", " ".join(plan.problems), "")
    request = resolve_run_request(plan)
    request = replace(request, mode=replace(request.mode, page=page))
    result = preprocess_dataset(plan, settings=request, progress=progress)
    if not result.written:
        raise refused("not_usable", "The images cannot be used.", "", result.issues)
    found += result.issues
    for report in (result.intensity, result.channel_identity):
        found += [] if report is None else report.validation_issues()
    if masks:
        checked = check_mask_step(replace(prepare_mask_step(None, output), page=page))
        if not checked.ok:
            raise refused("masks_not_usable", "The masks cannot be used.", "", checked.issues)
        found += [*checked.issues, *_kind_warnings(checked.report, masks)]
    return Prepared(result, warnings_of(found))


def _kind_warnings(report: MaskReport, masks: Iterable[MaskDeclaration]) -> list[ValidationIssue]:
    """Return what the mask check saw that is probably not what the person meant."""
    kinds = {item.source_type: report.types[item.source_type].kind for item in masks}
    objects = {item.source_type for item in masks if item.representation == "instances"}
    empty = [name for name, kind in kinds.items() if kind == "empty"]
    one = [name for name, kind in kinds.items() if kind == "one_value" and name in objects]
    found = []
    if empty:
        found.append(
            warning(
                NO_OBJECTS,
                f"Nothing is marked in {', '.join(empty)}: every pixel is background.",
                (),
                "Check that the right masks were chosen. If there is no object, go on.",
            )
        )
    if one:
        found.append(
            warning(
                ONE_NUMBER,
                f"All that is marked in {', '.join(one)} has the same number, so it counts as one "
                "object in each image.",
                (),
                "If it holds several objects, give each its own number. If it marks an area, say "
                "that it is one.",
            )
        )
    return found


def warnings_of(issues: Iterable[ValidationIssue]) -> tuple[ValidationIssue, ...]:
    """Return the warnings among the issues, each once."""
    return tuple(dict.fromkeys(issue for issue in issues if not issue.is_error))


__all__ = [
    "NotPrepared",
    "Prepared",
    "chosen_folder",
    "free_folder",
    "new_folder",
    "prepare_run",
    "refused",
    "warnings_of",
]
