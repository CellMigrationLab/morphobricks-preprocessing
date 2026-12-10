"""A masks folder for ``tissue-mask`` when the run has none (owner, 4 December 2026).

The H&E tissue mask is written into the run's masks folder only (Spec ADR 0005 BM15). A run
of scanner images often has no masks: before v0.10.1 the command then stopped with "Run
preprocessing with a masks folder first". Now it creates one, an empty folder beside the
experiment (``<experiment>_masks``) or the one ``--masks`` names, and records it the way
``run --masks FOLDER`` records a masks folder: by running preprocessing again on the output
folder with that masks folder and every other setting as the earlier run recorded
(:func:`.run.pipeline.run_experiment`; unchanged images are not read again). A folder that
already exists is never adopted silently: it must be empty, as a new one is.

Nothing is created when the run is refused: a folder this module created is removed again.
"""

from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path

from .report import format_issues
from .run import run_experiment
from .run_inputs import RunInputs
from .shell_words import by_hand_text, quote_word
from .validation import has_errors

MASKS_SUFFIX = "_masks"
"""The name of the default masks folder: the experiment folder's name and this suffix."""


class MasksFolderRefused(ValueError):
    """Raised when no masks folder can be created and recorded; nothing was left behind."""


@dataclass(frozen=True)
class CreatedFolder:
    """A masks folder created and recorded for the run; ``run`` is the run opened again."""

    folder: Path
    run: RunInputs


def default_masks_folder(experiment_root: Path) -> Path:
    """Return the masks folder created by default: ``<experiment>_masks`` beside it."""
    return experiment_root.parent / f"{experiment_root.name}{MASKS_SUFFIX}"


def create_masks_folder(run: RunInputs, folder: str | os.PathLike | None) -> CreatedFolder:
    """Create an empty masks folder and record it for the run; return it and the run again.

    Parameters
    ----------
    run
        The opened run, which records no masks folder.
    folder
        Where to create it, or None for :func:`default_masks_folder`.

    Raises
    ------
    MasksFolderRefused
        When the folder exists and is not empty, cannot be created, or the run with it is
        refused (its issues in the message). A folder created here is removed again.
    """
    target = Path(folder).resolve() if folder else default_masks_folder(run.experiment_root)
    created = not target.exists()
    if not created and (not target.is_dir() or any(target.iterdir())):
        output, masks = quote_word(str(run.output_folder)), quote_word(str(target))
        raise MasksFolderRefused(
            f"{target} already exists and is not an empty folder. Choose another empty folder "
            "with --masks. If this is your experiment's existing masks folder, register it "
            f"using morphobricks-preprocessing run --output {output} --masks {masks} before "
            "retrying." + by_hand_text(str(run.output_folder), str(target))
        )
    try:
        target.mkdir(parents=True, exist_ok=True)
    except OSError as exc:
        raise MasksFolderRefused(
            f"The masks folder {target} cannot be created ({exc.strerror or exc})."
        ) from exc
    result = run_experiment(output_folder=run.output_folder, masks_folder=target)
    if has_errors(result.issues):
        if created:
            target.rmdir()
        errors = [issue for issue in result.issues if issue.is_error]
        raise MasksFolderRefused(
            f"The run with the masks folder {target} was refused, so no masks folder was "
            f"recorded:\n{format_issues(errors)}"
        )
    return CreatedFolder(target, RunInputs.open(run.output_folder))


__all__ = [
    "MASKS_SUFFIX",
    "CreatedFolder",
    "MasksFolderRefused",
    "create_masks_folder",
    "default_masks_folder",
]
