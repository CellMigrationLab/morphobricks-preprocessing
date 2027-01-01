"""Where the command line's ``--log`` may write (issue #99; owner, 2 November 2026).

The log is checked before it is opened, once the command's arguments are checked, so an
invalid command writes nothing. It may not be in the experiment or masks folder (given, or
recorded by the earlier run) or ``convert``'s folder of copies, nor be, or be inside, a file or
folder this brick writes or keeps in its output folder (:data:`PROTECTED_OUTPUTS`,
:data:`PROTECTED_PREFIXES`). The rule is :func:`.write_target.write_target_refusal`; this module
gives it the folders and names of a command and words the refusal.
"""

from __future__ import annotations

import os
from collections.abc import Mapping
from pathlib import Path

from morphobricks_normalization.table_format import EARLIER_FILENAME, OUTPUT_FILENAME

from .calibration import CALIBRATION_FILENAME
from .check_record import CHECK_RECORD_FILENAME
from .conversion_record import RECORD_FILENAME
from .description_file import DESCRIPTION_FILENAME, DRAFT_FILENAME, RECORDS_FILENAME
from .design import DESIGN_FILENAME
from .discovery_report import REPORT_FILENAME, REPORT_HTML_FILENAME, REPORT_TEXT_FILENAME
from .entry_publish import ENTRY_FILENAME
from .folder_order import ORDER_FILENAME
from .ignored_masks import IGNORED_FILENAME
from .image_bank_record import BANK_FOLDER, BANK_RECORD
from .image_qc_record import IMAGE_QC_FILENAME
from .links import parts_below
from .manifest import MANIFEST_FILENAME
from .mask_representation import REPRESENTATION_FILENAME
from .mask_scan import MASK_REPORT_FILENAME
from .ome_zarr_copy import NOTEBOOK_FOLDER_NAME
from .projection import COPY_FOLDER_PREFIX, METHODS
from .report_findings import FINDINGS_FILENAME
from .run.draft_file import UNUSED_PREFIX
from .run.execution import EXECUTION_FILENAME
from .run.generation import PUBLISH_FOLDER
from .run.lock import LOCK_FILENAME
from .run.mask_records import RECORDS_FOLDER
from .run.recorded import recorded_masks_folder, usable
from .run.reuse import read_previous
from .run.staging import STAGING_FOLDER
from .write_target import output_parts, write_target_refusal

PROTECTED_OUTPUTS = frozenset(
    {
        OUTPUT_FILENAME,
        EARLIER_FILENAME,
        IMAGE_QC_FILENAME,
        MANIFEST_FILENAME,
        REPORT_FILENAME,
        REPORT_TEXT_FILENAME,
        REPORT_HTML_FILENAME,
        FINDINGS_FILENAME,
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
        DESCRIPTION_FILENAME,
        DRAFT_FILENAME,
        RECORDS_FILENAME,
        REPRESENTATION_FILENAME,
        IGNORED_FILENAME,
        ORDER_FILENAME,
        ENTRY_FILENAME,
        NOTEBOOK_FOLDER_NAME,
        BANK_FOLDER,
        BANK_RECORD,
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
) -> str | None:
    """Return why a log cannot be written at ``log`` (the message for the user), or None.

    ``folders`` (the log may not be in one) are named by what they are, None values left out;
    ``output`` is the command's output folder, where only this brick's names are refused.
    """
    why = write_target_refusal(
        log,
        protected_folders=folders,
        output=output,
        output_names=PROTECTED_OUTPUTS | _prefixed(log, output),
    )
    return None if why is None else _refused(log, why)


def _prefixed(log: str | os.PathLike, output: str | os.PathLike | None) -> frozenset[str]:
    """Return the name in ``output`` that ``log`` is (or is inside) when it has a protected prefix.

    The names of :data:`PROTECTED_PREFIXES` vary, so they are matched by their beginning,
    ignoring case, resolved and as written; an empty set otherwise.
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
    too, as the given ones. When its manifest is there but cannot be read, they are not known:
    only a log directly in the output folder is allowed. ``also`` names other folders the log
    may not be in (``convert``'s copies).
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
