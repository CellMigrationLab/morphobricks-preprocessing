"""Every run needs a published experiment description (Spec ADR 0002 AR10, AR11).

A run without a published ``morphobricks.toml`` in its output folder is refused on every route
(the notebook, the command line's ``check``, ``run`` and ``masks``, :func:`.run.run_experiment`,
:func:`.run.mask_step.prepare_mask_step` and :class:`.run_inputs.RunInputs`) with the one code
``A_DESCRIPTION_REQUIRED``, naming the fix: describe the experiment, in the notebook's describe
steps or with the command line's ``describe --publish`` (both named). Nothing is taken from folder
names in its place and there is no undescribed run.
"""

from __future__ import annotations

import os
from pathlib import Path
from typing import Literal

from .description_file import DESCRIPTION_FILENAME
from .discovery import check_output_folder
from .folder_rules import output_inside_masks_issues
from .validation import ValidationIssue, error

DESCRIPTION_REQUIRED = "A_DESCRIPTION_REQUIRED"
"""The refusal of a run without a published description (ADR 0002 AR11 ruling 1)."""

FIX = (
    "Describe the experiment first, which publishes morphobricks.toml in the output folder: "
    "either in the notebook (its describe steps, then Check and save), or on the command line "
    "with 'morphobricks-preprocessing describe EXPERIMENT --output FOLDER --channels ID,ID "
    "--image-type channels|rgb --accept-ids --comparable --confirmed-on YYYY-MM-DD --publish' "
    "(without --publish it shows what is still to be answered)."
)
"""What the user does about it: either route publishes (owner, 4 December 2026): the notebook's
describe steps, or the command line's ``describe --publish`` (fast mode)."""


def is_published(output_folder: str | os.PathLike) -> bool:
    """Return True when the output folder holds a published ``morphobricks.toml``.

    Only whether the name exists is looked at; nothing is read. A symbolic link counts: the run
    refuses it when it reads the file (``R_FILE_SYMLINK``).
    """
    return os.path.lexists(Path(output_folder) / DESCRIPTION_FILENAME)


def required_message(output_folder: str | os.PathLike) -> str:
    """Return the refusal's message for an output folder without a published description."""
    return (
        f"No published experiment description ({DESCRIPTION_FILENAME}) was found in "
        f"{Path(output_folder).as_posix()}: every run needs one ({DESCRIPTION_REQUIRED})."
    )


def description_required_issue(output_folder: str | os.PathLike) -> ValidationIssue:
    """Return the ``A_DESCRIPTION_REQUIRED`` error of an output folder, naming the fix."""
    return error(
        DESCRIPTION_REQUIRED,
        required_message(output_folder),
        [Path(output_folder).as_posix()],
        FIX,
    )


def undescribed_issues(
    experiment_root: str | os.PathLike | None,
    output_folder: str | os.PathLike,
    masks_folder: str | os.PathLike | Literal[False] | None = None,
) -> list[ValidationIssue]:
    """Return the refusal of a run without a published description; nothing is read.

    ``A_DESCRIPTION_REQUIRED``, then ``output_inside_experiment`` and ``output_inside_masks``
    when the folders given say so: only their paths (and device and inode) are compared, no
    image header and no recorded run is read.
    """
    issues = [description_required_issue(output_folder)]
    if experiment_root is not None:
        issues.extend(check_output_folder(experiment_root, output_folder))
    if masks_folder:
        issues.extend(output_inside_masks_issues(output_folder, Path(masks_folder).resolve()))
    return issues
