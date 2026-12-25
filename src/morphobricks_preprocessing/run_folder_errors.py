"""The run-folder refusals of Spec ADR 0007: one constructor per ``RUN_FOLDER_*`` code.

A brick opens a run folder only through :meth:`.run_inputs.RunInputs.open`, which raises these
(ADR 0007 RE4, "The run-folder family"). Each constructor below returns a
:class:`RunFolderError`: a :class:`.run_inputs_error.RunInputsError` whose ``code`` is set and
whose ``str()`` is the ADR's message, fixed at its acceptance (30 November 2026; the
``RUN_FOLDER_STALE`` text reworded by the owner on 23 December 2026, issue #843). A brick passes
it on with the same code and the same ``str()``, never reworded (ADR 0005 propagation rule).

The family:

- ``RUN_FOLDER_NOT_A_RUN`` (:func:`run_folder_not_a_run`): no folder, or no
  ``run_manifest.json`` and no report of a stopped run;
- ``RUN_FOLDER_STOPPED`` and ``RUN_FOLDER_REPORT_UNREADABLE``: shipped before this module
  (:class:`.run_inputs_error.RunStoppedError`, :class:`.run_inputs_error.RunReportUnreadableError`,
  built by :mod:`.run_inputs_stopped`), their texts unchanged;
- ``RUN_FOLDER_VERSION`` (:func:`run_folder_version`): the run manifest, the histogram table,
  the conversion record or, since the owner's answer to ADR 0007 question 8, the run report of a
  version this preprocessing does not read, with Spec ADR 0007 A14's message for the case (a
  newer file: :func:`run_folder_version_newer`; else by file kind);
- ``RUN_FOLDER_STALE`` (:func:`run_folder_stale`): a file the run recorded changed, was added
  (``calibration.csv``) or is gone; ``paths`` and ``reason`` say which and how (issue #598), and
  ``reasons`` how for each file: a file only touched (its content SHA-256 the recorded one) is
  ``touched``, still refused at the open (owner, 1 December 2026);
- ``RUN_FOLDER_MOVED`` (:func:`run_folder_moved`): every recorded image (or mask) is missing
  where the run read it;
- ``RUN_FOLDER_UNRECORDED`` (:func:`run_folder_unrecorded`): images or masks added since the run;
- ``RUN_FOLDER_BUSY`` (:func:`run_folder_busy`): another run kept publishing meanwhile;
- ``RUN_FOLDER_LAYOUT`` (:func:`run_folder_layout`): the folder rules refuse the layout;
- ``RUN_FOLDER_CONTENT_NOT_RECORDED`` (:func:`run_folder_content_not_recorded`): content
  verification was asked for (``RunInputs.open(..., verify_content=True)``) of a run that recorded
  no content SHA-256 (owner, 1 December 2026). Ahead of ADR 0007, which does not name it yet
  (CellMigrationLab/MorphoBricks-Spec#84).

Every message ends with "Nothing was read or written.": the refusal comes before any pixel or
mask is decoded and before a brick writes anything (ADR 0007, "Order of the checks").
"""

from __future__ import annotations

from collections.abc import Iterable, Mapping, Sequence
from pathlib import Path

from .manifest_versions import is_later
from .run_inputs_error import RunInputsError

NOT_A_RUN = "RUN_FOLDER_NOT_A_RUN"
STOPPED = "RUN_FOLDER_STOPPED"
REPORT_UNREADABLE = "RUN_FOLDER_REPORT_UNREADABLE"
VERSION = "RUN_FOLDER_VERSION"
STALE = "RUN_FOLDER_STALE"
MOVED = "RUN_FOLDER_MOVED"
UNRECORDED = "RUN_FOLDER_UNRECORDED"
BUSY = "RUN_FOLDER_BUSY"
LAYOUT = "RUN_FOLDER_LAYOUT"
CONTENT_NOT_RECORDED = "RUN_FOLDER_CONTENT_NOT_RECORDED"
RUN_FOLDER_CODES = (
    NOT_A_RUN,
    STOPPED,
    REPORT_UNREADABLE,
    VERSION,
    STALE,
    MOVED,
    UNRECORDED,
    BUSY,
    LAYOUT,
    CONTENT_NOT_RECORDED,
)
"""Every code of the family, in the order of ADR 0007's table; ``RUN_FOLDER_CONTENT_NOT_RECORDED``
last, ahead of the ADR (owner, 1 December 2026; pending MorphoBricks-Spec issue 84)."""

STALE_REASONS = ("fingerprint", "content", "added", "touched")
"""How a recorded file is stale:

- ``fingerprint``: its size or modification time differ, or it is gone, and whether its content
  changed is not known (the run recorded no content SHA-256 for it, or the open did not verify
  content);
- ``content``: its SHA-256 differs from the recorded one;
- ``added``: it was added since the run (``calibration.csv`` only);
- ``touched``: its size or modification time differ but its SHA-256 is the recorded one (an
  image of a run that recorded content hashes, opened with content verification; owner,
  1 December 2026). Still refused.
"""

_STRENGTH = ("touched", "fingerprint", "content", "added")
"""The reasons from weakest to strongest: a refusal naming files of several reasons has the
strongest as its ``reason``, so ``touched`` means every file named was only touched."""

_NOTHING = "Nothing was read or written."
_NOT_READ = "The file(s) named were not read."
"""The closing sentence of a refusal raised after ``RunInputs.open`` returned, while a brick reads
the run (Spec ADR 0007, "A refusal at read time"): other files may have been read by then."""
_NOT_USED = "Do not use results computed from the file(s) named."
"""The same for :meth:`.run_inputs.RunInputs.refuse_changed_content`, which a brick calls once it
has read everything: the files named were read by then, and what was computed is not valid."""
_LISTED = 10
"""How many paths a message names before ", and k more"."""


class RunFolderError(RunInputsError):
    """A run folder refused by :meth:`.run_inputs.RunInputs.open`, with its ``RUN_FOLDER_*`` code.

    Build one with the constructor of its code, never directly, so its text is the ADR's.

    Attributes
    ----------
    code
        One of :data:`RUN_FOLDER_CODES`.
    paths
        The files or folders the refusal names, in full (the message names at most ten).
    reason
        ``RUN_FOLDER_STALE``: one of :data:`STALE_REASONS`, the strongest of ``reasons``
        (``content``, then ``fingerprint``, then ``touched``); ``RUN_FOLDER_VERSION``: the file
        kind and its version (``"run manifest version 4"``); None for the other codes.
    reasons
        ``RUN_FOLDER_STALE``: each file of ``paths`` and its own reason, ``{path: reason}``;
        None for the other codes.
    """

    def __init__(
        self,
        code: str,
        message: str,
        paths: Sequence[str] = (),
        reason: str | None = None,
        reasons: Mapping[str, str] | None = None,
    ) -> None:
        if code not in RUN_FOLDER_CODES:
            raise ValueError(f"{code!r} is not a RUN_FOLDER_* code")
        super().__init__(message)
        self.code = code
        self.paths = tuple(paths)
        self.reason = reason
        self.reasons = None if reasons is None else dict(reasons)

    def __reduce__(self) -> tuple:
        """Pickle with the code, paths and reasons, so a worker can raise it to its parent."""
        return (type(self), (self.code, str(self), self.paths, self.reason, self.reasons))


def _listed(paths: Sequence[str]) -> str:
    """Name the first ten paths in the order given, then ", and k more"."""
    shown = ", ".join(paths[:_LISTED])
    rest = len(paths) - _LISTED
    return shown + (f", and {rest} more" if rest > 0 else "")


def run_folder_not_a_run(path: str | Path) -> RunFolderError:
    """Return ``RUN_FOLDER_NOT_A_RUN``: ``path`` is not a preprocessing run folder.

    The path is missing, not a folder, or holds no ``run_manifest.json`` and no report of a
    stopped run (no report, the report of ``check``, a provisional or a ``written`` report).
    """
    return RunFolderError(
        NOT_A_RUN,
        f"{NOT_A_RUN}: {path} is not a preprocessing run folder (no run_manifest.json). Give the "
        "output folder of a preprocessing run (by default <experiment>_MorphoBricks_Preprocessing "
        f"next to the experiment), or run preprocessing first. {_NOTHING}",
        (str(path),),
    )


GIVE_AGAIN = (
    " The experiment description (morphobricks.toml) is kept. Give everything else again: the "
    "axes, the excluded images, the masks folder and any setting you changed."
)
"""What a new run keeps of a run it cannot read, and what to give again."""
_KEPT = {
    "run manifest": GIVE_AGAIN,
    "run report": GIVE_AGAIN,
    "histogram table": " The experiment description (morphobricks.toml) and the settings of the "
    "old run are kept.",
}
"""What running again keeps, after "nothing is converted.", by file kind (Spec ADR 0007 A14,
the not-newer rows); the conversion record has its own advice."""
VERSION_KINDS = ("run manifest", "histogram table", "conversion record", "run report")
"""The files a ``RUN_FOLDER_VERSION`` names (``what``), as A14 names them."""


def is_newer(found: object, expected: str) -> bool:
    """Return whether ``found`` is newer than every version of ``expected`` (Spec A14).

    Newer: a whole number, written as text, above every version read (``expected``, the
    versions joined by " or ", for example ``"8"``). A lower number, and a value that is not a
    version at all, are not newer.
    """
    return is_later(found, max(expected.split(" or "), key=int))


def run_folder_version(
    path: str | Path, what: str, found: object, expected: str, release: str | None = None
) -> RunFolderError:
    """Return ``RUN_FOLDER_VERSION``: a file of a version this preprocessing does not read.

    The message is Spec ADR 0007 A14's for the case: a newer file
    (:func:`run_folder_version_newer`: update first), else by file kind: a run manifest or run
    report (run again; the description is kept, give everything else again), a histogram
    table (run again; the description and the settings are kept), a conversion record
    (convert the original images again into a new folder).

    Parameters
    ----------
    path
        The file (the run manifest, the histogram table, the conversion record or the run
        report).
    what
        Its kind, one of :data:`VERSION_KINDS`: ``"run manifest"``, ``"histogram table"``,
        ``"conversion record"`` or ``"run report"``.
    found
        The version the file records (shown with ``repr`` when it is not text).
    expected
        The versions this preprocessing reads, joined by " or " (for example ``"8"``).
    release
        The installed preprocessing release; this package's version by default.

    Raises
    ------
    ValueError
        For a ``what`` not in :data:`VERSION_KINDS`.
    """
    if what not in VERSION_KINDS:
        raise ValueError(f"{what!r} is not one of {VERSION_KINDS}")
    if is_newer(found, expected):
        return run_folder_version_newer(path, what, found, expected, release)
    if release is None:
        from . import __version__ as release
    shown = found if isinstance(found, str) else repr(found)
    if what == "conversion record":
        advice = (
            "Convert the original images again into a new folder, then run preprocessing "
            f"{release} on that folder."
        )
    else:
        advice = (
            f"Run preprocessing {release} again into the same output folder; nothing is "
            f"converted.{_KEPT[what]}"
        )
    return RunFolderError(
        VERSION,
        f"{VERSION}: {path} was written by another preprocessing ({what} version {shown}; this "
        f"one reads {expected}). {advice} {_NOTHING}",
        (str(path),),
        f"{what} version {shown}",
    )


def run_folder_version_newer(
    path: str | Path, what: str, found: object, expected: str, release: str | None = None
) -> RunFolderError:
    """Return ``RUN_FOLDER_VERSION`` for a file written by a **newer** preprocessing.

    Spec ADR 0007 A14 (accepted by the owner on 17 December 2026), its first row: update first,
    and do not run this preprocessing into the folder, which would replace the newer run. The
    code, ``paths``, ``reason`` and parameters are :func:`run_folder_version`'s, which gives
    this message for every newer file; ``run`` and the mask step raise it for a newer run
    manifest (:mod:`.run.newer_run`).
    """
    if release is None:
        from . import __version__ as release
    shown = found if isinstance(found, str) else repr(found)
    message = (
        f"{VERSION}: {path} was written by a newer preprocessing ({what} version {shown}; this "
        f"one, {release}, reads {expected}). Update first: install the current release of the "
        "MorphoBricks tool you are using, which brings its own preprocessing. Do not run "
        f"preprocessing {release} into this folder: it would replace the newer run. {_NOTHING}"
    )
    return RunFolderError(VERSION, message, (str(path),), f"{what} version {shown}")


def strongest_reason(reasons: Iterable[str]) -> str:
    """Return the strongest stale reason: ``added``, ``content``, ``fingerprint``, ``touched``.

    Raises
    ------
    ValueError
        For no reason, or one not in :data:`STALE_REASONS`.
    """
    found = set(reasons)
    for reason in sorted(found - set(STALE_REASONS)):
        raise ValueError(f"{reason!r} is not one of {STALE_REASONS}")
    if not found:
        raise ValueError("a stale folder names at least one file")
    return max(found, key=_STRENGTH.index)


def run_folder_stale(
    paths: Sequence[str],
    reason: str | Mapping[str, str],
    *,
    at_read: bool = False,
    at_end: bool = False,
    note: str = "",
) -> RunFolderError:
    """Return ``RUN_FOLDER_STALE``: files the run recorded changed, were added or are gone.

    Parameters
    ----------
    paths
        The files, as the run recorded them (images and masks relative to their root, the
        output folder's own files by name), in the order given.
    reason
        One of :data:`STALE_REASONS` for every file, or each file's own, ``{path: reason}``
        (every file of ``paths``, nothing else). The refusal's ``reason`` is then the strongest
        (:func:`strongest_reason`) and its ``reasons`` the mapping; the text is the same.
    at_read
        True when raised after ``RunInputs.open`` returned, as a file is read: the text then ends
        "The file(s) named were not read." instead of "Nothing was read or written." (Spec ADR
        0007, "A refusal at read time"); the code, paths and reasons are the same.
    at_end
        True when raised by :meth:`.run_inputs.RunInputs.refuse_changed_content`, after the files
        were read: the text then ends "Do not use results computed from the file(s) named."
    note
        A sentence more about the files, at the end.
    """
    if not paths:
        raise ValueError("a stale folder names at least one file")
    if isinstance(reason, str):
        reasons = dict.fromkeys(paths, reason)
    else:
        reasons = dict(reason)
        if set(reasons) != set(paths):
            raise ValueError("the reasons must name exactly the files of paths")
    reason = strongest_reason(reasons.values())
    closing = _NOT_USED if at_end else _NOT_READ if at_read else _NOTHING
    return RunFolderError(
        STALE,
        f"{STALE}: {len(paths)} file(s) the run recorded changed or are gone since the run: "
        f"{_listed(list(paths))}. First find out why: preprocessing again accepts the files as "
        "they are now and replaces this run. If the change was not intended, put the original "
        "files back. If it was, run preprocessing again (and the mask step when a mask "
        f"changed). {closing}{note and f' {note}'}",
        paths,
        reason,
        reasons,
    )


def run_folder_moved(count: int, root: str | Path, what: str = "images") -> RunFolderError:
    """Return ``RUN_FOLDER_MOVED``: none of the ``count`` recorded files is in ``root``.

    ``what`` is ``"images"`` (the experiment root) or ``"masks"`` (the masks root).
    """
    if what not in ("images", "masks"):
        raise ValueError(f"{what!r} is not 'images' or 'masks'")
    return RunFolderError(
        MOVED,
        f"{MOVED}: none of the {count} {what} the run recorded is in {root}. If the experiment "
        "folder was moved, give where it is now (experiment_root / --experiment-root; "
        f"masks_root / --masks-root for the masks folder). {_NOTHING}",
        (str(root),),
    )


def unrecorded_message(paths: Sequence[str]) -> str:
    """Return ``RUN_FOLDER_UNRECORDED``'s text for the added images and masks ``paths``."""
    return (
        f"{UNRECORDED}: {len(paths)} image(s) or mask(s) were added since the run: "
        f"{_listed(list(paths))}. Run preprocessing again to record them, or exclude them there. "
        f"{_NOTHING}"
    )


def run_folder_unrecorded(paths: Sequence[str]) -> RunFolderError:
    """Return ``RUN_FOLDER_UNRECORDED`` for images or masks added since the run.

    :meth:`.run_inputs.RunInputs.open` raises its subclass
    :class:`.run_inputs.UnrecordedFilesError` (which also carries the files by kind), built
    with the same text.
    """
    return RunFolderError(UNRECORDED, unrecorded_message(paths), paths)


def run_folder_busy(path: str | Path) -> RunFolderError:
    """Return ``RUN_FOLDER_BUSY``: another run kept publishing in ``path`` while it was opened."""
    return RunFolderError(
        BUSY,
        f"{BUSY}: another preprocessing run kept publishing in {path} while it was opened. Run "
        f"again once it has finished. {_NOTHING}",
        (str(path),),
    )


def run_folder_layout(message: str, paths: Sequence[str] = ()) -> RunFolderError:
    """Return ``RUN_FOLDER_LAYOUT``: the folder rules refuse the layout (their message as is)."""
    return RunFolderError(LAYOUT, f"{LAYOUT}: {message}", paths)


def run_folder_content_not_recorded(root: str | Path) -> RunFolderError:
    """Return ``RUN_FOLDER_CONTENT_NOT_RECORDED``: content verification of a run without hashes.

    ``RunInputs.open(..., verify_content=True)`` of a run whose manifest records no content
    SHA-256 (``settings.verify_content`` false): there is nothing to compare the images with.
    Raised before any image is checked. ``paths`` is the run folder.
    """
    return RunFolderError(
        CONTENT_NOT_RECORDED,
        f"{CONTENT_NOT_RECORDED}: {root} recorded no content hashes (the run had verify_content "
        "off), so its images' content cannot be checked. Run preprocessing again with "
        "verify_content on, or open it without content verification (verify_content=False or "
        f"None). {_NOTHING}",
        (str(root),),
    )
