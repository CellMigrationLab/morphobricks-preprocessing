"""What a run records of the slices of its Z-stacks and of its films over time, and the rules on it.

The record is one field of the run's report (:data:`FIELD`, made by :mod:`.run.series_step`):
for each Z-stack and channel the values of every slice (:mod:`.plane_series`), for each film how far
every time point lies from the first (:mod:`.image_moves`), and the time points with the pixels of
an earlier one. The rules are here, one each; their limits are :class:`.report_limits.ReportLimits`.
Pure.
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import dataclass

import numpy as np

from .image_moves import farthest
from .plane_series import rows_of

FIELD = "slices_and_time"
VERSION = "1"
"""Of the record: a later run keeps what an earlier one of the same version found."""


@dataclass(frozen=True)
class Slices:
    """The slices of one channel of a Z-stack: arrays by time point and slice, both from 0.

    ``signal`` is the brightest pixels above the middle one; ``high`` and ``zero`` the shares of
    pixels at the highest value and at 0, None where neither was counted or none is worth a name.
    """

    path: str
    channel: str
    signal: np.ndarray
    high: np.ndarray | None = None
    zero: np.ndarray | None = None

    @property
    def usual(self) -> np.ndarray:
        """The signal of each slice, its median over the time points."""
        return np.median(self.signal, axis=0)

    def dark(self, limit: float, least: float) -> list[tuple[int, int, float]]:
        """Return the slices suddenly dark: ``(time point, slice, share of its neighbours)``.

        Under ``limit`` of the same slice at the time point before and at the one after, whichever
        is lower; the first and the last time point have one of them. Without time, of the slices
        above and below. Neighbours under ``least`` hold too little to tell.
        """
        values = self.signal if len(self.signal) > 1 else self.signal.T
        ends = np.full((1, values.shape[1]), np.inf if len(self.signal) > 1 else np.nan)
        beside = np.minimum(np.vstack([ends, values[:-1]]), np.vstack([values[1:], ends]))
        known = np.where(beside >= max(least, np.finfo(float).tiny), beside, np.nan)
        share = values / known
        found = [(int(a), int(b), float(share[a, b])) for a, b in np.argwhere(share < limit)]
        return found if len(self.signal) > 1 else [(b, a, s) for a, b, s in found]

    def ends(self) -> tuple[float, float]:
        """Return the signal of the first and of the last slice over that of the brightest."""
        usual = self.usual
        top = float(usual.max())
        return (float(usual[0]) / top, float(usual[-1]) / top) if top > 0 else (0.0, 0.0)


@dataclass(frozen=True)
class Series:
    """What a run recorded (:data:`FIELD`): ``moved`` and ``repeated`` by the name of a film."""

    slices: tuple[Slices, ...] = ()
    moved: Mapping[str, Mapping[str, tuple[float | None, ...]]] = None
    repeated: Mapping[str, Sequence[tuple[int, int]]] = None


def series_of_report(report: Mapping | None) -> Series | None:
    """Return the record of a run's report; None when it holds none of this version."""
    found = (report or {}).get(FIELD)
    if not isinstance(found, Mapping) or found.get("version") != VERSION:
        return None
    slices = [
        Slices(path, name, *(None if of[k] is None else rows_of(of[k]) for k in _KINDS))
        for path, channels in found["slices"].items()
        for name, of in channels.items()
    ]
    moved = {
        film: {name: _places(text) for name, text in channels.items()}
        for film, channels in found["moved"].items()
    }
    repeated = {film: [tuple(pair) for pair in pairs] for film, pairs in found["repeated"].items()}
    return Series(tuple(slices), moved, repeated)


_KINDS = "signal", "high", "zero"


def _places(text: str) -> tuple[float | None, ...]:
    return tuple(None if value == "-" else float(value) for value in text.split())


def places_text(places: Sequence[float | None]) -> str:
    """Return how far the time points of a film lie from the first, as the record holds it."""
    return " ".join("-" if value is None else f"{value:.3g}" for value in places)


def film_move(channels: Mapping[str, Sequence[float | None]]) -> tuple[str, float, int] | None:
    """Return the channel in which a film moves least, how far at most, and at which time point.

    Every channel sees the same stage, so one that moves less has other moving things in it. None
    where no channel could be followed.
    """
    known = {name: far for name, of in channels.items() if (far := farthest(of)) is not None}
    if not known:
        return None
    name = min(known, key=lambda channel: (known[channel], channel))
    return name, known[name], list(channels[name]).index(known[name])


__all__ = ["FIELD", "VERSION", "Series", "Slices", "film_move", "places_text", "series_of_report"]
