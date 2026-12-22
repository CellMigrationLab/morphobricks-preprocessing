"""Whether an H&E image shows bare glass, and what a tissue mask's user is warned of.

The rules that take the glass's colour from the image (v2, v3) always find one: in an image that
is tissue from edge to edge it is the colour of the palest tissue, which is then left out as if
it were empty. :func:`shows_glass` tells the two apart from the plane's exact joint histogram, so
both routes of a mask give the same answer. It is a warning only: the mask is the same with it.

**How.** Glass is one colour, tissue is not. The image shows glass when some narrow band of
``R + G + B`` (:data:`BAND` on each side of a level) holds at least :data:`SHARE` of the pixels
and, within it, each channel varies by less than :data:`SPREAD` (from its 10th to its 90th
percentile, as a share of its median); or when that share of the pixels is pure white. Chosen on
512 px crops of three public cores and one slide (design he-tissue-mask, v3): the glass there
varies by 0.4 to 4.8 %, the most uniform tissue by 4.6 %.
"""

from __future__ import annotations

from collections.abc import Mapping

import numpy as np

BAND = 0.02
"""Half the width of the band looked at, as a share of its middle level."""
SHARE = 0.01
"""The least share of the image that counts as glass: less does not show its colour."""
SPREAD = 0.04
"""The most a channel of the glass varies, as a share of its median."""
NEARLY_ALL = 0.95
"""The kept share from which the user is told that nearly the whole image is kept."""


def _at(counts: np.ndarray, share: float) -> int:
    """Return the value below or at which ``share`` of the pixels lie, from their counts."""
    cumulative = np.cumsum(counts)
    return int(np.searchsorted(cumulative, share * cumulative[-1]))


def shows_glass(joint: np.ndarray) -> bool:
    """Return True when a plane shows bare glass, from its exact joint histogram.

    ``joint`` is :func:`.he_tissue_rule.joint_histogram` of the whole plane, or the sum of its
    windows'. Counting only: no pixel is read.
    """
    sums = joint[0].sum(axis=1, dtype=np.int64)
    top = len(sums) - 1
    pixels = int(sums.sum())
    white = int(joint[0, top, -1])  # pixels at 255 in the three channels
    if white >= SHARE * pixels:
        return True
    sums[top] -= white
    before = np.concatenate(([0], np.cumsum(sums)))
    levels = np.arange(top + 1)
    low = np.ceil(levels * (1 - BAND)).astype(int)
    high = np.minimum(np.floor(levels * (1 + BAND)).astype(int), top)
    held = before[high + 1] - before[low]
    for level in np.flatnonzero(held >= max(1, SHARE * pixels)):
        first, last = low[level], high[level]
        if held[level] < held[first : last + 1].max():
            continue  # the slope of a taller neighbour, not a peak
        bands = joint[:, first : last + 1].sum(axis=1, dtype=np.int64)
        if last == top:
            bands[:, -1] -= white
        spreads = ((_at(b, 0.9) - _at(b, 0.1)) / max(_at(b, 0.5), 1) for b in bands)
        if max(spreads) < SPREAD:
            return True
    return False


class Warned:
    """The ``warnings`` of a computed mask: its ``fractions`` and whether glass was found."""

    fractions: Mapping[str, float]
    glass_found: bool | None

    @property
    def warnings(self) -> tuple[str, ...]:
        """What to look at before using the mask (:func:`tissue_warnings`)."""
        return tissue_warnings(self.fractions, self.glass_found)


def tissue_warnings(fractions: Mapping[str, float], glass: bool | None) -> tuple[str, ...]:
    """Return what to look at before using a mask, in plain sentences (none when all is well).

    ``glass`` is :func:`shows_glass` of its image, or None for a rule that does not look for the
    glass (v1). Never a refusal: an image that is all tissue is kept whole, rightly.
    """
    found = []
    if fractions["kept"] >= NEARLY_ALL:
        found.append(
            f"Nearly the whole image is kept ({100 * fractions['kept']:.1f} %). That is right "
            "only if it shows almost no empty glass. A white border, strong glare or uneven light "
            "can make the glass count as tissue: check this mask before you use it."
        )
    if glass is False:
        found.append(
            "No clear area of bare glass was found in this image, so its palest tissue may be "
            "left out as if it were glass. Check this mask before you use it. It is "
            "safer to image an area that includes some empty glass."
        )
    return tuple(found)
