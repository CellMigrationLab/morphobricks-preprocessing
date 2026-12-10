"""Mask types and OME-Zarr label images a run skips (owner, 4 December 2026).

An OME-Zarr image may carry label images a run will not use (a segmentation of another tool,
an old annotation), and a masks folder may hold a mask type that is not part of the analysis.
Every mask type found must be declared (``R_MASK_TYPE_NOT_DECLARED``), and the experiment
description (``morphobricks.toml``, experiment-v1) has no field for "not used". So the
output folder holds a second, small file beside it, written by ``declare-masks --ignore
LABEL`` (:func:`.mask_declare.ignore_masks`, under the output folder's lock):

.. code-block:: toml

    # Mask types and OME-Zarr label images the runs of this output folder skip.
    # Written by declare-masks --ignore; declare a type to use it again.
    version = 1
    ignore = ["old_cells", "tissue_v0"]

``check`` and ``run`` read it (:func:`read_ignored`) and leave those types out of mask
discovery (:func:`.masks.find_masks` ``ignore``): no header check, no record, no
``R_MASK_TYPE_NOT_DECLARED``. The run records the list and the file's SHA-256 in the manifest
(``ignored_masks``), so :class:`.run_inputs.RunInputs` does not count those files as
unrecorded, and refuses a file changed, added or removed since the run
(``RUN_FOLDER_STALE``). Names are compared exactly, as declared types are. A type that is
declared cannot be ignored, and declaring a type takes it off the list. Undeclared types that
are not listed are still refused, as before.

The reader is strict: other keys, another version, a name twice or a name that is not a mask
type's are :class:`IgnoredMasksError`; nothing is guessed.
"""

from __future__ import annotations

import os
import tomllib
from collections.abc import Iterable
from dataclasses import dataclass
from pathlib import Path

from ._io import file_sha256
from .shell_words import by_hand_text, quote_word

IGNORED_FILENAME = "ignored_masks.toml"
IGNORED_VERSION = 1
MANIFEST_KEY = "ignored_masks"
"""The manifest's optional entry: ``{"types": [...], "file_sha256": "..."}``."""
HEADER = (
    "# Mask types and OME-Zarr label images the runs of this output folder skip.\n"
    "# Written by declare-masks --ignore; declare a type to use it again.\n"
)


class IgnoredMasksError(ValueError):
    """Raised when ``ignored_masks.toml`` cannot be read as written, or a name is refused."""


@dataclass(frozen=True)
class IgnoredMasks:
    """The ignored mask types of an output folder, and the file's SHA-256 (None: no file)."""

    types: tuple[str, ...] = ()
    sha256: str | None = None

    def to_manifest(self) -> dict | None:
        """Return the manifest's ``ignored_masks`` entry, or None when nothing is ignored."""
        if self.sha256 is None:
            return None
        return {"types": list(self.types), "file_sha256": self.sha256}


def recorded_ignored(entry: object) -> dict | None:
    """Return the manifest's ``ignored_masks`` entry checked, as written and as read.

    Raises
    ------
    ValueError
        When it is not ``{"types": [names, sorted, each once], "file_sha256": 64 hex}``.
    """
    if entry is None:
        return None
    sha = entry.get("file_sha256") if isinstance(entry, dict) else None
    types = entry.get("types") if isinstance(entry, dict) else None
    if (
        set(entry) != {"types", "file_sha256"}
        or not isinstance(sha, str)
        or len(sha) != 64
        or any(c not in "0123456789abcdef" for c in sha)
        or not isinstance(types, list)
        or not all(isinstance(t, str) and name_problem(t) is None for t in types)
        or types != sorted(set(types))
    ):
        raise ValueError(
            f"the manifest's {MANIFEST_KEY} entry is not {{types: sorted names, file_sha256}}"
        )
    return {"types": list(types), "file_sha256": sha}


def ignored_sha256(manifest: object) -> str | None:
    """Return the SHA-256 of ``ignored_masks.toml`` a run's manifest records (None: no file)."""
    entry = getattr(manifest, "ignored_masks", None)
    return None if entry is None else entry["file_sha256"]


def ignored_types(manifest: object) -> frozenset[str]:
    """Return the mask types a run's manifest records as skipped."""
    entry = getattr(manifest, "ignored_masks", None)
    return frozenset(() if entry is None else entry["types"])


def unreadable_fix(output_folder: str | os.PathLike) -> str:
    """Say how to recover from an ignore list that cannot be read (declare-masks reads it first).

    ``declare-masks`` reads the file before it writes it, so it refuses while the unreadable
    file is there: the file is moved out (kept as a backup), then the list is made again.
    """
    output = quote_word(Path(output_folder).as_posix())
    return (
        f"Move {IGNORED_FILENAME} out of the output folder and keep it as a backup: "
        "declare-masks reads the list before changing it, so it cannot rewrite an unreadable "
        "one. Then recreate the list with morphobricks-preprocessing declare-masks --output "
        f"{output} --ignore TYPE, once for every mask type you still intend to skip (replacing "
        "TYPE with its name; --ignore can be repeated), and run preprocessing again."
        + by_hand_text(Path(output_folder).as_posix())
    )


def name_problem(name: str) -> str | None:
    """Return why ``name`` cannot be an ignored mask type, or None when it can."""
    if not name or name != name.strip():
        return "Give a non-empty mask-type name without leading or trailing spaces."
    if any(c in name for c in "/\\") or any(ord(c) < 32 for c in name):
        return (
            "Give a mask-type name that is one folder or label name, without '/', '\\' or "
            "control characters."
        )
    return None


def ignored_text(types: Iterable[str]) -> str:
    """Return the file's canonical text for ``types`` (sorted, each once)."""
    names = sorted(set(types))
    for name in names:
        if name_problem(name) is not None:
            raise IgnoredMasksError(f"{name!r}: {name_problem(name)}")
    quoted = ", ".join('"' + n.replace("\\", "\\\\").replace('"', '\\"') + '"' for n in names)
    return f"{HEADER}version = {IGNORED_VERSION}\nignore = [{quoted}]\n"


def parse_ignored(data: bytes) -> tuple[str, ...]:
    """Return the ignored types of the file's bytes, checked strictly.

    Raises
    ------
    IgnoredMasksError
        Not UTF-8 TOML, other keys, another version, or an ``ignore`` that is not a list of
        distinct mask-type names.
    """
    try:
        table = tomllib.loads(data.decode("utf-8"))
    except (UnicodeDecodeError, tomllib.TOMLDecodeError) as exc:
        raise IgnoredMasksError(f"{IGNORED_FILENAME} is not UTF-8 TOML: {exc}") from exc
    if set(table) != {"version", "ignore"}:
        raise IgnoredMasksError(
            f"{IGNORED_FILENAME} holds the keys version and ignore only; it holds "
            f"{', '.join(sorted(table)) or 'none'}"
        )
    if table["version"] != IGNORED_VERSION or isinstance(table["version"], bool):
        raise IgnoredMasksError(
            f"{IGNORED_FILENAME} is version {table['version']!r}; this release reads version "
            f"{IGNORED_VERSION}"
        )
    names = table["ignore"]
    if not isinstance(names, list) or not all(isinstance(n, str) for n in names):
        raise IgnoredMasksError(f"{IGNORED_FILENAME}: ignore is a list of names")
    if len(set(names)) != len(names):
        raise IgnoredMasksError(f"{IGNORED_FILENAME}: a name is listed twice")
    for name in names:
        if name_problem(name) is not None:
            raise IgnoredMasksError(f"{IGNORED_FILENAME}: {name!r}: {name_problem(name)}")
    return tuple(sorted(names))


def read_ignored(output_folder: str | os.PathLike) -> IgnoredMasks:
    """Return the output folder's ignored mask types (empty without the file).

    Raises
    ------
    IgnoredMasksError
        When the file cannot be read as written (:func:`parse_ignored`), or is a link.
    """
    path = Path(output_folder) / IGNORED_FILENAME
    if not os.path.lexists(path):
        return IgnoredMasks()
    if path.is_symlink() or not path.is_file():
        raise IgnoredMasksError(f"{path} is not a plain file; a link is never followed")
    data = path.read_bytes()
    return IgnoredMasks(parse_ignored(data), file_sha256(path))


__all__ = [
    "IGNORED_FILENAME",
    "IGNORED_VERSION",
    "MANIFEST_KEY",
    "IgnoredMasks",
    "IgnoredMasksError",
    "ignored_sha256",
    "ignored_text",
    "ignored_types",
    "name_problem",
    "parse_ignored",
    "read_ignored",
    "recorded_ignored",
    "unreadable_fix",
]
