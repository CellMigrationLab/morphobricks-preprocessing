"""The installed packages consumer discovery reads (Spec ADR 0009), with ``importlib.metadata``.

Only the standard library's own finder is asked, and no entry point is loaded: a manifest is
read as data, never by importing the program. A file a package declares is read only when the
package's ``RECORD`` vouches for it (:meth:`Scan.read`).
"""

from __future__ import annotations

import base64
import hashlib
import os
import stat
from collections.abc import Sequence
from dataclasses import dataclass, replace
from importlib.metadata import Distribution, DistributionFinder, EntryPoint, MetadataPathFinder
from pathlib import Path

from .consumer_manifest import MAX_BYTES
from .consumer_record import normalized_distribution

MEMBER_BYTES = 16 * 1024 * 1024
"""The largest file of a package read, a manifest apart (16 MiB)."""


class UnsafeFile(OSError):
    """A file discovery refuses: a link, not a regular file, too large or not vouched for."""


@dataclass(frozen=True)
class Installed:
    """An installed distribution; ``problem``: why no identity can be read from it."""

    dist: Distribution
    name: str
    version: str
    entries: tuple[EntryPoint, ...]
    problem: str | None = None

    @property
    def text(self) -> str:
        """The distribution in words, with its folder."""
        return f"{self.name} {self.version} in {self.dist.locate_file('')}"

    def declared(self, group: str) -> tuple[EntryPoint, ...]:
        """Return the entry points of one group, duplicates included."""
        return tuple(entry for entry in self.entries if entry.group == group)


@dataclass(frozen=True)
class Scan:
    """The installed distributions, and the metadata that could not be read."""

    distributions: tuple[Installed, ...] = ()
    unknown: tuple[str, ...] = ()

    def read(self, owner: Installed, package: str, name: str) -> bytes:
        """Return the bytes of ``<package>/<name>``; its ``__init__.py`` is checked too.

        Raises
        ------
        UnsafeFile
            Unless each is listed once in the ``RECORD`` of ``owner`` and in no other of the
            same folder, is a regular file with no link, and has the size and SHA-256 recorded.
        OSError
            When one cannot be opened.
        """
        data = self._vouched(owner, f"{package}/{name}")
        self._vouched(owner, f"{package}/__init__.py")
        return data

    def _vouched(self, owner: Installed, wanted: str) -> bytes:
        """Return the bytes of one file its distribution's ``RECORD`` vouches for."""
        path = Path(str(owner.dist.locate_file(wanted)))
        if (recorded := owner.dist.read_text("RECORD")) is None:
            raise UnsafeFile(f"{owner.text} has no RECORD of its files")
        try:
            rows = [row for row in owner.dist.files or () if str(row) == wanted]
        except (TypeError, ValueError) as exc:
            raise UnsafeFile(f"malformed RECORD of {owner.text}: {exc}") from exc
        if len(rows) != 1:
            # Python 3.12 and later leave a recorded but missing file out of `files`: say so.
            if any(line.startswith(f"{wanted},") for line in recorded.splitlines()):
                os.lstat(path)
            raise UnsafeFile(
                f"{path} is listed {len(rows)} times, not once, in the RECORD of {owner.text}"
            )
        for other in self.distributions:
            if other is not owner and other.dist.locate_file(wanted) == owner.dist.locate_file(
                wanted
            ):
                record = other.dist.read_text("RECORD") or ""
                if any(line.startswith(f"{wanted},") for line in record.splitlines()):
                    raise UnsafeFile(f"{path} is listed by another distribution, {other.text}")
        if path.parent.is_symlink():
            raise UnsafeFile(f"{path.parent} is a symbolic link")
        data = safe_read(path, MAX_BYTES if path.suffix == ".toml" else MEMBER_BYTES)
        recorded, size = rows[0].hash, rows[0].size
        if size is not None and size != len(data):
            raise UnsafeFile(f"{path} differs from the size its RECORD gives")
        if recorded is not None:
            digest = base64.urlsafe_b64encode(hashlib.sha256(data).digest()).rstrip(b"=")
            if (recorded.mode, recorded.value) != ("sha256", digest.decode()):
                raise UnsafeFile(f"{path} differs from the SHA-256 its RECORD gives")
        return data


def safe_read(path: Path, bound: int) -> bytes:
    """Read a regular file, no link, of at most ``bound`` bytes (a pipe is never waited on).

    Raises
    ------
    UnsafeFile
        For a symbolic link, a file that is not regular, or one larger than ``bound``.
    OSError
        When it cannot be opened or read.
    """
    found = os.lstat(path)
    if stat.S_ISLNK(found.st_mode):
        raise UnsafeFile(f"{path} is a symbolic link")
    if not stat.S_ISREG(found.st_mode):
        raise UnsafeFile(f"{path} is not a regular file")
    if found.st_size > bound:
        raise UnsafeFile(f"{path} is too large (more than {bound} bytes)")
    return path.read_bytes()


def scan(path_entries: Sequence[str | os.PathLike]) -> Scan:
    """Read the metadata of every distribution installed in these folders (``sys.path``)."""
    roots = dict.fromkeys(os.path.realpath(entry) for entry in path_entries)
    found, unknown = [], []
    for dist in MetadataPathFinder.find_distributions(DistributionFinder.Context(path=[*roots])):
        try:
            headers = dist.metadata or {}
            name, version = headers.get("Name") or "", headers.get("Version") or ""
            entries = tuple(dist.entry_points)
        except (OSError, TypeError, ValueError) as exc:
            where = getattr(dist, "_path", dist.locate_file(""))
            unknown.append(f"unreadable metadata {where}: {exc}")
            continue
        problem = None if name and version else "malformed distribution metadata"
        found.append(Installed(dist, normalized_distribution(name), version, entries, problem))
    places: dict[str, list[str]] = {}
    for item in found:
        places.setdefault(item.name, []).append(item.text)
    for index, item in enumerate(found):
        if item.problem is None and len(places[item.name]) > 1:
            why = f"ambiguous distribution {item.name}: {', '.join(places[item.name])}"
            found[index] = replace(item, problem=why)
    return Scan(tuple(found), tuple(unknown))


__all__ = ["Installed", "Scan", "UnsafeFile", "safe_read", "scan"]
