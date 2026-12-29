"""Images less sharp than the others of their channel, condition and biological repeat.

The measure is read from ``image_qc.csv``; no image is read again. Over one or two pixels the
brightness of a sharp image changes more than that of a blurred one. :func:`sharpness` is that
fine change as a share of the change over 16 pixels. ``laplacian_variance`` or ``tenengrad`` alone
would not do: both also fall with a weak stain or few cells (``experiments/sharpness_study``). In a
difference between two correlations the noise of the camera, the gain and the offset cancel.

Something to look at, never a verdict: few cells can lower the value too, and no image is left
out. An image that cannot be compared is counted as not checked. Pure.
"""

from __future__ import annotations

from collections import defaultdict
from collections.abc import Mapping
from dataclasses import dataclass
from statistics import median

from .image_check_limits import LEAST_STRUCTURE
from .image_qc import ImageQc
from .image_qc_table import IDENTITY
from .image_type import RGB
from .manifest_volume import VOLUME
from .report_page_front import in_named_series
from .report_page_model import PageInputs

_CONDITION, _REPEAT = IDENTITY.index("condition"), IDENTITY.index("biological_repeat")


def sharpness(qc: ImageQc) -> float | None:
    """Return the change over 1 to 2 pixels over that of 1 to 16; None where it says nothing.

    The correlation at 2 pixels follows from two recorded measures: ``tenengrad`` is
    ``normalized_variance * (1 - rho_2)`` (:mod:`.image_qc`). None for an image with almost nothing
    in it but noise (:data:`.image_check_limits.LEAST_STRUCTURE`).
    """
    near, far = qc.correlation_1, qc.correlation_16
    if None in (near, far, qc.tenengrad) or not qc.normalized_variance:
        return None
    if near - far < LEAST_STRUCTURE:
        return None
    return (near - 1 + qc.tenengrad / qc.normalized_variance) / (near - far)


@dataclass(frozen=True)
class LessSharp:
    """One image less sharp than its group.

    ``shares`` is, for each channel that is, its sharpness over the group's middle, the lowest
    first; ``others`` the sharpness of the group's other images in the first of these channels.
    """

    path: str
    shares: tuple[tuple[str, float], ...]
    others: tuple[tuple[str, float], ...]


def _groups(inputs: PageInputs) -> dict[tuple[str, str, str], dict[str, float]]:
    """Return the sharpness of each image that can be compared, by condition, repeat, channel."""
    moving = in_named_series(inputs)
    single = {
        f.relative_path
        for f in inputs.manifest.files
        if f.plane_count == 1 and f.image_kind != VOLUME and f.relative_path not in moving
    }
    groups: dict[tuple[str, str, str], dict[str, float]] = defaultdict(dict)
    for row in inputs.qc_rows or ():
        if row.relative_path in single and (value := sharpness(row.qc)) is not None:
            key = (row.identity[_CONDITION], row.identity[_REPEAT], row.key[1])
            groups[key][row.relative_path] = value
    return groups


def shares_of_middle(values: Mapping[str, float], least: int) -> dict[str, float]:
    """Return each value over the middle one; empty for fewer than ``least`` images."""
    middle = median(values.values()) if len(values) >= least else 0.0
    return {path: value / middle for path, value in values.items()} if middle > 0 else {}


def compared(inputs: PageInputs) -> tuple[list[LessSharp], int]:
    """Return the images less sharp than their group, least sharp first, and how many were judged.

    An image is judged when it could be compared in at least one channel. A group needs the
    ``min_images`` of the brightness check. Colour images are not compared.
    """
    intensity = inputs.findings.intensity
    if intensity is None or inputs.manifest.image_type == RGB:
        return [], 0
    judged: set[str] = set()
    low: dict[str, list[tuple[float, str, dict[str, float]]]] = defaultdict(list)
    for (_, _, channel), values in _groups(inputs).items():
        shares = shares_of_middle(values, intensity.settings.min_images)
        judged.update(shares)
        for path, share in shares.items():
            if share < inputs.limits.sharpness_limit:
                low[path].append((share, channel, values))
    found = []
    for path, channels in low.items():
        channels.sort(key=lambda c: c[:2])
        others = tuple(sorted((p, v) for p, v in channels[0][2].items() if p not in low))
        found.append(LessSharp(path, tuple((c, share) for share, c, _ in channels), others))
    return sorted(found, key=lambda f: (f.shares[0][1], f.path)), len(judged)


__all__ = ["LessSharp", "compared", "shares_of_middle", "sharpness"]
