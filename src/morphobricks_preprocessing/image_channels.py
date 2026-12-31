"""Channels that look exchanged in a single image, compared with the other images of its repeat.

The check of the channels of a run (:mod:`.channel_identity`) compares wells or dishes, by the
middle of their images: one image whose channels were exchanged is lost in it. Here each image is a
unit of its own, compared with the others of its condition and biological repeat. Used by an
ordinary run (:func:`exchanged_channels`) and while images are acquired (:mod:`.live_checks`).

Named are only channels that look like **each other** (:func:`exchanged`): one channel that looks
like another one may just be dimmer. The check only knows how bright the channels are: two of
about the same brightness can be exchanged without being named. On 216 cell painting images it
named none wrongly, and found 186 of 720 exchanges made on purpose. Pure.
"""

from __future__ import annotations

from collections.abc import Collection, Iterable
from dataclasses import replace

from morphobricks_normalization.summaries import ImageSummary

from .channel_identity import check_channel_identity
from .channel_identity_model import (
    AMBIGUOUS_CHANNEL_SWAP,
    ChannelFinding,
    ChannelIdentitySettings,
    Unit,
)
from .image_checks_model import CheckResult, Flag, result_of
from .image_groups import UNAVAILABLE, few_reasons, single_images
from .report_page_model import PageInputs

EXCHANGED = "image_channels_exchanged"
ONE_CHANNEL = "one_channel"


def image_findings(
    images: Iterable[ImageSummary], settings: ChannelIdentitySettings, only: Unit | None = None
) -> tuple[ChannelFinding, ...]:
    """Return the channels that do not look like themselves among images of one repeat."""
    units = [replace(s, technical_repeat=s.source_relative_path) for s in images]
    return check_channel_identity(units, settings, only=only).findings


def exchanged(
    found: Iterable[ChannelFinding], image: str, blank: Collection[str] = ()
) -> tuple[list[ChannelFinding], tuple[str, ...]]:
    """Return the findings on channels of ``image`` that look like each other, and the channels."""
    findings = [
        f
        for f in found
        if f.unit.technical_repeat == image
        and f.channel not in blank
        and (f.mutual or f.code == AMBIGUOUS_CHANNEL_SWAP)
    ]
    channels = {f.channel for f in findings} | {f.nearest for f in findings if f.nearest}
    channels |= {name for f in findings for name, _ in f.alternatives}
    return findings, tuple(sorted(channels))


def exchanged_channels(inputs: PageInputs) -> CheckResult:
    """Return the images in which two channels look exchanged, one flag for each channel.

    The score of a flag is the distance to the channel's own usual look, in spreads.
    """
    images = [f.relative_path for f in inputs.manifest.files]
    intensity, identity = inputs.findings.intensity, inputs.findings.identity
    reasons = single_images(inputs.manifest.files, inputs.manifest.image_type)
    if intensity is None or identity is None:
        return result_of(EXCHANGED, images, {**dict.fromkeys(images, UNAVAILABLE), **reasons})
    settings = identity.settings
    groups: dict[tuple[str, str], list[ImageSummary]] = {}
    for s in intensity.summaries:
        if s.source_relative_path in reasons:
            continue
        if len(s.channels) < 2:
            reasons[s.source_relative_path] = ONE_CHANNEL
            continue
        groups.setdefault((s.condition, s.biological_repeat), []).append(s)
    judged, flags = set(), []
    for members in groups.values():
        if len(members) < max(intensity.settings.min_images, settings.min_reference + 1):
            continue
        judged |= {s.source_relative_path for s in members}
        found = image_findings(members, settings)
        blank = {
            (s.source_relative_path, c)
            for s in members
            for c, low, high in zip(s.channels, s.p_low, s.p_high, strict=True)
            if high is None or low == high
        }
        for path in sorted({f.unit.technical_repeat for f in found}):
            ours, _ = exchanged(found, path, {c for p, c in blank if p == path})
            flags += [Flag((path,), f.channel, f.distance, measure=f.nearest or "") for f in ours]
    valued = {s.source_relative_path for members in groups.values() for s in members}
    reasons = few_reasons(images, reasons, judged, valued)
    return result_of(EXCHANGED, images, reasons, flags, settings.outlier_limit)


__all__ = ["EXCHANGED", "exchanged", "exchanged_channels", "image_findings"]
