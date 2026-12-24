"""File writing shared by the brick's modules (private).

Every file the brick writes is written atomically: to a temporary file in the same folder,
then moved over the target with :func:`os.replace`, so a reader never sees half a file
and an interrupted write leaves the earlier file as it was (contract §9). One function
does it, so the rule is not copied per output file.

The writer and the mode rule are the Spec's shared ones (``_brick_settings``): a temporary file
is given the mode the file is to have (:func:`give_output_mode`) before it replaces the target:
the mode of the file it replaces, or for a new file ``0666`` without the process's umask. On
Windows, where files have no such modes, nothing is changed.
"""

from __future__ import annotations

import errno
import hashlib
import os
import shutil
from pathlib import Path

from ._brick_settings import output_mode, write_atomic


def write_text_atomic(
    path: str | os.PathLike, text: str, *, parents: bool = False, sync: bool = False
) -> Path:
    """Write UTF-8 text to ``path`` atomically, with the line endings as given.

    The shared writer (:func:`morphobricks_preprocessing._brick_settings.write_atomic`, Spec
    ADR 0011, owner D3); this adds only ``parents``.

    Parameters
    ----------
    path
        The file to write; replaced only once the whole text is written.
    text
        The content. Line endings are written as they are (no translation).
    parents
        Create the missing parent folders first.
    sync
        Flush the temporary file to the disk (``os.fsync``) before it replaces ``path``.

    Returns
    -------
    Path
        The file written.
    """
    path = Path(path)
    if parents:
        path.parent.mkdir(parents=True, exist_ok=True)
    return write_atomic(path, text, sync=sync)


def new_name(path: Path) -> Path:
    """Return ``path``, refusing a name that exists, a dangling link too.

    Called in every exclusive create (``open(new_name(path), "x")``) in a folder others can
    write to: POSIX refuses the link itself there, but Windows follows a dangling link and
    creates its target, outside the folder.
    """
    if os.path.lexists(path):
        raise FileExistsError(errno.EEXIST, "File exists", str(path))
    return path


def new_file_mode() -> int:
    """Return the mode a plain ``open()`` gives a new file: ``0666`` without the umask."""
    return output_mode("/nonexistent-folder/new-file")  # no such file: the new-file rule


def give_output_mode(temporary: str | os.PathLike, target: str | os.PathLike) -> None:
    """Give a temporary file the mode it is to have once it replaces ``target``.

    The mode is the shared rule (:func:`morphobricks_preprocessing._brick_settings.output_mode`):
    that of the file it replaces, else ``0666`` without the umask. Nothing is changed on Windows.
    """
    if os.name == "posix":
        os.chmod(temporary, output_mode(target))


def free_space(path: str | os.PathLike) -> int | None:
    """Return the free space on the drive holding ``path`` (or its nearest existing parent).

    Parameters
    ----------
    path
        A file or folder, which may not exist yet.

    Returns
    -------
    int or None
        Free bytes; None when it cannot be determined.
    """
    path = Path(path).resolve()
    for candidate in (path, *path.parents):
        if candidate.exists():
            try:
                return shutil.disk_usage(candidate).free
            except OSError:
                return None
    return None


def file_sha256(path: str | os.PathLike) -> str:
    """SHA-256 of a file, read in blocks (moved from :mod:`.manifest`, which re-exports it)."""
    digest = hashlib.sha256()
    with open(path, "rb") as fh:
        for block in iter(lambda: fh.read(1 << 20), b""):
            digest.update(block)
    return digest.hexdigest()
