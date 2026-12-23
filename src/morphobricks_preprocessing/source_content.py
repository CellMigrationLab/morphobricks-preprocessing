"""Strict reuse: a source's content SHA-256 (``verify_content``; owner, 3 November 2026).

By default a source is identified by its fingerprint (:mod:`.inventory`): metadata only,
which does not see a file rewritten with the same size whose modification time is then
set back. A run with ``verify_content`` (CLI ``--verify-content``) also records each
source's content SHA-256 in its manifest entry, and reuses an image's staged or earlier
rows only when that SHA-256 is the one recorded with them:

- a TIFF file: the SHA-256 of its bytes;
- an OME-Zarr folder: the SHA-256 of one line per file (its path relative to the folder,
  with ``/``, and its own SHA-256), in path order, over the files its fingerprint covers
  (:func:`.inventory.store_files`: the ``labels`` group left out, contained links followed).

It reads every analysed image whole twice more per run: when its entry is made, and right
before the run publishes, when its SHA-256 must not have changed.
"""

from __future__ import annotations

import hashlib
import logging
import os
from collections.abc import Callable, Iterable, Mapping
from dataclasses import replace
from pathlib import Path

from .content_memo import ContentMemo
from .inventory import store_files
from .manifest import FileEntry, file_sha256

logger = logging.getLogger(__name__)


def source_content_sha256(path: str | os.PathLike) -> str:
    """Return the content SHA-256 of a TIFF file or an OME-Zarr folder.

    Parameters
    ----------
    path
        The image.

    Returns
    -------
    str
        64 hexadecimal digits.

    Raises
    ------
    OSError
        If the image or a file of it cannot be read (``FileNotFoundError`` when gone), or
        its links reach one folder twice.
    """
    path = Path(path)
    if not path.is_dir():
        return file_sha256(path)
    digest = hashlib.sha256()
    for name, _ in store_files(path)[1]:
        digest.update(os.fsencode(name) + f"\0{file_sha256(path / name)}\n".encode())
    return digest.hexdigest()


def current_content(path: Path, memo: ContentMemo | None = None) -> str | None:
    """Return an image's content SHA-256 now, or None when it cannot be read.

    With ``memo`` (one press of the notebook, :mod:`.content_memo`), a SHA-256 the press
    already took is reused while the file's identity is unchanged.
    """
    try:
        if memo is not None:
            return memo.sha256(path, source_content_sha256)
        return source_content_sha256(path)
    except OSError:
        logger.warning("Cannot hash the content of %s", path, exc_info=True)
        return None


def with_content(
    entries: Mapping[str, FileEntry],
    root: Path,
    progress: Callable[[int, int, str], None] | None = None,
    memo: ContentMemo | None = None,
) -> tuple[dict[str, FileEntry], list[str]]:
    """Record each image's content SHA-256 in its entry.

    Parameters
    ----------
    entries
        The run's entries, ``{relative path: FileEntry}``.
    root
        The experiment folder.
    progress
        Called as ``progress(done, total, relative_path)`` before each image is hashed, and
        as ``progress(total, total, "")`` at the end: each image is read whole, which takes
        seconds for a large image on slow storage. It changes nothing about the result.
    memo
        The SHA-256s one press already took (:mod:`.content_memo`), reused only while a
        file's identity is unchanged; None: every image is read whole.

    Returns
    -------
    tuple
        ``(entries with content_sha256, images that could not be read)``; an image that
        cannot be read keeps None, and is never reused.
    """
    found, unreadable = {}, []
    total = len(entries)
    for done, (rel, entry) in enumerate(entries.items()):
        if progress is not None:
            progress(done, total, rel)
        sha = current_content(root / rel) if memo is None else current_content(root / rel, memo)
        if sha is None:
            unreadable.append(rel)
        found[rel] = replace(entry, content_sha256=sha)
    if progress is not None:
        progress(total, total, "")
    return found, unreadable


def content_changed(
    entries: Iterable[FileEntry], root: Path, memo: ContentMemo | None = None
) -> list[str]:
    """Return the images whose content SHA-256 now is not the one recorded (gone ones too).

    Parameters
    ----------
    entries
        The entries of a ``verify_content`` run.
    root
        The experiment folder.
    memo
        As :func:`with_content`; the check before a run publishes never passes one.

    Returns
    -------
    list of str
        The changed, unreadable or unrecorded images, sorted.
    """
    return sorted(
        entry.relative_path
        for entry in entries
        if entry.content_sha256 is None
        or (
            current_content(root / entry.relative_path)
            if memo is None
            else current_content(root / entry.relative_path, memo)
        )
        != entry.content_sha256
    )


def stale_reasons(
    entries: Iterable[FileEntry], root: Path, memo: ContentMemo | None = None
) -> dict[str, str]:
    """Tell, for images whose fingerprint differs, a touched one from one whose content changed.

    Only the images given are hashed (owner, 1 December 2026): :meth:`.run_inputs.RunInputs.open`
    passes the ones whose fingerprint is not the recorded one, never the whole run.

    Parameters
    ----------
    entries
        The entries of the mismatched images.
    root
        The experiment folder.
    memo
        As :func:`with_content`.

    Returns
    -------
    dict
        ``{relative path: reason}`` (:data:`.run_folder_errors.STALE_REASONS`): ``touched`` when
        the content SHA-256 now is the recorded one, ``content`` when it differs, and
        ``fingerprint`` when the entry records none or the image is gone or cannot be read
        (whether its content changed is not known).
    """
    return {
        entry.relative_path: changed_reason(entry.content_sha256, root / entry.relative_path, memo)
        for entry in entries
    }


def changed_reason(recorded: str | None, path: Path | None, memo: ContentMemo | None = None) -> str:
    """Return why a file whose fingerprint differs is stale (:func:`stale_reasons`'s words).

    ``recorded`` is its content SHA-256 in the run, None when there is none; ``path`` where it
    is now, None when it is not to be read.
    """
    if recorded is None or path is None or not path.exists():
        return "fingerprint"
    now = current_content(path) if memo is None else current_content(path, memo)
    if now is None:
        return "fingerprint"
    return "touched" if now == recorded else "content"
