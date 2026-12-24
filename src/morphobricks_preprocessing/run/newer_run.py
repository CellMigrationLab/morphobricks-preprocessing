"""Refuse an output folder whose run was made by a newer preprocessing (Spec ADR 0007 A14).

Owner decisions of 16 and 17 December 2026 (Spec ADR 0007 A14, Q-A14, accepted 17 December):
``run``, its plan and the mask step refuse an output folder that holds a run made by a newer
preprocessing, before anything is read or written, so that an older preprocessing never replaces
a newer run. A run of the same version is taken as before. One of an older version that is no
longer read is replaced, with a warning (:func:`older_run_issues`).

A run is **newer** when its ``manifest_version`` is a whole number, written as text, above the
one this package writes (:func:`.manifest_versions.is_later`), as A14 defines it. The
preprocessing release the run records (``versions``) is not compared to refuse a run: a later
release with the same ``manifest_version`` is not newer (owner, 17 December 2026). A
``manifest_version`` that
is not a whole number is not newer either, and a manifest that cannot be read at all: both are
left to the readers, as before.

The refusal is ``RUN_FOLDER_VERSION`` with A14's message for a newer run
(:func:`.run_folder_errors.run_folder_version_newer`).
"""

from __future__ import annotations

import json
import os
from pathlib import Path

from ..discovery import default_output_folder
from ..manifest import MANIFEST_FILENAME
from ..manifest_versions import MANIFEST_VERSION, READ_VERSIONS, READ_VERSIONS_TEXT, is_later
from ..required_description import is_published
from ..run_folder_errors import GIVE_AGAIN, VERSION, run_folder_version_newer
from ..validation import ValidationIssue, error, warning

NEWER_RUN = VERSION
"""The code of an output folder whose run was made by a newer preprocessing:
``RUN_FOLDER_VERSION`` (Spec ADR 0007 A14)."""


def recorded_manifest_version(output: Path) -> object:
    """Return the ``manifest_version`` the run in ``output`` records, or None.

    Only this key is read, so a manifest of a later version is still understood. None when
    there is no manifest file, or it is not a JSON object (the readers refuse it).
    """
    path = Path(output) / MANIFEST_FILENAME
    if not path.is_file():
        return None
    try:
        data = json.loads(path.read_bytes().decode("utf-8"))
    except (OSError, UnicodeDecodeError, json.JSONDecodeError):
        return None
    return data.get("manifest_version") if isinstance(data, dict) else None


def newer_run_issues(output: Path, installed: str | None = None) -> list[ValidationIssue]:
    """Refuse an output folder holding a run made by a newer preprocessing (Spec A14, Q-A14).

    Parameters
    ----------
    output
        The output folder.
    installed
        This preprocessing's release, as the message names it; the installed package's by
        default.

    Returns
    -------
    list of ValidationIssue
        ``[RUN_FOLDER_VERSION]`` with A14's newer-run message, or empty (no run, or not a
        newer one).
    """
    found = recorded_manifest_version(output)
    if not is_later(found, MANIFEST_VERSION):
        return []
    manifest = Path(output) / MANIFEST_FILENAME
    refusal = run_folder_version_newer(
        manifest, "run manifest", found, READ_VERSIONS_TEXT, installed
    )
    return [error(refusal.code, str(refusal), [manifest.as_posix()])]


class NewerRunRefused(ValueError):
    """``RUN_FOLDER_VERSION``: the output folder holds a run made by a newer preprocessing.

    Raised by :func:`.lock.output_lock` once the lock is held, before anything in the folder
    is read or written (ChatGPT ip-B1): a step prepared before a newer run was published, or a
    newer run published between a caller's own check and the lock, never writes over it. The
    ``str()`` is the issue's message, A14's, the same as :func:`newer_run_issues` gives.

    Attributes
    ----------
    issue
        The refusal, as :func:`newer_run_issues` returns it.
    """

    def __init__(self, issue: ValidationIssue) -> None:
        super().__init__(issue.message)
        self.issue = issue


def older_run_issues(output: Path) -> list[ValidationIssue]:
    """Warn that the run in ``output`` is of a version no longer read: nothing is taken from it."""
    found = recorded_manifest_version(output)
    if found is None or found in READ_VERSIONS or is_later(found, MANIFEST_VERSION):
        return []
    manifest = Path(output) / MANIFEST_FILENAME
    shown = found if isinstance(found, str) else repr(found)
    return [
        warning(
            VERSION,
            f"{VERSION}: {manifest} was written by another preprocessing (run manifest version "
            f"{shown}; this one reads {READ_VERSIONS_TEXT}). The axes, excluded images, masks "
            "folder and settings of that run are not taken over: an image it left out is analysed "
            "unless you exclude it again.",
            [manifest.as_posix()],
            GIVE_AGAIN.strip(),
        )
    ]


def refuse_newer_run(output: Path) -> None:
    """Raise :class:`NewerRunRefused` when ``output`` holds a run made by a newer preprocessing.

    Called under the output folder's lock (:func:`.lock.output_lock`), so the run checked is
    the one the caller then writes into (Spec A14, ChatGPT ip-B1).
    """
    if newer := newer_run_issues(output):
        raise NewerRunRefused(newer[0])


def newer_output_issues(
    experiment: str | os.PathLike | None, output_folder: str | os.PathLike | None
) -> list[ValidationIssue]:
    """Refuse a newer run in the folder a run or its plan will write to, before it is read.

    The output folder given, else the default one next to ``experiment``. Called before the
    experiment folder or the masks folder the run recorded are read from its manifest (review
    of #747). A folder without a published description is left to that refusal, which comes
    first; with neither folder given there is nothing to check.
    """
    if output_folder is None and experiment is None:
        return []
    output = Path(output_folder or default_output_folder(Path(experiment).resolve())).resolve()
    return newer_run_issues(output) if is_published(output) else []
