"""How much of a colour image is tissue, from its three histograms alone (contract §14.2).

The tissue rule (:mod:`.he_tissue_rule`, ``he_tissue_v3``) calls a pixel glass when it is almost
as bright as the bare glass of its image in every colour. Its white and its optical density limit
are used here on each colour's own histogram, so no image is read: a pixel is stained in a colour
when it is darker than the glass there, and the tissue is the largest of the three stained shares
(green, in H&E). On the seven Zenodo 4550300 cores this is the share of the rule's pixel test to
0.001. The rule's clean-up (small gaps and specks) needs the pixels and is not made. Pure.
"""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass

import numpy as np
from morphobricks_normalization.optical_density import optical_density

from .he_tissue_rule import (
    HE_TISSUE_V3,
    LEVELS,
    _linear_percentile,
    _median,
    measured_pixels,
    rule_record,
    white_share,
)

_RULE = rule_record(HE_TISSUE_V3, hed_source="", hed_sha256="")
RULE = HE_TISSUE_V3
"""The tissue rule whose white and optical density limit are used."""
_, _OPERATOR, GLASS_OD = _RULE["components"][0]["pixel"][0]
"""Below this optical density in every colour, a pixel is glass (the rule's own limit)."""


@dataclass(frozen=True)
class TissueShare:
    """The tissue of one colour image, by its histograms.

    ``share`` is the share of its pixels that are tissue; ``glass`` the grey level of the bare
    glass and ``median`` the median grey level of the stained pixels, by colour (None when no
    pixel is stained in it).
    """

    share: float
    glass: Mapping[str, float]
    median: Mapping[str, float | None]


def tissue_share(counts: Mapping[str, np.ndarray]) -> TissueShare:
    """Return the tissue of one image from the counts of its 256 grey levels, by colour.

    Raises
    ------
    ValueError
        When a colour has no pixel, or not 256 counts.
    """
    shares, glass, median = [], {}, {}
    for channel, found in counts.items():
        found = np.asarray(found, dtype=np.int64)
        total = int(found.sum())
        if found.shape != (LEVELS,) or total < 1:
            raise ValueError(f"channel {channel}: {LEVELS} counts of at least one pixel are needed")
        limit = white_share(_RULE) * _linear_percentile(np.cumsum(found), total)
        bright = np.where(np.arange(LEVELS) >= limit, found, 0)
        glass[channel] = max(_median(bright), 1.0)
        stained = np.where(_darker(glass[channel]), found, 0)
        shares.append(int(stained.sum()) / total)
        median[channel] = _median(stained) if stained.any() else None
    return TissueShare(max(shares), glass, median)


def _darker(white: float) -> np.ndarray:
    """Return which of the 256 grey levels the rule does not call glass, for this white."""
    levels = np.broadcast_to(np.arange(LEVELS, dtype=np.uint8), (3, 1, LEVELS))
    rescaled = measured_pixels(levels, (white, white, white))
    density, _ = optical_density(np.moveaxis(rescaled, 0, -1), np.full(3, LEVELS - 1.0))
    return density[0, :, 0] >= GLASS_OD


__all__ = ["GLASS_OD", "RULE", "TissueShare", "tissue_share"]
