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
from .links import experiment_not_found_issues
from .shell_words import by_hand_text, quote_word
from .validation import ValidationIssue, error

DESCRIPTION_REQUIRED = "A_DESCRIPTION_REQUIRED"
"""The refusal of a run without a published description (ADR 0002 AR11 ruling 1)."""

_EXAMPLE = (
    "morphobricks-preprocessing describe my_experiment{output} --channels "
    f"{quote_word('COL,FN')} "
    "--image-type channels --accept-ids --comparable --confirmed-on 2026-12-04 --publish"
)
_FIX = (
    "Describe the experiment before running preprocessing. Start with the command below, "
    "replacing EXPERIMENT with your images folder, and review the proposed IDs and channel "
    "order:\n"
    "    morphobricks-preprocessing describe EXPERIMENT{output}\n"
    "To publish a simple two-channel fluorescence experiment, use the following example, "
    "replacing my_experiment, the channels and the confirmation date with your own:\n"
    "    {example}\n"
    "If your acquisitions have different channel lists or orders, describe them in the notebook "
    "instead."
)
FIX = _FIX.format(output="", example=_EXAMPLE.format(output="")) + (
    " Add --output with your output folder to both commands when it is not the default one."
)
"""What the user does about it: either route publishes (owner, 4 December 2026): the notebook's
describe steps, or the command line's ``describe --publish`` (fast mode). Placeholders are
named in words, never as shell-unsafe text such as ``a|b`` (external review, 4 December 2026)."""


def fix_text(output_folder: str | os.PathLike) -> str:
    """Return :data:`FIX` naming the refused output folder in both commands (``--output``)."""
    output = f" --output {quote_word(Path(output_folder).as_posix())}"
    text = _FIX.format(output=output, example=_EXAMPLE.format(output=output))
    return text + by_hand_text(Path(output_folder).as_posix())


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
        fix_text(output_folder),
    )


def undescribed_issue(
    experiment_root: str | os.PathLike | None, output_folder: str | os.PathLike
) -> ValidationIssue:
    """Return why nothing can be read: ``experiment_not_found`` first, else no description."""
    missing = experiment_not_found_issues(experiment_root)
    return missing[0] if missing else description_required_issue(output_folder)


def undescribed_issues(
    experiment_root: str | os.PathLike | None,
    output_folder: str | os.PathLike,
    masks_folder: str | os.PathLike | Literal[False] | None = None,
) -> list[ValidationIssue]:
    """Return the refusal of a run without a published description; nothing is read.

    ``experiment_not_found`` or else ``A_DESCRIPTION_REQUIRED``, then
    ``output_inside_experiment`` and ``output_inside_masks`` when the folders given say so: only
    their paths (and device and inode) are compared, no image header and no recorded run is read.
    """
    issues = [undescribed_issue(experiment_root, output_folder)]
    if experiment_root is not None:
        issues.extend(check_output_folder(experiment_root, output_folder))
    if masks_folder:
        issues.extend(output_inside_masks_issues(output_folder, Path(masks_folder).resolve()))
    return issues
