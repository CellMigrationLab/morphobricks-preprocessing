"""The mask step's sums over a plane, fed one full-width band of rows at a time (roadmap B5).

The pure kernels of the windowed mask step (:mod:`.mask_scan_windows`): every quantity the mask
step computes from a plane (contract §15.1, Spec ADR 0005 BM11) is accumulated band by band,
top to bottom, and equals, exactly, the quantity computed on the whole plane:

- :class:`Tally`: integer sums per integer key (a label, or a pair of labels), merged in
  ``int64`` by sorting, never through floats;
- :class:`PieceStream`: the number of 8-connected pieces of every label. Each band's runs are
  joined inside the band by :func:`.mask_pieces._join_runs` (the kernel of
  :func:`.mask_pieces.piece_counts`, not a copy), and the pieces that touch the band's top row
  are joined to the pieces still open at the previous band's bottom row, with the same reach
  (:data:`.masks.binary.STRUCTURE`); each join of two pieces counted apart takes one from
  their label's count (a streamed union: only the pieces of one row are carried over);
- :class:`PairStream`: for two masks of one plane, the pixels each pair of nonzero labels
  shares, and the pixels where both carry the same label (:func:`.mask_pairs.pair_overlaps`
  turns them into :func:`.mask_scan.pair_counts`' arrays);
- :class:`LabelRange`: the smallest and largest value of a plane, so that its label check
  (:func:`.masks.check_labels`) is decided, and worded, on the whole plane.

Nothing here reads or writes a file.
"""

from __future__ import annotations

import numpy as np
from scipy.sparse import coo_matrix
from scipy.sparse.csgraph import connected_components

from .mask_pieces import _corner_reach, _join_runs, _runs

__all__ = ["PAIR_SHIFT", "LabelRange", "PairStream", "PieceStream", "Tally"]

PAIR_SHIFT = 31
"""A pair of labels is one ``int64`` key, ``child << 31 | parent`` (labels are below 2**31)."""


class Tally:
    """Integer sums per ``int64`` key, merged exactly as bands are added."""

    def __init__(self) -> None:
        self.keys = np.zeros(0, dtype=np.int64)
        self.values = np.zeros(0, dtype=np.int64)

    def add(self, keys: np.ndarray, values: np.ndarray) -> None:
        """Add ``values`` to the sums of ``keys`` (a key may repeat)."""
        if keys.size == 0:
            return
        keys = np.concatenate((self.keys, np.asarray(keys, dtype=np.int64)))
        values = np.concatenate((self.values, np.asarray(values, dtype=np.int64)))
        order = np.argsort(keys, kind="stable")
        keys, values = keys[order], values[order]
        starts = np.flatnonzero(np.r_[True, keys[1:] != keys[:-1]])
        self.keys, self.values = keys[starts], np.add.reduceat(values, starts)

    @property
    def nbytes(self) -> int:
        """The bytes the sums hold."""
        return self.keys.nbytes + self.values.nbytes


class LabelRange:
    """The smallest and largest value of a plane fed by bands, and its stored pixel type."""

    def __init__(self) -> None:
        self.low: np.generic | None = None
        self.high: np.generic | None = None
        self.dtype: np.dtype | None = None

    def add(self, band: np.ndarray) -> None:
        """Add a band's values (of any pixel type; a float band is the label check's to refuse)."""
        self.dtype = band.dtype
        if band.size == 0 or band.dtype.kind not in "biuf":
            return
        low, high = band.min(), band.max()
        self.low = low if self.low is None or low < self.low else self.low
        self.high = high if self.high is None or high > self.high else self.high

    def extremes(self) -> np.ndarray:
        """Return the plane's smallest and largest value as an array of its pixel type.

        :func:`.masks.check_labels` decides on, and words, these exactly as on the whole plane:
        it reads only the pixel type, the minimum and the maximum.
        """
        dtype = self.dtype if self.dtype is not None else np.dtype(np.uint8)
        if self.low is None:
            return np.zeros(0, dtype=dtype)
        return np.array([self.low, self.high], dtype=dtype)

    def valid(self) -> bool:
        """Return True while the values seen are labels (integers or booleans, 0 to 2**31 - 1)."""
        if self.dtype is not None and self.dtype.kind not in "biu":
            return False
        if self.low is None or self.dtype.kind == "b":
            return True
        return int(self.low) >= 0 and int(self.high) <= np.iinfo(np.int32).max


class PieceStream:
    """The 8-connected pieces of every label of one plane, fed by full-width bands in order.

    The open pieces are those touching the bottom row of the last band: their runs (first and
    last column, label) and, per run, its open piece. A new band's pieces that touch one of
    them are the same piece; each such join of pieces counted apart takes one from the count.
    """

    def __init__(self) -> None:
        self.reach = _corner_reach()
        self.tally = Tally()
        self._open: tuple[np.ndarray, np.ndarray, np.ndarray, np.ndarray] | None = None
        self._open_labels = np.zeros(0, dtype=np.int64)

    def add(self, band: np.ndarray) -> None:
        """Add the next band (the rows just below the previous one, the plane's full width)."""
        rows, width = band.shape
        first = band != 0
        first[:, 1:] &= band[:, 1:] != band[:, :-1]
        starts, ends, label = _runs(band, first, self.reach)
        del first
        piece = _join_runs(starts, ends, label, width + 2, self.reach)
        pieces = int(piece.max(initial=-1)) + 1
        piece_label = np.zeros(pieces, dtype=np.int64)
        piece_label[piece] = label
        self.tally.add(piece_label, np.ones(pieces, dtype=np.int64))
        top = starts < width + 2
        last = starts >= (rows - 1) * (width + 2)
        offset = (rows - 1) * (width + 2)
        component = self._join_open(
            (starts[top], ends[top], label[top].astype(np.int64), piece[top]),
            piece_label,
        )
        bottom = component[len(self._open_labels) + piece[last]]
        kept, open_piece = np.unique(bottom, return_inverse=True)
        open_labels = np.zeros(kept.size, dtype=np.int64)
        open_labels[open_piece] = label[last]
        self._open = (
            (starts[last] - offset).astype(np.int64),
            (ends[last] - offset).astype(np.int64),
            label[last].astype(np.int64),
            open_piece.astype(np.int64),
        )
        self._open_labels = open_labels

    def _join_open(
        self, top: tuple[np.ndarray, np.ndarray, np.ndarray, np.ndarray], piece_label: np.ndarray
    ) -> np.ndarray:
        """Join the band's top-row runs to the open runs; return every node's joined piece.

        Nodes are the open pieces, then the band's pieces. Each joined group of ``n`` nodes
        takes ``n - 1`` from its label's count.
        """
        opened = len(self._open_labels)
        nodes = opened + piece_label.size
        below, above = np.zeros(0, np.int64), np.zeros(0, np.int64)
        if self._open is not None and opened:
            o_starts, o_ends, o_label, o_piece = self._open
            t_starts, t_ends, t_label, t_piece = top
            low = np.searchsorted(o_ends, t_starts - self.reach, side="left")
            high = np.searchsorted(o_starts, t_ends + self.reach, side="right")
            touching = np.maximum(high - low, 0)
            run = np.repeat(np.arange(t_starts.size), touching)
            shift = np.cumsum(touching) - touching - low
            other = np.arange(int(touching.sum())) - np.repeat(shift, touching)
            same = t_label[run] == o_label[other]
            below, above = opened + t_piece[run[same]], o_piece[other[same]]
        graph = coo_matrix((np.ones(below.size, bool), (below, above)), shape=(nodes, nodes))
        component = connected_components(graph, directed=False)[1]
        sizes = np.bincount(component)
        joined = np.flatnonzero(sizes > 1)
        if joined.size:  # a joined group holds one label: any node's
            group_label = np.zeros(sizes.size, dtype=np.int64)
            group_label[component] = np.concatenate((self._open_labels, piece_label))
            self.tally.add(group_label[joined], -(sizes[joined] - 1))
        return component

    def counts(self) -> tuple[np.ndarray, np.ndarray]:
        """Return the sorted nonzero labels (``int64``) and the pieces of each (``int64``)."""
        return self.tally.keys, self.tally.values

    @property
    def nbytes(self) -> int:
        """The bytes the counts and the open runs hold."""
        carried = sum(a.nbytes for a in self._open) if self._open is not None else 0
        return self.tally.nbytes + carried + self._open_labels.nbytes


class PairStream:
    """The overlaps of two masks of one plane, fed by the same bands of both.

    The pixels each pair of nonzero labels shares, and the pixels where both carry the same
    nonzero label.
    """

    def __init__(self) -> None:
        self.shared = Tally()
        self.same_label = 0

    def add(self, first: np.ndarray, second: np.ndarray) -> None:
        """Add the same band of both masks."""
        on = first != 0
        self.same_label += int(np.count_nonzero(first[on] == second[on]))
        both = on & (second != 0)
        del on
        keys = first[both].astype(np.int64) << PAIR_SHIFT
        keys |= second[both].astype(np.int64)
        del both
        keys, counts = np.unique(keys, return_counts=True)
        self.shared.add(keys, counts)

    @property
    def nbytes(self) -> int:
        """The bytes the sums hold."""
        return self.shared.nbytes


def label_sizes(band: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    """Return a band's nonzero labels (``int64``) and their numbers of pixels (``int64``)."""
    labels, sizes = np.unique(band[band != 0], return_counts=True)
    return labels.astype(np.int64), sizes.astype(np.int64)
