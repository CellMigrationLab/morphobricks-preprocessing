"""Check a folder of images in one call, then make its run folder in another.

:func:`prepare_folder` is the entry for a short form (napari, Fiji, QuPath): the conditions and
repeats come from the folder names, and the form asks only for the channels, the kind of image, and
whether each repeat was prepared and imaged the same way. With ``check`` nothing is written: the
person reads the table of what was found, and says it is right by asking for the run.

A folder whose name cannot be an ID (``control`` is reserved) is given one that can (``ctrl``), as
is a channel, and the check says so: the person accepts it with the table. Whatever the form does
not ask (a control condition, pairing, differing channels, Z-stacks) is for the notebook.
"""

from __future__ import annotations

import os
from collections.abc import Callable, Mapping
from dataclasses import dataclass, field, fields, replace
from pathlib import Path

from .dataset import BiologicalRepeat
from .dataset_axes import resolve_axes
from .dataset_check import check_findings, check_folder
from .dataset_describe import DatasetDescription, FastStatements, describe_dataset
from .dataset_prepare import (
    NotPrepared,
    chosen_folder,
    free_folder,
    new_folder,
    prepare_run,
    refused,
    warnings_of,
)
from .dataset_scan import DatasetScan, scan_dataset
from .describe_ids import example_id
from .description_rules import REPRESENTATIONS
from .discovery import default_output_folder
from .draft import Draft
from .draft_answers import valid_day
from .fast_answers import RGB_LIST
from .mask_declare import MaskDeclaration
from .pixel_size_summary import size_words, xy_groups
from .prepare_names import changed_names, usable_ids
from .run import Preflight, RunResult
from .validation import ValidationIssue, error, has_errors, warning

ANSWER_MISSING = "answer_missing"
"""An answer of the form that is missing, or that does not fit the images."""
MASKS_TAKEN_AS_OBJECTS = "masks_taken_as_objects"
"""The warning of a mask type whose kind was not answered."""
NOTEBOOK = "For anything this form does not ask, prepare the folder in the preprocessing notebook."
_DAY_OF_A_CHECK = "2000-01-01"  # never written: a check without its day still reads the images


@dataclass(frozen=True, kw_only=True)
class FolderAnswers(FastStatements):
    """The answers of the form: :class:`.dataset_describe.FastStatements`, and the masks.

    ``channels`` are the names in stored order; for colour images (``image_type="rgb"``) they are
    always R, G, B and may be left empty. ``accept_ids`` says that the table of the check is right.

    Parameters
    ----------
    masks
        What each mask type is, by the name of its folder: ``"instances"`` (one number per object),
        ``"binary"`` (one area) or ``"parent_labels"``. A type left out is taken as ``"instances"``,
        with a warning.
    folder_order
        What the first folders are, as in :func:`.dataset_scan.scan_dataset`; None is condition
        first.
    """

    masks: Mapping[str, str] = field(default_factory=dict)
    folder_order: str | None = None

    def __post_init__(self) -> None:
        """Refuse an answer of the wrong kind; nothing is coerced."""
        super().__post_init__()
        if not isinstance(self.masks, Mapping):
            raise TypeError("masks: a mapping {mask type: what it is}")
        wrong = sorted(set(self.masks.values()) - set(REPRESENTATIONS))
        if wrong:
            raise ValueError(f"masks: {', '.join(REPRESENTATIONS)}, got {', '.join(wrong)}")


@dataclass(frozen=True)
class FolderRow:
    """One line of the table to confirm: a biological repeat of one condition.

    ``condition`` and ``repeat`` are the folder names (``single`` when there is no such level) and
    ``condition_id`` the condition's name in the results. ``technical_repeats`` is 0 without such
    folders. ``pixel_size`` is in words, ``none`` when the images give none.
    """

    condition: str
    condition_id: str
    repeat: str
    images: int
    technical_repeats: int
    pixel_size: str


@dataclass(frozen=True)
class PreparedFolder:
    """What was found in a folder of images, and the run folder made from it.

    ``table`` is for the person to confirm, with ``channels`` (name given to ID) and ``masks``
    (type to what it is). ``problems`` stop the preparation and ``warnings`` do not; each has a
    ``message`` and an ``action``. ``output_folder`` is the run folder, to give to the next
    tool; None after a check, which writes nothing, as is ``run``.
    """

    table: tuple[FolderRow, ...]
    channels: Mapping[str, str]
    masks: Mapping[str, str]
    problems: tuple[ValidationIssue, ...] = ()
    warnings: tuple[ValidationIssue, ...] = ()
    output_folder: Path | None = None
    run: RunResult | None = None

    @property
    def ready(self) -> bool:
        """True when nothing stops the preparation."""
        return not self.problems


@dataclass(frozen=True)
class _Looked:
    """A folder looked at: its scan, the complete statements, the masks, and what to show."""

    scan: DatasetScan
    statements: FastStatements
    masks: tuple[MaskDeclaration, ...]
    shown: PreparedFolder


def _missing(message: str, action: str) -> ValidationIssue:
    """Return the problem of one answer."""
    return error(ANSWER_MISSING, message, (), action)


def _answer_problems(answers: FolderAnswers) -> list[ValidationIssue]:
    """Return the answers still missing, in the words of a form."""
    found = []
    rgb = answers.image_type == "rgb"
    if not answers.image_type:
        found.append(
            _missing("The image type is not answered.", "Choose separate stains or colour images.")
        )
    if rgb and answers.channels and tuple(answers.channels) != RGB_LIST:
        found.append(
            _missing(
                "Colour images have the channels R, G and B, and no others.",
                "Leave the channel names empty, or choose separate stains.",
            )
        )
    elif not rgb and not answers.channels:
        found.append(
            _missing("No channel is named.", "Name every channel, in the order they are stored.")
        )
    elif len(set(answers.channels)) != len(answers.channels):
        found.append(_missing("Two channels have the same name.", "Name each channel once."))
    if not answers.comparable:
        found.append(
            _missing(
                "It is not confirmed that, in each repeat, all conditions were prepared and imaged "
                "the same way.",
                "Confirm it only if it is true. If it is not true for some repeats, prepare the "
                "folder in the notebook, which records which ones.",
            )
        )
    if answers.confirmed_on is None or not valid_day(answers.confirmed_on):
        found.append(
            _missing(
                "The day of these answers is missing.", "Give it as YYYY-MM-DD (confirmed_on)."
            )
        )
    return found


def _folder_ids(draft: Draft, given: Mapping[str, str]) -> dict[str, str]:
    """Return an ID for every folder that has no proposed one and is not named in ``given``."""
    levels = {
        "condition": ("conditions", draft.conditions),
        "technical": ("technical_repeats", draft.technical_repeats),
        "repeat": ("repeats", {label: repeat.id for label, repeat in draft.repeats.items()}),
    }
    out = {}
    for level, (kind, slots) in levels.items():
        used = {slot.proposed for slot in slots.values() if slot.proposed}
        for label, slot in sorted(slots.items()):
            if slot.proposed is None and not {label, f"{level}:{label}"} & set(given):
                out[f"{level}:{label}"] = chosen = example_id(kind, label, used)
                used.add(chosen)
    return out


def _table(pre: Preflight, ids: Mapping[str, str]) -> tuple[FolderRow, ...]:
    """Return one row per condition and biological repeat, in folder order."""

    def size(repeat: BiologicalRepeat) -> str:
        """Return the pixel size of the repeat's images in words."""
        start = "" if repeat.folder == "." else f"{repeat.folder}/"
        inside = {p: s for p, s in pre.calibration.sizes.items() if p.startswith(start)}
        return "; ".join(size_words(group) for group in xy_groups(inside)) or "none"

    return tuple(
        FolderRow(
            row.condition,
            ids.get(f"condition:{row.condition}", ids.get(row.condition, row.condition)),
            row.biological_repeat,
            row.image_count,
            row.technical_repeat_count,
            size(row),
        )
        for row in pre.dataset.repeats
    )


def _masks(
    pre: Preflight, answers: FolderAnswers, folder: Path | None
) -> tuple[list[MaskDeclaration], list[ValidationIssue]]:
    """Return what each mask type found is, and what to say about the masks."""
    types = () if pre.masks is None else pre.masks.types
    ids = usable_ids("masks", types)
    declared = [MaskDeclaration(t, answers.masks.get(t, "instances"), ids[t]) for t in types]
    found = changed_names("mask", ids)
    assumed = [t for t in types if t not in answers.masks]
    if assumed:
        found.append(
            warning(
                MASKS_TAKEN_AS_OBJECTS,
                f"The masks {', '.join(assumed)} are taken as objects: each number in them is one "
                "object, and 0 is background.",
                (),
                "If a mask marks an area instead, prepare the folder in the notebook.",
            )
        )
    absent = sorted(set(answers.masks) - set(types))
    if absent:
        found.append(
            _missing(
                f"There are no masks called {', '.join(absent)}.",
                f"The masks found are: {', '.join(types) or 'none'}.",
            )
        )
    elif folder is not None and not types and not has_errors(pre.masks.issues):
        found.append(
            _missing(
                f"No mask that belongs to an image was found in {folder}.",
                "Choose the folder that holds one folder per kind of mask, or no masks.",
            )
        )
    return declared, found


def _description_problems(found: DatasetDescription, channels: int) -> list[ValidationIssue]:
    """Return why the images do not fit the answers, in the words of a form where there are any."""
    named = len(found.header_names)
    if named not in (0, channels):
        return [
            _missing(
                f"The images name {named} channels ({', '.join(map(str, found.header_names))}), "
                f"and {channels} are given.",
                "Name every stored channel once, in the order they are stored.",
            )
        ]
    said = [*found.blockers, *([found.refusal] if found.refusal else [])]
    return [*found.issues, *(_missing(text, NOTEBOOK) for text in said)]


def _completed(
    answers: FolderAnswers, draft: Draft
) -> tuple[FastStatements, dict[str, str], list[ValidationIssue]]:
    """Return the statements with every name usable, the channels' IDs, and what was changed."""
    made = _folder_ids(draft, answers.ids)
    if answers.image_type == "rgb":
        channels = {name: name for name in RGB_LIST}
    else:
        channels = usable_ids("channels", answers.channels)
    stated = {f.name: getattr(answers, f.name) for f in fields(FastStatements)}
    stated |= {"channels": tuple(channels.values()), "ids": {**made, **answers.ids}}
    changed = changed_names("channel", channels)
    changed += changed_names("folder", {key.partition(":")[2]: name for key, name in made.items()})
    return FastStatements(**stated), channels, changed


def _header_issues(
    pre: Preflight, output: Path, statements: FastStatements
) -> list[ValidationIssue]:
    """Return what ``check`` says of the folders and headers, an axis without a name included."""
    axes, _, _ = resolve_axes(pre, None, statements.axes)
    check = check_findings(pre, output, write=False, axes=axes)
    found, needed = list(check.issues), check.run_axes and check.run_axes.needs_role
    if needed and axes is None:  # a warning there: only the run is told the roles
        found = [issue for issue in found if issue.code != needed.code]
        found.append(error(needed.code, needed.message, needed.paths, NOTEBOOK))
    return found


def _look(images: Path, masks: Path | None, answers: FolderAnswers, output: Path) -> _Looked:
    """Read the folders and headers, and judge them with the answers; nothing is written."""
    order = answers.folder_order
    scan = scan_dataset(images, output, folder_order=order)
    if not scan.ok:
        issues = (*scan.issues, *scan.description_issues)
        problems = tuple(issue for issue in issues if issue.is_error)
        return _Looked(scan, answers, (), PreparedFolder((), {}, {}, problems, warnings_of(issues)))
    missing = _answer_problems(answers)
    statements, channels, issues = _completed(answers, scan.draft)
    pre = check_folder(images, output, masks_folder=masks, folder_order=order).found
    declared, said = _masks(pre, answers, masks)
    issues += [*said, *_header_issues(pre, output, statements)]
    rgb = answers.image_type == "rgb"
    if rgb or (answers.image_type and channels and len(channels) == len(answers.channels)):
        trial = replace(statements, comparable=True, accept_ids=True, confirmed_on=_DAY_OF_A_CHECK)
        found = describe_dataset(scan, trial)
        issues += [*_description_problems(found, len(channels)), *found.warnings]
    problems = [*missing, *(issue for issue in issues if issue.is_error)]
    shown = PreparedFolder(
        _table(pre, statements.ids),
        channels,
        {item.source_type: item.representation for item in declared},
        tuple(dict.fromkeys(problems)),
        warnings_of(issues),
    )
    return _Looked(scan, statements, tuple(declared), shown)


def _existing(what: str, folder: str | os.PathLike) -> Path:
    """Return a folder that was chosen, or refuse one that is not there."""
    if not os.fspath(folder) or not Path(folder).is_dir():
        raise NotPrepared(
            "folder_not_found",
            f"The {what} folder {os.fspath(folder)!r} was not found.",
            f"Choose the folder that holds the {what}.",
        )
    return Path(folder).resolve()


def prepare_folder(
    images: str | os.PathLike,
    masks: str | os.PathLike | None,
    answers: FolderAnswers,
    output: str | os.PathLike,
    check: bool,
    *,
    progress: Callable[[int, int, str], None] | None = None,
) -> PreparedFolder:
    """Check a folder of images with the answers of a short form, then make its run folder.

    Call it twice. With ``check=True`` nothing is written: show ``table``, ``channels``, ``masks``,
    ``problems`` and ``warnings``. When the person says that the table is right, call it with
    ``check=False`` and ``accept_ids=True`` in the answers.

    Parameters
    ----------
    images
        The folder of images, ``condition / repeat / (well) / image`` (or the repeat first:
        ``answers.folder_order``). It is only read.
    masks
        The folder of masks, one folder per kind of mask with the images' folders in it, or None.
    answers
        :class:`FolderAnswers`.
    output
        The folder to save in. The run folder is always a new folder in it,
        ``<images>_MorphoBricks_Preprocessing``, then ``..._2``: nothing is written over.
    check
        True: only look. False: make the run folder.
    progress
        ``progress(done, total, relative_path)`` as the images are read, as in
        :func:`.dataset_run.preprocess_dataset`.

    Returns
    -------
    PreparedFolder

    Raises
    ------
    NotPrepared
        When a folder is missing, or, with ``check=False``, when anything stops the preparation;
        ``issues`` lists it all. Nothing is kept.
    """
    parent, root = chosen_folder(output), _existing("images", images)
    masks_root = None if masks is None else _existing("masks", masks)
    target = free_folder(parent, default_output_folder(root).name)
    looked = _look(root, masks_root, answers, target)
    if check:
        return looked.shown
    if not looked.shown.ready:
        raise refused("not_ready", "The folder cannot be prepared.", "", looked.shown.problems)
    if not answers.accept_ids:
        raise NotPrepared(
            "table_not_confirmed",
            "The table of conditions, repeats and images was not confirmed.",
            "Check the folder first, read the table, and confirm that it is right.",
        )
    with new_folder(target):
        made = prepare_run(
            looked.scan, looked.statements, masks_root, looked.masks, progress=progress
        )
    return replace(
        looked.shown,
        warnings=warnings_of((*looked.shown.warnings, *made.warnings)),
        output_folder=target,
        run=made.run,
    )


__all__ = ["FolderAnswers", "FolderRow", "PreparedFolder", "prepare_folder"]
