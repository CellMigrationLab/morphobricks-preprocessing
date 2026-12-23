"""Distance of every object pixel to its object's edge: one implementation (contract §16).

The edge of an object is the nearest pixel outside it: the background or another object. Whether
the outside of the image counts too is the caller's choice, ``border_is_edge``, without a default,
since the measurements that use these distances differ on it.

Two functions, since their values differ in the last bit and each is kept exact:

- :func:`edge_squared_distances`: whole-number squared distances in pixels.
- :func:`edge_distances`: distances in the unit of the pixel sizes, in float64, by SciPy's exact
  transform, which multiplies by the pixel sizes before it squares and adds.
"""

from __future__ import annotations

import math
from collections.abc import Iterator, Sequence
from dataclasses import dataclass
from numbers import Real

import numpy as np
from numpy.typing import ArrayLike
from scipy import ndimage

from .border_rule import border_labels, checked_labels
from .object_paths import checked_spacing
from .squared_transform import column_distances, envelope, row_pass

NO_EDGE = -1
"""The squared distance in an object without an edge: it covers the whole image."""

_CELL_BUDGET = 1 << 20  # stacked pixels per batch, so memory does not follow the summed boxes
_SCATTERED = 16  # a box this many times its object's pixels is measured piece by piece


@dataclass(frozen=True)
class _Objects:
    """The pixels of a mask, object after object, in raster order inside each.

    ``place`` is each pixel's position in the raveled mask; object ``i`` holds the pixels
    ``starts[i]:starts[i + 1]`` and the inclusive box ``top, bottom, left, right`` at ``i``.
    """

    shape: tuple[int, int]
    place: np.ndarray
    rows: np.ndarray
    cols: np.ndarray
    starts: np.ndarray
    top: np.ndarray
    bottom: np.ndarray
    left: np.ndarray
    right: np.ndarray

    def pixels(self, number: int) -> slice:
        """Where the pixels of object ``number`` are."""
        return slice(int(self.starts[number]), int(self.starts[number + 1]))


def _grouped(mask: np.ndarray) -> _Objects:
    """Group the pixels of a checked mask by label."""
    place = np.flatnonzero(mask)
    labels = mask.reshape(-1)[place]
    if mask.dtype != bool:
        order = np.argsort(labels, kind="stable")
        place, labels = place[order], labels[order]
    first = np.flatnonzero(np.r_[True, labels[1:] != labels[:-1]]) if place.size else place
    rows, cols = np.divmod(place, mask.shape[1])
    starts = np.append(first, place.size)
    return _Objects(
        shape=(mask.shape[0], mask.shape[1]),
        place=place,
        rows=rows,
        cols=cols,
        starts=starts,
        top=rows[first],
        bottom=rows[starts[1:] - 1],
        left=np.minimum.reduceat(cols, first) if first.size else first,
        right=np.maximum.reduceat(cols, first) if first.size else first,
    )


def _batches(objects: _Objects) -> Iterator[np.ndarray]:
    """Return objects of similar width together, at most ``_CELL_BUDGET`` stacked pixels each.

    An object whose own box exceeds the budget is a batch alone.
    """
    classes = np.ceil(np.log2(objects.right - objects.left + 3)).astype(np.int64)
    for value in np.unique(classes):
        group = np.flatnonzero(classes == value)
        width = int((objects.right[group] - objects.left[group]).max()) + 3
        area = np.cumsum(objects.bottom[group] - objects.top[group] + 3) * width
        lo = 0
        while lo < group.size:
            base = int(area[lo - 1]) if lo else 0
            hi = max(int(np.searchsorted(area, base + _CELL_BUDGET, side="right")), lo + 1)
            yield group[lo:hi]
            lo = hi


def _batch_distances(
    objects: _Objects, batch: np.ndarray, ratio: float | None, out: np.ndarray
) -> None:
    """Write the squared distances of the objects of ``batch``, the border an edge, in ``out``."""
    heights = objects.bottom[batch] - objects.top[batch] + 3
    width = int((objects.right[batch] - objects.left[batch]).max()) + 3
    lengths = objects.starts[batch + 1] - objects.starts[batch]
    before = np.cumsum(lengths) - lengths
    where = np.repeat(objects.starts[batch] - before, lengths) + np.arange(lengths.sum())
    first_row = np.cumsum(heights) - heights
    row = objects.rows[where] + np.repeat(first_row - objects.top[batch] + 1, lengths)
    col = objects.cols[where] - np.repeat(objects.left[batch] - 1, lengths)
    columns = np.zeros((width, int(heights.sum())), dtype=bool)  # stacked images, transposed
    columns[col, row] = True
    distance = column_distances(columns)
    del columns
    used, row = np.unique(row, return_inverse=True)  # only rows that hold object pixels
    if used.size < distance.shape[1]:
        distance = np.ascontiguousarray(distance[:, used])
    if ratio is None:
        squared = row_pass(distance)
    else:  # rounded values: always the envelope
        squared = envelope(distance**2 * (ratio * ratio))
    out[where] = squared[col, row]


def _without_border(objects: _Objects, squared: np.ndarray) -> None:
    """Measure again, in place, the pixels whose nearest outside pixel is beyond the image."""
    height, width = objects.shape
    cut = (objects.top == 0) | (objects.bottom == height - 1)
    cut |= (objects.left == 0) | (objects.right == width - 1)
    for number in np.flatnonzero(cut):
        where = objects.pixels(number)
        if where.stop - where.start == height * width:
            squared[where] = NO_EDGE
            continue
        rows, cols = objects.rows[where], objects.cols[where]
        border = np.minimum(np.minimum(rows + 1, height - rows), np.minimum(cols + 1, width - cols))
        moved = np.flatnonzero(squared[where] >= border * border)  # no other pixel can change
        top, left = max(objects.top[number] - 1, 0), max(objects.left[number] - 1, 0)
        bottom = min(objects.bottom[number] + 2, height)
        right = min(objects.right[number] + 2, width)
        row, col = rows - top, cols - left
        columns = np.zeros((right - left, bottom - top), dtype=bool)
        columns[col, row] = True
        # A side beyond the image is farther than any pixel of the box, so it never wins.
        nearest = column_distances(columns, far=bottom - top + right - left)
        used, row = np.unique(row[moved], return_inverse=True)
        found = row_pass(np.ascontiguousarray(nearest[:, used]))
        squared[where.start + moved] = found[col[moved], row]


def _checked_border(border_is_edge: object) -> None:
    """Refuse a border rule that is not True or False."""
    if not isinstance(border_is_edge, (bool, np.bool_)):
        raise ValueError(f"border_is_edge must be True or False; got {border_is_edge!r}.")


def _checked_ratio(ratio: object, border_is_edge: bool) -> float | None:
    """Return ``ratio`` as a float; refuse one that is no ratio of two pixel sizes."""
    if ratio is None:
        return None
    if not border_is_edge:
        raise ValueError(
            "ratio is only taken with border_is_edge=True; for two pixel sizes where the image "
            "border is no edge, call edge_distances with the pixel height and width."
        )
    number = isinstance(ratio, Real) and not isinstance(ratio, (bool, np.bool_))
    if not (number and math.isfinite(ratio) and ratio > 0):
        raise ValueError(
            f"ratio must be a finite number above 0, pixel height / pixel width; got {ratio!r}."
        )
    return float(ratio)


def _check_with_border(with_border: object, mask: np.ndarray, border_is_edge: bool) -> None:
    """Refuse a ``with_border`` that is not needed, or cannot be the result of ``mask``."""
    if border_is_edge:
        raise ValueError("with_border is only taken with border_is_edge=False.")
    if not (
        isinstance(with_border, np.ndarray)
        and with_border.dtype == np.int64
        and with_border.shape == mask.shape
        and np.array_equal(with_border > 0, mask != 0)
    ):
        raise ValueError(
            "with_border must be what edge_squared_distances returned for the same mask with "
            "border_is_edge=True and no ratio."
        )


def edge_squared_distances(
    objects: ArrayLike,
    *,
    border_is_edge: bool,
    ratio: float | None = None,
    with_border: np.ndarray | None = None,
) -> np.ndarray:
    """Return the squared distance of every object pixel to the nearest pixel outside its object.

    Parameters
    ----------
    objects
        The instance mask ``(Y, X)``: whole-number labels, 0 the background, or true/false for
        one object.
    border_is_edge
        True: a pixel beyond the image counts as outside, so a pixel on the image border is one
        pixel from the edge. False: only pixels of the image count, so an object cut by the
        border has no edge there.
    ratio
        Pixel height / pixel width when they differ, only with ``border_is_edge=True``. Default:
        square pixels.
    with_border
        Only with ``border_is_edge=False``: what this function returned for the same mask with
        ``border_is_edge=True``, when both are needed. Only objects cut by the border are then
        measured again. It is not changed.

    Returns
    -------
    numpy.ndarray
        Of the mask's shape, 0 in the background: int64 in square pixels, exact; with ``ratio``,
        float64 in units of the pixel width, squared. :data:`NO_EDGE` (-1) for every pixel of an
        object that covers the whole image when its border is no edge.

    Raises
    ------
    ValueError
        If the mask fails :func:`.border_rule.checked_labels`, ``border_is_edge`` is not True or
        False, ``ratio`` is not a finite number above 0 or is given with
        ``border_is_edge=False``, or ``with_border`` cannot be this mask's result.
    """
    _checked_border(border_is_edge)
    ratio = _checked_ratio(ratio, bool(border_is_edge))
    mask = checked_labels(objects, "objects")
    if with_border is not None:
        _check_with_border(with_border, mask, bool(border_is_edge))
        result = with_border.copy()
        cut = np.isin(mask, list(border_labels(mask, "objects")))
        grouped = _grouped(np.where(cut, mask, 0))
        squared = result.reshape(-1)[grouped.place]
    else:
        kind = np.int64 if ratio is None else np.float64
        grouped = _grouped(mask)
        squared = np.zeros(grouped.place.size, dtype=kind)
        for batch in _batches(grouped):
            _batch_distances(grouped, batch, ratio, squared)
        result = np.zeros(mask.shape, dtype=kind)
    if not border_is_edge:
        _without_border(grouped, squared)
    result.reshape(-1)[grouped.place] = squared
    return result


def _pieces(objects: _Objects, number: int) -> Iterator[tuple[int, int, np.ndarray]]:
    """Return the first row, the first column and the filled box of each piece to measure.

    An object is one piece, unless its box is mostly empty: its 8-connected parts then have a box
    each, so memory does not follow the distance between them. The values are the same: the
    outside pixel nearest to a part touches that part.
    """
    where = objects.pixels(number)
    top, left = int(objects.top[number]), int(objects.left[number])
    shape = int(objects.bottom[number]) - top + 1, int(objects.right[number]) - left + 1
    inside = np.zeros(shape, dtype=bool)
    inside[objects.rows[where] - top, objects.cols[where] - left] = True
    if inside.size <= _SCATTERED * (where.stop - where.start):
        yield top, left, inside
        return
    parts, _ = ndimage.label(inside, np.ones((3, 3), dtype=bool))
    for part, box in enumerate(ndimage.find_objects(parts), start=1):
        yield top + box[0].start, left + box[1].start, parts[box] == part


def edge_distances(
    objects: ArrayLike, spacing: Sequence[float], *, border_is_edge: bool
) -> np.ndarray:
    """Return the distance of every object pixel to the nearest pixel outside its object.

    Parameters
    ----------
    objects
        The instance mask ``(Y, X)``: whole-number labels, 0 the background, or true/false for
        one object.
    spacing
        ``(dy, dx)``, the height and the width of a pixel; the distances are in their unit.
    border_is_edge
        As for :func:`edge_squared_distances`.

    Returns
    -------
    numpy.ndarray
        float64, of the mask's shape, 0 in the background: the values of
        ``scipy.ndimage.distance_transform_edt`` with ``sampling=spacing``, object by object.
        Infinite for every pixel of an object that covers the whole image when its border is no
        edge.

    Raises
    ------
    ValueError
        If the mask fails :func:`.border_rule.checked_labels`, ``spacing`` is not two finite
        numbers above 0, or ``border_is_edge`` is not True or False.
    """
    _checked_border(border_is_edge)
    sizes = checked_spacing(spacing)
    mask = checked_labels(objects, "objects")
    result = np.zeros(mask.shape)
    grouped = _grouped(mask)
    for number in range(grouped.top.size):
        for top, left, piece in _pieces(grouped, number):
            bottom, right = top + piece.shape[0], left + piece.shape[1]
            ring = [(1, 1), (1, 1)]  # outside pixels around the box
            if not border_is_edge:  # none beyond the image
                ring = [
                    (int(top > 0), int(bottom < mask.shape[0])),
                    (int(left > 0), int(right < mask.shape[1])),
                ]
            ringed = np.pad(piece, ring)
            if ringed.all():
                found = np.full(piece.shape, np.inf)
            else:
                found = ndimage.distance_transform_edt(ringed, sampling=sizes)
                found = found[ring[0][0] :, ring[1][0] :][: piece.shape[0], : piece.shape[1]]
            result[top:bottom, left:right][piece] = found[piece]
    return result
