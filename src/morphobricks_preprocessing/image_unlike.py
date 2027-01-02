"""How far each image is from the others of its condition and biological repeat: one value each.

:func:`unlike_values` gives the value, :func:`with_unlike` the run's warnings from it. In each
channel the ten :data:`MEASURES` of an image are compared with the middle of the other images of
its condition and repeat. Each difference is counted in spreads: the robust spread of these
differences in the whole repeat, never less than that of the usual repeat of the run, nor than
:data:`LEAST`. The root mean square of the ten is how far the image is in that channel, and its
value is that of its most unusual channel, divided by the middle image of the run: 1 is the usual
image, and one above :data:`.image_check_limits.UNLIKE_LIMIT` is named.

The value is something to look at, never a verdict: nothing is left out. Blur has its own check
(:mod:`.image_focus`), so has one channel in place of another (:mod:`.image_channels`), and a whole
condition or well that is wrong is not seen here. Pure.
"""

from __future__ import annotations

import warnings
from collections import defaultdict
from collections.abc import Iterable, Mapping, Sequence
from dataclasses import dataclass, replace
from math import isfinite
from statistics import median

import numpy as np
from morphobricks_normalization.issues import WARNING, Issue
from morphobricks_normalization.normalization import NORMAL_CONSISTENCY
from morphobricks_normalization.summaries import ImageSummary

from .image_check_limits import UNLIKE_FEWEST, UNLIKE_LIMIT
from .image_qc_table import QcRow
from .intensity import UNLIKE, IntensityReport
from .validation import told

BRIGHTNESS = ("median", "p_high")
LEAST = {
    "tile_mean_cv": 0.14,
    "foreground_fraction": 0.02,
    "otsu_separation": 0.02,
    "otsu_threshold": 0.14,
    "normalized_variance": 0.14,
    "correlation_4": 0.02,
    "correlation_16": 0.02,
    "entropy": 0.2,
    **dict.fromkeys(BRIGHTNESS, 0.14),
}
"""The measures, each with the smallest spread used: about 10 % for a ratio (in doublings), 0.02
for a share or a correlation, 0.2 bit for the entropy."""
MEASURES = tuple(LEAST)
RATIOS = ("tile_mean_cv", "otsu_threshold", "normalized_variance")
"""Compared as ratios, as the brightness is; the others as differences."""
_TINY = 1e-6
_DARKEST = 1e-3
"""The least brightness of decimal numbers, over the usual high percentile of the channel. Whole
numbers count from 1 grey level."""
_LEAST_USUAL = 0.5
"""The least distance of the middle image, in spreads: where nearly all images are the same, a
difference smaller than every spread is not made large by dividing it."""


@dataclass(frozen=True)
class Unlike:
    """How far one image is from the others, 1 being the usual image of the run.

    ``value`` is that of ``channel``, its most unusual one, and ``channels`` holds that of each.
    ``spreads`` are the differences in ``channel``, by :data:`MEASURES`: how many spreads above or
    below the others, None where a measure could not be compared. ``value`` is None for an image
    with too few others.
    """

    value: float | None = None
    channel: str | None = None
    channels: Mapping[str, float] | None = None
    spreads: tuple[float | None, ...] = ()

    @property
    def named(self) -> bool:
        """Whether the value is above the limit."""
        return self.value is not None and self.value > UNLIKE_LIMIT


def _table(
    summaries: Sequence[ImageSummary], rows: Iterable[QcRow], channels: Sequence[str]
) -> np.ndarray:
    """Return the measures, ``(images, channels, measures)``, on the scale they are compared on.

    Of a film, the middle of its time points. NaN where there is no value.
    """
    planes: dict[tuple[str, str], list[QcRow]] = defaultdict(list)
    for row in rows:
        planes[row.relative_path, row.key[1]].append(row)
    found = np.full((len(summaries), len(channels), len(MEASURES)), np.nan)
    for i, s in enumerate(summaries):
        for k, channel in enumerate(s.channels):
            own = planes.get((s.source_relative_path, channel), ())
            for m, measure in enumerate(MEASURES):
                if measure in BRIGHTNESS:
                    values = [getattr(s, measure)[k]]
                else:
                    values = [getattr(row.qc, measure) for row in own]
                values = [v for v in values if v is not None and isfinite(v)]
                if values:
                    found[i, channels.index(channel), m] = median(values)
    return _scaled(found, all(np.dtype(s.dtype).kind in "iu" for s in summaries))


def _scaled(found: np.ndarray, whole: bool) -> np.ndarray:
    """Return the measures, those of :data:`RATIOS` and the brightness in doublings."""
    high = np.nanmedian(found[:, :, MEASURES.index("p_high")], axis=0)
    usual = np.where(
        np.isfinite(high), high, np.nanmedian(found[:, :, MEASURES.index("median")], 0)
    )
    darkest = 1.0 if whole else np.fmax(usual * _DARKEST, np.finfo(float).tiny)
    for m, measure in enumerate(MEASURES):
        if measure in RATIOS or measure in BRIGHTNESS:
            least = darkest if measure in BRIGHTNESS else _TINY
            found[:, :, m] = np.log2(np.maximum(found[:, :, m], least))
    return found


def _from_others(values: np.ndarray) -> np.ndarray:
    """Return each image's difference from the middle of the others, by column; NaN with too few.

    Divided by how much the middle of few others varies by itself.
    """
    n = np.isfinite(values).sum(0) - 1
    ordered = np.sort(values, axis=0)
    rank = np.argsort(np.argsort(values, axis=0, kind="stable"), axis=0, kind="stable")

    def at(k: np.ndarray) -> np.ndarray:
        return np.take_along_axis(ordered, np.where(rank <= k, k + 1, k), axis=0)

    middle = (at(np.maximum(n - 1, 0) // 2) + at(np.maximum(n, 0) // 2)) / 2
    found = (values - middle) / np.sqrt(1 + 1.57 / np.maximum(n, 1))
    return np.where(n + 1 >= UNLIKE_FEWEST, found, np.nan)


def _groups(keys: Iterable[object]) -> list[np.ndarray]:
    """Return the places of each key, in the order the keys first come."""
    found: dict[object, list[int]] = defaultdict(list)
    for i, key in enumerate(keys):
        found[key].append(i)
    return [np.array(places) for places in found.values()]


def _spreads(summaries: Sequence[ImageSummary], table: np.ndarray) -> np.ndarray:
    """Return how many spreads each measure is above or below the others of its group."""
    apart = np.full(table.shape, np.nan)
    for members in _groups((s.condition, s.biological_repeat) for s in summaries):
        if len(members) >= UNLIKE_FEWEST:
            apart[members] = _from_others(table[members])
    repeats = _groups(s.biological_repeat for s in summaries)
    each = np.stack([_robust(apart[members]) for members in repeats])
    usual, least = np.nanmedian(each, axis=0), np.array(list(LEAST.values()))
    for members, own in zip(repeats, each, strict=True):
        apart[members] /= np.maximum(np.fmax(own, usual), least)
    return apart


def _robust(values: np.ndarray) -> np.ndarray:
    """Return the robust spread of each column: the median distance from its middle, scaled."""
    return NORMAL_CONSISTENCY * np.nanmedian(np.abs(values - np.nanmedian(values, 0)), axis=0)


def unlike_values(summaries: Iterable[ImageSummary], rows: Iterable[QcRow]) -> dict[str, Unlike]:
    """Return how far each image is from the others of its condition and biological repeat.

    ``summaries`` are the brightness of the images compared and ``rows`` their measures of
    ``image_qc.csv``; a measure an image lacks is left out of its value.
    """
    summaries = sorted(summaries, key=lambda s: s.source_relative_path)
    channels = sorted({c for s in summaries for c in s.channels})
    if not summaries or not channels:
        return {}
    with warnings.catch_warnings():  # a column without a value: NaN in, NaN out
        warnings.simplefilter("ignore", RuntimeWarning)
        apart = _spreads(summaries, _table(summaries, rows, channels))
        by_channel = np.sqrt(np.nanmean(apart**2, axis=2))
        by_channel /= max(float(np.nanmedian(np.nanmax(by_channel, axis=1))), _LEAST_USUAL)
    found = {}
    for s, values, spreads in zip(summaries, by_channel, apart, strict=True):
        own = {c: float(v) for c, v in zip(channels, values, strict=True) if isfinite(v)}
        if not own:
            found[s.source_relative_path] = Unlike()
            continue
        channel = max(own, key=own.__getitem__)
        each = tuple(float(v) if isfinite(v) else None for v in spreads[channels.index(channel)])
        found[s.source_relative_path] = Unlike(own[channel], channel, own, each)
    return found


def with_unlike(report: IntensityReport, rows: Iterable[QcRow] | None) -> IntensityReport:
    """Return ``report`` with each image's value and a warning for each image above the limit.

    Unchanged without ``rows``: the measures were not recorded.
    """
    if rows is None:
        return report
    values = unlike_values(report.summaries, rows)
    of = {s.source_relative_path: s for s in report.summaries}
    named = sorted((p for p, v in values.items() if v.named), key=lambda p: (-values[p].value, p))
    issues = [_issue(of[path], values[path]) for path in named]
    kept = (i for i in report.issues if i.code != UNLIKE)
    return replace(report, issues=(*issues, *kept), unlike=values)


def _issue(summary: ImageSummary, found: Unlike) -> Issue:
    """Return the warning of one image above the limit."""
    said = told(
        UNLIKE,
        (summary.source_relative_path,),
        image=summary.source_relative_path,
        value=found.value,
        channel=found.channel,
        condition=summary.condition,
        repeat=summary.biological_repeat,
        limit=UNLIKE_LIMIT,
    )
    return Issue(
        WARNING, UNLIKE, said.message, items=said.paths, action=said.action, channel=found.channel
    )


__all__ = ["BRIGHTNESS", "MEASURES", "Unlike", "unlike_values", "with_unlike"]
