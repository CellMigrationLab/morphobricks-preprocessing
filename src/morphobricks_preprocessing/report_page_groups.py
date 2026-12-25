"""Each biological repeat's pixels pooled, for the report page (review of PR #656, section 3).

The page's "Biological repeats" and "Conditions" sections show, per channel, each repeat's
pooled percentiles and its cumulative intensity distribution. Both come from the run's own
functions on the histogram rows: :func:`.report.group_summaries` at the biological-repeat level
and :func:`.intensity.repeat_distributions` (the curves the notebook drew); nothing is
computed here but the thinning of each curve to at most :data:`CURVE_POINTS` points, chosen
evenly between its 0.1th and 99.9th percentiles. A channel only some planes of a repeat have
is never pooled over the planes that have it (Spec ``A_SCOPE_INCOMPLETE``): the summaries are
then left out, and said so.
"""

from __future__ import annotations

from collections.abc import Collection, Mapping, Sequence
from dataclasses import replace
from typing import TYPE_CHECKING

import numpy as np
from morphobricks_normalization.fitting import ChannelScopeIncompleteError
from morphobricks_normalization.records import PlaneRecord
from morphobricks_normalization.summaries import ImageSummary, image_summaries

from .camera_limit import CameraLimits
from .intensity import cumulative_share, repeat_distributions
from .report import group_summaries, pooled_summary
from .report_page_model import Curve, RepeatGroups
from .zero_cut import ZeroCuts

if TYPE_CHECKING:
    from .histogram_pools import RepeatPools

CURVE_POINTS = 128
"""Points kept of one repeat's curve at most."""
PERCENTILES = (1.0, 99.8)
"""The percentiles shown beside each repeat's median (the intensity checks' own)."""
NO_ROWS = "No pooled values: the histogram table has no rows."
PARTIAL = (
    "No pooled values per repeat: in some repeat a channel is in only some planes, and it is "
    "never pooled over the planes that have it without your choice (A_SCOPE_INCOMPLETE). The "
    "curves leave out such repeats too."
)


def repeat_groups(records: Sequence[object]) -> RepeatGroups:
    """Return each biological repeat's pooled summaries and curves, per channel."""
    records = list(records)
    if not records:
        return RepeatGroups(note=NO_ROWS)
    note = ""
    try:
        summaries = tuple(group_summaries(records, "biological_repeat", PERCENTILES))
    except ChannelScopeIncompleteError:
        summaries = ()
        note = PARTIAL
    channels = sorted({c for record in records for c in record.channels})
    curves = {
        channel: tuple(
            _curve(condition, repeat, pooled)
            for condition, found in repeat_distributions(records, channel).items()
            for repeat, pooled in found.items()
        )
        for channel in channels
    }
    return RepeatGroups(summaries, curves, note)


def pooled_groups(pools: RepeatPools) -> RepeatGroups:
    """Return what :func:`repeat_groups` returns, from the repeats pooled row by row.

    The same summaries, curves and note, in the same order, from :class:`.histogram_pools.
    RepeatPools` (the report page's table read in parts) instead of every row at once.
    """
    groups = pools.groups()
    if not groups:
        return RepeatGroups(note=NO_ROWS)
    summaries, note = (), PARTIAL
    if not pools.partial():
        note = ""
        summaries = tuple(
            pooled_summary(
                key, channel, (planes, n, planes - n), pools.pooled(key, channel), PERCENTILES
            )
            for key, planes, having in groups
            for channel, n in sorted(having.items())
        )
    channels = sorted({channel for _, _, having in groups for channel in having})
    curves = {
        channel: tuple(
            _curve(key[0], key[1], pooled)
            for key, planes, having in groups
            if having.get(channel) == planes and (pooled := pools.pooled(key, channel)) is not None
        )
        for channel in channels
    }
    return RepeatGroups(summaries, curves, note)


def time_summaries(planes: Sequence[PlaneRecord]) -> tuple[ImageSummary, ...]:
    """Return the image summary of each time point of one film, in the order of time.

    The summary the intensity checks use for a whole image, of the rows of one time point (all
    its slices together). For the page's graphs only: no check reads it.
    """
    points: dict[int, list[PlaneRecord]] = {}
    for plane in planes:
        points.setdefault(plane.t, []).append(plane)
    return tuple(image_summaries(points[t])[0] for t in sorted(points))


def with_times(
    groups: RepeatGroups, records: Sequence[PlaneRecord], paths: Collection[str]
) -> RepeatGroups:
    """Return ``groups`` with what single planes say of an image, from the rows of every one.

    The summary of each time point of the films ``paths``, the images cut off at a camera's
    limit and each channel's highest value (:mod:`.camera_limit`), and those with many pixels
    at 0 (:mod:`.zero_cut`).
    """
    planes: dict[str, list[PlaneRecord]] = {path: [] for path in sorted(paths)}
    limits, zeros = CameraLimits(), ZeroCuts()
    for record in records:
        limits.add(record)
        zeros.add(record)
        if record.source_relative_path in planes:
            planes[record.source_relative_path].append(record)
    times: Mapping[str, tuple[ImageSummary, ...]] = {
        path: time_summaries(found) for path, found in planes.items() if found
    }
    return replace(
        groups, times=times, limits=limits.found(), zeros=zeros.found(), highest=limits.highest()
    )


def _curve(condition: str, repeat: str, pooled: object) -> Curve:
    """Return ``pooled``'s cumulative distribution, thinned to :data:`CURVE_POINTS` points."""
    values = np.asarray(pooled.values, dtype=float)
    share = cumulative_share(pooled)
    low, high = pooled.percentile(0.1), pooled.percentile(99.9)
    inside = np.flatnonzero((values >= low) & (values <= high))
    if inside.size == 0:
        inside = np.arange(values.size)
    count = min(inside.size, CURVE_POINTS)
    chosen = inside[np.unique(np.linspace(0, inside.size - 1, count).round().astype(int))]
    return Curve(
        condition,
        repeat,
        tuple(float(f"{v:.6g}") for v in values[chosen]),
        tuple(float(f"{s:.6g}") for s in share[chosen]),
    )


__all__ = [
    "CURVE_POINTS",
    "PERCENTILES",
    "pooled_groups",
    "repeat_groups",
    "time_summaries",
    "with_times",
]
