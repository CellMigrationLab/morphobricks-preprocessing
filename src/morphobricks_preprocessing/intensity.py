"""Intensity checks on the histogram table (``docs/advanced/contract.md`` §14, follow-up P5).

After the histograms are computed, the normalization brick's
:func:`~morphobricks_normalization.summaries.image_summaries` pools every image's
Z and T planes per channel, and
:func:`~morphobricks_normalization.checks.intensity_checks` compares the images
(normalization contract §7, N38): biological repeats of a condition that differ,
saturated images and images without intensity spread. Its check of single images is not
used: :mod:`.image_unlike` takes its place, from these summaries and ``image_qc.csv``. Its
:func:`~morphobricks_normalization.checks.unchecked_channels` names each image
channel without finite pixels, which those checks cannot see (normalization
issue #57). Comparisons stay within a condition, so a treatment effect is never
reported. Everything is computed from the table's rows; no image is read and
nothing is written.

This module also prepares what the notebook plots, channel by channel: the
image medians and high percentiles per condition and biological repeat, with the
flagged images, and the pooled intensity distribution of each biological repeat.
The drawing itself is in :mod:`.notebook_ui`; the command line prints the
warnings only.
"""

from __future__ import annotations

import os
from collections.abc import Iterable, Mapping
from dataclasses import dataclass, field
from functools import cached_property
from typing import TYPE_CHECKING

import numpy as np
from morphobricks_normalization.checks import (
    MIN_REPEATS_JUDGED,
    IntensityCheckSettings,
    intensity_checks,
    unchecked_channels,
)
from morphobricks_normalization.issues import (
    CHANNEL_WITHOUT_FINITE_PIXELS,
    IMAGE_INTENSITY_OUTLIER,
    IMAGE_OUTLIER_NOT_ASSESSABLE,
    INFO,
    NO_INTENSITY_SPREAD,
    REPEAT_INTENSITY_SHIFT,
    REPEAT_SHIFT_NOT_ASSESSABLE,
    SATURATED_IMAGE,
    SATURATION_NOT_ASSESSABLE,
    Issue,
)
from morphobricks_normalization.parquet_io import read_plane_histograms
from morphobricks_normalization.pooling import NoValidPixelsError, PooledHistogram
from morphobricks_normalization.records import PlaneRecord
from morphobricks_normalization.repeat_comparison import RepeatComparison, compare_repeats
from morphobricks_normalization.settings import DEFAULT_PERCENTILE
from morphobricks_normalization.summaries import ImageSummary, image_summaries

from ._report_text import texts
from .image_check_limits import UNLIKE_FEWEST, UNLIKE_LIMIT
from .report_limits import ReportLimits
from .validation import ValidationIssue, plural, warning

if TYPE_CHECKING:
    from .image_unlike import Unlike

say = texts("intensity")

UNLIKE = "image_unlike_others"
"""The code of an image unlike the others of its condition and repeat (:mod:`.image_unlike`)."""
NOT_USED = (IMAGE_INTENSITY_OUTLIER, IMAGE_OUTLIER_NOT_ASSESSABLE)
"""Normalization's check of single images, not used: :mod:`.image_unlike` takes its place."""
SATURATED_SIGNAL, TISSUE_MOSTLY_LOST = "saturated_signal", "tissue_mostly_lost"
"""The codes of this brick's own checks on the part that holds signal (:mod:`.signal_checks`)."""
GLASS_CODES = NEARLY_ALL_TISSUE, NO_GLASS, GLASS_UNSURE = (
    "nearly_all_tissue",
    "no_glass_found",
    "glass_not_sure",
)
"""The codes of a colour image whose glass may be wrong, and so its tissue."""
INTENSITY_CODES = (
    UNLIKE,
    REPEAT_INTENSITY_SHIFT,
    TISSUE_MOSTLY_LOST,
    *GLASS_CODES,
    SATURATED_IMAGE,
    SATURATED_SIGNAL,
    NO_INTENSITY_SPREAD,
    CHANNEL_WITHOUT_FINITE_PIXELS,
)
# Checks that could not be made (normalization 0.11.0, severity ``info``): notes, not warnings.
NOTE_CODES = (REPEAT_SHIFT_NOT_ASSESSABLE, SATURATION_NOT_ASSESSABLE)
# Findings about one image, which the plots mark on that image.
IMAGE_CODES = (
    UNLIKE,
    TISSUE_MOSTLY_LOST,
    SATURATED_IMAGE,
    SATURATED_SIGNAL,
    NO_INTENSITY_SPREAD,
)


@dataclass(frozen=True)
class IntensityReport:
    """The intensity checks of one histogram table.

    Attributes
    ----------
    summaries
        One per image, sorted by condition, biological repeat, technical repeat
        and path.
    issues
        The normalization brick's findings, in its order: image outliers, repeat
        shifts, saturated images, images without spread; then the image channels
        without finite pixels, which were not checked. Each has the channel it is
        about (``Issue.channel``). Since normalization 0.11.0 they include ``info``
        notes, checks that could not be made (:attr:`notes`); the others are
        :attr:`warnings`.
    settings
        The limits used.
    tissue
        True when the summaries are those of the stained pixels of colour images
        (:func:`.signal_checks.with_signal`): a median, and no percentile.
    limits
        From which size the page and the notebook name something (:mod:`.report_limits`).
    unlike
        How far each image is from the others of its condition and repeat, by path; empty until
        :func:`.image_unlike.with_unlike` compares them.
    """

    summaries: tuple[ImageSummary, ...] = ()
    issues: tuple[Issue, ...] = ()
    settings: IntensityCheckSettings = field(default_factory=IntensityCheckSettings)
    tissue: bool = False
    limits: ReportLimits = field(default_factory=ReportLimits)
    unlike: Mapping[str, Unlike] = field(default_factory=dict)

    @property
    def warnings(self) -> tuple[Issue, ...]:
        """The findings to read: every issue that is not an ``info`` note."""
        return tuple(i for i in self.issues if i.severity != INFO)

    @property
    def notes(self) -> tuple[Issue, ...]:
        """The checks that could not be made (severity ``info``); never counted as warnings."""
        return tuple(i for i in self.issues if i.severity == INFO)

    def conditions_with_few_repeats(self) -> tuple[tuple[str, int], ...]:
        """Each condition with fewer than ``MIN_REPEATS_JUDGED`` biological repeats, and its count.

        Normalization compares repeats from ``MIN_REPEATS_JUDGED`` (2) on: the biological repeat
        is the unit of replication, and the images (fields of view) of one repeat do not count
        as repeats.
        """
        repeats: dict[str, set[str]] = {}
        for summary in self.summaries:
            repeats.setdefault(summary.condition, set()).add(summary.biological_repeat)
        return tuple(
            (condition, len(found))
            for condition, found in repeats.items()
            if len(found) < MIN_REPEATS_JUDGED
        )

    @property
    def channel_ids(self) -> tuple[str, ...]:
        """Every channel ID some image has, sorted; empty without images.

        Images may have different channels (Stage 3): each channel is checked among the
        images that have it, by ID.
        """
        return tuple(sorted({c for summary in self.summaries for c in summary.channels}))

    @property
    def high_percentile(self) -> float:
        """The high percentile of the summaries, in percent (99.8 by default)."""
        return self.summaries[0].percentile[1] if self.summaries else DEFAULT_PERCENTILE[1]

    def flagged_images(self, channel: str) -> dict[str, tuple[str, ...]]:
        """Return the codes of the warnings about each image in ``channel``, by path."""
        found: dict[str, list[str]] = {}
        for issue in self.issues:
            if issue.channel == channel and issue.code in IMAGE_CODES:
                for path in issue.items:
                    codes = found.setdefault(path, [])
                    if issue.code not in codes:
                        codes.append(issue.code)
        return {path: tuple(codes) for path, codes in found.items()}

    def shifted_repeats(self, channel: str) -> set[tuple[str, str]]:
        """Return the ``(condition, biological_repeat)`` named as different in ``channel``.

        The dimmest and the brightest repeat of each condition reported; which of the two is
        unusual is not known.
        """
        shifted = set()
        for issue in self.issues:
            if issue.channel == channel and issue.code == REPEAT_INTENSITY_SHIFT:
                for item in issue.items:
                    condition, _, repeat = item.partition("/")
                    shifted.add((condition, repeat))
        return shifted

    @cached_property
    def group_sizes(self) -> dict[tuple[str, str, str], int]:
        """Images with a value per ``(condition, biological_repeat, channel)``.

        These are the groups of the image comparison: normalization compares an image only within
        its group.
        """
        sizes: dict[tuple[str, str, str], int] = {}
        for summary in self.summaries:
            for key in _groups_of(summary):
                sizes[key] = sizes.get(key, 0) + 1
        return sizes

    def not_compared(self) -> tuple[int, int]:
        """Return how many images were compared in no channel, and in only some of theirs.

        Only for lack of images in their groups (:attr:`group_sizes`). An image without a value
        in any channel is not counted: its own warning names it.
        """
        none = some = 0
        for summary in self.summaries:
            groups = _groups_of(summary)
            small = sum(self.group_sizes[key] < UNLIKE_FEWEST for key in groups)
            none += bool(groups) and small == len(groups)
            some += 0 < small < len(groups)
        return none, some

    def not_compared_lines(self) -> list[str]:
        """Say how many images were not compared with others, and why; nothing when all were.

        For the command line and the notebook (issue #852).
        """
        none, some = self.not_compared()
        why = f"fewer than {UNLIKE_FEWEST} images in their condition and biological repeat"
        lines = []
        if none:
            lines.append(
                f"{plural(none, 'image')} not compared with others: {why}. "
                "Only checks of each image on its own were made for them."
            )
        if some:
            lines.append(
                f"{plural(some, 'image')} compared with others in only some channels: {why} "
                "have the other channels."
            )
        return lines

    @cached_property
    def comparisons(self) -> tuple[RepeatComparison, ...]:
        """Every comparison of the biological repeats of a condition, reported or not."""
        return tuple(compare_repeats(self.summaries))

    def is_named(self, comparison: RepeatComparison) -> bool:
        """Return whether ``comparison`` reaches the limit, so a warning names it."""
        return comparison.reaches(self.settings.repeat_fold_limit)

    def validation_issues(self) -> list[ValidationIssue]:
        """Return the warnings as this brick's validation issues, for printing and showing."""
        return [warning(i.code, i.message, i.items, i.action) for i in self.warnings]


def _groups_of(summary: ImageSummary) -> list[tuple[str, str, str]]:
    """Return the comparison groups of one image: one per channel in which it has a value."""
    return [
        (summary.condition, summary.biological_repeat, channel)
        for channel, median in zip(summary.channels, summary.median, strict=True)
        if median is not None
    ]


@dataclass(frozen=True)
class RepeatBox:
    """The image values of one condition and biological repeat in one channel, for a box plot.

    Attributes
    ----------
    condition, biological_repeat
        The folder labels.
    paths
        The images with a value in the channel.
    medians, highs
        Their median and high percentile, in the order of ``paths`` (no high percentile, None,
        for the stained pixels of colour images).
    flagged
        For each image, the codes of the warnings about it in the channel.
    shifted
        True when the biological repeat is one of two reported as different in the channel.
    """

    condition: str
    biological_repeat: str
    paths: tuple[str, ...]
    medians: tuple[float, ...]
    highs: tuple[float | None, ...]
    flagged: tuple[tuple[str, ...], ...]
    shifted: bool = False

    @property
    def label(self) -> str:
        """``condition / biological repeat``, for the plot's axis."""
        return f"{self.condition} / {self.biological_repeat}"


def check_intensities(
    records: Iterable[PlaneRecord], settings: IntensityCheckSettings | None = None
) -> IntensityReport:
    """Summarise every image of the table and run the intensity checks.

    An image channel without finite pixels (every value NaN or infinite) has blank
    summaries, so the four checks cannot see it; the normalization brick's
    :func:`~morphobricks_normalization.checks.unchecked_channels` names each one as a
    ``channel_without_finite_pixels`` warning (normalization issue #57), after the
    four checks' warnings.

    Parameters
    ----------
    records
        Rows of ``plane_histograms.parquet``.
    settings
        The limits; None uses the defaults (``outlier_limit`` 3.0,
        ``saturation_limit`` 0.01, ``min_images`` 5,
        ``repeat_fold_limit`` 1.5).

    Returns
    -------
    IntensityReport
        The summaries and warnings. Images are never read.
    """
    return summaries_report(image_summaries(records), settings)


def summaries_report(
    summaries: Iterable[ImageSummary], settings: IntensityCheckSettings | None = None
) -> IntensityReport:
    """Run the intensity checks on image summaries already made (:func:`check_intensities`).

    ``summaries`` are one per image, in the order of
    :func:`~morphobricks_normalization.summaries.image_summaries`; the report page's table read
    in parts makes them image by image (:mod:`.report_page_table`).
    """
    settings = IntensityCheckSettings() if settings is None else settings
    summaries = tuple(summaries)
    issues = (*intensity_checks(summaries, settings), *unchecked_channels(summaries))
    used = tuple(issue for issue in issues if issue.code not in NOT_USED)
    return IntensityReport(summaries, used, settings)


def check_table(
    path: str | os.PathLike, settings: IntensityCheckSettings | None = None
) -> tuple[list[PlaneRecord], IntensityReport]:
    """Read a ``plane_histograms.parquet`` and check its intensities.

    Raises
    ------
    morphobricks_normalization.table_format.PlaneHistogramsError
        If the file is not a histogram table this version can read.
    """
    records = read_plane_histograms(path)
    return records, check_intensities(records, settings)


def repeat_boxes(report: IntensityReport, channel: str) -> list[RepeatBox]:
    """Return the image values of every condition and biological repeat in ``channel``.

    ``channel`` is a canonical channel ID. Images without the channel (absent from their
    unit) or without finite pixels in it are left out; a repeat with no such image is left
    out too. Sorted by condition, then biological repeat.
    """
    flagged = report.flagged_images(channel)
    shifted = report.shifted_repeats(channel)
    groups: dict[tuple[str, str], list[tuple[ImageSummary, int]]] = {}
    for summary in report.summaries:
        if channel not in summary.channels:
            continue
        index = summary.channels.index(channel)
        if summary.median[index] is None:
            continue
        key = (summary.condition, summary.biological_repeat)
        groups.setdefault(key, []).append((summary, index))
    return [
        RepeatBox(
            condition,
            repeat,
            tuple(s.source_relative_path for s, _ in members),
            tuple(s.median[i] for s, i in members),
            tuple(s.p_high[i] for s, i in members),
            tuple(flagged.get(s.source_relative_path, ()) for s, _ in members),
            (condition, repeat) in shifted,
        )
        for (condition, repeat), members in sorted(groups.items())
    ]


def repeat_distributions(
    records: Iterable[PlaneRecord], channel: str
) -> dict[str, dict[str, PooledHistogram]]:
    """Pool ``channel`` of every biological repeat, condition by condition.

    ``channel`` is a canonical channel ID. A condition's repeat is drawn only when every
    plane of it has the channel: a repeat whose acquisitions have it only partly is left out
    (never pooled over the planes that have it without the user's choice, Spec
    ``A_SCOPE_INCOMPLETE``), and so is a repeat without it.

    Returns
    -------
    dict
        ``{condition: {biological_repeat: PooledHistogram}}``, sorted; repeats
        without finite pixels in the channel are left out.
    """
    groups: dict[tuple[str, str], list[PlaneRecord]] = {}
    for record in records:
        groups.setdefault((record.condition, record.biological_repeat), []).append(record)
    groups = {
        key: members
        for key, members in groups.items()
        if all(record.has_channel(channel) for record in members)
    }
    curves: dict[str, dict[str, PooledHistogram]] = {}
    for (condition, repeat), members in sorted(groups.items()):
        try:
            pooled = PooledHistogram(members, channel=channel)
        except NoValidPixelsError:
            continue
        curves.setdefault(condition, {})[repeat] = pooled
    return curves


def cumulative_share(pooled: PooledHistogram) -> np.ndarray:
    """Share of the pooled pixels at or below each bin's value."""
    return np.cumsum(pooled.counts) / pooled.pixel_count


CHECK_TITLES = {
    UNLIKE: "Images unlike the others of their biological repeat",
    REPEAT_INTENSITY_SHIFT: "Biological repeats of one condition that differ",
    TISSUE_MOSTLY_LOST: "Images with much less tissue than the others",
    NEARLY_ALL_TISSUE: "Images that are nearly all tissue",
    NO_GLASS: "Images without a clear area of empty glass",
    GLASS_UNSURE: "Images in which the empty glass is not sure",
    SATURATED_IMAGE: "Saturated images",
    SATURATED_SIGNAL: "Images whose signal is saturated",
    NO_INTENSITY_SPREAD: "Images without intensity spread",
    CHANNEL_WITHOUT_FINITE_PIXELS: "Image channels without finite pixels, not checked",
    REPEAT_SHIFT_NOT_ASSESSABLE: "Biological repeats that could not be compared",
    SATURATION_NOT_ASSESSABLE: "Images whose saturation check could not be made",
}


def describe_settings(settings: IntensityCheckSettings) -> str:
    """Describe the limits in plain words, for the command line and the notebook."""
    return say(
        "limits",
        unlike=UNLIKE_LIMIT,
        saturation=100 * settings.saturation_limit,
        fold=settings.repeat_fold_limit,
    )


NOT_CHECKED = "not made. Every image is a Z-stack, and intensity is not checked for Z-stacks."
"""Said instead of the checks when the run holds no plane image, so no image was checked."""


def intensity_text(report: IntensityReport) -> str:
    """Describe the checks as plain text: the summary, the limits, each kind of warning, the notes.

    Images not compared with others for lack of images are counted right after the summary
    (:meth:`IntensityReport.not_compared_lines`), so "no
    intensity warnings" never stands for a check not made.

    Each kind lists its findings (image or repeat, channel ID and the
    compared values, as the normalization brick words them) and says once what
    to do. The notes (checks that could not be made) follow in their own
    "Notes" section and are not warnings. A run of Z-stacks only has no image to
    check: that is said, never "no warnings".
    """
    if not report.summaries:
        return f"Intensity checks: {intensity_summary(report)}"
    lines = [
        f"Intensity checks: {intensity_summary(report)}",
        *(f"  {line}" for line in report.not_compared_lines()),
        f"  {say('limits_used', limits=describe_settings(report.settings))}",
    ]
    lines += _kinds_text(report.warnings, INTENSITY_CODES, "")
    if report.notes:
        lines += ["", "Notes (checks that could not be made; these are not warnings):"]
        lines += _kinds_text(report.notes, NOTE_CODES, "  ")
    return "\n".join(lines)


def _kinds_text(issues: tuple[Issue, ...], codes: tuple[str, ...], indent: str) -> list[str]:
    """Return the lines of ``issues``, one block per code of ``codes``, indented by ``indent``."""
    lines: list[str] = []
    for code in codes:
        found = [issue for issue in issues if issue.code == code]
        if not found:
            continue
        lines += ["", f"{indent}{CHECK_TITLES[code]} ({code}, {len(found)}):"]
        lines += [f"{indent}  - {issue.message}" for issue in found]
        lines.append(f"{indent}  What to do: {found[0].action}")
    return lines


def intensity_summary(report: IntensityReport) -> str:
    """Describe the checks in one line, e.g. ``"12 images checked: 2 intensity warnings."``.

    Notes, checks that could not be made, are counted apart, e.g.
    ``"12 images checked: no intensity warnings, 1 note."``.
    Without any image: :data:`NOT_CHECKED`.
    """
    if not report.summaries:
        return NOT_CHECKED
    images = plural(len(report.summaries), "image")
    found = (
        plural(len(report.warnings), "intensity warning")
        if report.warnings
        else ("no intensity warnings")
    )
    notes = f", {plural(len(report.notes), 'note')}" if report.notes else ""
    return f"{images} checked: {found}{notes}."
