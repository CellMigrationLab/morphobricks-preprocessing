"""Where an entry output goes and how it is published (Spec ADR 0007 RE9, "Publication").

An output is ``<parent>/<run folder name>__<brick_id>`` by default (:func:`default_output`),
never a file nor inside the run, experiment or masks folder or another entry output
(:func:`check_output_place`, ``ENTRY_OUTPUT_PLACE``). It is computed into a staging folder in its
parent (:func:`staging_folder`), its record written last, then moved onto its path in one rename
that fails when the path exists (:func:`publish`): of concurrent runs for one output exactly one
publishes; never an overwrite.
"""

from __future__ import annotations

import ctypes
import os
import shutil
import sys
import tempfile
from pathlib import Path

from .entry_errors import entry_output_place

ENTRY_FILENAME = "morphobricks_entry.json"
"""The record of an entry output, written last: its presence marks a complete output."""


def default_output(run_folder: str | os.PathLike, brick_id: str) -> Path:
    """Return an entry's default output: ``<parent>/<run folder name>__<brick_id>`` (RE9)."""
    run = Path(run_folder).resolve()
    return run.parent / f"{run.name}__{brick_id}"


def _inside(path: Path, folder: Path | None) -> bool:
    """Return True when ``path`` is ``folder`` or inside it."""
    return folder is not None and (path == folder or folder in path.parents)


def check_output_place(
    output: str | os.PathLike,
    run_folder: str | os.PathLike,
    experiment_root: str | os.PathLike | None = None,
    masks_root: str | os.PathLike | None = None,
) -> Path:
    """Return the output folder resolved, or refuse its place (``ENTRY_OUTPUT_PLACE``).

    An output is never a file, nor inside the run, experiment or masks folder, nor inside
    another entry output (a folder holding ``morphobricks_entry.json``).
    """
    path = Path(output).resolve()
    if path.is_file():
        raise entry_output_place(path, "a file", path)
    places = (
        ("the run folder", run_folder),
        ("the experiment folder", experiment_root),
        ("the masks folder", masks_root),
    )
    for what, folder in places:
        where = None if folder is None else Path(folder).resolve()
        if _inside(path, where):
            raise entry_output_place(path, what, where)
    for parent in path.parents:
        if (parent / ENTRY_FILENAME).is_file():
            raise entry_output_place(path, "another entry output", parent)
    return path


def staging_folder(output: str | os.PathLike) -> Path:
    """Create and return a new staging folder next to ``output`` (in its parent)."""
    path = Path(output)
    path.parent.mkdir(parents=True, exist_ok=True)
    return Path(tempfile.mkdtemp(prefix=f".{path.name}.staging-", dir=path.parent))


_RENAME_NOREPLACE = 1


def _rename_noreplace(source: Path, target: Path) -> bool | None:
    """Rename ``source`` onto ``target`` unless it exists; None when the platform cannot."""
    if not sys.platform.startswith("linux"):
        return None
    try:
        libc = ctypes.CDLL(None, use_errno=True)
        renameat2 = libc.renameat2
    except (OSError, AttributeError):
        return None
    at_fdcwd = -100
    result = renameat2(
        at_fdcwd, os.fsencode(source), at_fdcwd, os.fsencode(target), _RENAME_NOREPLACE
    )
    if result == 0:
        return True
    error = ctypes.get_errno()
    if error == 17:  # EEXIST: another run published first
        return False
    if error in (22, 38, 95):  # EINVAL, ENOSYS, EOPNOTSUPP: not on this file system
        return None
    raise OSError(error, os.strerror(error), str(target))


def publish(staging: str | os.PathLike, output: str | os.PathLike) -> bool:
    """Move a complete staging folder onto ``output``, exclusively; never overwrite.

    One rename that fails when the path exists (``renameat2`` with ``RENAME_NOREPLACE`` on
    Linux); elsewhere an exclusive ``mkdir`` of the output as a lock, then each file moved in,
    the record last. Returns True when this call published, False when another run published
    first; the staging folder is then removed, and the caller decides again as at step 6
    (:func:`reuse_or_refuse`).
    """
    source, target = Path(staging), Path(output)
    if not (source / ENTRY_FILENAME).is_file():
        raise ValueError(f"{source} holds no {ENTRY_FILENAME}: write the record last, then publish")
    renamed = _rename_noreplace(source, target)
    if renamed is None:
        try:
            target.mkdir()
        except FileExistsError:
            renamed = False
        else:
            for item in sorted(source.iterdir(), key=lambda p: p.name == ENTRY_FILENAME):
                shutil.move(str(item), str(target / item.name))
            source.rmdir()
            return True
    if not renamed:
        shutil.rmtree(source)
    return bool(renamed)
