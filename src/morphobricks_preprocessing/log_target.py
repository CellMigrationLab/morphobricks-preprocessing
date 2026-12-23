"""Where the command line's ``--log`` may write (issue #99; owner, 2 November 2026).

The log is checked before it is opened, and it is opened only once the command's arguments
are checked, so an invalid command writes nothing (design v0.4 §1: sources are never
touched). A log is refused:

- inside the experiment folder or the masks folder, given or recorded by the earlier run in
  the output folder (it would become a source, or change one);
- inside the folder of named-axis copies of ``convert`` (every file there is a copy, and
  the conversion refuses files it did not write);
- as, or inside, a file or folder the run writes or keeps in its output folder
  (:data:`PROTECTED_OUTPUTS`, the lock and the staging folders). Any other name in the
  output folder is fine;
- when it is a folder, or its folder does not exist.

Paths are compared resolved, so a link to a protected file is refused as the file, and by
device and inode where they exist, so another spelling of a folder (case on macOS and
Windows) is refused as the folder; output names are compared ignoring case. An existing file
with another name (a hard link) is refused: it may be a source or an output under that name.
The rule is the shared :func:`.write_target.write_target_refusal` (owner, 3 November 2026),
which other bricks apply to the files their users name; this module gives it the folders,
files and output names of a command and words the refusal for ``--log``.
"""

from __future__ import annotations

import os
from collections.abc import Callable, Mapping
from pathlib import Path
from typing import TextIO

from morphobricks_normalization.table_format import EARLIER_FILENAME, OUTPUT_FILENAME

from .calibration import CALIBRATION_FILENAME
from .check_record import CHECK_RECORD_FILENAME
from .conversion_record import RECORD_FILENAME
from .description_file import DESCRIPTION_FILENAME, DRAFT_FILENAME, RECORDS_FILENAME
from .design import DESIGN_FILENAME
from .discovery_report import REPORT_FILENAME, REPORT_HTML_FILENAME, REPORT_TEXT_FILENAME
from .entry_publish import ENTRY_FILENAME
from .ignored_masks import IGNORED_FILENAME
from .image_qc_record import IMAGE_QC_FILENAME
from .links import parts_below
from .manifest import MANIFEST_FILENAME
from .mask_representation import REPRESENTATION_FILENAME
from .mask_scan import MASK_REPORT_FILENAME
from .ome_zarr_copy import NOTEBOOK_FOLDER_NAME
from .projection import COPY_FOLDER_PREFIX, METHODS
from .report_page_kept import KEPT_FILENAME
from .run.draft_file import UNUSED_PREFIX
from .run.execution import EXECUTION_FILENAME
from .run.generation import PUBLISH_FOLDER
from .run.lock import LOCK_FILENAME
from .run.mask_records import RECORDS_FOLDER
from .run.recorded import recorded_masks_folder, usable
from .run.reuse import read_previous
from .run.staging import STAGING_FOLDER
from .write_target import CHANGED_MEANWHILE, open_checked, output_parts, write_target_refusal

PROTECTED_OUTPUTS = frozenset(
    {
        OUTPUT_FILENAME,
        EARLIER_FILENAME,
        IMAGE_QC_FILENAME,
        MANIFEST_FILENAME,
        REPORT_FILENAME,
        REPORT_TEXT_FILENAME,
        REPORT_HTML_FILENAME,
        DESIGN_FILENAME,
        CALIBRATION_FILENAME,
        MASK_REPORT_FILENAME,
        LOCK_FILENAME,
        RECORD_FILENAME,
        CHECK_RECORD_FILENAME,
        EXECUTION_FILENAME,
        PUBLISH_FOLDER,
        STAGING_FOLDER,
        RECORDS_FOLDER,
        KEPT_FILENAME,
        DESCRIPTION_FILENAME,
        DRAFT_FILENAME,
        RECORDS_FILENAME,
        REPRESENTATION_FILENAME,
        IGNORED_FILENAME,
        ENTRY_FILENAME,
        NOTEBOOK_FOLDER_NAME,
    }
)
"""Names in an output folder a log may not be written to, or inside: the one registry of the
files and folders this brick writes or keeps there (#536), compared ignoring case. The table of
an earlier schema (``plane_histograms.csv``) is one: a run removes it (review pb L2)."""
PROTECTED_PREFIXES = (UNUSED_PREFIX, *(COPY_FOLDER_PREFIX + method for method in METHODS))
"""Beginnings of names in an output folder a log may not have, or be inside: the unused drafts
kept aside (``morphobricks.draft.unused-N.json``) and the notebook's folders of projected copies
(``projected_max``, ``projected_mean_z2-5_zarr``, ...: the prefix and a projection method, so a
user's own ``projected_notes.log`` stays allowed), compared ignoring case."""


def log_refusal(
    log: str | os.PathLike,
    folders: Mapping[str, str | os.PathLike | None],
    output: str | os.PathLike | None = None,
    *,
    files: Mapping[str, str | os.PathLike | None] | None = None,
) -> str | None:
    """Return why a log cannot be written at ``log``, or None when it can.

    The rule is :func:`.write_target.write_target_refusal`'s, with the output folder's
    :data:`PROTECTED_OUTPUTS`.

    Parameters
    ----------
    log
        The log file asked for.
    folders
        Folders the log may not be in, by what they are (``"experiment folder"``); None
        values are left out.
    output
        The command's output folder, where only :data:`PROTECTED_OUTPUTS` and the staging
        folders are refused; None when the command has none.
    files
        Files the log may not be, by what they are; None values are left out.

    Returns
    -------
    str or None
        The message for the user, naming the log and what it would touch.
    """
    why = write_target_refusal(
        log,
        protected_folders=folders,
        protected_files=files or {},
        output=output,
        output_names=PROTECTED_OUTPUTS | _prefixed(log, output),
    )
    return None if why is None else _refused(log, why)


def _prefixed(log: str | os.PathLike, output: str | os.PathLike | None) -> frozenset[str]:
    """Return the name in ``output`` that ``log`` is (or is inside) when it has a protected prefix.

    The names of :data:`PROTECTED_PREFIXES` vary (numbered ``-1``, ``-2``...; a projection's
    method and range), so they are matched by their beginning, ignoring case, resolved and as
    written (:func:`.write_target.output_parts`); an empty set otherwise.
    """
    found = () if output is None else output_parts(log, Path(output))
    prefixes = tuple(prefix.casefold() for prefix in PROTECTED_PREFIXES)
    return frozenset(
        parts[0] for parts in found if parts and parts[0].casefold().startswith(prefixes)
    )


def run_log_refusal(
    log: str | os.PathLike,
    experiment: str | os.PathLike,
    output: str | os.PathLike,
    masks: str | os.PathLike | None,
    *,
    also: Mapping[str, str | os.PathLike | None] | None = None,
) -> str | None:
    """Return why the log of ``run``, ``masks`` or ``convert`` cannot be written, or None.

    The experiment and masks folders recorded by the earlier run in ``output`` are refused
    too, as the given ones (the manifest is only read). When that manifest is there but cannot
    be read, they are not known: only a log directly in the output folder is allowed.

    Parameters
    ----------
    log
        The log file asked for.
    experiment
        The experiment folder given (or the recorded one).
    output
        The output folder.
    masks
        The masks folder given, or None.
    also
        Other folders the log may not be in, by what they are (``convert``'s copies).

    Returns
    -------
    str or None
        As :func:`log_refusal`.
    """
    recorded = usable(read_previous(Path(output).resolve())[0])
    folders = {"experiment folder": experiment, "masks folder": masks, **(also or {})}
    if recorded is not None:
        folders["experiment folder of the earlier run"] = recorded.experiment_root
        folders["masks folder of the earlier run"] = recorded_masks_folder(recorded)
    elif os.path.lexists(Path(output) / MANIFEST_FILENAME) and not _at_top(log, output):
        # The folders it recorded are unknown, so never assumed safe (review pb L3).
        return _refused(
            log,
            f"it is not directly in the output folder, and the earlier run's {MANIFEST_FILENAME} "
            "there cannot be read, so the experiment and masks folders it recorded are not known",
            f"directly in the output folder {Path(output).resolve()}, for example run.log there",
        )
    return log_refusal(log, folders, output)


def open_log(
    log: str | os.PathLike, refusal: Callable[[], str | None]
) -> tuple[TextIO | None, str | None]:
    """Open the log to append to it, or return the message why it was not opened.

    ``refusal`` is the command's check (:func:`run_log_refusal`), asked before the log is
    opened and again before anything is written (:func:`.write_target.open_checked`, #151).
    """
    stream, why = open_checked(log, refusal)
    return stream, _refused(log, why) if why == CHANGED_MEANWHILE else why


def _at_top(log: str | os.PathLike, output: str | os.PathLike) -> bool:
    """Return True when ``log`` (resolved) is a file directly in ``output``, not in a folder.

    No experiment or masks folder can be the output folder itself (contract §15), so such a
    log is in neither, whatever an unreadable manifest recorded.
    """
    return len(parts_below(Path(log).resolve(), Path(output)) or ()) == 1


def _refused(
    log: str | os.PathLike,
    why: str,
    where: str = "outside the experiment and masks folders, for example run.log in the output "
    "folder",
) -> str:
    """Say that the log is not opened, why, and where to give it instead."""
    return (
        f"The log {log} was not opened: {why}. Nothing was written. Give --log another file, "
        f"{where}."
    )
