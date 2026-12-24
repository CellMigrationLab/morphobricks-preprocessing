"""Distance of every object pixel to its object's edge: one implementation (contract §16).

The edge of an object is the nearest pixel outside it: the background or another object. Whether
the outside of the image counts too is the caller's choice, ``border_is_edge``, without a default,
since the measurements that use these distances differ on it.

The distances are those of SciPy's exact transform, one object at a time in its own box.
"""

from __future__ import annotations

from collections.abc import Sequence

import numpy as np
from numpy.typing import ArrayLike
from scipy import ndimage

from .border_rule import checked_labels
from .object_paths import checked_spacing

_SCATTERED = 16  # a box this many times its object's pixels is measured piece by piece


def _measure(
    result: np.ndarray, numbers: np.ndarray, sizes: tuple[float, float], *, split: bool = True
) -> None:
    """Write into ``result`` the distances of every object of ``numbers`` (above 0).

    Each object is measured in its own box, one pixel wider where the image goes on. A mostly
    empty box is measured one 8-connected piece at a time, so memory does not follow the distance
    between the pieces. The values are the same: the outside pixel nearest to a piece touches it.
    """
    for number, box in enumerate(ndimage.find_objects(numbers), start=1):
        if box is None:  # a number no object has
            continue
        wide = tuple(slice(max(side.start - 1, 0), side.stop + 1) for side in box)
        inside = numbers[wide] == number
        if split and inside.size > _SCATTERED * np.count_nonzero(inside):
            pieces, _ = ndimage.label(inside, np.ones((3, 3), dtype=bool))
            _measure(result[wide], pieces, sizes, split=False)
        elif inside.all():  # the object covers the image, and the border is no edge
            result[wide] = np.inf
        else:
            result[wide][inside] = ndimage.distance_transform_edt(inside, sampling=sizes)[inside]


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
    ring = int(border_is_edge)  # background around the image, when its border is an edge
    if int(mask.max()) > mask.size:  # numbered 1, 2, ..., or the search below would list them all
        labels = np.unique(mask)
        mask = np.searchsorted(labels, mask) + int(labels[0] != 0)
    numbers = np.pad(mask.astype(np.int64, copy=False), ring)
    result = np.zeros(numbers.shape)
    _measure(result, numbers, sizes)
    return result[ring : ring + mask.shape[0], ring : ring + mask.shape[1]].copy()
