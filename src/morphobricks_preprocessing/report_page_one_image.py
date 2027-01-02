"""Differences between repeats that one image makes, which a check of single images names already.

The value of a repeat is the mean of its images, so one overexposed image can lift a whole repeat.
:func:`of_named_images` finds the comparisons that reach no limit without the images named: they
are told as a note beside the finding on the image (:func:`one_image_card`), and are no finding on
the repeat. Every recorded value stays. Pure.
"""

from __future__ import annotations

from collections.abc import Mapping

from morphobricks_normalization.repeat_comparison import RepeatComparison, compare_repeats

from ._report_text import texts
from .channel_identity_model import ChannelFinding
from .image_check_limits import UNLIKE_LIMIT
from .image_checks import image_checks
from .report_page_design import in_conditions, named, short_names
from .report_page_findings import (
    UNLIKE_OTHERS,
    SharedShift,
    explained_by,
    other_differences,
    shared_shifts,
    unjudged,
)
from .report_page_model import About, Action, PageInputs
from .report_page_repeats import limit_text
from .report_page_saturation import saturated

say = texts("one_image")

ONE_IMAGE = "repeat_shift_of_named_images"
Key = tuple[str, str, str]
"""The condition, the channel and the measure of a comparison."""


def _key(c: RepeatComparison) -> Key:
    return c.condition, c.channel, c.statistic


def _named_by_channel(inputs: PageInputs) -> dict[str, set[str]]:
    """Return the images a check of single images names, or saturated ones, by channel.

    An image named as a whole counts for each channel.
    """
    checks, found = image_checks(inputs), {}
    named = [
        (path, flag.channel)
        for result in (checks.channels, checks.less_sharp)
        for flag in result.flags
        for path in flag.images
    ]
    named += [(path, channel) for _, path, channel, *_ in saturated(inputs)]
    values = inputs.findings.intensity.unlike
    for (path,) in (flag.images for flag in checks.unlike.flags):
        named += [(path, c) for c, far in values[path].channels.items() if far > UNLIKE_LIMIT]
    for path, channel in named:
        for c in inputs.findings.intensity.channel_ids if channel is None else (channel,):
            found.setdefault(c, set()).add(path)
    return found


def of_named_images(inputs: PageInputs) -> dict[Key, tuple[str, ...]]:
    """Return the differences that are gone without the images named, found once for a page."""
    if ONE_IMAGE not in inputs.kept:
        inputs.kept[ONE_IMAGE] = _of_named_images(inputs)
    return inputs.kept[ONE_IMAGE]


def _of_named_images(inputs: PageInputs) -> dict[Key, tuple[str, ...]]:
    """Return the differences between repeats that are gone without the images named, with these.

    In a channel, only the images named in that channel count: one odd in another stain does not
    explain it. A repeat that would then hold no image is compared as it is. Where one measure of
    a channel still differs in a condition, nothing there is explained.
    """
    intensity = inputs.findings.intensity
    if intensity is None or not any(map(intensity.is_named, intensity.comparisons)):
        return {}
    found = {}
    for channel, apart in _named_by_channel(inputs).items():
        kept = [s for s in intensity.summaries if s.source_relative_path not in apart]
        without = {_key(c): c for c in compare_repeats(kept)} if kept else {}
        for c in filter(intensity.is_named, intensity.comparisons):
            other = without.get(_key(c))
            if c.channel != channel or other is None or intensity.is_named(other):
                continue
            if other.values.keys() == c.values.keys():
                found[_key(c)] = tuple(
                    s.source_relative_path
                    for s in intensity.summaries
                    if s.source_relative_path in apart
                    and s.condition == c.condition
                    and other.values[s.biological_repeat] != c.values[s.biological_repeat]
                    and s.biological_repeat in (c.lowest, c.highest)
                )
    left = {_key(c)[:2] for c in filter(intensity.is_named, intensity.comparisons)
            if _key(c) not in found}  # fmt: skip
    return {key: paths for key, paths in found.items() if key[:2] not in left}


def own_shifts(inputs: PageInputs) -> list[SharedShift]:
    """Return the differences alike in every condition that no single image makes."""
    intensity = inputs.findings.intensity
    if intensity is None:
        return []
    known = of_named_images(inputs)
    return [
        s
        for s in shared_shifts(inputs, intensity)
        if not any(_key(c) in known for c in s.comparisons)
    ]


def own_differences(inputs: PageInputs) -> list[RepeatComparison]:
    """Return the other differences between repeats that no single image makes."""
    intensity = inputs.findings.intensity
    if intensity is None:
        return []
    known = of_named_images(inputs)
    return [c for c in other_differences(intensity, own_shifts(inputs)) if _key(c) not in known]


def own_channels(inputs: PageInputs) -> list[str]:
    """Return the channels in which a repeat itself is named, the most important first."""
    first = [s.channel for s in own_shifts(inputs)]
    return list(dict.fromkeys([*first, *sorted(c.channel for c in own_differences(inputs))]))


def unexplained(inputs: PageInputs) -> list[ChannelFinding]:
    """Return the channels that look unlike themselves for no difference between repeats.

    Only a difference that is itself a finding explains one, else neither would be on the page.
    None of a channel that cannot be judged (:func:`.report_page_findings.unjudged`).
    """
    identity = inputs.findings.identity
    named = [*own_differences(inputs), *(c for s in own_shifts(inputs) for c in s.comparisons)]
    unknown = unjudged(inputs)
    return [
        f
        for f in (identity.findings if identity else ())
        if not explained_by(f, named) and not (f.code == UNLIKE_OTHERS and f.channel in unknown)
    ]


def one_image_text(inputs: PageInputs, known: Mapping[Key, tuple[str, ...]] | None = None) -> str:
    """Return the sentence on the images that make a difference between repeats; or ""."""
    known = of_named_images(inputs) if known is None else known
    if not known:
        return ""
    paths = sorted({path for paths in known.values() for path in paths})
    names = named(short_names(inputs, paths))
    limit = limit_text(inputs.findings.intensity.settings.repeat_fold_limit)
    places: dict[str, set[str]] = {}
    for condition, channel, _ in known:
        places.setdefault(channel, set()).add(inputs.condition(condition))
    where = in_conditions([f"{c} ({', '.join(sorted(of))})" for c, of in sorted(places.items())])
    return say("without", n=len(paths), names=names, channels=where, limit=limit)


def one_image_card(inputs: PageInputs) -> list[Action]:
    """Return the note on repeats that differ by an image named already; none without any."""
    if not (known := of_named_images(inputs)):
        return []
    paths = sorted({path for paths in known.values() for path in paths})
    names = named(short_names(inputs, paths))
    channels = sorted({channel for _, channel, _ in known})
    about = About(
        ONE_IMAGE,
        images=tuple(paths),
        channels=tuple(channels),
        conditions=tuple(sorted({condition for condition, *_ in known})),
    )
    told = say("card", names=names, channels=named(channels), without=one_image_text(inputs, known))
    return [Action(**told, about=about, compare=False)]


__all__ = [
    "ONE_IMAGE",
    "of_named_images",
    "one_image_card",
    "one_image_text",
    "own_channels",
    "own_differences",
    "own_shifts",
    "unexplained",
]
