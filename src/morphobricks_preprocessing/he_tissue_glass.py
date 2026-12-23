"""The colour of an H&E image's bare glass, and what a tissue mask's user is warned of.

:func:`plane_white` gives the white each rule measures a plane against, from the plane's exact
joint histogram (:func:`.he_tissue_rule.joint_histogram`), so both routes of a mask take the same.

**The glass of he_tissue_v3** (:func:`find_glass`). Glass is one colour, tissue is not. The glass
is the largest narrow peak of ``R + G + B``: a level whose band, 2 % on each side, holds at least
1 % of the pixels and more than any level near it, and in which each channel varies by less than
4 % (from its 10th to its 90th percentile, as a share of its median). The numbers are in the rule
record (``white.peak``) and were chosen on 512 px crops of three public cores and one slide: glass
varied there by 0.4 to 4.8 %, the most uniform tissue by 4.6 %. Two cares:

- **Pure white is looked at apart.** A white border, a filled background or clipped glare is
  (255, 255, 255) exactly, which is brighter than most glass. It is taken as the glass only when
  there is no narrow peak, or when the peak is nearly white itself (a saturated scan).
- **A black border or fill is a narrow peak too**: a level under 30 % of the brightest one is never
  the glass. Its pixels, (0, 0, 0) exactly, are empty space all the same (:func:`glass_share`);
  none of the nine test images has one such pixel.

Without a peak the image shows no clear glass. The colour is then that of the brightest pixels
(``white.otherwise``), often the palest tissue, and the user is warned (:func:`tissue_warnings`).
v2 has its own white, unchanged; the same search only tells whether to warn.
"""

from __future__ import annotations

from collections.abc import Mapping
from typing import Literal

import numpy as np

from .he_tissue_rule import BRIGHTNESS, GLASS_PEAK, estimates_white, white_from_histogram

NEARLY_WHITE = 0.98
"""From this share of pure white a peak is one glass with it, clipped: above the
rule's 0.965, so that the peak's own noise still counts as glass against pure white."""
NEAR_BRIGHTEST = 0.95
"""Without a peak: the share of the brightest level from which pixels are looked at."""
NEARLY_ALL = 0.95
"""The kept share from which the user is told that nearly the whole image is kept."""
UNSURE = "unsure"
"""``glass_found`` when exact white holds more pixels than the peak taken as the glass."""
White = tuple[float, float, float]
GlassFound = bool | Literal["unsure"] | None
PURE_WHITE: White = (255.0, 255.0, 255.0)


def _at(counts: np.ndarray, share: float) -> int:
    """Return the value at which ``share`` of the pixels is reached, from their counts."""
    cumulative = np.cumsum(counts)
    return int(np.searchsorted(cumulative, share * cumulative[-1]))


def _largest_peak(joint: np.ndarray, pure: int, peak: Mapping[str, float]) -> tuple | None:
    """Return the pixels in the largest narrow peak's band and its median colour, or None."""
    sums = joint[0].sum(axis=1, dtype=np.int64)
    top = len(sums) - 1
    pixels = int(sums.sum())
    darkest = peak["least_of_brightest"] * _at(sums, 0.999)
    sums[top] -= pure
    before = np.concatenate(([0], np.cumsum(sums)))
    levels = np.arange(top + 1)
    low = np.ceil(levels * (1 - peak["band"])).astype(int)
    high = np.minimum(np.floor(levels * (1 + peak["band"])).astype(int), top)
    held = before[high + 1] - before[low]
    order = np.flatnonzero(
        (held >= max(1, peak["least_share"] * pixels)) & (levels >= max(1, darkest))
    )
    for level in sorted(order, key=lambda at: (-held[at], -at)):  # the largest; the brighter of two
        first, last = low[level], high[level]
        if held[level] < held[first : last + 1].max():
            continue  # the slope of a taller neighbour, not a peak
        bands = joint[:, first : last + 1].sum(axis=1, dtype=np.int64)
        if last == top:
            bands[:, -1] -= pure
        middle = tuple(_at(band, 0.5) for band in bands)
        spreads = (_at(b, 0.9) - _at(b, 0.1) for b in bands)
        if (
            max(s / max(m, 1) for s, m in zip(spreads, middle, strict=True))
            < peak["largest_spread"]
        ):
            return int(held[level]), tuple(float(max(m, 1)) for m in middle)
    return None


def find_glass(joint: np.ndarray, peak: Mapping[str, float] = GLASS_PEAK) -> White | None:
    """Return the colour of a plane's bare glass, or None when it shows no clear glass.

    ``joint`` is the joint histogram of the whole plane, or the sum of its windows'; ``peak`` the
    rule record's ``white.peak``. Counting only: no pixel is read.
    """
    return _glass(joint, peak)[0]


def _glass(joint: np.ndarray, peak: Mapping[str, float]) -> tuple[White | None, bool]:
    """Return :func:`find_glass`'s colour, and whether more exact white was passed over for it."""
    pure = int(joint[0, -1, -1])
    found = _largest_peak(joint, pure, peak)
    if found is not None and (sum(found[1]) < NEARLY_WHITE * sum(PURE_WHITE) or pure < found[0]):
        return found[1], pure > found[0]
    if pure and pure >= peak["least_share"] * int(joint[0].sum()):
        return PURE_WHITE, False
    return (None if found is None else found[1]), False


def plane_white(
    joint: np.ndarray | None, rule: Mapping[str, object]
) -> tuple[White | None, GlassFound]:
    """Return the white a rule measures a plane against, and whether the plane shows glass.

    :data:`UNSURE` (v3): the glass taken is a peak under 98 % of white, and exact white holds more
    pixels. White filling round a pale glass and pale tissue on clipped glass look the same.

    Both are None for a rule with a fixed white (v1), whose ``joint`` is None.
    """
    if joint is None or not estimates_white(rule):
        return None, None
    count = int(joint[0].sum())
    glass, more_white = _glass(joint, GLASS_PEAK)
    if "peak" not in rule["white"]:  # v2: its own estimate, unchanged
        return white_from_histogram(joint, count), glass is not None
    if glass is not None:
        return glass, UNSURE if more_white else True
    return white_from_histogram(joint, count, NEAR_BRIGHTEST), False


def glass_share(
    pixels: np.ndarray, white: tuple[float, float, float] | None, rule: Mapping[str, object]
) -> np.ndarray | None:
    """Return :data:`BRIGHTNESS` of ``uint8`` ``(3, Y, X)`` pixels as read; None if not compared.

    One float64 division a pixel: a quotient equal to the limit as written is on the limit. A
    pixel of exact black, the filling of a stitched canvas, is given 1: empty, as the glass is.
    """
    if all(test[0] != BRIGHTNESS for part in rule["components"] for test in part["pixel"]):
        return None
    grey = pixels[0].astype(np.uint16)
    grey += pixels[1]
    grey += pixels[2]
    share = grey / np.float64(sum(white))
    share[grey == 0] = 1.0
    return share


class Warned:
    """The ``warnings`` of a computed mask: its ``fractions`` and whether glass was found."""

    fractions: Mapping[str, float]
    glass_found: GlassFound

    @property
    def warnings(self) -> tuple[str, ...]:
        """What to look at before using the mask (:func:`tissue_warnings`)."""
        return tissue_warnings(self.fractions, self.glass_found)


def tissue_warnings(fractions: Mapping[str, float], glass: GlassFound) -> tuple[str, ...]:
    """Return what to look at before using a mask, in plain sentences (none when all is well).

    ``glass`` is :func:`plane_white`'s second answer for its image, None for a rule that does not
    look for the glass (v1). Never a refusal: an image that is all tissue is kept whole, rightly.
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
    if glass == UNSURE:
        found.append(
            "Much of this image is pure white, and a darker, even area was taken as the "
            "bare glass and left out. That is right if the white is filling or a border. If the "
            "white is the glass itself, pale tissue may be missing: look at this mask, and if so "
            "draw or supply your own mask."
        )
    return tuple(found)
