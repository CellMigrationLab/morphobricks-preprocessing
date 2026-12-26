"""Which differences between images the page and the notebook list (owner, 22 and 26 December 2026).

The outlier check names every image far from the others of its repeat, however small the
difference is. People are shown only those of :data:`LISTED_FOLD` or more, with the number of
smaller ones in one line. This changes what is shown, never what a run records: its files,
warnings and exit code keep every difference. Every other check is listed whatever its size.
"""

from __future__ import annotations

import math
from collections.abc import Collection, Mapping, Sequence
from dataclasses import replace

from morphobricks_normalization.issues import IMAGE_INTENSITY_OUTLIER

from .discovery_report import REPORT_TEXT_FILENAME
from .intensity import IntensityReport
from .report_page_findings import StandOut, standing_out
from .report_page_model import Findings
from .validation import plural

LISTED_FOLD = 2
"""An image this many times brighter or dimmer than the others of its repeat is listed.

With 1.5 and images that vary by 15 %, about a third of the normal repeats of 5 images named one;
with 2 almost none, and an image 3-fold too dim is still found (owner, 26 December 2026)."""

CONDITION_FOLD = 1.5
"""Conditions whose background, or whose outlined part, differs this many times are named."""


def is_listed(item: StandOut) -> bool:
    """Return True for a difference of :data:`LISTED_FOLD` or more, either way.

    An image without a ratio because a value is 0 or below (an empty image) is listed: its
    difference has no size. Two values that are both close to zero are not. A saturated value can
    hide how large a difference is: such an image is listed from :data:`CONDITION_FOLD`.
    """
    if item.near_zero:
        return False
    fold = CONDITION_FOLD if item.twofold is None else LISTED_FOLD
    return item.ratio is None or item.change >= math.log2(fold) - 1e-9


def listed(report: IntensityReport) -> tuple[IntensityReport, tuple[str, ...]]:
    """Return ``report`` without its smaller differences between images, and those images.

    An image keeps all its outlier warnings when its largest one is listed.
    """
    smaller = tuple(sorted(i.path for i in standing_out(report) if not is_listed(i)))
    left_out = set(smaller)
    kept = tuple(
        i
        for i in report.issues
        if i.code != IMAGE_INTENSITY_OUTLIER or not left_out.issuperset(i.items)
    )
    return (replace(report, issues=kept) if smaller else report), smaller


def listed_findings(findings: Findings) -> Findings:
    """Return the page's findings with only the differences between images it lists."""
    if findings.intensity is None:
        return findings
    report, smaller = listed(findings.intensity)
    return replace(findings, intensity=report, smaller=smaller)


def listed_issues(issues: Sequence[Mapping], smaller: Collection[str]) -> list[Mapping]:
    """Return the run's recorded issues without the outlier warnings of the ``smaller`` images."""
    left_out = set(smaller)
    return [
        i
        for i in issues
        if i.get("code") != IMAGE_INTENSITY_OUTLIER
        or not i.get("paths")
        or not left_out.issuperset(i["paths"])
    ]


def smaller_text(smaller: Collection[str]) -> str:
    """Return the one line on the differences that are not listed; empty without any."""
    if not smaller:
        return ""
    differ = "differs" if len(smaller) == 1 else "differ"
    return (
        f"{plural(len(smaller), 'image')} {differ} less than {LISTED_FOLD:g}-fold from the others "
        f"of the same repeat, or only by a few grey levels: not listed, all in "
        f"{REPORT_TEXT_FILENAME}."
    )


__all__ = [
    "CONDITION_FOLD",
    "LISTED_FOLD",
    "is_listed",
    "listed",
    "listed_findings",
    "listed_issues",
    "smaller_text",
]
