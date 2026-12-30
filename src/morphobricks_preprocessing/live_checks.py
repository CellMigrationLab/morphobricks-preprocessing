"""What to tell at once about an image just registered, while others are still acquired.

**Experimental**, for :class:`.field_session.FieldSession`. Every check is the normal run's own,
with the limits that the run of the first images recorded, on the images there are so far:

- of the image alone: saturated pixels, a channel of one value;
- compared with the other images of its condition and biological repeat: how bright it is
  (normalization's image check, from the size the report page names), whether two of its channels
  look swapped (:mod:`.channel_identity`, each image here on its own), whether it has few whole
  outlines, and whether many of its outlines have no partner (:mod:`.outline_checks`).

What needs the whole experiment is not said here: differences between repeats and conditions,
uneven light, the final outliers. A message warns and guides; no image is left out for one.

Pure: what was measured in, messages out.
"""

from __future__ import annotations

from collections.abc import Collection, Iterable, Mapping, Sequence
from dataclasses import dataclass, field, replace
from functools import cached_property

from morphobricks_normalization.checks import IntensityCheckSettings
from morphobricks_normalization.issues import (
    CHANNEL_WITHOUT_FINITE_PIXELS,
    IMAGE_INTENSITY_OUTLIER,
    NO_INTENSITY_SPREAD,
    SATURATED_IMAGE,
)
from morphobricks_normalization.summaries import ImageSummary

from .channel_identity import check_channel_identity
from .channel_identity_model import (
    AMBIGUOUS_CHANNEL_SWAP,
    ChannelFinding,
    ChannelIdentitySettings,
    Unit,
)
from .intensity import SATURATED_SIGNAL, IntensityReport, summaries_report
from .mask_image_sums import ImageSums
from .mask_scan import DEFAULT_THRESHOLDS, MaskReport, report_of
from .outline_checks import FEW, Declared, alone_pairs, alone_share, whole_outlines
from .report_limits import ReportLimits
from .report_page_findings import standing_out
from .report_page_listed import listed
from .signal_checks import SIGNAL_CHECKS_VERSION, with_signal
from .validation import plural

FEW_OUTLINES, WITHOUT_PARTNER = "few_whole_outlines", "outlines_without_partner"
NOT_COMPARED = "not_compared_yet"
"""The codes that a run does not have; the others are those of the run's own checks."""
SATURATED = (SATURATED_IMAGE, SATURATED_SIGNAL)
BLANK = (NO_INTENSITY_SPREAD, CHANNEL_WITHOUT_FINITE_PIXELS)


@dataclass(frozen=True)
class LiveMessage:
    """One thing to know at once.

    ``code`` is stable; ``text`` is a short sentence on what was seen and what you can do;
    ``image`` is its path in the experiment, empty for a message about the start; ``about`` is the
    channels or masks concerned. ``warning`` is False for a note, such as a check that has too few
    images yet.
    """

    code: str
    text: str
    image: str = ""
    about: tuple[str, ...] = ()
    warning: bool = True


@dataclass(frozen=True)
class SeenImage:
    """What was recorded of one image: its labels, its intensities and its masks' counts.

    ``summary`` is None for a Z-stack, whose intensity is not checked; ``colour`` is True for a
    colour image, whose brightest pixels are bare glass. ``saturation`` and
    ``tissue`` are the image's entries of :func:`.signal_checks.signal_data`, ``sums`` the counts
    of the mask step; None (or empty) where the run has none.
    """

    condition: str
    repeat: str
    summary: ImageSummary | None = None
    colour: bool = False
    saturation: tuple[Mapping, ...] = ()
    tissue: Mapping | None = None
    sums: ImageSums | None = None


@dataclass(frozen=True)
class LiveLimits:
    """The limits of the first run and the masks declared, which every message uses."""

    intensity: IntensityCheckSettings = field(default_factory=IntensityCheckSettings)
    identity: ChannelIdentitySettings = field(default_factory=ChannelIdentitySettings)
    report: ReportLimits = field(default_factory=ReportLimits)
    masks: Declared = ()


class LiveChecks:
    """The checks on the images so far; :meth:`about` gives the messages about one of them.

    Parameters
    ----------
    seen
        Every image so far, by its path: those of the first run and those registered since.
    limits
        The limits of the first run.
    every
        True to ask about many images: the channels of all are then compared at once.
    """

    def __init__(
        self, seen: Mapping[str, SeenImage], limits: LiveLimits, *, every: bool = False
    ) -> None:
        self._seen, self._limits, self._every = seen, limits, every
        self._reports: dict[tuple[str, str], IntensityReport] = {}
        self._swaps: dict[tuple[str, str], tuple[ChannelFinding, ...]] = {}

    def about(self, image: str) -> tuple[LiveMessage, ...]:
        """Return the messages about ``image``, one of the images so far."""
        own = self._seen[image]
        group = own.condition, own.repeat
        same = {p: s for p, s in self._seen.items() if (s.condition, s.repeat) == group}
        found = []
        if own.summary is not None:
            if group not in self._reports:
                self._reports[group] = _checked(same.values(), self._limits)
            found += _intensity(image, self._reports[group])
            blank = {c for m in found if m.code in BLANK for c in m.about}
            found += _swapped(image, self._channels(image, group, same.values()), blank)
        if own.sums is not None:
            found += _outlines(image, same, self._masks, self._limits)
        return (*found, *_not_compared(image, own, len(same), self._limits))

    def _channels(
        self, image: str, group: tuple[str, str], same: Iterable[SeenImage]
    ) -> tuple[ChannelFinding, ...]:
        """Return the channels that do not look like themselves, each image being one unit."""
        if group in self._swaps:
            return self._swaps[group]
        units = [
            replace(s.summary, technical_repeat=s.summary.source_relative_path)
            for s in same
            if s.summary is not None
        ]
        only = None if self._every else Unit(*group, image)
        found = check_channel_identity(units, self._limits.identity, only=only).findings
        if self._every:
            self._swaps[group] = found
        return found

    @cached_property
    def _masks(self) -> MaskReport:
        """How the masks relate, such as nuclei in cells: found over every image, as a run does."""
        sums = [s.sums for s in self._seen.values() if s.sums is not None]
        types = sorted({name for s in sums for name in s.pieces})
        return report_of(sums, types, DEFAULT_THRESHOLDS)


def _not_compared(image: str, own: SeenImage, count: int, limits: LiveLimits) -> list[LiveMessage]:
    """Return the note on an image that has too few others beside it."""
    least, where = limits.intensity.min_images, f"{own.condition} / {own.repeat}"
    if count >= least:
        return []
    text = f"Only {count} images of {where} so far: too few to say if this one is unusual."
    if count == 1:
        text = f"This is the first image of {where}: there is nothing to compare it with yet."
    text += " Look at it yourself."
    if own.summary is not None:
        text += f" Its brightness is compared from {least} images on."
    return [LiveMessage(NOT_COMPARED, text, image, warning=False)]


def _intensity(image: str, report: IntensityReport) -> list[LiveMessage]:
    """Return the messages on how bright the image's pixels are."""
    by_code: dict[str, list[str]] = {}
    for issue in report.issues:
        if image in issue.items:
            by_code.setdefault(issue.code, []).append(issue.channel)
    found = []
    if channels := _channels(by_code, SATURATED):
        code = next(c for c in SATURATED if c in by_code)
        text = (
            f"{_listed(channels)}: too many saturated pixels. Lower the exposure or the laser "
            "power for the next images; do not compare how bright this stain is here."
        )
        found.append(LiveMessage(code, text, image, channels))
    if blank := _channels(by_code, BLANK):
        code = next(c for c in BLANK if c in by_code)
        text = (
            f"{_listed(blank)}: blank, every pixel has the same value or none. Check the lamp or "
            "laser, the filter and the camera, then take the image again."
        )
        found.append(LiveMessage(code, text, image, blank))
    if IMAGE_INTENSITY_OUTLIER in by_code:
        found += _brightness(image, report, blank)
    return found


def _checked(same: Iterable[SeenImage], limits: LiveLimits) -> IntensityReport:
    """Return the run's intensity checks on the images of one condition and repeat."""
    planes = [s for s in same if s.summary is not None]
    report = summaries_report((s.summary for s in planes), limits.intensity)
    report = replace(report, limits=limits.report)
    data: dict = {"version": SIGNAL_CHECKS_VERSION, "saturation": None, "tissue": None}
    if not any(s.colour for s in planes):
        entries = [entry for s in planes for entry in s.saturation]
        data["saturation"] = {"limit": limits.report.saturated_signal_limit, "images": entries}
    elif all(s.tissue is not None for s in planes):
        entries = [s.tissue for s in planes]
        data["tissue"] = {"limit": limits.report.lost_tissue_limit, "images": entries}
    return listed(with_signal(report, data))[0]


def _brightness(image: str, report: IntensityReport, blank: Sequence[str]) -> list[LiveMessage]:
    """Return the message on an image far brighter or dimmer than the others of its repeat."""
    item = next(i for i in standing_out(report) if i.path == image)
    channels = tuple(c for c in item.channels if c not in blank)
    if not channels:
        return []
    how = "much brighter or dimmer than"
    if item.ratio is not None:
        brighter = item.ratio > 1
        size = item.ratio if brighter else 1 / item.ratio
        how = f"about {size:.2g} times {'brighter' if brighter else 'dimmer'} than"
    others = len(report.summaries) - 1
    text = (
        f"{_listed(channels)}: {how} the other {plural(others, 'image')} of its condition and "
        "repeat. Check the focus, the exposure and the staining; if they are right, keep it."
    )
    return [LiveMessage(IMAGE_INTENSITY_OUTLIER, text, image, channels)]


def _swapped(
    image: str, found: Iterable[ChannelFinding], blank: Collection[str]
) -> list[LiveMessage]:
    """Return the message on channels of the image that look like each other's.

    Both ways only: one channel that looks like another may just be dimmer.
    """
    findings = [
        f
        for f in found
        if f.unit.technical_repeat == image
        and f.channel not in blank
        and (f.mutual or f.code == AMBIGUOUS_CHANNEL_SWAP)
    ]
    if not findings:
        return []
    channels = {f.channel for f in findings} | {f.nearest for f in findings if f.nearest}
    channels |= {name for f in findings for name, _ in f.alternatives}
    named = tuple(sorted(channels))
    text = (
        f"{_listed(named)} look swapped, compared with the other images of its condition and "
        "repeat. Check the order of the channels and the filters before you go on."
    )
    return [LiveMessage(findings[0].code, text, image, named)]


def _outlines(
    image: str, same: Mapping[str, SeenImage], report: MaskReport, limits: LiveLimits
) -> list[LiveMessage]:
    """Return the messages on the image's masks."""
    found = []
    for counts in whole_outlines(report, limits.masks, same)[0]:
        if image in counts.few:
            text = (
                f"{counts.name}: {counts.whole[image]:g} whole outlines, fewer than {FEW}; "
                f"the middle image of its condition and repeat has {counts.typical:g}. Is "
                "the field nearly empty, or did the segmentation miss cells? Look at the image "
                "with its outlines."
            )
            found.append(LiveMessage(FEW_OUTLINES, text, image, (counts.name,)))
    limit = limits.report.unmatched_outlines_limit
    for pair in alone_pairs(report, limits.masks, {path: path for path in same}, limit):
        alone, every, share = pair.shares.get(image, (0, 0, 0.0))
        others = alone_share([p for p in pair.counts if p.image != image])[-1]
        if share < limit or share < limits.report.image_fold_limit * others:
            continue
        text = (
            f"{alone} of {every} {pair.outer} have no {pair.inner} inside. Look at both masks: "
            f"small pieces, or {pair.inner} that were missed? Correct the masks if so."
        )
        found.append(LiveMessage(WITHOUT_PARTNER, text, image, (pair.outer, pair.inner)))
    return found


def _channels(by_code: Mapping[str, Sequence[str]], codes: Iterable[str]) -> tuple[str, ...]:
    """Return the channels named with one of ``codes``, sorted."""
    return tuple(sorted({channel for code in codes for channel in by_code.get(code, ())}))


def _listed(names: Sequence[str]) -> str:
    """Return names as text: ``A, B and C``."""
    return " and ".join(", ".join(names).rsplit(", ", 1))


__all__ = [
    "FEW_OUTLINES",
    "NOT_COMPARED",
    "WITHOUT_PARTNER",
    "LiveChecks",
    "LiveLimits",
    "LiveMessage",
    "SeenImage",
]
