"""Where each object of a label plane is: its centre and its box, in pixels."""

from __future__ import annotations

from typing import NamedTuple

import numpy as np


class ObjectPlaces(NamedTuple):
    """The objects of one plane in label order, one array per column.

    ``center_y`` and ``center_x`` are the mean row and column of an object's pixels (the centre
    of the first pixel is 0). The box is half-open, as the bounds of every window of this package:
    rows ``y0`` to ``y1 - 1``, columns ``x0`` to ``x1 - 1``.
    """

    label: np.ndarray
    center_y: np.ndarray
    center_x: np.ndarray
    y0: np.ndarray
    y1: np.ndarray
    x0: np.ndarray
    x1: np.ndarray


def object_places(labels: np.ndarray) -> ObjectPlaces:
    """Return the place of every object (a label above 0) of a ``(Y, X)`` plane."""
    places = np.nonzero(labels)
    found, number, pixels = np.unique(labels[places], return_inverse=True, return_counts=True)
    centres, boxes = [], []
    for along in places:
        first = np.full(found.size, labels.size, np.int64)
        last = np.zeros(found.size, np.int64)
        np.minimum.at(first, number, along)
        np.maximum.at(last, number, along + 1)
        centres.append(np.bincount(number, along, found.size) / pixels)
        boxes += [first, last]
    return ObjectPlaces(found.astype(np.int64), *centres, *boxes)


__all__ = ["ObjectPlaces", "object_places"]
