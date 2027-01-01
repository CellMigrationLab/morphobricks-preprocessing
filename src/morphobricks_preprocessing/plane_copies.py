"""Neighbouring planes of a Z-stack that hold exactly the same pixels (report page only).

:class:`PlaneCopies` takes each plane while the read check has it (:mod:`.volume_check`), so no
pixel is read again, and keeps one digest per plane. Two planes next to each other in Z, of one
channel and time point, are the same image when every pixel is equal: camera noise makes even two
recordings of the same place differ. A **plane of one single value** is never counted, wherever it
is: empty slices that fill up a stack are alike without being a copy.

Nothing is judged and no exit code depends on it. Pure: arrays in, counts out.
"""

from __future__ import annotations

import hashlib
from collections.abc import Mapping, Sequence
from dataclasses import dataclass

import numpy as np


@dataclass(frozen=True)
class ChannelCopies:
    """The slices of one channel that repeat the one before: ``same`` of ``pairs`` neighbours.

    ``pairs`` counts every time point; ``t`` and ``z`` are where the first copy is (0-based; the
    slices ``z`` and ``z + 1`` are alike).
    """

    channel: int
    same: int
    pairs: int
    t: int
    z: int


class _Digest:
    """The digest of one plane, block by block; None for a plane of one single value."""

    def __init__(self) -> None:
        self._hash, self._first, self._flat = hashlib.sha256(), None, True

    def add(self, pixels: np.ndarray) -> None:
        """Add the next block: a plane's blocks are the same for every plane of an image."""
        if pixels.size == 0:
            return
        if self._first is None:
            self._first = pixels[0, 0]
        parts = [pixels] if pixels.flags.c_contiguous else pixels  # else row by row: no copy of all
        for part in parts:
            self._hash.update(np.ascontiguousarray(part).data)
        self._flat = self._flat and all((row == self._first).all() for row in pixels)

    def result(self) -> bytes | None:
        """Return the digest."""
        return None if self._flat else self._hash.digest()


class PlaneCopies:
    """The digests of a volume's planes, and which neighbours in Z are alike."""

    def __init__(self) -> None:
        self._found: dict[tuple[int, int, int], bytes | None] = {}
        self._now = _Digest()

    def add_block(self, pixels: np.ndarray) -> None:
        """Add a block of the plane being read."""
        self._now.add(pixels)

    def end_plane(self, t: int | None, z: int | None, c: int | None) -> None:
        """Keep the plane whose blocks were added, by its coordinates (None: no such axis)."""
        self._found[c or 0, t or 0, z or 0] = self._now.result()
        self._now = _Digest()

    def result(self) -> tuple[ChannelCopies, ...]:
        """Return the channels that have copies, in order."""
        places: dict[int, list[tuple[int, int]]] = {}
        pairs: dict[int, int] = {}
        for (c, t, z), digest in sorted(self._found.items(), key=lambda item: item[0]):
            if (c, t, z + 1) not in self._found:
                continue
            pairs[c] = pairs.get(c, 0) + 1
            if digest is not None and digest == self._found[c, t, z + 1]:
                places.setdefault(c, []).append((t, z))
        return tuple(ChannelCopies(c, len(at), pairs[c], *at[0]) for c, at in places.items())

    def repeated(self) -> list[list[int]]:
        """Return each time point whose every slice is that of an earlier one: ``[t, earlier]``.

        One in which every slice holds a single value is empty, and never counted.
        """
        times: dict[int, list[tuple]] = {}
        for (c, t, z), digest in sorted(self._found.items(), key=lambda item: item[0]):
            times.setdefault(t, []).append((c, z, digest))
        return same_times({t: tuple(v) for t, v in times.items() if any(d for *_, d in v)})


def same_times(keys: Mapping[int, object]) -> list[list[int]]:
    """Return each time point with the key of an earlier one, as ``[t, the first such]``."""
    first: dict[object, int] = {}
    found = [[t, first.setdefault(key, t)] for t, key in sorted(keys.items())]
    return [pair for pair in found if pair[0] != pair[1]]


def copies_data(copies: Sequence[ChannelCopies]) -> list[list[int]]:
    """Return the copies as JSON data, for :func:`copies_of`."""
    return [[c.channel, c.same, c.pairs, c.t, c.z] for c in copies]


def copies_of(data: Sequence[Sequence[int]]) -> tuple[ChannelCopies, ...]:
    """Return the copies from :func:`copies_data`'s data."""
    return tuple(ChannelCopies(*map(int, found)) for found in data)
