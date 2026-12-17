"""The neighbour pairs and Laplacian centres of a plane that cross a block edge (contract §19).

:class:`.image_qc_sums.BlockSums` sums the pixel pairs and the Laplacian centres that lie
inside one block. A plane read in blocks also has pairs whose two pixels lie in two blocks,
and centres whose neighbours do; :class:`Seams` sums those, so that the blocks together give
every pair and every centre of the whole plane exactly once, whatever the blocks.

The blocks come in raster order: bands of rows from the top, each band's blocks from the left,
every block of a band as high as the band. Each pair or centre is summed when the last of its
pixels arrives. For that, :class:`Seams` keeps the last :data:`CONTEXT` rows above the
current band over the plane's whole width (``hist``) and the last :data:`CONTEXT` columns of
the current band to the left of the block (``left``), as the pixel type: ``2 * CONTEXT`` rows
of the plane's width and ``CONTEXT`` columns of the band (:func:`seam_memory`).

For an ``exact`` pixel type (:func:`.image_qc_sums.exact_dtype`) the sums are taken in
``int64`` and returned as Python integers, so they are exact.
"""

from __future__ import annotations

from collections.abc import Sequence

import numpy as np

CONTEXT = 16
"""Rows above the band and columns left of the block that are kept: the longest lag."""
PAIR = tuple[int, float | int, float | int, float | int, float | int, float | int]
"""``n`` and the sums of ``a``, ``b``, ``a²``, ``b²`` and ``ab`` of ``n`` pairs."""
CENTRES = tuple[int, float | int, float | int]
"""``n`` and the sums of the Laplacian ``L`` and of ``L²`` over ``n`` centres."""
STATE = 4 * 2**10
"""Python objects a plane read in blocks keeps between its blocks (its sums, the tile grid's,
the sample grid of its offset, the seams' record), whatever its size."""


def seam_memory(rows: int, cols: int, plane_cols: int, itemsize: int) -> int:
    """Return an upper bound of the memory :class:`Seams` holds for a block, in bytes.

    The plane's own record (:data:`STATE`), the rows kept above the band and those being kept
    for the next band (``CONTEXT`` rows of the plane's width each, as the pixel type), the
    columns kept left of the block (the old and the new ones while they are replaced), and the
    float64 or ``int64`` copies summed, one offset at a time: two strips of ``CONTEXT`` rows of
    the block's width, or of ``CONTEXT`` columns of its rows, and the rows and columns of the
    Laplacian centres with their temporaries (measured with ``tracemalloc``,
    ``tests/test_image_qc_memory.py``).

    Parameters
    ----------
    rows, cols
        The block's (rows, columns) as summed (stored orientation).
    plane_cols
        The plane's columns in the same orientation.
    itemsize
        Bytes per pixel.
    """
    kept = 2 * CONTEXT * (plane_cols + rows) * itemsize
    pairs = max(cols * (CONTEXT + min(rows, CONTEXT)), 2 * CONTEXT * rows)
    centres = 8 * (cols + rows + 4)
    return STATE + kept + 8 * (pairs + centres)


class Seams:
    """Sums the pairs and Laplacian centres that cross the edges of a plane's blocks.

    Parameters
    ----------
    shape
        The plane's (rows, columns) in the orientation of the blocks.
    dtype
        Its pixel type.
    ref
        The constant subtracted from every pixel before a pair is summed (the plane's
        accumulators are relative to it).
    exact
        Whether the sums are exact integers.
    keys
        The pair offsets ``(dy, dx)`` summed: ``(0, k)`` or ``(k, 0)`` with ``k`` at most
        :data:`CONTEXT`.
    """

    def __init__(
        self,
        shape: tuple[int, int],
        dtype: np.dtype,
        ref: float | int,
        exact: bool,
        keys: Sequence[tuple[int, int]],
    ) -> None:
        self.height, self.width = shape
        self.dtype = np.dtype(dtype)
        self.ref, self.exact, self.keys = ref, exact, tuple(keys)
        self.top = self.bottom = 0
        self.next_x = self.width  # the first block starts a band at row 0
        self.hist = np.empty((0, self.width), self.dtype)
        self.after: np.ndarray | None = None
        self.left = np.empty((0, 0), self.dtype)

    def add(
        self, y: int, x: int, pixels: np.ndarray
    ) -> tuple[dict[tuple[int, int], PAIR], CENTRES]:
        """Return the pairs and centres that the block at ``(y, x)`` completes.

        Raises
        ------
        ValueError
            If the block is not the next one in raster order.
        """
        h, w = pixels.shape
        if y == self.top and x == self.next_x and h == self.bottom - self.top:
            pass  # the next block of the band
        elif x == 0 and self.next_x == self.width and y == self.bottom:
            self._start_band(y, h)
        else:
            raise ValueError(
                f"the QC block at row {y}, column {x} ({h} x {w} pixels) is not the next one "
                "in raster order"
            )
        if x + w > self.width or y + h > self.height:
            raise ValueError(f"the QC block at row {y}, column {x} lies outside the plane")
        pairs = {}
        for key in self.keys:
            found = self._pairs(key, y, x, pixels)
            if found[0]:
                pairs[key] = found
        centres = self._centres(y, x, pixels)
        self._keep(x, pixels)
        self.next_x = x + w
        return pairs, centres

    def _start_band(self, y: int, h: int) -> None:
        if self.after is not None:
            self.hist = self.after
        self.top, self.bottom = y, y + h
        self.after = np.empty((min(CONTEXT, y + h), self.width), self.dtype)
        self.left = np.empty((h, 0), self.dtype)

    def _keep(self, x: int, pixels: np.ndarray) -> None:
        """Keep the block's last rows for the next band and its last columns for the next block."""
        h, w = pixels.shape
        kept = self.after.shape[0]
        own = min(h, kept)
        above = kept - own
        if above:
            self.after[:above, x : x + w] = self.hist[self.hist.shape[0] - above :, x : x + w]
        self.after[above:, x : x + w] = pixels[h - own :]
        lw = self.left.shape[1]
        own = min(w, CONTEXT)
        left = np.empty((h, min(CONTEXT, lw + w)), self.dtype)
        old = left.shape[1] - own  # columns still kept from the blocks before
        left[:, :old] = self.left[:, lw - old :]
        left[:, old:] = pixels[:, w - own :]
        self.left = left

    def _values(self, part: np.ndarray) -> np.ndarray:
        return np.subtract(part, self.ref, dtype=np.int64 if self.exact else np.float64)

    def _number(self, value: np.generic) -> float | int:
        return int(value) if self.exact else float(value)

    def _pair_sums(self, a: np.ndarray, b: np.ndarray) -> PAIR:
        a, b = self._values(a), self._values(b)

        def dot(u: np.ndarray, v: np.ndarray) -> float | int:
            return self._number(np.einsum("ij,ij->", u, v))

        sa, sb = self._number(a.sum()), self._number(b.sum())
        return a.size, sa, sb, dot(a, a), dot(b, b), dot(a, b)

    def _pairs(self, key: tuple[int, int], y: int, x: int, pixels: np.ndarray) -> PAIR:
        """Return the pairs at ``key`` with their second pixel in the block, first one not."""
        dy, dx = key
        h, w = pixels.shape
        empty = (0,) + (self._number(0),) * 5
        if dy == 0:  # first pixel in the columns kept left of the block, same rows
            lw = self.left.shape[1]
            first = range(max(x - dx, x - lw), min(x, x + w - dx))
            if not first:
                return empty
            a = self.left[:, first.start - (x - lw) : first.stop - (x - lw)]
            return self._pair_sums(a, pixels[:, first.start + dx - x : first.stop + dx - x])
        k = self.hist.shape[0]  # first pixel in the rows kept above the band, same columns
        second = range(max(0, dy - k), min(h, dy))
        if not second:
            return empty
        a = self.hist[k + second.start - dy : k + second.stop - dy, x : x + w]
        return self._pair_sums(a, pixels[second.start : second.stop])

    def _centres(self, y: int, x: int, pixels: np.ndarray) -> CENTRES:
        """Return the Laplacian centres whose last pixel is in the block but not all four."""
        h, w = pixels.shape
        k, lw = self.hist.shape[0], self.left.shape[1]
        found = []
        if k >= 2:  # the last row above the band: its lower neighbour is in the block
            cols = slice(max(x, 1), min(x + w, self.width - 1))
            if cols.start < cols.stop:
                row = self._values(self.hist[k - 1, cols.start - 1 : cols.stop + 1])
                up = self._values(self.hist[k - 2, cols])
                down = self._values(pixels[0, cols.start - x : cols.stop - x])
                found.append(up + down + row[:-2] + row[2:] - 4 * row[1:-1])
        l2 = min(2, lw)
        base = x - l2
        if y >= 1 and h >= 2:  # the band's first row, from the column left of the block
            start, stop = max(x - 1, 1), x + w - 1
            if start < stop:
                rows = [
                    self._values(np.concatenate((self.left[r, lw - l2 :], pixels[r])))
                    for r in (0, 1)
                ]
                up = self._values(self.hist[k - 1, base : x + w])
                a, b = start - base, stop - base
                row, below = rows
                found.append(
                    up[a:b] + below[a:b] + row[a - 1 : b - 1] + row[a + 1 : b + 1] - 4 * row[a:b]
                )
        if h >= 3:  # the column left of the block and its first column, below the first row
            strip = self._values(
                np.concatenate((self.left[:, lw - l2 :], pixels[:, : min(2, w)]), axis=1)
            )
            for col in (x - 1, x):
                if col >= 1 and col + 1 < x + w and col - 1 >= base:
                    j = col - base
                    found.append(
                        strip[:-2, j]
                        + strip[2:, j]
                        + strip[1:-1, j - 1]
                        + strip[1:-1, j + 1]
                        - 4 * strip[1:-1, j]
                    )
        if not found:
            return 0, self._number(0), self._number(0)
        values = np.concatenate(found)
        return (
            values.size,
            self._number(values.sum()),
            self._number(np.einsum("i,i->", values, values)),
        )
