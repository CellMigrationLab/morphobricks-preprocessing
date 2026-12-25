"""The images that changed while a run checked or read them: found, and refused (issue #90).

Moved from :mod:`.resume`; the masks' own are :mod:`..mask_binding`'s.
"""

from __future__ import annotations

from collections.abc import Mapping
from pathlib import Path

from ..fingerprint import Fingerprint, current_fingerprint
from ..manifest import FileEntry
from ..validation import ValidationIssue, error, plural

SOURCE_CHANGED = "source_changed_during_run"


def changed_since(entries: Mapping[str, FileEntry | Mapping], root: Path) -> list[str]:
    """Return the images whose fingerprint now is not their entry's (gone ones included).

    Parameters
    ----------
    entries
        The run's manifest entries, as fingerprinted when the run checked the images, and those
        of the damaged images it leaves out (:mod:`.._damaged_images`).
    root
        The experiment folder.

    Returns
    -------
    list of str
        The changed or missing images, sorted.
    """
    return sorted(
        rel
        for rel, entry in entries.items()
        if current_fingerprint(root / rel) != Fingerprint.recorded(entry)
    )


CHANGE_TEXTS = {
    "fingerprint": "their size, time or files are no longer those the run started with",
    "fingerprint or content": (
        "their size, time, files or content (SHA-256) are no longer those the run started with"
    ),
    "content": (
        "their content (SHA-256) is no longer the one the run checked, even if their size "
        "and time are"
    ),
}
"""What changed, by what the run compared (:func:`changed_issue`)."""


def changed_issue(paths: list[str], compared: str = "fingerprint") -> ValidationIssue:
    """Return the error naming the images that changed while the run checked or read them.

    Parameters
    ----------
    paths
        The images, sorted.
    compared
        What was compared, a key of :data:`CHANGE_TEXTS`: ``"fingerprint"`` (size, time,
        files), ``"fingerprint or content"`` (an image read in a ``verify_content`` run, whose
        content the check before the commit compares) or ``"content"`` (that last check).

    Returns
    -------
    ValidationIssue
        ``source_changed_during_run``.
    """
    return error(
        SOURCE_CHANGED,
        f"{plural(len(paths), 'image')} changed or went missing while the run was checking "
        f"or reading them ({CHANGE_TEXTS[compared]}), so their rows would not describe "
        "them. Nothing was published.",
        paths,
        "Wait until nothing is writing to these images (an acquisition or a copy still "
        "running), then run again: the images already read resume from their staged rows.",
    )
