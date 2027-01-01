"""Where each object of a label plane is: its centre and its box, in pixels."""

from __future__ import annotations

from collections.abc import Iterable
from typing import NamedTuple

import numpy as np


class ObjectPlaces(NamedTuple):
    """The objects of one plane in label order, one array per column.

    ``center_y`` and ``center_x`` are the mean row and column of an object's pixels (the centre
    of the first pixel is 0). The box is half-open, as the bounds of every window of this package:
    rows ``y0`` to ``y1 - 1``, columns ``x0`` to ``x1 - 1``.
    """

    label_id: np.ndarray
    center_y: np.ndarray
    center_x: np.ndarray
    y0: np.ndarray
    y1: np.ndarray
    x0: np.ndarray
    x1: np.ndarray


def object_places(bands: Iterable[tuple[int, np.ndarray]]) -> ObjectPlaces:
    """Return the place of every object (a label above 0) of a plane given in bands of rows.

    Each band is the row it starts at and its ``(rows, X)`` labels.
    """
    parts = []
    for top, labels in bands:
        y, x = np.nonzero(labels)
        found = labels[y, x].astype(np.int64)
        y += top
        parts.append(_gathered(found, None, y, x, y, y, x, x))
    found, pixels, y, x, y0, y1, x0, x1 = _gathered(*map(np.concatenate, zip(*parts, strict=True)))
    return ObjectPlaces(found, y / pixels, x / pixels, y0, y1 + 1, x0, x1 + 1)


def _gathered(labels: np.ndarray, *values: np.ndarray | None) -> tuple[np.ndarray, ...]:
    """Return each label once, with its pixels, sums of y and x, and first and last y and x."""
    found, number = np.unique(labels, return_inverse=True)
    sums = [np.bincount(number, each, found.size) for each in values[:3]]
    ends = []
    for each, end in zip(values[3:], [np.minimum, np.maximum] * 2, strict=True):
        ends.append(np.zeros(found.size, np.int64))
        ends[-1][number] = each  # one of its values, to start from
        end.at(ends[-1], number, each)
    return found, *sums, *ends


__all__ = ["ObjectPlaces", "object_places"]
