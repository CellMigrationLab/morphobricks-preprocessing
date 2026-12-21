"""Reading the files of consumer discovery safely (Spec ADR 0009, *Safe file reading*).

Every file discovery opens (an ``entry_points.txt``, ``METADATA``, ``RECORD``, a consumer
manifest, a snapshot member file, a bundle, a relevance read) is read by one procedure, so that
the bytes hashed are the bytes of the file that was validated:

1. **Bounded, non-blocking, regular.** The final open never blocks (``O_NONBLOCK``), the opened
   handle must be a regular file (``fstat``), and at most the bound is read: a larger file is
   "too large". A handle that is not a regular file is closed unread.
2. **Race-resistant containment** (:func:`read_below`). Where the platform has directory file
   descriptors and ``O_NOFOLLOW`` (Linux, macOS), the path below the resolved root is opened
   component by component, each folder with ``O_DIRECTORY | O_NOFOLLOW`` relative to its
   parent's descriptor and the file with ``O_NOFOLLOW``: a component replaced by a symbolic link
   after it was checked fails the open instead of being followed.
3. **Identity re-check elsewhere** (Windows). Each component is ``lstat``-ed (no link, the
   expected kind), the file is opened, ``fstat``-ed and read, then every component is
   ``lstat``-ed again: every device and file ID, and the handle's, must be equal before and
   after ("changed while read"). A file system with no stable file ID (``st_ino == 0``) cannot
   meet the rule ("containment cannot be established").

Nothing is retried and nothing waits. A refusal is :class:`UnsafeFile`; a file that cannot be
opened at all (missing) is the ordinary :class:`OSError`.
"""

from __future__ import annotations

import errno
import os
import stat
from collections.abc import Sequence
from pathlib import Path

_open = os.open
"""The reader's own open (a test hook replaces it to simulate a race, ADR 0009 P112)."""
_NOFOLLOW = getattr(os, "O_NOFOLLOW", 0)
_DIRECTORY = getattr(os, "O_DIRECTORY", 0)
_FILE_FLAGS = os.O_RDONLY | getattr(os, "O_NONBLOCK", 0) | getattr(os, "O_BINARY", 0)
DIR_FD = bool(_NOFOLLOW and _DIRECTORY and os.open in os.supports_dir_fd)
"""Whether :func:`read_below` opens component by component (else the identity re-check)."""
_LINK_ERRORS = frozenset({errno.ELOOP, getattr(errno, "EMLINK", errno.ELOOP)})


class UnsafeFile(OSError):
    """A file the safe reading refuses: a link, not a regular file, too large or changed."""


def safe_read(path: Path, bound: int) -> bytes:
    """Read a regular file whose last component is no link, without blocking, at most ``bound``.

    The rule of a bundled manifest (ADR 0009, *Bundled by a LabConstrictor app*).

    Raises
    ------
    UnsafeFile
        For a symbolic link, a file that is not regular, or one larger than ``bound``.
    OSError
        When it cannot be opened or read.
    """
    if path.is_symlink():
        raise UnsafeFile(f"{path} is a symbolic link")
    try:
        handle = _open(path, _FILE_FLAGS | _NOFOLLOW)
    except OSError as exc:
        raise _refused(exc, path) from exc
    return _read_handle(handle, path, bound)[0]


def read_followed(path: Path, bound: int, prefix: bool = False) -> bytes:
    """Read a file following links, without blocking, at most ``bound`` (a relevance read).

    ADR 0009, metadata reader step 2: a metadata file that is not read as a distribution's is
    read once, following a link only to read those bytes, by the same bounded rules.
    ``prefix``: return the first ``bound`` bytes of a larger file (a ``METADATA`` header block).
    """
    return _read_handle(_open(path, _FILE_FLAGS), path, bound, prefix)[0]


def read_below(root: Path, relative: str, bound: int, *, prefix: bool = False) -> bytes:
    """Read ``root/relative`` with no symbolic link below the resolved ``root``.

    Parameters
    ----------
    root
        The resolved root (links at or above it were followed once, when discovery started).
    relative
        A ``/``-separated path below the root.
    bound
        The most bytes read.
    prefix
        Return the first ``bound`` bytes of a larger file instead of refusing it (the header
        block of a ``METADATA``).

    Raises
    ------
    UnsafeFile
        For a symbolic link on the way, a file that is not regular, a file larger than the
        bound, a component changed while read, or containment that cannot be established.
    OSError
        When a component is missing or cannot be opened.
    """
    parts = relative.split("/")
    if DIR_FD:
        return _below_dir_fd(root, parts, bound, prefix)
    return _below_rechecked(root, parts, bound, prefix)


def _below_dir_fd(root: Path, parts: Sequence[str], bound: int, prefix: bool) -> bytes:
    """Open each component relative to its parent's descriptor, never following a link."""
    folder = _open(root, os.O_RDONLY | _DIRECTORY)
    current = root
    try:
        for part in parts[:-1]:
            current = current / part
            try:
                inner = _open(part, os.O_RDONLY | _DIRECTORY | _NOFOLLOW, dir_fd=folder)
            except OSError as exc:
                raise _refused(exc, current) from exc
            os.close(folder)
            folder = inner
        current = current / parts[-1]
        try:
            handle = _open(parts[-1], _FILE_FLAGS | _NOFOLLOW, dir_fd=folder)
        except OSError as exc:
            raise _refused(exc, current) from exc
    finally:
        os.close(folder)
    return _read_handle(handle, current, bound, prefix)[0]


def _below_rechecked(root: Path, parts: Sequence[str], bound: int, prefix: bool) -> bytes:
    """``lstat`` every component, read, ``lstat`` again: the identities must not change."""
    paths = [root.joinpath(*parts[: index + 1]) for index in range(len(parts))]
    before = [_identity(path, last=path is paths[-1]) for path in paths]
    data, opened = _read_handle(_open(paths[-1], _FILE_FLAGS), paths[-1], bound, prefix)
    after = [_identity(path, last=path is paths[-1]) for path in paths]
    if before != after or (opened.st_dev, opened.st_ino) != before[-1]:
        raise UnsafeFile(f"{paths[-1]} changed while read")
    return data


def _identity(path: Path, *, last: bool) -> tuple[int, int]:
    """Return a component's device and file ID; refuse a link, a wrong kind or no stable ID."""
    found = os.lstat(path)
    if stat.S_ISLNK(found.st_mode):
        raise UnsafeFile(f"{path} is a symbolic link")
    if not last and not stat.S_ISDIR(found.st_mode):
        raise UnsafeFile(f"{path} is not a folder")
    if last and not stat.S_ISREG(found.st_mode):  # Windows opens no folder to say so
        raise UnsafeFile(f"{path} is not a regular file")
    if found.st_ino == 0:
        raise UnsafeFile(f"{path}: containment cannot be established (no stable file ID)")
    return found.st_dev, found.st_ino


def _refused(exc: OSError, path: Path) -> OSError:
    """Return the refusal an open's error means: a link is unsafe, the rest stays an error."""
    if exc.errno in _LINK_ERRORS or exc.errno == errno.ENOTDIR:
        # O_DIRECTORY | O_NOFOLLOW on a link fails with ENOTDIR on Linux, ELOOP elsewhere
        kind = "a symbolic link" if os.path.islink(path) else "not a folder"
        return UnsafeFile(f"{path} is {kind}")
    exc.filename = str(path)  # the whole path, not the component opened
    return exc


def _read_handle(
    handle: int, path: Path, bound: int, prefix: bool = False
) -> tuple[bytes, os.stat_result]:
    """Read at most ``bound`` bytes of an open handle that must be a regular file; close it."""
    try:
        opened = os.fstat(handle)
        if not stat.S_ISREG(opened.st_mode):
            raise UnsafeFile(f"{path} is not a regular file")
        with os.fdopen(handle, "rb", closefd=False) as stream:
            data = stream.read(bound + 1)
    finally:
        os.close(handle)
    if len(data) > bound:
        if not prefix:
            raise UnsafeFile(f"{path} is too large (more than {bound} bytes)")
        data = data[:bound]
    return data, opened


__all__ = ["DIR_FD", "UnsafeFile", "read_below", "read_followed", "safe_read"]
