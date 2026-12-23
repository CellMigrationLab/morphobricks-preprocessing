"""The exact squared Euclidean distance transform of stacked masks, in whole numbers.

One pass down the columns gives each pixel's distance ``g`` to the nearest pixel outside, above or
below; the row pass then gives ``d^2(c) = min_c' (c - c')^2 + g(c')^2``. Where every ``g`` is short
the row pass compares each column with its neighbours, near to far; elsewhere it takes the lower
envelope of parabolas (Felzenszwalb and Huttenlocher), for all rows at once, with exact
comparisons of the parabolas' intersections. Both give the same integers.

:mod:`.object_edges` is the only caller: it stacks the objects and holds the rules.
"""

from __future__ import annotations

import numpy as np

_NEAR = 512  # columns apart up to which direct comparison is faster than the envelope
_BLOCK_CELLS = 1 << 15  # pixels compared together: int32 arrays that stay in the cache
_CHECK_EVERY = 8  # columns between two tests of whether the search can stop


def column_distances(columns: np.ndarray, far: int = 0) -> np.ndarray:
    """Distance of each ``True`` pixel to the nearest ``False`` one in its image column.

    ``columns`` is the stacked image transposed (one image column per row, contiguous). Every
    such row starts and ends with ``False`` (the stacked images' margins), or ``far`` is the
    distance beyond the image where a column has no ``False`` pixel on one side.
    """
    length = columns.shape[1]
    dtype = np.int32 if length < np.iinfo(np.int32).max else np.int64
    index = np.arange(length, dtype=dtype)[None, :]
    above = np.maximum.accumulate(np.where(columns, dtype(-1 - far), index), axis=1)
    below = np.minimum.accumulate(np.where(columns, dtype(length + far), index)[:, ::-1], axis=1)
    distance = np.minimum(index - above, below[:, ::-1] - index)
    distance[~columns] = 0
    return distance.astype(np.int64)


class _Envelope:
    """Lower envelopes of parabolas for many rows at once, columns added left to right.

    Arrays are column-major (``[column, row]``) and addressed by flat index so each step is
    contiguous. Intersections are kept as exact fractions ``z_num / z_den`` (``z_den > 0``).
    """

    def __init__(self, squared: np.ndarray) -> None:
        n_cols, n_rows = squared.shape
        self.n_rows = n_rows
        self.rows = np.arange(n_rows, dtype=np.int64)
        self.squared = squared.reshape(-1)
        weight = squared + (np.arange(n_cols, dtype=np.int64) ** 2)[:, None]
        kind = squared.dtype  # int64, or float64 when the two pixel sizes differ
        self.weight = weight.reshape(-1)
        self.apex = np.zeros(n_cols * n_rows, dtype=np.int64)
        self.z_num = np.zeros((n_cols + 1) * n_rows, dtype=kind)
        self.z_den = np.ones((n_cols + 1) * n_rows, dtype=np.int64)
        self.top = np.zeros(n_rows, dtype=np.int64)

    def _intersection(self, q: int, rows: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
        """Where the parabola of column ``q`` meets the top one of ``rows``, as a fraction."""
        vertex = self.apex[self.top[rows] * self.n_rows + rows]
        num = self.weight[q * self.n_rows + rows] - self.weight[vertex * self.n_rows + rows]
        return num, 2 * (q - vertex)

    def _hidden(self, rows: np.ndarray, num: np.ndarray, den: np.ndarray) -> np.ndarray:
        """Whether the top parabola of each row is hidden (intersection left of its start)."""
        at = self.top[rows] * self.n_rows + rows
        return (self.top[rows] > 0) & (num * self.z_den[at] <= self.z_num[at] * den)

    def add(self, q: int) -> None:
        """Add the parabola of column ``q`` to every row, dropping the ones it hides."""
        num, den = self._intersection(q, self.rows)
        pending = np.flatnonzero(self._hidden(self.rows, num, den))
        while pending.size:
            self.top[pending] -= 1
            num[pending], den[pending] = self._intersection(q, pending)
            pending = pending[self._hidden(pending, num[pending], den[pending])]
        self.top += 1
        at = self.top * self.n_rows + self.rows
        self.apex[at], self.z_num[at], self.z_den[at] = q, num, den

    def evaluate(self) -> np.ndarray:
        """Return the envelope of every row at every column, ``[column, row]``."""
        n_cols = self.apex.size // self.n_rows
        last, level = self.top, np.zeros(self.n_rows, dtype=np.int64)
        result = np.empty(n_cols * self.n_rows, dtype=self.squared.dtype)
        for q in range(n_cols):
            rows = self.rows
            while rows.size:
                at = np.minimum(level[rows] + 1, n_cols) * self.n_rows + rows
                ahead = (level[rows] < last[rows]) & (self.z_num[at] < q * self.z_den[at])
                rows = rows[ahead]
                level[rows] += 1
            vertex = self.apex[level * self.n_rows + self.rows]
            result[q * self.n_rows : (q + 1) * self.n_rows] = (q - vertex) ** 2 + self.squared[
                vertex * self.n_rows + self.rows
            ]
        return result.reshape(n_cols, self.n_rows)


def envelope(squared: np.ndarray) -> np.ndarray:
    """``min_c' (c - c')^2 + squared[c', r]`` at every ``[c, r]`` (column-major; int64: exact)."""
    parabolas = _Envelope(squared)
    for q in range(1, squared.shape[0]):
        parabolas.add(q)
    return parabolas.evaluate()


def _near_minimum(squared: np.ndarray, reach: int) -> np.ndarray:
    """Return :func:`envelope` of int32 ``squared`` by comparing columns up to ``reach`` apart.

    ``reach`` is at least the largest distance. A column ``k`` away gives at least ``k ** 2``, so
    the search stops once no pixel is farther than that.
    """
    nearest = squared.copy()
    raised = np.empty_like(squared)
    for k in range(1, min(reach, squared.shape[0] - 1) + 1):
        if k % _CHECK_EVERY == 1 and k * k >= nearest.max():
            break
        np.add(squared, k * k, out=raised)
        np.minimum(nearest[k:], raised[:-k], out=nearest[k:])
        np.minimum(nearest[:-k], raised[k:], out=nearest[:-k])
    return nearest


def row_pass(distance: np.ndarray) -> np.ndarray:
    """Return the squared distances ``[column, row]`` from the column distances (int64).

    Rows whose distances are all short compare neighbouring columns directly, in int32 and in
    blocks that stay in the processor's cache; the others take :class:`_Envelope`. Both are exact
    on integers, so the choice changes the time only. ``distance`` is best contiguous by column.
    """
    n_cols, n_rows = distance.shape
    result = np.empty((n_cols, n_rows), dtype=np.int64)
    block = max(_BLOCK_CELLS // n_cols, 1)
    far = []
    for lo in range(0, n_rows, block):
        rows = slice(lo, lo + block)
        reach = int(distance[:, rows].max())
        if reach > _NEAR:
            far.append(np.arange(lo, min(lo + block, n_rows)))
            continue
        result[:, rows] = _near_minimum(distance[:, rows].astype(np.int32) ** 2, reach)
    if far:
        rows = np.concatenate(far)
        result[:, rows] = envelope(np.ascontiguousarray(distance[:, rows]) ** 2)
    return result
