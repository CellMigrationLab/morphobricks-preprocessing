"""Add one image's pictures to an inspection folder that already exists (Spec ADR 0015 I1).

A brick's entry writes its whole ``inspection/`` at once, in a staging folder
(:class:`.inspection_output.InspectionWriter`). A producer that publishes image by image
(``tissue-mask``) writes each image's pictures with the same writer into a staged folder of their
own, checked (IC1), and :func:`put_image` moves them into the one ``inspection/`` of its output.
No picture is rendered here, and an entry of ``inspection.json`` is moved as the writer made it:
the folder is the one the writer would give for all its images at once, byte for byte, whatever
the order they were added in.

**What is in the folder is what its ``inspection.json`` names.** :func:`read_folder` refuses
(:class:`.inspection_output.InspectionError`) any other file or folder, a missing picture, a link
and another brick's record, so nothing is added to a folder that is not the brick's own.
System files (``.DS_Store``, ``Thumbs.db``: a user browses these pictures) are ignored, and so is
a folder nothing else is left in.

**Order, and a stopped process.** The first image's staged folder becomes ``inspection/`` by one
rename. For the next ones, ``inspection.json`` first names the new pictures, then their folder is
renamed into place. Between the two, the record names an image that has none of its pictures:
such an image is **pending** (as a pending line of ``mask_lineage.jsonl``). It is ignored, and
:func:`drop_pending` removes its entries. One process at a time writes a folder, as for
``mask_lineage.jsonl``.
"""

from __future__ import annotations

import json
import logging
import os
import shutil
from collections.abc import Mapping
from dataclasses import dataclass
from pathlib import Path

from ._io import write_text_atomic
from .content_memo import Identity, file_identity
from .entry_record import canonical_json
from .image_names import is_system_name
from .inspection_inventory import FILE, MODES, NONE
from .inspection_output import (
    INSPECTION_VERSION,
    ImageKey,
    InspectionError,
    folder_entries,
    parent_folders,
)

logger = logging.getLogger(__name__)
_REPLACED = ".replaced"
"""Where the pictures an image had are moved, in the staged folder, until it is removed (no image
key starts with a dot)."""


@dataclass(frozen=True)
class HeldFolder:
    """An inspection folder that is exactly what its ``inspection.json`` names.

    ``images`` maps the folder of each image key whose pictures are there to their paths;
    ``pending`` holds the keys named with none of their pictures there. ``seen`` is the identity
    of the ``inspection.json`` this was read from or written to (:meth:`unchanged`).
    """

    record: Mapping[str, object]
    images: Mapping[str, frozenset[str]]
    pending: Mapping[str, frozenset[str]]
    seen: Identity | None = None

    def unchanged(self, folder: Path) -> bool:
        """Return False when another program wrote or removed the ``inspection.json`` since."""
        return self.seen is not None and file_identity(folder / FILE) == self.seen


def _record(folder: Path, brick: str) -> dict:
    """Return the folder's ``inspection.json``, refusing one ``brick`` did not write."""
    try:
        record = json.loads((folder / FILE).read_text(encoding="utf-8"))
    except (OSError, ValueError) as exc:
        raise InspectionError(f"its {FILE} cannot be read: {exc}") from exc
    if not isinstance(record, dict) or record.get("brick") != brick:
        raise InspectionError(f"its {FILE} is not {brick}'s")
    version, mode = record.get("inspection_version"), record.get("inspection")
    if version != INSPECTION_VERSION or mode not in MODES or mode == NONE:
        raise InspectionError(f"its {FILE} has version {version!r} and inspection {mode!r}")
    return record


def _by_image(record: Mapping[str, object]) -> dict[str, set[str]]:
    """Return the paths ``inspection.json`` names, by the folder of their image key.

    Every entry must say what it shows (``item``, and ``source`` as the writer records it), so
    that a caller can rely on both.
    """
    named: dict[str, set[str]] = {}
    paths: dict[str, str] = {}  # each image key checked once, not once per picture
    try:
        for name, entry in record["files"].items():
            text = repr(entry["image_key"])
            if text not in paths:
                paths[text] = ImageKey(**entry["image_key"]).path
            key = paths[text]
            if not name.startswith(f"{key}/") or {"", ".", ".."} & set(name.split("/")):
                raise InspectionError(f"its {FILE} names {name} for the image {key}")
            if not isinstance(entry.get("source"), dict) or not isinstance(entry.get("item"), str):
                raise InspectionError(f"its {FILE} does not say what {name} shows (source, item)")
            named.setdefault(key, set()).add(name)
    except (AttributeError, KeyError, TypeError) as exc:
        raise InspectionError(f"its {FILE} is not complete ({exc!r})") from exc
    return named


def _users(names: set[str]) -> set[str]:
    """Return the paths that are not system files nor in a system folder."""
    return {name for name in names if not any(map(is_system_name, name.split("/")))}


def read_folder(folder: Path, brick: str) -> HeldFolder | None:
    """Return what an inspection folder holds, None when there is none. Nothing is written.

    Raises
    ------
    InspectionError
        When the folder is not exactly what ``brick``'s ``inspection.json`` in it names.
    """
    if not os.path.lexists(folder):
        return None
    if not folder.is_symlink() and not folder.is_dir():
        raise InspectionError("it is not a folder")
    files, folders = folder_entries(folder)
    system = (files | folders) - _users(files | folders)
    files, folders = _users(files), _users(folders) - parent_folders(system)
    seen = file_identity(folder / FILE)  # before the read: a later change is then seen
    record = _record(folder, brick)
    named = _by_image(record)
    pending = {key for key, names in named.items() if not names & files}
    wanted = {FILE}.union(*(names for key, names in named.items() if key not in pending))
    known = parent_folders(set().union(*named.values()))
    extra, missing = sorted((files - wanted) | (folders - known)), sorted(wanted - files)
    if extra or missing:
        raise InspectionError(
            f"its {FILE} does not name {extra[:5]}" if extra else f"{missing[:5]} are missing"
        )
    return HeldFolder(
        record,
        {key: frozenset(names) for key, names in named.items() if key not in pending},
        {key: frozenset(named[key]) for key in pending},
        seen,
    )


def _write_record(folder: Path, record: Mapping[str, object], files: Mapping) -> Identity | None:
    """Replace ``inspection.json`` in one step by ``record`` with ``files`` (the writer's form).

    Returns the identity of the file written.
    """
    text = canonical_json({**record, "files": dict(sorted(files.items()))}) + "\n"
    write_text_atomic(folder / FILE, text, sync=True)
    return file_identity(folder / FILE)


def _gone(folder: Path) -> bool:
    """Remove a pending image's folder if it is empty (never forced).

    Returns True when it is not there now, or only system files keep it (:func:`read_folder`
    ignores it then).
    """
    try:
        folder.rmdir()
    except OSError:
        return not os.path.lexists(folder) or any(is_system_name(p.name) for p in folder.rglob("*"))
    return True


def drop_pending(folder: Path, brick: str) -> HeldFolder | None:
    """Remove what a stopped :func:`put_image` left, and return what the folder holds.

    The entries of the pending images and their empty folders are removed; no other file is (a
    temporary file named as ``inspection.json``'s may be a user's, and stays). A folder only
    system files are left in stays, without its entries; one that cannot be removed stays with
    them, so that the folder is still the brick's.

    Raises
    ------
    InspectionError
        As :func:`read_folder`; nothing is removed then.
    """
    held = read_folder(folder, brick)
    if held is None:
        return None
    # No ``.inspection.json.*.tmp`` file is removed (IO2): write_text_atomic removes the one it
    # makes when it fails, and a file of that name it did not make (a stopped process's, or a
    # user's) is not known to be ours. Such dot-files are system names, ignored when read.
    if not held.pending:
        return held
    kept_folders = parent_folders(set().union(*held.images.values()))
    dropped: set[str] = set()
    for names in held.pending.values():
        own = sorted(parent_folders(set(names)) - kept_folders, key=len, reverse=True)
        if all([_gone(folder / name) for name in own]):  # each is tried, deepest first
            dropped |= names
    files = {name: entry for name, entry in held.record["files"].items() if name not in dropped}
    if dropped:
        _write_record(folder, held.record, files)
    return read_folder(folder, brick)


def check_room(
    held: HeldFolder | None, folder: Path, key: ImageKey, mode: str, names: frozenset[str]
) -> None:
    """Refuse an image whose pictures ``names`` cannot go into the folder (:func:`put_image`).

    Raises
    ------
    InspectionError
        When the folder was written with another ``inspection`` than ``mode`` (its one
        ``inspection.json`` names one value), or holds anything but ``names`` for this image.
    """
    if held is None:
        return
    if held.images and held.record["inspection"] != mode:
        raise InspectionError(
            f'it was written with inspection = "{held.record["inspection"]}", not "{mode}"'
        )
    target = folder / key.path
    if key.path not in held.images:
        if os.path.lexists(target) and key.path not in held.pending:
            raise InspectionError(f"its {FILE} does not name {key.path}")
        if target.is_dir() and any(target.iterdir()):
            raise InspectionError(f"{key.path} is not empty")
        return
    found = {path for path in target.rglob("*") if is_system_name(path.name) or path.is_file()}
    if not held.images[key.path] == names == {p.relative_to(folder).as_posix() for p in found}:
        raise InspectionError(f"{key.path} does not hold exactly the pictures of this image")


def put_image(
    staged: Path, folder: Path, brick: str, key: ImageKey, held: HeldFolder | None = None
) -> HeldFolder:
    """Move one image's staged inspection folder into ``folder``, and remove the staged one.

    ``staged`` is a whole inspection folder of the image ``key`` alone, written and checked by
    :class:`.inspection_output.InspectionWriter` on the same file system as ``folder``. Pictures
    the folder names for this image are replaced, when they are exactly the same files: the
    caller decides that (:func:`check_room`, before it computes anything).

    ``held`` is what the folder holds, for a caller that adds many images in one call and read
    it before the first (None: it is read now); the caller reads it again when it is no longer
    :meth:`HeldFolder.unchanged`. What it holds with this image is returned.

    Raises
    ------
    InspectionError
        When ``folder`` is not the brick's own, or has no room for the image.
    OSError
        From the file system. What the folder held for other images is unchanged, and ``staged``
        is left.
    """
    held = drop_pending(folder, brick) if held is None else held
    new = _record(staged, brick)
    names = frozenset(new["files"])
    if held is None:
        seen = file_identity(staged / FILE)
        os.rename(staged, folder)
        return HeldFolder(new, {key.path: names}, {}, seen)
    check_room(held, folder, key, new["inspection"], names)
    files = {**held.record["files"], **new["files"]}
    target = folder / key.path
    try:
        if key.path in held.images:
            os.rename(target, staged / _REPLACED)
        seen = _write_record(folder, new, files)
        target.parent.mkdir(parents=True, exist_ok=True)
        if target.is_dir():  # an empty one a stopped process left
            target.rmdir()
        os.rename(staged / key.path, target)
    except BaseException:
        try:
            drop_pending(folder, brick)
        except (OSError, InspectionError) as exc:  # the first error is raised: it is the cause
            logger.warning("%s is repaired by the next call (now: %s)", folder, exc)
        raise
    shutil.rmtree(staged, ignore_errors=True)  # published: a leftover is the next call's
    return HeldFolder({**new, "files": files}, {**held.images, key.path: names}, {}, seen)


__all__ = ["HeldFolder", "check_room", "drop_pending", "put_image", "read_folder"]
