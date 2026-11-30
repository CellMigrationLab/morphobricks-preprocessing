"""The border rule: which objects of a mask touch the image border (Spec ADR 0012 FP9).

One implementation for every brick that removes border objects (CellPatcher's cell scan,
MorphoFeature's assembly, MorphoObjects' and MorphoEmbed's own entries), under the one setting
``keep_border_objects`` (default ``false``, a Spec default: ADR 0007's closed list,
:data:`.entry_settings.SPEC_DEFAULTS`). Moved from CellPatcher's ``object_geometry`` (its
``border_labels`` and its label check ``_checked_mask``), unchanged: the same labels, the same
refusals, byte for byte (ADR 0012 T8, ``tests/test_border_rule.py``). No brick tests the edge
itself.
"""

from __future__ import annotations

import numpy as np
from numpy.typing import ArrayLike

from .masks import check_labels


def checked_labels(labels: ArrayLike, name: str = "the mask") -> np.ndarray:
    """Return a 2-D instance mask as an array, after preprocessing's label check.

    Raises
    ------
    ValueError
        If the mask is not 2-D, has no pixel, or fails :func:`.masks.check_labels` (labels that
        are not whole numbers, negative, or above int32).
    """
    mask = np.asarray(labels)
    if mask.ndim != 2:
        raise ValueError(
            f"{name} must be a 2D instance mask (Y, X); got {mask.ndim} dimensions, "
            f"shape {mask.shape}."
        )
    if mask.size == 0:
        raise ValueError(f"{name} is empty (shape {mask.shape}).")
    check_labels(mask, name)
    return mask


def border_labels(labels: ArrayLike, name: str = "the mask") -> frozenset[int]:
    """Return the non-zero labels with at least one pixel on the image border.

    Raises
    ------
    ValueError
        As :func:`checked_labels`.
    """
    mask = checked_labels(labels, name)
    edges = np.concatenate([mask[0, :], mask[-1, :], mask[:, 0], mask[:, -1]])
    return frozenset(int(label) for label in np.unique(edges) if label != 0)
