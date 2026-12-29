"""The limits you can set to leave out poor images automatically during an acquisition.

**Experimental**, for :class:`.field_session.FieldSession`; off unless a limit is set, in the
``[live]`` section of a settings file (:func:`.settings.live_limits`). A limit is on a value the
image's run already measured (``image_qc.csv``, and the share of saturated pixels). An image is
left out when one channel is beyond one limit, and each such value is recorded beside its limit.

Leaving out is a mark: the image and its small run stay where they are. Pure.
"""

from __future__ import annotations

import math
from collections.abc import Iterable, Mapping
from dataclasses import dataclass, fields
from statistics import median

from morphobricks_normalization.summaries import ImageSummary

from .image_qc_table import QcRow

NOT_FOR_STACKS = "Z-stacks are never left out"
"""Said at the start of a session and on the settings page: a stack's intensity is not measured."""
SATURATED_SHARE = "saturated_fraction"
"""The one measured value that is not a column of ``image_qc.csv``."""


@dataclass(frozen=True)
class LeftOut:
    """Why an image is left out: the ``value`` measured in ``channel`` and the ``limit`` set."""

    channel: str
    setting: str
    value: float
    limit: float


@dataclass(frozen=True)
class LiveQualityLimits:
    """The limits that leave an image out; None is off. False as a truth value when all are off.

    Attributes
    ----------
    channels
        The channel IDs the limits are for; empty: every channel.
    max_saturated_fraction
        Highest share of saturated pixels, 0 to 1.
    min_otsu_separation
        Lowest separation of the bright part from the rest, 0 to 1 (noise alone gives 0.64).
    min_correlation_1
        Lowest likeness of neighbouring pixels, -1 to 1 (camera noise alone gives about 0).
    min_laplacian_variance
        Lowest sharpness: it falls when an image is out of focus.

    Raises
    ------
    ValueError
        For a value that is not a number, or outside its range.
    """

    channels: tuple[str, ...] = ()
    max_saturated_fraction: float | None = None
    min_otsu_separation: float | None = None
    min_correlation_1: float | None = None
    min_laplacian_variance: float | None = None

    def __post_init__(self) -> None:
        if isinstance(self.channels, str) or not all(isinstance(c, str) for c in self.channels):
            raise ValueError(f"channels must be a list of channel IDs; got {self.channels!r}.")
        object.__setattr__(self, "channels", tuple(self.channels))
        for name, value in self.limits.items():
            low, high = _RANGES[name]
            number = isinstance(value, (int, float)) and not isinstance(value, bool)
            if not (number and math.isfinite(value) and low <= value <= high):
                upper = "" if high == math.inf else f" and at most {high:g}"
                raise ValueError(f"{name} must be a number of at least {low:g}{upper}; "
                                 f"got {value!r}.")  # fmt: skip

    def __bool__(self) -> bool:
        """Return whether a limit is set; ``channels`` alone leaves out nothing."""
        return bool(self.limits)

    @property
    def limits(self) -> dict[str, float]:
        """The limits that are set, by name."""
        found = {f.name: getattr(self, f.name) for f in fields(self) if f.name != "channels"}
        return {name: value for name, value in found.items() if value is not None}

    def beyond(self, summary: ImageSummary | None, rows: Iterable[QcRow]) -> tuple[LeftOut, ...]:
        """Return every value of one image beyond its limit, by channel; empty: keep the image.

        ``rows`` are the image's rows of ``image_qc.csv``; the middle time point counts. A value
        that was not measured is beyond no limit, so a Z-stack is never left out.
        """
        measured = _measured(summary, list(rows))
        found = []
        for channel, values in sorted(measured.items()):
            if self.channels and channel not in self.channels:
                continue
            for name, limit in self.limits.items():
                side, value = name[:3], values.get(name[4:])
                if value is not None and (value > limit if side == "max" else value < limit):
                    found.append(LeftOut(channel, name, value, limit))
        return tuple(found)


_RANGES = {
    "max_saturated_fraction": (0.0, 1.0),
    "min_otsu_separation": (0.0, 1.0),
    "min_correlation_1": (-1.0, 1.0),
    "min_laplacian_variance": (0.0, math.inf),
}
"""The lowest and the highest value each limit takes."""


def _measured(summary: ImageSummary | None, rows: list[QcRow]) -> dict[str, Mapping[str, float]]:
    """Return each channel's measured values, by the name in a limit after ``min_``/``max_``."""
    if summary is None:
        return {}
    found: dict[str, dict[str, float]] = {}
    for channel, saturated in zip(summary.channels, summary.saturated_fraction, strict=True):
        values = found.setdefault(channel, {})
        if saturated is not None:
            values[SATURATED_SHARE] = saturated
        for name in (key[4:] for key in _RANGES if key[4:] != SATURATED_SHARE):
            of = [getattr(row.qc, name) for row in rows if row.identity[-1] == channel]
            if of := [value for value in of if value is not None]:
                values[name] = median(of)
    return found


__all__ = ["NOT_FOR_STACKS", "LeftOut", "LiveQualityLimits"]
