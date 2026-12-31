"""The words of the channel-identity check: warnings, limits and the command line's text.

Pure, ASCII only (the command line prints it on Windows consoles too); ``docs/advanced/contract.md``
§14.1.
"""

from __future__ import annotations

from collections.abc import Sequence

from ._report_text import texts
from .channel_identity_model import (
    AMBIGUOUS_CHANNEL_SWAP,
    CHANNEL_IDENTITY_CODES,
    POSSIBLE_CHANNEL_SWAP,
    ChannelFinding,
    ChannelIdentityReport,
    ChannelIdentitySettings,
)
from .validation import ValidationIssue, plural, warning

say = texts("identity")


def finding_issues(
    findings: Sequence[ChannelFinding], settings: ChannelIdentitySettings
) -> list[ValidationIssue]:
    """Return the findings as warnings, naming the unit once per warning.

    A mutual swap is one warning, and so is each ambiguous group (every channel of it).
    """
    by_place = {(f.unit, f.channel): f for f in findings}
    issues, done = [], set()
    for found in findings:
        if (found.unit, found.channel) in done:
            continue
        partner = by_place.get((found.unit, found.nearest)) if found.mutual else None
        if found.code == AMBIGUOUS_CHANNEL_SWAP:
            group = _group(found, by_place)
            done.update((f.unit, f.channel) for f in group)
            message = _ambiguous_message(group, settings.pair_tolerance)
        elif partner is not None:
            done.add((partner.unit, partner.channel))
            message = _swap_message(found, partner)
        else:
            message = _message(found, settings)
        action = say("actions")[found.code]
        issues.append(warning(found.code, message, (found.unit.label,), action))
    return issues


def _group(found: ChannelFinding, by_place: dict[tuple, ChannelFinding]) -> list[ChannelFinding]:
    """Return the ambiguous findings of ``found``'s unit linked to it, sorted by channel."""
    group, todo = {}, [found]
    while todo:
        item = todo.pop()
        if item.channel in group:
            continue
        group[item.channel] = item
        for channel, _ in item.alternatives:
            other = by_place.get((item.unit, channel))
            if other is not None and other.code == AMBIGUOUS_CHANNEL_SWAP:
                todo.append(other)
    return [group[channel] for channel in sorted(group)]


def _names(channels: Sequence[str]) -> str:
    """Return the channels as words: ``A``, ``A and B`` or ``A, B and C``."""
    return channels[0] if len(channels) == 1 else f"{', '.join(channels[:-1])} and {channels[-1]}"


def _ambiguous_message(group: Sequence[ChannelFinding], tolerance: float) -> str:
    """Word an ambiguous swap: every channel, its own distance and those to its alternatives.

    ``tolerance`` is the limits' ``pair_tolerance``, the one the group was found with.
    """
    parts = [
        say(
            "ambiguous_part",
            channel=found.channel,
            alike=" or ".join(c for c, _ in found.alternatives),
            distance=found.distance,
            near=", ".join(f"{d:.1f} to {c}" for c, d in found.alternatives),
        )
        for found in group
    ]
    said = say(
        "ambiguous",
        place=group[0].unit.label,
        channels=_names([f.channel for f in group]),
        others=say("others")[any(f.across_conditions for f in group)],
        parts="; ".join(parts),
        tolerance=tolerance,
    )
    return said + "".join(
        say("ambiguous_alike", alike=_names([c for c, _ in f.alternatives]), channel=f.channel)
        for f in group
        if len(f.alternatives) > 1
    )


def _swap_message(first: ChannelFinding, second: ChannelFinding) -> str:
    """Word a mutual swap: both channels, with their distances, in channel order."""
    first, second = sorted((first, second), key=lambda f: f.channel)
    return say(
        "swap",
        place=first.unit.label,
        a=first.channel,
        b=second.channel,
        others=say("others")[first.across_conditions or second.across_conditions],
        a_own=first.distance,
        a_near=first.nearest_distance,
        b_own=second.distance,
        b_near=second.nearest_distance,
    )


def _message(found: ChannelFinding, settings: ChannelIdentitySettings) -> str:
    """Word one finding: the unit, the channel, the distances and the components off."""
    near = found.nearest
    distances = f"distance {found.distance:.1f} to {found.channel}"
    if near is not None:
        distances += f", {found.nearest_distance:.1f} to {near}"
    of = say("others")[found.across_conditions]
    place, channel, limit = found.unit.label, found.channel, settings.outlier_limit
    if found.code == POSSIBLE_CHANNEL_SWAP:
        return say(
            "like_another",
            place=place,
            channel=channel,
            others=of,
            near=near,
            distances=distances,
            limit=limit,
        )
    text = say(
        "unlike",
        place=place,
        channel=channel,
        others=of,
        words=" and ".join(say("components")[name] for name in found.off),
        n=len(found.off),
        distances=distances,
        limit=limit,
    )
    if found.clear and found.nearest_absent:
        text += say("absent", near=near)
    elif near is not None and found.nearest_distance < found.distance:
        text += say("nearest", near=near)
    return text


def describe_settings(settings: ChannelIdentitySettings) -> str:
    """Describe the limits in plain words, for the command line and the notebook."""
    return say("limits", settings=settings)


def channel_identity_summary(report: ChannelIdentityReport) -> str:
    """Describe the check in one line: the channels compared and the number of warnings.

    Only the unit channels compared with a reference count; with none, it says that no
    channel could be checked.
    """
    if not report.compared and not report.not_checked:  # Z-stacks only: no list follows
        return say("none_checked")
    if not report.compared:
        return say("none_checked_listed")
    found = plural(len(report.issues), "channel warning") + "."
    return say("compared", n=report.compared) + (found if report.issues else say("all_alike"))


def not_compared_text(report: ChannelIdentityReport) -> str | None:
    """Name the pixel types whose units were not compared with each other, or None."""
    if len(report.pixel_types) < 2:
        return None
    types = ", ".join(say("types", dtype=dtype, n=n) for dtype, n in report.pixel_types)
    return say("types_apart", types=types)


def channel_identity_text(report: ChannelIdentityReport) -> str:
    """Describe the check as plain ASCII text: summary, limits, warnings by kind, not checked.

    The limits only when a channel was compared: without one they decided nothing.
    """
    lines = [f"Channel identity: {channel_identity_summary(report)}"]
    if report.compared:
        lines.append(f"  {say('limits_used', limits=describe_settings(report.settings))}")
    for code in CHANNEL_IDENTITY_CODES:
        found = [issue for issue in report.issues if issue.code == code]
        if found:
            lines += ["", f"{say('titles')[code]} ({code}, {len(found)}):"]
            lines += [f"  - {issue.message}" for issue in found]
            lines.append(f"  What to do: {found[0].action}")
    if report.not_checked:
        lines += ["", f"Not checked ({len(report.not_checked)}):"]
        lines += [
            f"  - {n.unit.label}, channel {n.channel}: {n.reason}" for n in report.not_checked
        ]
    note = not_compared_text(report)
    if note:
        lines += ["", note]
    return "\n".join(lines)
