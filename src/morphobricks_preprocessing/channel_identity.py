"""The channel check: does each tagged channel look like itself elsewhere? (contract §14.1).

After the run, every image of a channel is compared with the images of all channels in the other
biological repeats, by its intensity and its texture: the summaries of the intensity checks and the
rows of ``image_qc.csv``. No image is read, and nothing is blocked.

**Measures.** Of each image and channel: the logs of its median, its high percentile and its
contrast (high minus low percentile), and the metrics of :mod:`.image_qc` but the Otsu threshold,
which is an intensity again. Each is divided by its spread within a channel: all count alike.

**Neighbours.** The nearest images in the other repeats, and which channels they carry: the share of
neighbours with which MorphoCoverage says how much a condition is like itself. Every repeat gives
equally many neighbours, so that one repeat with exchanged channels does not outvote the others, and
holds equally many images of each channel. The shares of a unit are the mean over its images. An
experiment with one repeat is compared with its other units.

**Findings** (warnings, never blocking): ``possible_channel_swap`` when most neighbours of each of
two channels carry the other's name, ``channel_unlike_others`` when almost none carries the
channel's own, said only where the condition is in another repeat too: a treatment may change it.
An exchange made in the same way in every repeat is not seen.
"""

from __future__ import annotations

from collections import Counter, defaultdict
from collections.abc import Iterable, Mapping, Sequence
from dataclasses import dataclass, field

import numpy as np
from morphobricks_normalization.summaries import ImageSummary

from ._report_text import texts
from .channel_identity_model import (
    CHANNEL_UNLIKE_OTHERS,
    POSSIBLE_CHANNEL_SWAP,
    REPEATS,
    WELLS,
    ChannelFinding,
    ChannelIdentityReport,
    ChannelIdentitySettings,
    ChannelShares,
    ExchangedImage,
    NotChecked,
    Unit,
)
from .channel_identity_text import channel_identity_text, finding_issues
from .image_qc import METRICS
from .image_qc_table import IDENTITY, QcRow

say = texts("identity")

TEXTURE = tuple(name for name in METRICS if name != "otsu_threshold")
"""The measures of ``image_qc.csv`` that are compared."""
OFFSET_FRACTION = 0.003
"""Added before the log of an intensity: this share of the usual high percentile of the dimmest
channel, and at least one count, so that a median of 0 or 1 is not read as a large ratio."""
SMALLEST = 1e-6
"""The log of a texture measure is taken from this value on: a smaller one is 0 in practice."""
FEWEST = 4
"""Images of a channel there must be to compare with."""
LARGEST = 300
"""Images of a channel compared with at most."""
AT_ONCE = 1000
"""Images compared at once, which bounds the memory."""

Key = tuple[int, str]
"""An image, by its number, and a channel."""
Shares = Mapping[str, Mapping[str, float]]
"""Of each channel of one image or unit: the share of its neighbours with each channel's name."""


@dataclass
class _Found:
    """What the comparison of the images gives, by image and channel."""

    shares: dict[Key, np.ndarray] = field(default_factory=dict)
    why: dict[Key, str] = field(default_factory=dict)
    """Why one was not compared."""
    near: dict[Key, int] = field(default_factory=dict)
    """How many neighbours were looked at."""


def check_channel_identity(
    summaries: Iterable[ImageSummary],
    qc: Iterable[QcRow],
    settings: ChannelIdentitySettings | None = None,
    *,
    colour: bool = False,
) -> ChannelIdentityReport:
    """Compare the channels of every image with all channels in the other repeats.

    Parameters
    ----------
    summaries
        The image summaries of the table (:attr:`.intensity.IntensityReport.summaries`).
    qc
        The rows of ``image_qc.csv`` of these images.
    settings
        The limits; None uses the defaults of :class:`ChannelIdentitySettings`.
    colour
        True for colour images, whose red, green and blue are not compared.

    Returns
    -------
    ChannelIdentityReport
        What the neighbours carry, findings (warnings, never blocking) and what was not checked.
    """
    settings = ChannelIdentitySettings() if settings is None else settings
    images = [] if colour else sorted(summaries, key=lambda s: (_unit(s), s.source_relative_path))
    units = [_unit(s) for s in images]
    against = REPEATS if len({u.biological_repeat for u in units}) > 1 else WELLS
    groups = [u.biological_repeat if against == REPEATS else u for u in units]
    names = sorted({c for s in images for c in s.channels})
    texture, found = _texture(qc), _Found()
    for dtype in sorted({str(s.dtype) for s in images}):  # a count is another intensity in each
        mine = {i: s for i, s in enumerate(images) if str(s.dtype) == dtype}
        keys, values = _measured(mine, texture, found.why)
        if keys:
            _compare(keys, values, [groups[i] for i, _ in keys], names, settings.neighbours, found)
    return _report(images, units, names, found, against, settings)


def _unit(summary: ImageSummary) -> Unit:
    return Unit(summary.condition, summary.biological_repeat, summary.technical_repeat)


def _texture(qc: Iterable[QcRow]) -> dict[tuple[str, str], np.ndarray]:
    """Return the texture of each image and channel, of a film the middle of its time points.

    One with a blank measure has none: nothing is filled in.
    """
    path, channel = IDENTITY.index("source_relative_path"), IDENTITY.index("channel")
    planes = defaultdict(list)
    for row in qc:
        measures = [getattr(row.qc, name) for name in TEXTURE]
        if None not in measures:
            planes[row.identity[path], row.identity[channel]].append(measures)
    return {key: _on_scales(np.median(rows, axis=0)) for key, rows in planes.items()}


def _on_scales(measures: np.ndarray) -> list[float]:
    """Return the measures on scales on which equal steps count alike.

    The log of a ratio, and of how far a correlation is from 1; the Otsu separation as it is.
    """
    found = []
    for name, value in zip(TEXTURE, measures, strict=True):
        ratio = 1 - value if name.startswith("correlation") else value
        found.append(value if name == "otsu_separation" else np.log(max(ratio, SMALLEST)))
    return found


def _measured(
    images: Mapping[int, ImageSummary],
    texture: Mapping[tuple[str, str], list[float]],
    why: dict[Key, str],
) -> tuple[list[Key], np.ndarray]:
    """Return the images and channels of one pixel type that have all measures, and the measures.

    The others are left out, with the reason in ``why``.
    """
    highs = defaultdict(list)
    for s in images.values():
        for channel, high in zip(s.channels, s.p_high, strict=True):
            if high is not None and high > 0:
                highs[channel].append(high)
    offset = OFFSET_FRACTION * min((float(np.median(h)) for h in highs.values()), default=0.0)
    if next(iter(images.values())).dtype.kind in "iub":
        offset = max(offset, 1.0)
    keys, rows = [], []
    for i, s in images.items():
        for channel, middle, low, high in zip(s.channels, s.median, s.p_low, s.p_high, strict=True):
            seen = texture.get((s.source_relative_path, channel))
            if None in (middle, low, high) or low == high:
                why[i, channel] = say("no_signal")
            elif middle < 0:
                why[i, channel] = say("negative")
            elif seen is None:
                why[i, channel] = say("no_texture")
            else:
                keys.append((i, channel))
                rows.append([*np.log(np.array([middle, high, high - low]) + offset), *seen])
    return keys, np.array(rows)


def _compare(
    keys: Sequence[Key],
    values: np.ndarray,
    groups: Sequence[object],
    names: Sequence[str],
    most: int,
    found: _Found,
) -> None:
    """Add to ``found`` the share of each channel's name among the neighbours of every image.

    ``groups`` are the repeats (or units): an image is compared with those of the other groups, each
    of which gives equally many neighbours (with more groups than neighbours: put together).
    """
    channel = np.array([names.index(c) for _, c in keys])
    order = {group: n for n, group in enumerate(dict.fromkeys(groups))}
    group = np.array([order[g] for g in groups])
    within = np.mean([values[channel == c].var(axis=0) for c in np.unique(channel)], axis=0)
    values = values / np.sqrt(np.where(within > 0, within, 1.0))
    for g in order.values():
        mine, others = np.flatnonzero(group == g), [o for o in order.values() if o != g]
        pools = [np.flatnonzero(np.isin(group, others[n::most])) for n in range(most)]
        pools = [pool for pool in pools if len(pool)]
        count = np.bincount(channel[group != g], minlength=len(names))
        for i in mine[count[channel[mine]] < FEWEST]:
            n = int(count[channel[i]])
            found.why[keys[i]] = say("few", n=n, least=FEWEST) if n else say("nowhere_else")
        mine = mine[count[channel[mine]] >= FEWEST]
        votes, near = np.zeros((len(mine), len(names))), np.zeros((len(mine), 2), int)
        for pool in pools:
            chosen, k = _evenly(pool, channel, -(-most // len(pools)), LARGEST // len(pools))
            told = np.isin(channel[mine], channel[chosen]) & (len(set(channel[chosen])) > 1)
            for at in np.array_split(np.flatnonzero(told), len(mine) // AT_ONCE + 1):
                carried = channel[chosen][_nearest(values[mine[at]], values[chosen], k)]
                votes[at] += (carried[..., None] == np.arange(len(names))).mean(axis=1)
            near[told] += k, 1
        for i, vote, (k, heard) in zip(mine, votes, near, strict=True):
            if heard:
                found.shares[keys[i]], found.near[keys[i]] = vote / heard, int(k)
            else:
                found.why[keys[i]] = say("one_channel")


def _evenly(pool: np.ndarray, channel: np.ndarray, k: int, most: int) -> tuple[np.ndarray, int]:
    """Return images of ``pool``, equally many of each channel, and how many neighbours to take.

    They are evenly spaced in the order of the table. At most ``k`` neighbours, and half of the
    images of a channel.
    """
    every = [pool[channel[pool] == c] for c in np.unique(channel[pool])]
    each = min(most, *map(len, every))
    chosen = [of[np.arange(each) * len(of) // each] for of in every]
    return np.concatenate(chosen), max(1, min(k, each // 2))


def _nearest(values: np.ndarray, others: np.ndarray, k: int) -> np.ndarray:
    """Return the ``k`` nearest rows of ``others`` of each row."""
    squares = np.zeros((len(values), len(others)))
    for mine, its in zip(values.T, others.T, strict=True):  # no matrix product: repeatable
        squares += (mine[:, None] - its[None]) ** 2
    return np.argpartition(squares, k - 1, axis=1)[:, :k]


def _report(
    images: Sequence[ImageSummary],
    units: Sequence[Unit],
    names: Sequence[str],
    found: _Found,
    against: str,
    settings: ChannelIdentitySettings,
) -> ChannelIdentityReport:
    """Return the report: the shares of each unit, what they name, and what was not compared."""
    of_unit, of_image = defaultdict(lambda: defaultdict(list)), defaultdict(dict)
    near: dict[tuple[Unit, str], int] = {}
    for (i, channel), share in sorted(found.shares.items()):
        of_unit[units[i]][channel].append(share)
        of_image[i][channel] = _named(names, share)
        k = found.near[i, channel]
        near[units[i], channel] = min(k, near.get((units[i], channel), k))
    compared, findings = [], []
    places = {(u.condition, c, u.biological_repeat if against == REPEATS else u)
              for u, channels in of_unit.items() for c in channels}  # fmt: skip
    again = Counter((condition, c) for condition, c, _ in places)
    for unit, channels in sorted(of_unit.items()):
        shares = {c: _named(names, np.mean(of, axis=0)) for c, of in channels.items()}
        mine = [
            ChannelShares(
                unit, c, of, near[unit, c] >= settings.neighbours and again[unit.condition, c] > 1
            )
            for c, of in shares.items()
        ]
        compared += mine
        findings += _findings(mine, settings)
    reasons = {(units[i], channel): reason for (i, channel), reason in sorted(found.why.items())}
    paths = [s.source_relative_path for s in images]
    return ChannelIdentityReport(
        compared=tuple(compared),
        findings=tuple(findings),
        images=tuple(
            ExchangedImage(paths[i], units[i], (a, b), (of[a][b], of[b][a]))
            for i, of in of_image.items()
            for a, b in _exchanged(of, settings.exchanged)
        ),
        judged=frozenset(paths[i] for i, of in of_image.items() if len(of) > 1),
        not_checked=tuple(
            NotChecked(unit, channel, reason)
            for (unit, channel), reason in sorted(reasons.items())
            if channel not in of_unit.get(unit, ())
        ),
        against=against,
        issues=tuple(finding_issues(findings, against)),
        settings=settings,
    )


def _named(names: Sequence[str], share: np.ndarray) -> dict[str, float]:
    return {name: round(float(value), 6) for name, value in zip(names, share, strict=True)}


def _exchanged(shares: Shares, limit: float) -> list[tuple[str, str]]:
    """Return the pairs of channels of which each mostly has neighbours with the other's name."""
    return [
        (a, b)
        for a in shares
        for b in shares
        if a < b and shares[a][b] >= limit and shares[b][a] >= limit
    ]


def _findings(
    channels: Sequence[ChannelShares], settings: ChannelIdentitySettings
) -> list[ChannelFinding]:
    """Return the channels of one unit that look exchanged, or unlike themselves."""
    partner = {}
    for a, b in _exchanged({c.channel: c.shares for c in channels}, settings.exchanged):
        partner |= {a: b, b: a}
    found = []
    for c in channels:
        unlike = c.can_be_unlike and c.own <= settings.unlike
        if c.channel in partner or unlike:
            code = POSSIBLE_CHANNEL_SWAP if c.channel in partner else CHANNEL_UNLIKE_OTHERS
            nearest = partner.get(c.channel) or max(c.shares, key=c.shares.__getitem__)
            said = c.own, nearest, c.shares[nearest]
            found.append(ChannelFinding(code, c.unit, c.channel, *said))
    return found


__all__ = ["channel_identity_text", "check_channel_identity"]
