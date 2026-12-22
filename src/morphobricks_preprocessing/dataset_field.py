"""Register one new image of a described experiment as a small run of its own.

While a microscope is still saving images, the experiment's run is refused as soon as an image it
does not record appears (``RUN_FOLDER_UNRECORDED``), and registering the whole folder again takes
longer with every image. :func:`register_field` gives one new image its own experiment folder and
output folder, which later bricks open with ``RunInputs.open`` like any other run. The experiment
is not written to, and its own run is made again, over every image, once acquisition ends.

Nothing is asked or guessed here. The experiment is described and preprocessed first, on the
images already there, and the new image takes over **your published answers**:

- its identity: it is copied to the same relative path, so its condition, repeats and position are
  those of the experiment. Its acquisition folder must be in the published description
  (``field_not_described`` otherwise), with the channels stated for it;
- the comparability of its repeat, with the date you confirmed it. That answer was given for the
  whole repeat, of which this image's folder is a described part;
- the pixel sizes stated in ``calibration.csv`` that cover it;
- the run's recorded settings (histogram, intensity limits, content verification).

A reference condition is left out, since its folder is not in the small run. The axis roles are the
ones the image's own header names; a plain stack names none, and they must be given (``axes``).

The checks are the existing ones: this module only composes :func:`.dataset_scan.scan_dataset`,
:func:`.published_answers.reopen`, :func:`.dataset_describe.register_dataset` and
:func:`.dataset_run.preprocess_dataset`.
"""

from __future__ import annotations

import json
import os
import shutil
import time
from collections.abc import Iterable
from dataclasses import dataclass, replace
from pathlib import Path

from .axes import AxisMapping
from .calibration import Calibration
from .calibration_io import CALIBRATION_FILENAME, read_calibration, write_calibration_file
from .dataset_check import taken_over
from .dataset_describe import register_dataset
from .dataset_run import plan_preprocessing, preprocess_dataset, resolve_axes
from .dataset_scan import DatasetScan, scan_dataset
from .draft_answers import DraftAnswers
from .links import is_inside
from .manifest import RunManifest
from .published_answers import published_answers, reopen
from .run import RunResult, preflight
from .run.description_run import RunDescription, load_description
from .run.reuse import read_previous, recorded_generation
from .run_request import recorded_values
from .settings import COMMON
from .tiff_incomplete import header_values_lost
from .validation import ValidationIssue

FIELD_FILENAME = "registered_field.json"
"""The record beside the small run: which image it holds and whose answers it took over."""
FIELD_FORMAT = 1
SETTLE_SECONDS = 2.0
"""How long an image must stay unchanged before it is read, unless the caller says otherwise."""
IMAGES, OUTPUT = "experiment", "preprocessing"
"""The two folders of a registered field: its one image, and its run's output."""


class FieldRefused(ValueError):
    """The image was not registered, and nothing of it was kept.

    ``code`` is stable, ``message`` says why and ``action`` what to do; ``issues`` are the
    refusals of the description or of the run, when one of them refused.
    """

    def __init__(
        self, code: str, message: str, action: str, issues: Iterable[ValidationIssue] = ()
    ) -> None:
        self.code, self.message, self.action = code, message, action
        self.issues = tuple(issues)
        super().__init__(f"{code}: {message} {action}")


@dataclass(frozen=True)
class RegisteredField:
    """One image registered as a run of its own.

    ``image`` is its path relative to the experiment, there and in the small run;
    ``output_folder`` the folder to open with ``RunInputs.open``; ``record`` the
    :data:`FIELD_FILENAME` written once everything else is; ``run`` the run's own result.
    """

    image: str
    output_folder: Path
    record: Path
    run: RunResult


@dataclass(frozen=True)
class _Source:
    """The experiment as its published description and its run record it."""

    root: Path
    output: Path
    described: RunDescription
    recorded: RunManifest
    manifest_sha256: str


def _source(experiment_run: Path) -> _Source:
    """Read the experiment's description and run manifest; neither opens an image."""
    generation = recorded_generation(experiment_run)  # before it is read
    recorded, missing = read_previous(experiment_run)
    if recorded is None:
        raise FieldRefused(
            "experiment_not_preprocessed",
            f"{experiment_run} holds no run of the experiment: {missing}.",
            "Describe and preprocess the experiment first, on the images already there.",
        )
    described, issues = load_description(experiment_run)
    if described is None:
        raise FieldRefused(
            "experiment_not_described",
            f"The published description in {experiment_run} is missing or cannot be read.",
            "Describe the experiment first, or correct the description as the issues say.",
            issues,
        )
    root = Path(recorded.experiment_root)
    return _Source(root, experiment_run, described, recorded, generation)


def _not_readable(image: str, issues: Iterable[ValidationIssue] = ()) -> FieldRefused:
    """Return the refusal of an image whose header cannot be read whole."""
    return FieldRefused(
        "field_not_readable",
        f"{image} cannot be read whole: it is incomplete or damaged.",
        "Finish saving or copying it, then register it again.",
        issues,
    )


def _look(image: Path) -> tuple[int, int]:
    """Return the image's size and modification time."""
    try:
        found = image.stat()
    except FileNotFoundError:
        raise FieldRefused(
            "field_missing", f"{image} does not exist.", "Check the path of the image."
        ) from None
    if not image.is_file():
        raise FieldRefused(
            "field_not_a_file",
            f"{image} is a folder.",
            "Register OME-Zarr images with the whole experiment; one field is one TIFF file.",
        )
    return found.st_size, found.st_mtime_ns


def _still_written(image: Path) -> FieldRefused:
    """Return the refusal of an image that changed between two looks."""
    return FieldRefused(
        "field_still_written",
        f"{image} is still changing: its size or modification time moved while it was read.",
        "Register it again once the microscope has finished saving it.",
    )


def _place(image: Path, target: Path, settle_seconds: float) -> tuple[int, int]:
    """Copy a finished image; refuse one that changes within ``settle_seconds`` or meanwhile."""
    before = _look(image)
    if settle_seconds:
        time.sleep(settle_seconds)
    if _look(image) != before:
        raise _still_written(image)
    target.parent.mkdir(parents=True)
    shutil.copy2(image, target)
    if _look(image) != before or target.stat().st_size != before[0]:
        raise _still_written(image)
    return before


def _inherited(scan: DatasetScan, source: _Source, image: str) -> DraftAnswers:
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
    unit = scan.discovery.leaves[0].labels
    if unit not in published_answers(published, "").units:
        raise FieldRefused(
            "field_not_described",
            f"The acquisition folder of {image} ({' / '.join(unit)}) is not in the published "
            f"description of {source.output}.",
            "Add the folder to the experiment's description, then register the image again.",
        )
    answers = reopen(scan.draft, published, source.described.sha256).answers
    repeats = {
        label: replace(answer, confirmed_on=published.repeats[label].confirmed_on)
        for label, answer in answers.repeats.items()
    }
    return replace(answers, base_sha256="absent", repeats=repeats)


def _state_sizes(source: _Source, image: str, output: Path) -> None:
    """Take over the experiment's pixel-size statements that cover the image."""
    path = source.output / CALIBRATION_FILENAME
    if not path.exists():
        return
    stated, _ = read_calibration(path)
    covering = tuple(entry for entry in stated.entries if entry.covers(image))
    if covering:
        output.mkdir(parents=True, exist_ok=True)
        write_calibration_file(Calibration(covering), output / CALIBRATION_FILENAME)


def _roles(
    image: str, images: Path, output: Path, axes: AxisMapping | str | None
) -> AxisMapping | None:
    """Return the image's axis roles: those given, else those its own header names."""
    pre = preflight(images, output)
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


def _run(source: _Source, image: str, folder: Path, axes: AxisMapping | str | None) -> RunResult:
    """Describe the one image with the experiment's answers, then preprocess it."""
    images, output = folder / IMAGES, folder / OUTPUT
    scan = scan_dataset(images, output)
    answers = _inherited(scan, source, image)
    used = taken_over(source.recorded, (), False)
    roles = _roles(image, images, output, axes)
    missing = used.missing_as_singleton
    made = register_dataset(scan, answers, axes=roles, missing_as_singleton=missing)
    if not made.published:
        raise FieldRefused(
            "field_does_not_fit",
            f"{image} does not fit the experiment's description. {' '.join(made.blockers)}".strip(),
            "Read the issues; compare the image's channels and axes with the description.",
            made.issues,
        )
    _state_sizes(source, image, output)
    plan = plan_preprocessing(
        images,
        output,
        axes=roles,
        missing_as_singleton=missing,
        keep_z_stacks=used.keep_z_stacks,
        image_type=source.recorded.image_type,
    )
    values = recorded_values(replace(plan, recorded=source.recorded))
    result = preprocess_dataset(plan, settings={COMMON: values})
    if not result.written:
        raise FieldRefused(
            "field_not_accepted",
            f"Preprocessing refused {image}.",
            "Read the issues; an incomplete file must be finished, or saved or copied again.",
            result.issues,
        )
    return result


def _record(source: _Source, image: str, seen: tuple[int, int], folder: Path) -> Path:
    """Write which image this is and whose answers it took over, once all else is written."""
    content = {
        "record": "morphobricks-preprocessing registered field",
        "format": FIELD_FORMAT,
        "image": image,
        "size": seen[0],
        "mtime_ns": seen[1],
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


def _new_folder(field_folder: str | os.PathLike, source: _Source) -> Path:
    """Return the field's folder, which must not exist, outside the experiment and its run."""
    folder = Path(field_folder).resolve()
    if any(is_inside(folder, other) for other in (source.root, source.output)):
        raise FieldRefused(
            "field_folder_inside_experiment",
            f"{folder} is inside the experiment folder or its output folder.",
            "Give a folder outside both.",
        )
    if folder.exists():
        raise FieldRefused(
            "field_folder_exists",
            f"{folder} already exists; a registered field is never replaced.",
            f"Open the run in it, or, if it holds no {FIELD_FILENAME} (the registration was cut "
            "off), delete the folder and register the image again.",
        )
    return folder


def register_field(
    image: str | os.PathLike,
    experiment_run: str | os.PathLike,
    field_folder: str | os.PathLike,
    *,
    axes: AxisMapping | str | None = None,
    settle_seconds: float = SETTLE_SECONDS,
) -> RegisteredField:
    """Register one new image of a described, preprocessed experiment as its own small run.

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
    settle_seconds
        The time the image's size and modification date must stay the same before it is read. 0
        compares only before and after the copy, for a caller that already waited.

    Returns
    -------
    RegisteredField

    Raises
    ------
    FieldRefused
        When the image is not registered; the new folder is then removed.
    """
    source = _source(Path(experiment_run).resolve())
    path = Path(image)
    path = Path(os.path.abspath(path if path.is_absolute() else source.root / path))
    if not is_inside(path, source.root):
        raise FieldRefused(
            "field_outside_experiment",
            f"{path} is not inside the experiment folder {source.root}.",
            "Give an image of the experiment the run was made for.",
        )
    relative = path.relative_to(source.root).as_posix()
    folder = _new_folder(field_folder, source)
    try:
        seen = _place(path, folder / IMAGES / relative, settle_seconds)
        result = _run(source, relative, folder, axes)
        if _look(path) != seen:
            raise _still_written(path)
        record = _record(source, relative, seen, folder)
    except BaseException:  # an interrupt too: only this call's own folder is removed
        shutil.rmtree(folder, ignore_errors=True)
        raise
    return RegisteredField(relative, folder / OUTPUT, record, result)


__all__ = ["FIELD_FILENAME", "FieldRefused", "RegisteredField", "register_field"]
