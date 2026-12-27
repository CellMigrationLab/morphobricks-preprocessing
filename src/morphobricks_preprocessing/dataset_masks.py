"""Register and validate a dataset's masks: ``declare-masks`` and ``masks``, for Python.

Masks are four separate steps, never one: find or make them; **register** them (state what each
mask type is: ``instances``, ``binary`` or ``parent_labels``, never inferred from a file);
**run** preprocessing again so the run records them; **validate** them (their pixels read once:
kinds, relationships, representation checks, ``mask_relationships.json``). Only validated masks
reach the next brick.

- :func:`register_masks` is ``declare-masks``: the declarations published into
  ``morphobricks.toml`` by its one writer (:func:`.mask_declare.declare_masks`) and the mask types
  the runs skip (``ignored_masks.toml``, :func:`.mask_declare.ignore_masks`); both are checked
  before either is written.
- :func:`validate_masks` is ``masks``: :func:`.run.mask_step.prepare_mask_step` (the masks
  paired with the inputs the run recorded) then :func:`check_mask_step`, which reads them
  (:func:`.run.mask_step.describe_masks`) and turns a mask changed while it was read into its
  issue, as the command line and the notebook do.

Omitted inputs are the recorded ones (``exclude=None``, ``masks_folder=None``); ``exclude=()``
clears the recorded exclusions for this scan.
"""

from __future__ import annotations

import os
from collections.abc import Callable, Iterable, Mapping
from dataclasses import dataclass
from pathlib import Path

from .dataset_scan import path_list
from .mask_binding import MaskChangedError
from .mask_declare import (
    DeclaredMasks,
    MaskDeclaration,
    MaskDeclarationRefused,
    check_ignore,
    declare_masks,
    declared_types,
    ignore_masks,
)
from .mask_scan import MaskReport, mask_thresholds
from .mask_scan_windows import MASK_STEP_MEMORY, MaskStepMemoryRefused
from .masks.header import first_series, open_tiff, reading_header
from .open_checks import Checking
from .run.lock import OutputLockedError
from .run.mask_step import (
    MaskStep,
    MaskStepResult,
    describe_masks,
    prepare_mask_step,
    recorded_masks,
)
from .validation import ValidationIssue, error, has_errors

NO_MASKS = "no_masks_found"
"""The issue of a mask step that found no mask type to validate."""
UNUSABLE = "masks_unusable"
"""The issue of masks whose pixels cannot be used (planes, labels; the reader's ValueError)."""
REFUSED, ERRORS, CHANGED, LOCKED, NO_DESCRIPTION = (
    "step_refused",
    "mask_errors",
    "masks_changed",
    "output_locked",
    "description_unreadable",
)
"""Why no report was written (:attr:`MaskValidation.failure`), with :data:`NO_MASKS` and
:data:`UNUSABLE`: the step was refused (no recorded experiment), a mask error stops it, a mask
changed while read, the output folder is locked, or the description cannot be read. The command
line and the notebook word each one their own way; the decision is made here once."""


class MasksNotRegistered(ValueError):
    """The registration was refused; ``declared`` says what was written before the refusal.

    ``stage`` is ``"declare"`` (nothing was written) or ``"ignore"`` (the declarations in
    ``declared`` stand, the ignore list was not updated); ``codes`` are the refusal's codes and
    ``cause`` the refusal itself.
    """

    def __init__(self, cause: Exception, stage: str, declared: DeclaredMasks | None) -> None:
        self.cause, self.stage, self.declared = cause, stage, declared
        self.codes = tuple(getattr(cause, "codes", ()))
        super().__init__(str(cause))


@dataclass(frozen=True)
class MaskRegistration:
    """What :func:`register_masks` changed: the declarations and the ignore list."""

    declared: DeclaredMasks | None
    ignored: tuple[str, ...] = ()
    ignore_changed: bool = False

    @property
    def added(self) -> tuple[str, ...]:
        """The mask IDs newly declared (empty when every type was declared as asked)."""
        return () if self.declared is None else self.declared.added


def register_masks(
    output_folder: str | os.PathLike,
    declarations: Iterable[MaskDeclaration] | Mapping[str, str] = (),
    *,
    masks_folder: str | os.PathLike | None = None,
    ignore: Iterable[str] = (),
    change_type: bool = False,
) -> MaskRegistration:
    """Declare mask types in the published description, and the types the runs skip.

    Parameters
    ----------
    output_folder
        The output folder holding the published ``morphobricks.toml``.
    declarations
        :class:`.mask_declare.MaskDeclaration` items, or ``{mask type: representation}`` with
        ``"instances"``, ``"binary"`` or ``"parent_labels"`` (your statement; never inferred).
    masks_folder
        The masks folder; each declared type must be a folder name it may hold.
    ignore
        Mask types (or OME-Zarr label images) the runs skip; a type declared here or already is
        refused, and declaring a listed type takes it off the list.
    change_type
        Change the representation of a type already declared with another one, on purpose;
        without it that is refused. Run preprocessing and the mask check again afterwards.

    Raises
    ------
    MasksNotRegistered
        With ``stage`` and what stands (:class:`MasksNotRegistered`).
    """
    ignore = tuple(ignore)
    if isinstance(declarations, Mapping):
        declarations = [MaskDeclaration(t, r) for t, r in declarations.items()]
    declarations = tuple(declarations)
    if not declarations and not ignore:
        raise ValueError("Give at least one mask type to declare or to ignore.")
    done = None
    try:
        if ignore:  # refused before anything is declared: both apply or neither
            declaring = {item.source_type for item in declarations}
            known = {*declared_types(output_folder), *declaring}
            check_ignore(output_folder, ignore, declared=known)
        if declarations:
            done = declare_masks(
                output_folder, declarations, masks_folder=masks_folder, change_type=change_type
            )
    except (ValueError, MaskDeclarationRefused, OutputLockedError, OSError) as exc:
        raise MasksNotRegistered(exc, "declare", None) from exc
    try:
        listed, changed = ignore_masks(
            output_folder, ignore, declared=declared_types(output_folder)
        )
    except (ValueError, OutputLockedError, OSError) as exc:
        raise MasksNotRegistered(exc, "ignore", done) from exc
    return MaskRegistration(done, listed, changed)


def not_whole_numbers(
    masks_folder: str | os.PathLike, types: Iterable[str]
) -> tuple[tuple[str, str], ...]:
    """Return ``(file, pixel type)`` of each type whose first TIFF mask is not whole numbers (#863).

    A run refuses such masks (``mask_pixel_type``). Only the header of the first mask of each type
    is read, so nothing returned does not say that the masks are valid; a mask that cannot be read
    is left to the run, which names its fault.
    """
    folder = Path(masks_folder)
    found = []
    for name in types:
        first = _first_mask(folder, name)
        if first is None:
            continue
        shown = first.relative_to(folder).as_posix()
        try:
            with reading_header(shown), open_tiff(first, shown) as tif:
                dtype = first_series(tif, shown).dtype
        except (OSError, ValueError):
            continue
        if dtype is not None and dtype.kind not in "uib":
            found.append((shown, str(dtype)))
    return tuple(found)


def _first_mask(folder: Path, mask_type: str) -> Path | None:
    """Return the first TIFF of ``folder/mask_type``, else the first one ending with the type."""
    for start, ending in ((folder / mask_type, ""), (folder, f"_{mask_type}")):
        for parent, folders, files in os.walk(start):
            folders.sort()
            for name in sorted(files):
                path = Path(parent, name)
                tiff = path.suffix.lower() in (".tif", ".tiff") and not name.startswith(".")
                if tiff and path.stem.endswith(ending):
                    return path
    return None


def no_masks_text(step: MaskStep) -> str:
    """Return why the mask check found no masks, and what to do (#863).

    With a mask type declared: the folder searched is named, to be checked. Only without one is
    the last run named, and as what it recorded, since only a run records the masks.
    """
    declared = declared_types(step.output_folder) if step.output_folder is not None else ()
    if declared:
        found = f"No masks were found, but the description declares {', '.join(declared)}."
        if step.masks.folder is not None:
            return (
                f"{found} The folder searched is {step.masks.folder}. Check that it is the masks "
                "folder itself, not one above or below it, and that it still holds the masks; "
                "then repeat this check, with --masks FOLDER when it is another folder."
            )
        run = recorded_masks(step.output_folder)
        if run is not None and run.mask_types:  # label images inside OME-Zarr images
            return (
                f"{found} The last complete preprocessing run recorded masks of "
                f"{', '.join(run.mask_types)} inside the images. Check that the images still hold "
                "them, then repeat this check."
            )
        last = "No complete preprocessing run was found"
        if run is not None:
            last = "The last complete preprocessing run used no masks"
        return (
            f"{found} {last} (a run that was stopped does not count). Run preprocessing with "
            "--masks FOLDER, let it finish, then repeat this check."
        )
    return (
        "No masks were found. If you have external masks, declare them (declare-masks), run "
        "preprocessing with --masks FOLDER, then repeat this check. If you do not intend to "
        "analyse masks, skip this command."
    )


@dataclass(frozen=True)
class MaskValidation:
    """What validating the masks found; ``ok`` only when every mask passed.

    ``step`` holds the masks paired and the inputs used; ``result`` the report and its path
    (None when nothing was read). ``issues`` are every issue of the step and of the reading.
    ``failure`` says why no report was written (:data:`REFUSED`, :data:`ERRORS`,
    :data:`NO_MASKS`, :data:`CHANGED`, :data:`UNUSABLE`, :data:`LOCKED`,
    :data:`NO_DESCRIPTION`), None when one was; ``detail`` is the reader's own words for
    :data:`UNUSABLE`.
    """

    step: MaskStep
    result: MaskStepResult | None = None
    issues: tuple[ValidationIssue, ...] = ()
    failure: str | None = None
    detail: str = ""

    @property
    def failure_issues(self) -> tuple[ValidationIssue, ...]:
        """The issues of the failure itself (after the step's own), for its message."""
        return self.issues[len(self.step.issues) :] if self.failure else ()

    @property
    def report(self) -> MaskReport | None:
        """The masks' kinds and relationships, or None when nothing was read."""
        return None if self.result is None else self.result.report

    @property
    def path(self) -> Path | None:
        """The ``mask_relationships.json`` written, or None."""
        return None if self.result is None else self.result.path

    @property
    def ok(self) -> bool:
        """True when a report was written and no mask failed its checks."""
        return self.path is not None and self.report is not None and not has_errors(self.issues)


def check_mask_step(
    step: MaskStep,
    *,
    thresholds: Mapping[str, float] | None = None,
    progress: Callable[[int, int, str], None] | None = None,
    checking: Checking | None = None,
) -> MaskValidation:
    """Read the masks of a prepared step and write their report; refusals become issues.

    The command line prints the masks found between :func:`.run.mask_step.prepare_mask_step`
    and this call. ``thresholds`` are changes to :data:`.mask_scan.DEFAULT_THRESHOLDS`
    (checked by :func:`.mask_scan.mask_thresholds`, a ``ValueError`` when refused);
    ``progress`` and ``checking`` are those of :func:`.run.mask_step.describe_masks`.
    """
    limits = mask_thresholds(dict(thresholds or {}))
    if step.refusal is not None:
        return MaskValidation(step, issues=(step.refusal,), failure=REFUSED)
    if has_errors(step.issues):
        return MaskValidation(step, issues=step.issues, failure=ERRORS)
    if not step.masks.types:
        found = error(
            NO_MASKS,
            "No masks were found.",
            (),
            "If you have external masks, give their folder (masks_folder, or --masks); if you "
            "do not analyse masks, skip this step.",
        )
        return MaskValidation(step, issues=(*step.issues, found), failure=NO_MASKS)
    try:
        result = describe_masks(step, progress=progress, thresholds=limits, checking=checking)
    except MaskChangedError as exc:  # changed since its header was read, or while read
        return MaskValidation(step, issues=(*step.issues, exc.issue), failure=CHANGED)
    except MaskStepMemoryRefused as exc:  # not within the memory limit (roadmap B5)
        refused = error(exc.code, str(exc), (), exc.action)
        issues = (*step.issues, refused)
        return MaskValidation(step, issues=issues, failure=UNUSABLE, detail=str(exc))
    except ValueError as exc:  # masks whose pixels cannot be used (planes, labels)
        unusable = error(UNUSABLE, f"The masks cannot be used: {exc}", (), "Correct the masks.")
        issues = (*step.issues, unusable)
        return MaskValidation(step, issues=issues, failure=UNUSABLE, detail=str(exc))
    extra = () if result.refusal is None else (result.refusal,)
    failure = LOCKED if result.refusal is not None else None
    if failure is None and result.report is None:  # the description is gone or unreadable
        failure = NO_DESCRIPTION
    return MaskValidation(step, result, (*step.issues, *extra, *result.issues), failure)


def validate_masks(
    experiment: str | os.PathLike | None = None,
    output_folder: str | os.PathLike | None = None,
    *,
    exclude: Iterable[str] | None = None,
    masks_folder: str | os.PathLike | None = None,
    mask_axes: Mapping[str, str] | None = None,
    verify_content: bool | None = None,
    thresholds: Mapping[str, float] | None = None,
    progress: Callable[[int, int, str], None] | None = None,
) -> MaskValidation:
    """Validate the masks of a preprocessed dataset (``masks``); writes ``mask_relationships.json``.

    Every input left as None is the one the run in ``output_folder`` recorded (the experiment
    folder too). The masks' pixels are read, each between two fingerprints (with
    ``verify_content`` also its content SHA-256), under the output folder's lock, within 1 GiB
    of working memory: an image's masks are read whole when their plan fits, else by row bands
    with the same results, or refused (``mask_step_memory``). For another limit, pass
    ``memory_limit`` to :func:`.run.mask_step.prepare_mask_step` and call
    :func:`check_mask_step`.
    """
    step = prepare_mask_step(
        experiment,
        output_folder,
        exclude=path_list("exclude", exclude),
        masks_folder=masks_folder,
        mask_axes=mask_axes,
        verify_content=verify_content,
    )
    return check_mask_step(step, thresholds=thresholds, progress=progress)


__all__ = [
    "CHANGED",
    "ERRORS",
    "LOCKED",
    "MASK_STEP_MEMORY",
    "NO_DESCRIPTION",
    "NO_MASKS",
    "REFUSED",
    "UNUSABLE",
    "MaskDeclaration",
    "MaskRegistration",
    "MaskValidation",
    "MasksNotRegistered",
    "check_mask_step",
    "no_masks_text",
    "not_whole_numbers",
    "register_masks",
    "validate_masks",
]
