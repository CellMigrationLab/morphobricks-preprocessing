"""The installed-file inventory (``RECORD``) of consumer discovery (Spec ADR 0009, I2).

A consumer's ``<package>/morphobricks_consumer.toml`` and ``<package>/__init__.py``, and a
snapshot member's ``<P>/<member_file>`` and ``<P>/__init__.py``, are **protected files**: they
are located through their declaring distribution's ``RECORD`` and read only when it vouches for
them (:meth:`Inventories.read`), in this order, every refusal before the file is opened:

1. the ``RECORD`` is read (16 MiB at most) and well formed: UTF-8 CSV rows of exactly three
   fields, a path, a hash (empty or ``<algorithm>=<urlsafe base64>``) and a size (empty or a
   decimal integer); anything else is a "malformed inventory";
2. each protected file is listed in exactly one row, written exactly so (the protected paths
   are plain by construction: a package name, then a file name);
3. no other row of the distribution names the same file, by text that normalizes to it or by
   the same physical file ("ambiguous inventory entry");
4. a hash on a protected row uses ``sha256`` ("unsupported inventory hash");
5. no other read distribution lists it: the same path in the same root, or a path that
   resolves to the same physical file ("listed by another distribution");
6. the file is read below the root by the safe reading rules (:mod:`.consumer_files`) and
   matches the row's hash and size when they are given.

An inventory no relevant declaration relies on is never consulted for its own validity; for
ownership (step 5) another distribution's rows are read leniently, and one whose ``RECORD``
cannot be read lists nothing. Physical identity is compared for **every** row, whatever its
name (owner decision of 15 December 2026): each row's file is examined once per discovery
(:meth:`Inventories._places`), the first time a protected file needs it.
"""

from __future__ import annotations

import base64
import csv
import hashlib
import io
import os
import posixpath
import re
from collections.abc import Collection, Sequence
from dataclasses import dataclass
from pathlib import Path

from .consumer_files import UnsafeFile, read_below
from .consumer_metadata import Distribution

RECORD_BYTES = 16 * 1024 * 1024
"""The largest ``RECORD`` read (ADR 0009, *Safe file reading*)."""
DEFAULT_BOUND = 1024 * 1024
"""The bound of a protected file whose row records no size (1 MiB)."""
MAX_PROTECTED = 16 * 1024 * 1024
"""The largest size a ``RECORD`` row may record for a protected file (16 MiB): a larger one
is refused as too large before the number is converted or anything is read."""
_HASH = re.compile(r"([A-Za-z0-9_]+)=([A-Za-z0-9_\-]+)")
"""``algorithm=digest``: a non-empty unpadded URL-safe base64 digest (ChatGPT fc M1)."""
_SHA256_DIGEST = re.compile(r"[A-Za-z0-9_\-]{42}[AEIMQUYcgkosw048]")
"""An unpadded URL-safe base64 SHA-256: 43 characters, the last carrying 2 bits."""
_SIZE = re.compile(r"[0-9]+")


class InventoryRefusal(UnsafeFile):
    """A protected file the inventory does not vouch for (``E_CONSUMER_SOURCE_UNSAFE``)."""


@dataclass(frozen=True)
class Row:
    """One ``RECORD`` row: the path as written, its hash and size (``""`` when absent)."""

    path: str
    digest: str
    size: str


def parse_record(text: str) -> tuple[Row, ...]:
    """Parse a ``RECORD``'s text strictly: one row per line (ChatGPT fc M1).

    Each physical line is one row, parsed by ``csv`` in strict mode (a quoted field may hold a
    comma, never a line break); a hash is ``algorithm=digest`` with a non-empty unpadded
    URL-safe base64 digest (43 characters for ``sha256``); a size is decimal digits.

    Raises
    ------
    ValueError
        "malformed inventory" for a row that is not exactly a path, a hash and a size.
    """
    rows = []
    lines = text.split("\n")
    if lines[-1] == "":
        lines.pop()  # the newline that ends the last row
    for number, line in enumerate((line.removesuffix("\r") for line in lines), start=1):
        try:
            (fields,) = csv.reader([line], strict=True)
        except (csv.Error, ValueError) as exc:
            raise ValueError(f"malformed inventory: row {number} is not one CSV row") from exc
        if len(fields) != 3 or not fields[0]:
            raise ValueError(f"malformed inventory: row {number} is not path,hash,size")
        path, digest, size = fields
        if (digest and not _digest_ok(digest)) or (size and not _SIZE.fullmatch(size)):
            raise ValueError(f"malformed inventory: row {number} has a malformed hash or size")
        rows.append(Row(path, digest, size))
    return tuple(rows)


def _digest_ok(digest: str) -> bool:
    """Return whether a ``RECORD`` hash is well formed (a ``sha256`` one of its exact length)."""
    match = _HASH.fullmatch(digest)
    if match is None:
        return False
    return match[1] != "sha256" or bool(_SHA256_DIGEST.fullmatch(match[2]))


class Inventories:
    """The ``RECORD`` of every read distribution, each read once, when first needed."""

    def __init__(self, distributions: Sequence[Distribution]) -> None:
        self._all = tuple(distributions)
        self._strict: dict[Path, tuple[Row, ...] | InventoryRefusal] = {}
        self._lenient: dict[Path, tuple[str, ...]] = {}
        self._places_of: dict[Path, dict[tuple[int, int], set[str]]] = {}

    def rows(self, owner: Distribution) -> tuple[Row, ...]:
        """Return a distribution's inventory, read strictly.

        Raises
        ------
        InventoryRefusal
            When it is missing, unreadable or malformed.
        """
        found = self._strict.get(owner.path)
        if found is None:
            found = self._strict[owner.path] = _strict_rows(owner)
        if isinstance(found, InventoryRefusal):
            raise found
        return found

    def read(
        self,
        owner: Distribution,
        relatives: Sequence[str],
        bounds: Sequence[int | None] | None = None,
    ) -> list[bytes]:
        """Return the bytes of protected files the owner's inventory vouches for.

        Parameters
        ----------
        owner
            The declaring distribution.
        relatives
            The protected files, as ``/``-separated paths below its root.
        bounds
            The most bytes read of each file; None (for all, or for one): the size its row
            records, else 1 MiB.

        Raises
        ------
        InventoryRefusal
            For a refusal of the inventory (steps 1-5, before any file is opened) or a hash or
            size that differs (step 6).
        UnsafeFile
            For a link below the root, a file that is not regular or too large.
        OSError
            For a protected file that is missing.
        """
        rows = self.rows(owner)
        listing = f"{owner.path}/RECORD"
        missing = [path for path in relatives if [row.path for row in rows].count(path) != 1]
        if missing:
            raise InventoryRefusal(f"{', '.join(missing)} not listed exactly once in {listing}")
        chosen = [next(row for row in rows if row.path == path) for path in relatives]
        for row in chosen:
            self._unambiguous(owner, row, rows)
            if row.digest and row.digest.partition("=")[0] != "sha256":
                algorithm = row.digest.partition("=")[0]
                raise InventoryRefusal(
                    f"unsupported inventory hash {algorithm} for {row.path} in {listing}"
                )
            self._owned(owner, row)
        limits = bounds if bounds is not None else [None] * len(chosen)
        return [_verified(owner, row, limit) for row, limit in zip(chosen, limits, strict=True)]

    def _unambiguous(self, owner: Distribution, row: Row, rows: Sequence[Row]) -> None:
        """Refuse another row of the owner naming the same file, by text or physically."""
        same_file = self._reaching(owner, _identity(owner.root / row.path))
        for other in rows:
            if other.path == row.path:
                continue
            if posixpath.normpath(other.path) == row.path or other.path in same_file:
                raise InventoryRefusal(
                    f"ambiguous inventory entry: {row.path} and {other.path} in "
                    f"{owner.path}/RECORD name the same file"
                )

    def _owned(self, owner: Distribution, row: Row) -> None:
        """Refuse a protected file another read distribution lists."""
        target = _identity(owner.root / row.path)
        for other in self._all:
            if other.path == owner.path:
                continue
            same_path = other.root == owner.root and row.path in self._paths(other)
            if same_path or self._reaching(other, target):
                raise InventoryRefusal(
                    f"{owner.root / row.path} is listed by another distribution: "
                    f"{other.name} {other.version} ({other.path}/RECORD)"
                )

    def _reaching(self, owner: Distribution, target: os.stat_result | None) -> Collection[str]:
        """Return the paths a distribution lists that resolve to the file ``target`` describes."""
        if target is None:
            return ()
        return self._places(owner).get((target.st_dev, target.st_ino), ())

    def _places(self, owner: Distribution) -> dict[tuple[int, int], set[str]]:
        """Return every file a distribution lists, by device and file ID, with its paths.

        Every row is examined (links followed), once; a row whose file cannot be examined
        names none.
        """
        places = self._places_of.get(owner.path)
        if places is None:
            places = {}
            for path in self._paths(owner):
                found = _identity(Path(path) if os.path.isabs(path) else owner.root / path)
                if found is not None:
                    places.setdefault((found.st_dev, found.st_ino), set()).add(path)
            self._places_of[owner.path] = places
        return places

    def _paths(self, other: Distribution) -> tuple[str, ...]:
        """Return the paths another distribution lists, read leniently; none when unreadable."""
        found = self._lenient.get(other.path)
        if found is None:
            try:
                data = read_below(other.root, f"{other.folder}/RECORD", RECORD_BYTES)
                text = data.decode("utf-8")
                found = tuple(row[0] for row in csv.reader(io.StringIO(text)) if row)
            except (OSError, ValueError, csv.Error):
                found = ()
            self._lenient[other.path] = found
        return found


def _strict_rows(owner: Distribution) -> tuple[Row, ...] | InventoryRefusal:
    """Read and parse one inventory strictly; return its refusal instead of raising it."""
    try:
        data = read_below(owner.root, f"{owner.folder}/RECORD", RECORD_BYTES)
    except OSError as exc:
        why = exc if isinstance(exc, UnsafeFile) else exc.strerror or exc
        return InventoryRefusal(
            f"no readable installed-file inventory (RECORD) in {owner.path}: {why}"
        )
    try:
        return parse_record(data.decode("utf-8"))
    except (ValueError, csv.Error) as exc:
        return InventoryRefusal(f"{exc} in {owner.path}/RECORD")


def _identity(path: Path) -> os.stat_result | None:
    """Return a file's status (links followed), or None when it cannot be examined."""
    try:
        return os.stat(path)
    except (OSError, ValueError):
        return None


def _verified(owner: Distribution, row: Row, bound: int | None) -> bytes:
    """Read one protected file below the root; compare it with its row's hash and size."""
    path = owner.root / row.path
    digits = row.size.lstrip("0") or "0"  # leading zeros are a valid decimal (fc M1)
    if row.size and (len(digits) > len(str(MAX_PROTECTED)) or int(digits) > MAX_PROTECTED):
        shown = digits if len(digits) <= 20 else f"a {len(digits)}-digit number of"
        raise InventoryRefusal(
            f"{path} is too large: {owner.path}/RECORD records {shown} bytes, more than "
            f"{MAX_PROTECTED}"
        )
    limit = bound if bound is not None else int(digits) if row.size else DEFAULT_BOUND
    data = read_below(owner.root, row.path, limit)
    if row.digest:
        written = row.digest.partition("=")[2]
        digest = base64.urlsafe_b64encode(hashlib.sha256(data).digest()).rstrip(b"=")
        if digest.decode("ascii") != written:
            raise InventoryRefusal(f"{path}: its SHA-256 differs from {owner.path}/RECORD")
    if row.size and int(digits) != len(data):
        raise InventoryRefusal(f"{path}: its size differs from {owner.path}/RECORD")
    return data


__all__ = [
    "DEFAULT_BOUND",
    "MAX_PROTECTED",
    "RECORD_BYTES",
    "InventoryRefusal",
    "Inventories",
    "Row",
    "parse_record",
]
