"""Scan a dataset for its experiment description: the public first step (no file written).

:func:`scan_dataset` is what ``describe`` (the command line) and a Python caller start from:
the folders are discovered, a folder label that is not Unicode NFC is refused
(``R_FOLDER_NOT_NFC``, experiment-v1 section 3.3; never normalized), and then either

- there is no published ``morphobricks.toml``: the **draft** is built from the folders alone
  (:func:`.draft.draft_from_discovery`; proposed IDs, the default repeat pairing, every open
  question), and no image is opened; or
- a description is published: it is read strictly (:func:`.run.description_run.load_description`)
  and compared with the folders and the image headers (no pixel) exactly as the notebook
  compares them on reopening (:func:`.reconcile_observe.observe_folders`, then
  :func:`.description_reconcile.reconcile` and :func:`.description_removal.removal_questions`).
  The draft is then the reopened one (the published file's retired and listed IDs kept), and
  :attr:`DatasetScan.published_answers` are the published answers to start a change from.

Nothing is confirmed for the user and a scan writes nothing. This module adds no rule: it only
calls the functions the command line and the notebook call.
"""

from __future__ import annotations

import os
from collections.abc import Iterable, Mapping
from dataclasses import dataclass
from pathlib import Path

from ._io import write_text_atomic
from .description import Description
from .description_file import DESCRIPTION_FILENAME
from .description_reconcile import CHANNELS_CHANGED, Reconciliation, Status, reconcile
from .description_removal import RemovalQuestion, removal_questions
from .discovery import DiscoveryResult, default_output_folder, discover_experiment
from .draft import Draft, DraftError, OpenQuestion, draft_from_discovery
from .draft_answers import DraftAnswers
from .fingerprint import Fingerprint
from .folder_order import (
    CONDITION_FIRST,
    FOLDER_ORDERS,
    ORDER_FILENAME,
    REPEAT_FIRST,
    order_text,
    read_order,
)
from .metadata import TiffMetadata, inspect_images
from .name_issues import non_nfc_folders_issue
from .published_answers import ReopenedAnswers, published_answers, reopen, retired_ids
from .reconcile_observe import observe_folders
from .run.description_run import RunDescription, load_description
from .run.exclusions import nothing_left
from .run.lock import output_lock
from .run.recorded import normalise_relative_path
from .validation import ValidationIssue, has_errors


@dataclass(frozen=True)
class DatasetScan:
    """What the folders, and the published description if any, say about a dataset.

    ``issues`` are discovery's issues and the NFC refusal; ``description_issues`` say why a
    published description cannot be read. :attr:`ok` is False while any is an error (nothing
    can be described then, and ``draft`` is None). ``draft`` holds the proposed IDs and open
    questions; with a published description it is the reopened draft and ``reconciliation``
    the comparison with the folders and headers.
    """

    experiment: Path
    output_folder: Path
    excluded: tuple[str, ...]
    discovery: DiscoveryResult
    issues: tuple[ValidationIssue, ...]
    draft: Draft | None = None
    published: RunDescription | None = None
    reconciliation: Reconciliation | None = None
    description_issues: tuple[ValidationIssue, ...] = ()
    """Why the published ``morphobricks.toml`` cannot be read (then ``draft`` is None)."""
    _headers: Mapping[str, tuple[Fingerprint, TiffMetadata]] | None = None
    """Headers just read, not read again while the image is unchanged (:mod:`.run.image_reads`)."""

    @property
    def ok(self) -> bool:
        """True when the dataset can be described (no error in either list of issues)."""
        return not has_errors((*self.issues, *self.description_issues))

    @property
    def description(self) -> Description | None:
        """The published description, or None when none is published."""
        return None if self.published is None else self.published.description

    @property
    def open_questions(self) -> tuple[OpenQuestion, ...]:
        """The draft's open questions (IDs, repeat confirmations); empty without a draft."""
        return () if self.draft is None else self.draft.open_questions()

    @property
    def removals(self) -> tuple[RemovalQuestion, ...]:
        """One question per condition whose published folders are gone (Yes, remove)."""
        if self.published is None or self.reconciliation is None:
            return ()
        return removal_questions(self.published.description, self.reconciliation)

    @property
    def published_answers(self) -> DraftAnswers | None:
        """The published description as answers for the folders now, the start of a change.

        As the notebook reopens it (:func:`.published_answers.reopen`): answers of folders that
        are gone dropped, and the comparability date of every repeat whose layout changed taken
        back (:attr:`reopened_repeats`), to be confirmed again. None: not published.
        """
        found = self.reopened
        if found is not None:
            return found.answers
        if self.published is None:
            return None
        return published_answers(self.published.description, self.published.sha256)

    @property
    def reopened(self) -> ReopenedAnswers | None:
        """The reopened answers with what was dropped and asked again; None if not reopened."""
        if self.published is None or self.draft is None:
            return None
        try:
            return reopen(self.draft, self.published.description, self.published.sha256)
        except DraftError:  # answers that no longer apply: describe refuses them, named
            return None

    @property
    def reopened_repeats(self) -> tuple[str, ...]:
        """The repeats whose comparability must be confirmed again (their layout changed)."""
        found = self.reopened
        return () if found is None else found.asked

    @property
    def headers_changed(self) -> tuple[str, ...]:
        """Acquisitions whose image headers no longer fit the published channels (folder paths)."""
        rec = self.reconciliation
        if rec is None:
            return ()
        return tuple(
            "/".join((u.folders.condition, u.folders.source_repeat, u.folders.technical))
            for u in rec.unchanged
            if CHANNELS_CHANGED in u.reasons
        )

    @property
    def changed(self) -> bool:
        """True when the folders differ from the published description (always False without)."""
        rec = self.reconciliation
        if rec is None:
            return False
        return bool(
            rec.new
            or rec.with_status(Status.REMOVED)
            or rec.counts
            or rec.reopened
            or self.headers_changed
        )


def path_list(name: str, value: Iterable[str] | None) -> tuple[str, ...] | None:
    """Return ``value`` as a tuple of paths (None stays None); a plain string is refused.

    A string would otherwise be read letter by letter (``exclude="a.tif"``); every step of the
    API takes its lists of images through this check.
    """
    if value is None:
        return None
    if isinstance(value, (str, bytes)):
        raise TypeError(f"{name}: give a list of paths, e.g. [{value!r}], not a string")
    return tuple(value)


def id_list(name: str, value: Iterable[str]) -> tuple[str, ...]:
    """Return ``value`` as a tuple of non-empty strings; a plain string or an empty ID is refused.

    Nothing is dropped or read letter by letter: channel IDs and roles are statements.
    """
    if isinstance(value, (str, bytes)):
        raise TypeError(f"{name}: give one ID per item, e.g. ({value!r},), not a string")
    items = tuple(value)
    if any(not isinstance(item, str) or not item for item in items):
        raise ValueError(f"{name}: every ID is a non-empty string, got {items}")
    return items


def require_bool(name: str, value: object) -> bool:
    """Return ``value`` when it is True or False; anything else (``"no"``, 0, None) is refused.

    A statement such as ``comparable`` is never read from a value's truthiness.
    """
    if not isinstance(value, bool):
        raise TypeError(f"{name}: give True or False, got {value!r}")
    return value


def scan_dataset(
    experiment: str | os.PathLike,
    output_folder: str | os.PathLike | None = None,
    *,
    exclude: tuple[str, ...] | list[str] = (),
    folder_order: str | None = None,
) -> DatasetScan:
    """Scan an experiment folder for its description; nothing is written or confirmed.

    Parameters
    ----------
    experiment
        The experiment folder (never written to).
    output_folder
        The folder that holds, or will hold, ``morphobricks.toml``; default
        :func:`.discovery.default_output_folder` (``<experiment>_MorphoBricks_Preprocessing``).
    exclude
        Images to leave out, relative to the experiment folder.
    folder_order
        What the first folders are: ``"condition_first"`` (condition / biological repeat /
        technical repeat) or ``"repeat_first"`` (biological repeat / condition / technical
        repeat). It is kept with the description, and every later step reads it there. None: as
        kept there, else condition first.

    Returns
    -------
    DatasetScan
        With ``draft`` None when an error stops the description (see :attr:`DatasetScan.issues`).
        Reads folder names only for a new description; the image headers (no pixel) when a
        description is published.
    """
    root = Path(experiment).resolve()
    output = Path(output_folder).resolve() if output_folder else default_output_folder(root)
    listed = path_list("exclude", exclude)
    excluded = tuple(sorted({normalise_relative_path(path) for path in listed}))
    discovery = discover_experiment(root, output, folder_order=folder_order)
    issues = [
        *discovery.issues,
        *non_nfc_folders_issue(discovery.leaves),
        *nothing_left(discovery, excluded),  # else the draft has no condition and no repeat
    ]
    scan = DatasetScan(root, output, excluded, discovery, tuple(issues))
    if has_errors(issues):
        return scan
    found, problems = load_description(output)
    if problems:
        return DatasetScan(
            root, output, excluded, discovery, tuple(issues), description_issues=tuple(problems)
        )
    if found is None:
        draft = draft_from_discovery(discovery, excluded)
        return DatasetScan(root, output, excluded, discovery, tuple(issues), draft)
    images = [image for image in discovery.images if image not in excluded]
    headers = inspect_images(discovery.root, images).files
    rec = reconcile(found.description, observe_folders(discovery, excluded, headers))
    draft = draft_from_discovery(
        discovery,
        excluded,
        used_ids=retired_ids(found.description),
        listed_ids=found.description.used_ids,
    )
    return DatasetScan(root, output, excluded, discovery, tuple(issues), draft, found, rec)


def recorded_order(
    experiment: str | os.PathLike, output_folder: str | os.PathLike | None = None
) -> str | None:
    """Return the order of the folders kept in the output folder; None when none was stated.

    Parameters
    ----------
    experiment
        The experiment folder; its default output folder is used when none is given.
    output_folder
        The output folder.

    Raises
    ------
    ValueError
        When the file that keeps it cannot be read.
    """
    return read_order(output_folder or default_output_folder(Path(experiment).resolve()))


def keep_order(output_folder: Path, order: str | None) -> None:
    """Keep condition first, stated for an experiment described without an order: not asked again.

    Nothing else is ever written here: such an experiment is read condition first, so the other
    order is refused, and before the description the order is kept with it.
    """
    described = (output_folder / DESCRIPTION_FILENAME).is_file()
    if order == CONDITION_FIRST and described and read_order(output_folder) is None:
        with output_lock(output_folder):
            write_text_atomic(output_folder / ORDER_FILENAME, order_text(order))


__all__ = [
    "CONDITION_FIRST",
    "FOLDER_ORDERS",
    "REPEAT_FIRST",
    "DatasetScan",
    "id_list",
    "keep_order",
    "path_list",
    "recorded_order",
    "require_bool",
    "scan_dataset",
]
