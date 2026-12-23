"""How much of a colour image is tissue, by the tissue rule itself (contract §14.2).

The pixel test of ``he_tissue_v3`` on an image's joint histogram
(:func:`.he_tissue_rule.joint_histogram`): the glass is the one :func:`.he_tissue_glass.plane_white`
finds, and a pixel is tissue when its grey (``R + G + B``) is below the rule's own share of the
glass. Exact black, the filling of a stitched canvas, is empty as the glass is
(:func:`.he_tissue_glass.glass_share`). White and limit are read from the rule's record, so there is
no second definition. The rule's clean-up (small gaps and specks) needs the pixels' places and is
not made. Pure.
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import dataclass

import numpy as np

from .he_tissue_glass import GlassFound, plane_white
from .he_tissue_rule import BRIGHTNESS, HE_TISSUE_V3, LEVELS, SUMS, _median, rule_record

_RULE = rule_record(HE_TISSUE_V3, hed_source="", hed_sha256="")
RULE = HE_TISSUE_V3
"""The tissue rule whose glass and limit are used."""
((_QUANTITY, _OPERATOR, GLASS_FROM),) = _RULE["components"][0]["pixel"]
"""From this share of the glass's grey on, a pixel is glass (the rule's own limit)."""
if (_QUANTITY, _OPERATOR) != (BRIGHTNESS, ">="):
    raise ImportError(f"{RULE} does not compare the grey with the glass; {__name__} must follow it")


@dataclass(frozen=True)
class TissueShare:
    """The tissue of one colour image.

    ``share`` is the share of all its pixels, filling included, that are tissue; ``glass`` the grey
    level of the bare glass and ``median`` the median grey level of the tissue's pixels, by colour
    (None without tissue). ``glass_found`` is False when the image shows no clear glass: its palest
    tissue is then taken for it. It is ``"unsure"`` when exact white holds more pixels than that
    glass: the white is filling, or it is the glass and pale tissue was taken for it.
    """

    share: float
    glass: Mapping[str, float]
    median: Mapping[str, float | None]
    glass_found: GlassFound


def tissue_share(joint: np.ndarray, channels: Sequence[str]) -> TissueShare:
    """Return the tissue of one image from its joint histogram; ``channels`` names R, G and B.

    Raises
    ------
    ValueError
        When ``joint`` is not the joint histogram of at least one pixel.
    """
    if joint.shape != (3, SUMS, LEVELS) or len(channels) != 3 or not joint[0].any():
        raise ValueError("the joint histogram of the red, green and blue of an image is needed")
    glass, found = plane_white(joint, _RULE)
    dark = np.arange(SUMS) / np.float64(sum(glass)) < GLASS_FROM
    dark[0] = False  # exact black: filling, as in the mask
    tissue = joint[:, dark].sum(axis=1)
    count = int(tissue[0].sum())
    middle = [_median(counts) if count else None for counts in tissue]
    return TissueShare(
        count / int(joint[0].sum()),
        dict(zip(channels, glass, strict=True)),
        dict(zip(channels, middle, strict=True)),
        found,
    )


__all__ = ["GLASS_FROM", "RULE", "TissueShare", "tissue_share"]
