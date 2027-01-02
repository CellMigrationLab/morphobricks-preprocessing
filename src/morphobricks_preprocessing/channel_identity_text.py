"""The words of the channel check: warnings, limits and the command line's text.

Pure, ASCII only (the command line prints it on Windows consoles too); ``docs/advanced/contract.md``
§14.1.
"""

from __future__ import annotations

from collections.abc import Sequence

from ._report_text import texts
from .channel_identity_model import (
    CHANNEL_IDENTITY_CODES,
    POSSIBLE_CHANNEL_SWAP,
    ChannelFinding,
    ChannelIdentityReport,
    ChannelIdentitySettings,
)
from .validation import ValidationIssue, plural, warning

say = texts("identity")


def finding_issues(findings: Sequence[ChannelFinding], against: str) -> list[ValidationIssue]:
    """Return the findings as warnings; the two channels of an exchange are one."""
    issues, shares = [], {(f.unit, f.channel): f.share for f in findings}
    for f in findings:
        if f.code == POSSIBLE_CHANNEL_SWAP and f.nearest < f.channel:
            continue  # said with the other channel
        messages = say(
            "messages",
            place=f.unit.label,
            channel=f.channel,
            near=f.nearest,
            own=f.own,
            share=f.share,
            back=shares.get((f.unit, f.nearest), 0.0),
            others=say("others")[against],
        )
        issues.append(warning(f.code, messages[f.code], (f.unit.label,), say("actions")[f.code]))
    return issues


def describe_settings(settings: ChannelIdentitySettings) -> str:
    """Describe the limits in plain words."""
    return say("limits", settings=settings)


def channel_identity_summary(report: ChannelIdentityReport) -> str:
    """Describe the check in one line: the channels compared and the number of warnings."""
    if not report.compared:
        return say("none_checked_listed") if report.not_checked else say("none_checked")
    found = plural(len(report.issues), "channel warning") + "."
    n, others = len(report.compared), say("others")[report.against]
    said = say("compared", n=n, others=others)
    return said + (found if report.issues else say("all_alike"))


def channel_identity_text(report: ChannelIdentityReport) -> str:
    """Describe the check as plain ASCII text: summary, limits, warnings by kind, not checked."""
    lines = [f"Channel check: {channel_identity_summary(report)}"]
    if report.compared:
        lines.append(f"  {say('limits_used', limits=describe_settings(report.settings))}")
    for code in CHANNEL_IDENTITY_CODES:
        found = [issue for issue in report.issues if issue.code == code]
        if found:
            lines += ["", f"{say('titles')[code]} ({code}, {len(found)}):"]
            lines += [f"  - {issue.message}" for issue in found]
            lines.append(f"  What to do: {found[0].action}")
    named = {f.unit for f in report.findings if f.code == POSSIBLE_CHANNEL_SWAP}
    if single := [e for e in report.images if e.unit not in named]:
        lines += ["", f"{say('single_images')} ({len(single)}):"]
        lines += [f"  - {e.image}: {' and '.join(e.channels)}" for e in single]
    if report.not_checked:
        lines += ["", f"Not checked ({len(report.not_checked)}):"]
        lines += [
            f"  - {n.unit.label}, channel {n.channel}: {n.reason}" for n in report.not_checked
        ]
    return "\n".join(lines)
