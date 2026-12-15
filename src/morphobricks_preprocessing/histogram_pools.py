"""Pool plane histograms one at a time into normalization's ``PooledHistogram`` (roadmap A3).

:class:`morphobricks_normalization.pooling.PooledHistogram` takes every histogram of a group
at once. :class:`PoolBuilder` takes them one at a time, in the same order, and keeps only the
merged ``(value, count)`` pairs so far (at most one pair per distinct value: the bins of one
channel), the tails' moments and the extrema. :meth:`PoolBuilder.pooled` returns a
``PooledHistogram`` with the same attributes, bit for bit, as the one built from the whole list:
merging sorts the distinct values and adds their counts as integers, which gives the same arrays
whatever the parts are (normalization ``pooling._merge``); the tails keep their order. A value
``-0.0`` is the one case where merging in parts could keep the other zero's sign:
:class:`PoolOrderError` is raised then, and the caller pools the whole list.

:class:`RepeatPools` keeps one builder per biological repeat and channel, for the report page's
"Biological repeats" and "Conditions" sections (:mod:`.report_page_groups`).
"""

from __future__ import annotations

from dataclasses import dataclass, field

import numpy as np
from morphobricks_normalization import pooling
from morphobricks_normalization.histogram import PlaneHistogram
from morphobricks_normalization.integrity import INT64_MAX
from morphobricks_normalization.pooling import NoValidPixelsError, PooledHistogram
from morphobricks_normalization.records import PlaneRecord

FLUSH_ENTRIES = 2**20
"""Pairs waiting to be merged at most, before they are merged into the pool so far."""


class PoolOrderError(ValueError):
    """A value ``-0.0``: the parts could merge into another zero's sign; pool the whole list."""


class _Merged:
    """``(value, count)`` pairs merged so far, and the parts waiting to be merged."""

    def __init__(self) -> None:
        self.values = np.zeros(0, dtype=np.float64)
        self.counts = np.zeros(0, dtype=np.int64)
        self.pending: list[tuple[np.ndarray, np.ndarray]] = []
        self.waiting = 0
        self.merged = False

    def add(self, values: np.ndarray, counts: np.ndarray) -> None:
        """Queue one part; merge when :data:`FLUSH_ENTRIES` pairs wait."""
        if bool((np.signbit(values) & (values == 0)).any()):
            raise PoolOrderError("a representative value is -0.0")
        self.pending.append((values, counts))
        self.waiting += values.size
        if self.waiting >= FLUSH_ENTRIES:
            self.merge()

    def merge(self) -> tuple[np.ndarray, np.ndarray]:
        """Merge the waiting parts into the pairs so far; return them."""
        if self.pending:
            # The pairs so far join only once there are some, so the first merge is the one
            # PooledHistogram makes of the same parts (the same dtypes included).
            parts = [(self.values, self.counts)] if self.merged else []
            parts += self.pending
            self.merged = True
            self.values, self.counts = pooling._merge([v for v, _ in parts], [c for _, c in parts])
            self.pending, self.waiting = [], 0
        return self.values, self.counts


class PoolBuilder:
    """The histograms of one group and channel, pooled as they come (see the module)."""

    def __init__(self) -> None:
        self._all, self._bins = _Merged(), _Merged()
        self.tails: list[tuple[float, float, float]] = []
        self.n_planes = self.n_excluded_planes = 0
        self.minimum, self.maximum = np.inf, -np.inf
        self.max_representative_error = 0.0
        self._pixels = 0

    def add(self, hist: PlaneHistogram) -> None:
        """Add one plane's histogram, as ``PooledHistogram``'s loop does.

        Raises
        ------
        ValueError
            When the planes added hold more than ``2**63 - 1`` finite pixels together
            (``PooledHistogram``'s refusal); :class:`PoolOrderError` for a value ``-0.0``.
        """
        if hist.is_empty:
            self.n_excluded_planes += 1
            return
        self.n_planes += 1
        occupied = hist.counts > 0
        values, counts = hist.representatives[occupied], hist.counts[occupied]
        parts = [(values, counts)]
        for tail in (hist.underflow, hist.overflow):
            if not tail.is_empty:
                parts.append((np.array([tail.mean]), np.array([tail.count], dtype=np.int64)))
                self.tails.append((tail.count, tail.mean, tail.std))
        self._pixels += sum(int(c.sum()) for _, c in parts)
        if self._pixels > INT64_MAX:
            raise ValueError(
                "These planes hold more than 2**63 - 1 finite pixels together, more than the "
                "pixel counts can hold. Pool fewer planes per group."
            )
        for part in parts:
            self._all.add(*part)
        self._bins.add(values, counts)
        self.minimum = min(self.minimum, float(hist.pixel_min))
        self.maximum = max(self.maximum, float(hist.pixel_max))
        self.max_representative_error = max(
            self.max_representative_error, hist.max_representative_error
        )

    def pooled(self) -> PooledHistogram:
        """Return the ``PooledHistogram`` of every histogram added.

        Raises
        ------
        NoValidPixelsError
            If none of them has a finite pixel (``PooledHistogram``'s refusal).
        """
        if self.n_planes == 0:
            raise NoValidPixelsError(
                "None of the selected planes contains finite pixel values, so no statistics "
                "can be calculated for this group."
            )
        pooled = PooledHistogram.__new__(PooledHistogram)
        pooled.tails = list(self.tails)
        pooled.n_planes, pooled.n_excluded_planes = self.n_planes, self.n_excluded_planes
        pooled.minimum, pooled.maximum = self.minimum, self.maximum
        pooled.max_representative_error = self.max_representative_error
        pooled.values, pooled.counts = self._all.merge()
        pooled.pixel_count = int(pooled.counts.sum())
        pooled._cumulative = np.cumsum(pooled.counts)
        if pooled.tails:
            pooled.bin_values, pooled.bin_counts = self._bins.merge()
        else:
            pooled.bin_values, pooled.bin_counts = pooled.values, pooled.counts
        pooled._frequencies, pooled._bin_frequencies = pooled.counts, pooled.bin_counts
        pooled._total = pooled.pixel_count
        return pooled


@dataclass
class _Repeat:
    """One biological repeat: its planes, how many have each channel, a pool per channel."""

    planes: int = 0
    having: dict[str, int] = field(default_factory=dict)
    pools: dict[str, PoolBuilder] = field(default_factory=dict)


class RepeatPools:
    """Each biological repeat's planes pooled per channel, rows added one at a time.

    The groups of :func:`.report.group_summaries` at the ``biological_repeat`` level and of
    :func:`.intensity.repeat_distributions`: ``(condition, biological_repeat)``, the planes in
    the order they are added (the table's).
    """

    def __init__(self) -> None:
        self._groups: dict[tuple[str, str], _Repeat] = {}

    def add(self, record: PlaneRecord) -> None:
        """Add one row: every channel it has goes into its repeat's pool of that channel."""
        group = self._groups.setdefault(record.group_key("biological_repeat"), _Repeat())
        group.planes += 1
        for channel in record.channels:
            group.having[channel] = group.having.get(channel, 0) + 1
            group.pools.setdefault(channel, PoolBuilder()).add(record.channel_histogram(channel))

    def groups(self) -> list[tuple[tuple[str, str], int, dict[str, int]]]:
        """Return each repeat's labels, planes and planes per channel, sorted by labels."""
        return [(key, g.planes, dict(g.having)) for key, g in sorted(self._groups.items())]

    def partial(self) -> bool:
        """Return whether some repeat has a channel in only some of its planes."""
        return any(n != g.planes for g in self._groups.values() for n in g.having.values())

    def pooled(self, key: tuple[str, str], channel: str) -> PooledHistogram | None:
        """Return the pool of one repeat and channel; None without a finite pixel."""
        try:
            return self._groups[key].pools[channel].pooled()
        except NoValidPixelsError:
            return None


__all__ = ["FLUSH_ENTRIES", "PoolBuilder", "PoolOrderError", "RepeatPools"]
