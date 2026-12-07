"""What a folder check or scan is of, and which of its failures are expected (bc B5).

Moved out of :mod:`.notebook_folder` (v0.9.1) to keep it under the 600-line rule.
"""

from __future__ import annotations

import html
from pathlib import Path

from . import notebook_style as ui


def expected_check_failure(exc: BaseException) -> bool:
    """Return True for a failure the folder check reports and survives (issue #101).

    A storage error (``OSError``: a Google Drive that stopped answering, a folder gone) or
    one of this package's coded refusals (an ``Exception`` with a ``code``); anything else is
    a programming error or an interrupt, raised after the earlier check is cleared.
    ``SystemExit("message")`` has a str ``code`` too, but it is not an ``Exception``: it
    propagates.
    """
    return isinstance(exc, OSError) or (
        isinstance(exc, Exception) and isinstance(getattr(exc, "code", None), str)
    )


class FoldersEditedError(Exception):
    """The folder boxes were edited while a check read them (review bc B5): not used."""

    code = "folders_edited_during_check"


def check_inputs(app: object) -> tuple:
    """Return the folders and exclusions as typed now: what a scan or a folder check is of.

    Captured before the folders are read and compared after: a result of other folders (the
    boxes edited meanwhile) is not used (review bc B5).
    """
    return (
        ui.clean_path(app.folder.value),
        app._output_folder(),
        ui.clean_path(app.masks_folder.value),
        tuple(app._excluded()),
    )


def has_default_output(folder: str) -> bool:
    r"""Return False for a drive or root folder: it has no :func:`.default_output_folder`.

    A folder such as ``C:\`` or ``/`` has no name and no parent to put a sibling in, so the
    user has to choose an output folder. A folder box passes through such a path while a
    longer one is typed (``C:\`` on the way to ``C:\data``; Windows CI).
    """
    return bool(Path(folder).resolve().name)


def root_folder_hint(folder: str) -> str:
    """Return the output folder's hint for a drive or root ``folder`` and no output folder."""
    return (
        f"<div class='mb-help'><b>{html.escape(folder)}</b> is a drive or a root folder: there "
        "is no folder next to it for the results. Choose an output folder.</div>"
    )


def file_in_the_way(target: Path) -> Path | None:
    """Return the file the output folder ``target`` is, or is under; None if it can be a folder.

    A path such as ``somefile/out`` can never be created, so the notebook says so instead of
    failing with ``NotADirectoryError`` when it looks there.
    """
    target = target.absolute()
    for path in (target, *target.parents):
        if path.exists():
            return None if path.is_dir() else path
    return None


__all__ = [
    "FoldersEditedError",
    "check_inputs",
    "expected_check_failure",
    "file_in_the_way",
    "has_default_output",
    "root_folder_hint",
]
