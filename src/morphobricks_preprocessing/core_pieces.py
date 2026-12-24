"""The numbered cores of a tissue mask, found through bands of rows (Spec ADR 0005, proposed).

A core is an 8-connected piece of the whole plane of at least a given number of mm². The plane is
given twice, in the same full-width bands from top to bottom: :class:`CorePieces` joins the pieces
across the bands and measures them, then :meth:`Cores.numbered` gives each band's numbers. The
numbers are 1 to n in the order of each core's first pixel, row by row, so they do not depend on
the bands' heights. Smaller pieces are 0.

What is kept between bands: the pieces that reach the last row read, and the cores. A small piece
that ended is forgotten, so dust does not add up.

Pure: arrays in, arrays out.
"""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass, field

import numpy as np
from scipy import ndimage
from scipy.sparse import coo_matrix
from scipy.sparse.csgraph import connected_components

from .masks.binary import STRUCTURE


@dataclass(frozen=True)
class Cores:
    """The cores of one plane: how many, those on its border, and their pieces in each band."""

    count: int
    touching_border: tuple[int, ...]
    _numbers: Mapping[int, tuple[np.ndarray, np.ndarray]] = field(default_factory=dict)

    def numbered(self, index: int, band: np.ndarray) -> np.ndarray:
        """Return band ``index`` (the pixels :meth:`CorePieces.add` was given) as core numbers."""
        found = np.zeros(band.shape, dtype=np.int32)
        if index not in self._numbers:
            return found
        count = ndimage.label(band != 0, STRUCTURE, output=found)
        local, numbers = self._numbers[index]
        table = np.zeros(count + 1, dtype=np.int32)
        table[local] = numbers
        return table[found]


@dataclass(frozen=True)
class _Pieces:
    """Pieces: pixels, first pixel (counted row by row) and whether on the border; their parts.

    ``parts`` has one row per part: the band, its label there, and the place of its piece.
    """

    pixels: np.ndarray
    first: np.ndarray
    border: np.ndarray
    parts: np.ndarray

    def taken(self, keep: np.ndarray) -> _Pieces:
        """Return the pieces ``keep`` marks, in the same order."""
        place = np.cumsum(keep) - 1
        parts = self.parts[keep[self.parts[:, 2]]]
        parts[:, 2] = place[parts[:, 2]]
        return _Pieces(self.pixels[keep], self.first[keep], self.border[keep], parts)


def _none() -> _Pieces:
    empty = np.zeros(0, np.int64)
    return _Pieces(empty, empty, np.zeros(0, bool), np.zeros((0, 3), np.int64))


def _joined(pieces: list[_Pieces], group: np.ndarray | None = None) -> _Pieces:
    """Return pieces one after the other, those of one ``group`` made one."""
    offsets = np.cumsum([0, *(p.pixels.size for p in pieces)])
    parts = np.concatenate(
        [p.parts + (0, 0, start) for p, start in zip(pieces, offsets[:-1], strict=True)]
    )
    pixels, first, border = (
        np.concatenate([getattr(p, name) for p in pieces]) for name in ("pixels", "first", "border")
    )
    if group is None or not group.size:
        return _Pieces(pixels, first, border, parts)
    count = int(group.max()) + 1
    total, least = np.zeros(count, np.int64), np.full(count, np.iinfo(np.int64).max)
    edge = np.zeros(count, bool)
    np.add.at(total, group, pixels)
    np.minimum.at(least, group, first)
    np.logical_or.at(edge, group, border)
    parts[:, 2] = group[parts[:, 2]]
    return _Pieces(total, least, edge, parts)


class CorePieces:
    """The pieces of one plane, given by its bands in order (:meth:`add`), then :meth:`cores`.

    Parameters
    ----------
    shape
        The plane's height and width.
    pixel_mm2
        The area of one pixel, in mm².
    smallest_mm2
        The area from which a piece is a core.
    """

    def __init__(self, shape: tuple[int, int], pixel_mm2: float, smallest_mm2: float) -> None:
        self.height, self.width = shape
        self._large = lambda pixels: pixels * pixel_mm2 >= smallest_mm2
        self._row = self._bands = 0
        self._open = _none()
        self._last = np.zeros(self.width, np.int64)  # the last row's open pieces, from 1
        self._cores: list[_Pieces] = []

    def add(self, band: np.ndarray) -> None:
        """Add the next rows, the plane's full width; anything not 0 is tissue."""
        labels = np.empty(band.shape, dtype=np.int32)
        count = ndimage.label(band != 0, STRUCTURE, output=labels)
        flat = labels.reshape(-1)
        at = np.flatnonzero(flat)[::-1]
        first = np.zeros(count + 1, np.int64)
        first[flat[at]] = at  # backwards, so that each label's first pixel is the one kept
        border = np.zeros(count + 1, bool)
        bottom = self._row + len(band) == self.height
        edges = [labels[:, 0], labels[:, -1], labels[0][: None if self._row == 0 else 0]]
        for edge in (*edges, labels[-1][: None if bottom else 0]):
            border[edge] = True
        local = np.arange(count, dtype=np.int64)
        parts = np.stack([np.full(count, self._bands), local + 1, local], axis=1)
        new = _Pieces(
            np.bincount(flat, minlength=count + 1)[1:].astype(np.int64),
            first[1:] + self._row * self.width,
            border[1:],
            parts,
        )
        group = self._groups(labels[0], count)
        pieces = _joined([self._open, new], group)
        held = labels[-1] != 0
        last = np.zeros(self.width, np.int64)
        last[held] = group[self._open.pixels.size + labels[-1][held] - 1]
        still = np.zeros(pieces.pixels.size, bool)
        still[last[held]] = True
        self._cores.append(pieces.taken(~still & self._large(pieces.pixels)))
        self._last = np.where(held, (np.cumsum(still))[last] if still.size else 0, 0)
        self._open = pieces.taken(still)
        self._row += len(band)
        self._bands += 1

    def _groups(self, top: np.ndarray, count: int) -> np.ndarray:
        """Return the joined piece of each open piece, then of each of the band's ``count``."""
        opened = self._open.pixels.size
        above, below = [], []
        for shift in (-1, 0, 1):  # a corner is enough (8-connected)
            a = self._last[max(0, shift) : self.width + min(0, shift)]
            b = top[max(0, -shift) : self.width + min(0, -shift)]
            touch = (a != 0) & (b != 0)
            above.append(a[touch] - 1)
            below.append(opened + b[touch].astype(np.int64) - 1)
        rows, columns = np.concatenate(above), np.concatenate(below)
        size = opened + count
        if not size:
            return np.zeros(0, np.int64)
        graph = coo_matrix((np.ones(rows.size, bool), (rows, columns)), shape=(size, size))
        return connected_components(graph, directed=False)[1].astype(np.int64)

    def cores(self) -> Cores:
        """Return the cores, once every row was added.

        Raises
        ------
        ValueError
            When the bands did not hold exactly the plane's rows.
        """
        if self._row != self.height:
            raise ValueError(f"{self._row} rows were given of a plane of {self.height}")
        found = _joined([*self._cores, self._open.taken(self._large(self._open.pixels))])
        order = np.argsort(found.first)
        number = np.empty(order.size, np.int32)
        number[order] = np.arange(1, order.size + 1, dtype=np.int32)
        bands = {
            int(b): (mine[:, 1], number[mine[:, 2]])
            for b in np.unique(found.parts[:, 0])
            for mine in [found.parts[found.parts[:, 0] == b]]
        }
        return Cores(order.size, tuple(sorted(number[found.border].tolist())), bands)


__all__ = ["CorePieces", "Cores"]
