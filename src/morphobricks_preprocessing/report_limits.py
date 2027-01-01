"""The user's limits of the report page: from which size something is named there.

:class:`ReportLimits` is the one place of their names, defaults and ranges. They are settings of a
run like the others (``[common]`` of a settings file; ``defaults.toml`` holds the help of each).
They decide what the page and its warnings name, never a measured value: no image is read again
for them, and they are recorded beside the run manifest (``run_execution.json``), not in it, so a
changed limit makes no measurement out of date.

What is not here: the limits the light check and the check of masks against channels use while they
read the images (:mod:`.illumination`, :mod:`.mask_follow`), and those the run manifest records
(:class:`.channel_identity_model.ChannelIdentitySettings`, normalization's intensity checks).
"""

from __future__ import annotations

import math
from collections.abc import Mapping
from dataclasses import asdict, dataclass, field, fields
from typing import Any

import numpy as np

KEY = "report_limits"
"""The key of the limits in ``run_execution.json``."""
FOLD, SHARE, COUNT = "fold", "share", "count"
_RANGES = {
    FOLD: ("a number above 1", lambda v: v > 1),
    SHARE: ("a number above 0 and below 1", lambda v: 0 < v < 1),
    COUNT: ("a number of at least 0", lambda v: v >= 0),
}
"""What each kind of limit accepts, in words and as a test."""


def _limit(default: float, kind: str) -> float:
    return field(default=default, metadata={"kind": kind})


@dataclass(frozen=True)
class ReportLimits:
    """From which size the report page names something.

    Attributes
    ----------
    image_fold_limit
        An image this many times brighter or dimmer than the others of its repeat stands out.
        With 1.5 and images that vary by 15 %, about a third of the normal repeats of 5 images
        named one; with 2 almost none, and an image 3-fold too dim is still found (owner,
        26 December 2026).
    saturated_image_fold_limit
        The same where a saturated value hides how large the difference is; never above
        ``image_fold_limit``, which is used when it is the smaller one.
    background_fold_limit, outlined_area_fold_limit
        Conditions whose background, or whose bright area over the outlined area, differs this
        many times.
    saturated_signal_limit
        Share of the signal that may be saturated. JUMP Target2 (1,080 image channels) reaches
        3.7 %.
    lost_tissue_limit
        A colour image with less than this part of the other images' middle tissue share.
    dark_time_point_limit, dark_time_point_steps
        A time point is odd when its brightest pixels are below this share of both neighbours,
        and the drop is this many usual steps of the film. Both must hold.
    film_change_fold_limit, film_trend_limit
        A film changes when its last time points are this many times brighter or dimmer, and its
        brightness follows time this closely (rank correlation). Both must hold.
    cut_objects_limit
        Share of a condition's objects cut at an end of the Z-stacks.
    unmatched_outlines_limit
        Share of a condition's outlines without a partner, such as cells without a nucleus.
    clear_stain_limit
        ``otsu_separation`` above which an image has a clear stain. Noise alone gives 2/pi, 0.64
        (:mod:`.image_qc`): the threshold then splits the noise.
    near_zero_limit
        Grey levels: two values below this give no ratio (3 against 0.5 is not "6x").
    image_area_fold_limit
        The largest image area over the smallest (owner decision D53).
    dark_slice_limit
        A slice has less than this share of its neighbours' signal.
        Of slices made 3 times dimmer or more, 85 to 100 % are found.
    stack_end_limit
        The share of the brightest slice's signal that the first or last slice still has.
    depth_change_fold_limit
        The last slices over the first, with ``film_trend_limit``.
    film_move_limit
        How far a film moves, over the side of its image. A sample that changes its shape
        moves too.
    imaging_order_fold_limit
        The last fifth of a repeat's images over the first, in the order of imaging.

    Raises
    ------
    ValueError
        For a limit outside its range.
    """

    image_fold_limit: float = _limit(2.0, FOLD)
    saturated_image_fold_limit: float = _limit(1.5, FOLD)
    background_fold_limit: float = _limit(1.5, FOLD)
    outlined_area_fold_limit: float = _limit(1.5, FOLD)
    saturated_signal_limit: float = _limit(0.05, SHARE)
    lost_tissue_limit: float = _limit(0.5, SHARE)
    dark_time_point_limit: float = _limit(0.85, SHARE)
    dark_time_point_steps: float = _limit(5.0, COUNT)
    film_change_fold_limit: float = _limit(2.0, FOLD)
    film_trend_limit: float = _limit(0.85, SHARE)
    cut_objects_limit: float = _limit(0.1, SHARE)
    unmatched_outlines_limit: float = _limit(0.2, SHARE)
    clear_stain_limit: float = _limit(0.65, SHARE)
    near_zero_limit: float = _limit(10.0, COUNT)
    image_area_fold_limit: float = _limit(1.25, FOLD)
    dark_slice_limit: float = _limit(0.4, SHARE)
    stack_end_limit: float = _limit(0.5, SHARE)
    depth_change_fold_limit: float = _limit(2.0, FOLD)
    film_move_limit: float = _limit(0.08, SHARE)
    imaging_order_fold_limit: float = _limit(1.5, FOLD)

    def __post_init__(self) -> None:
        for f in fields(self):
            value = getattr(self, f.name)
            words, accepted = _RANGES[f.metadata["kind"]]
            number = isinstance(value, (int, float, np.number)) and not isinstance(value, bool)
            if not (number and math.isfinite(value) and accepted(value)):
                raise ValueError(f"{f.name} must be {words}; got {value!r}.")
            object.__setattr__(self, f.name, float(value))

    def to_dict(self) -> dict[str, float]:
        """Return the limits by name, for the run's record."""
        return asdict(self)

    @classmethod
    def from_dict(cls, data: Mapping[str, Any]) -> ReportLimits:
        """Read limits written by :meth:`to_dict`; every key is required, none is defaulted.

        Raises
        ------
        ValueError
            For a missing or unknown key, or a value outside its range.
        """
        if not isinstance(data, Mapping) or set(data) != set(LIMIT_KEYS):
            found = sorted(data) if isinstance(data, Mapping) else data
            raise ValueError(f"Expected the report limits {list(LIMIT_KEYS)}; got {found!r}.")
        return cls(**data)


LIMIT_KEYS = tuple(f.name for f in fields(ReportLimits))
"""The ``common`` keys of the limits, in their order."""


__all__ = ["KEY", "LIMIT_KEYS", "ReportLimits"]
