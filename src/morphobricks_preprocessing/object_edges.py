"""Distance of every object pixel to its object's edge: one implementation (contract §16).

The edge of an object is the nearest pixel outside it: the background or another object. Whether
the outside of the image counts too is the caller's choice, ``border_is_edge``, without a default,
since the measurements that use these distances differ on it.

The distances are those of SciPy's exact transform, one object at a time in its own box.
"""

from __future__ import annotations

from collections.abc import Iterator, Sequence

import numpy as np
from numpy.typing import ArrayLike
from scipy import ndimage

from .border_rule import checked_labels
from .object_paths import checked_spacing

_SCATTERED = 16  # a box this many times its object's pixels is measured piece by piece


def _objects(mask: np.ndarray) -> Iterator[tuple[np.ndarray, np.ndarray]]:
    """Return the rows and the columns of the pixels of each object of a checked mask."""
    place = np.flatnonzero(mask)
    if not place.size:
        return
    labels = mask.reshape(-1)[place]
    if mask.dtype != bool:
        order = np.argsort(labels, kind="stable")
        place, labels = place[order], labels[order]
    rows, cols = np.divmod(place, mask.shape[1])
    starts = np.flatnonzero(np.r_[True, labels[1:] != labels[:-1], True])
    for lo, hi in zip(starts[:-1], starts[1:], strict=True):
        yield rows[lo:hi], cols[lo:hi]


def _pieces(rows: np.ndarray, cols: np.ndarray) -> Iterator[tuple[int, int, np.ndarray]]:
    """Return the first row, the first column and the filled box of each piece to measure.

    An object is one piece, unless its box is mostly empty: its 8-connected parts then have a box
    each, so memory does not follow the distance between them. The values are the same: the
    outside pixel nearest to a part touches that part.
    """
    top, left = int(rows.min()), int(cols.min())
    inside = np.zeros((int(rows.max()) - top + 1, int(cols.max()) - left + 1), dtype=bool)
    inside[rows - top, cols - left] = True
    if inside.size <= _SCATTERED * rows.size:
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
        True: a pixel beyond the image counts as outside, so a pixel on the image border is one
        pixel from the edge. False: only pixels of the image count, so an object cut by the
        border has no edge there.

    Returns
    -------
    numpy.ndarray
        float64, of the mask's shape, 0 in the background: the values of
        ``scipy.ndimage.distance_transform_edt`` with ``sampling=spacing``, object by object.
        With ``spacing=(1, 1)``, ``numpy.rint(distances**2)`` is the exact whole-number square.
        Infinite for every pixel of an object that covers the whole image when its border is no
        edge.

    Raises
    ------
    ValueError
        If the mask fails :func:`.border_rule.checked_labels`, ``spacing`` is not two finite
        numbers above 0, or ``border_is_edge`` is not True or False.
    """
    if not isinstance(border_is_edge, (bool, np.bool_)):
        raise ValueError(f"border_is_edge must be True or False; got {border_is_edge!r}.")
    sizes = checked_spacing(spacing)
    mask = checked_labels(objects, "objects")
    result = np.zeros(mask.shape)
    for rows, cols in _objects(mask):
        for top, left, piece in _pieces(rows, cols):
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
