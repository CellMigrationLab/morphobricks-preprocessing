"""Checks on the part of an image that holds the signal (contract §14.2).

Two of normalization's intensity checks look at every pixel, so an image with much background
hides what they look for. These look at the signal only:

- ``saturated_signal``: the saturated pixels as a share of the pixels above the image's own
  threshold (the Otsu threshold image QC already measured, ``foreground_fraction``), above
  ``saturated_signal_limit``. ``saturated_image`` keeps its meaning, a share of all pixels.
- colour images (H&E): the comparison between images and between repeats uses the median of the
  stained pixels instead of the median and the bright end of all pixels, which are those of the
  bare glass; and ``tissue_mostly_lost`` names an image with much less tissue than the others of
  its repeat (:mod:`.he_tissue_share`; no mask is needed). ``saturated_image`` is not given for
  them: the pixels at the highest value are the glass.

:func:`signal_data` puts their values together for the run; they are recorded in the run's report;
:func:`with_signal` turns the recorded values into the findings, for the run and for a page
written later. Nothing here reads an image, and no finding leaves an image out.
"""

from __future__ import annotations

from collections.abc import Iterable, Mapping, Sequence
from dataclasses import replace
from statistics import median

from morphobricks_normalization.checks import intensity_checks
from morphobricks_normalization.issues import (
    IMAGE_INTENSITY_OUTLIER,
    IMAGE_OUTLIER_NOT_ASSESSABLE,
    REPEAT_INTENSITY_SHIFT,
    REPEAT_SHIFT_NOT_ASSESSABLE,
    SATURATED_IMAGE,
    WARNING,
    Issue,
)
from morphobricks_normalization.summaries import ImageSummary

from .he_tissue_share import GLASS_FROM, RULE, TissueShare
from .image_qc_table import QcRow
from .image_type import RGB
from .intensity import SATURATED_SIGNAL, TISSUE_MOSTLY_LOST, IntensityReport
from .report_limits import ReportLimits

FIELD = "signal_checks"
"""The key of the values in ``discovery_report.json``."""
SIGNAL_CHECKS_VERSION = "1"
"""Version of the definitions; a changed definition is another version. The user's
limits (:mod:`.report_limits`) are recorded with the values."""
LEAST_SIGNAL = 0.001
"""Share of the image that must be signal: below, a few bright specks would be judged."""
ROUNDING = 1e-12
"""Shares closer than this are equal: they are rounded numbers, and 1 - (1 - n / N) is often just
under n / N. Less than one pixel of any plane, so a share really above a limit stays above it."""
_COMPARED = (
    IMAGE_INTENSITY_OUTLIER,
    REPEAT_INTENSITY_SHIFT,
    IMAGE_OUTLIER_NOT_ASSESSABLE,
    REPEAT_SHIFT_NOT_ASSESSABLE,
)
CHECK_OUTLINES = (
    "Look at the outlines before you measure shape or position there: where the brightest parts "
    "are cut off, edges can shift and neighbouring objects can merge."
)
"""What saturation can do to a shape, said with every finding of it."""
SATURATED_ACTION = (
    "Saturated pixels have lost their true intensity: do not compare how bright this stain is in "
    f"this image. {CHECK_OUTLINES} Next time, lower the exposure or the laser power."
)
LOST_ACTION = (
    "Open the image: was the tissue torn off, folded or out of the field? If so, leave the image "
    "out, or say that only what is left was measured. If the sample is small, or this field has "
    "little tissue, keep it."
)

UNSURE_GLASS = (
    " Its bare glass is not clear, so pale tissue may have been counted as glass: look at the "
    "image before you believe this."
)


def signal_data(
    summaries: Iterable[ImageSummary],
    qc: Iterable[QcRow],
    tissue: Mapping[str, TissueShare],
    *,
    colour: bool,
    limits: ReportLimits,
) -> dict:
    """Return the values of the checks, as the run's report records them.

    Parameters
    ----------
    summaries
        The images' summaries (:attr:`.intensity.IntensityReport.summaries`).
    qc
        The image QC rows of the same planes.
    tissue
        Each colour image's tissue (:func:`.run.signal_step.colour_tissue`), by its path; empty
        when it was not measured.
    colour
        True for a run of colour images: their tissue is measured, and not their saturation,
        since a stain is dark there and the brightest pixels are bare glass.
    limits
        The run's limits: ``saturated_signal_limit`` and ``lost_tissue_limit``.
    """
    data = {"version": SIGNAL_CHECKS_VERSION, "saturation": None, "tissue": None}
    if colour:
        data["tissue"] = _tissue(tissue, limits.lost_tissue_limit)
    else:
        data["saturation"] = {
            "limit": limits.saturated_signal_limit,
            "least_signal": LEAST_SIGNAL,
            "images": _saturated(summaries, qc),
        }
    return data


def _saturated(summaries: Iterable[ImageSummary], qc: Iterable[QcRow]) -> list[dict]:
    """Return every image channel with a saturated pixel, and that share of its signal.

    The planes of an image have one size, so its signal is the mean of their shares; a plane of
    one value has none.
    """
    signal: dict[tuple[str, str], list[float]] = {}
    for row in qc:
        found = signal.setdefault((row.relative_path, row.identity[-1]), [])
        found.append(row.qc.foreground_fraction or 0.0)
    images = []
    for s in summaries:
        for channel, share in zip(s.channels, s.saturated_fraction, strict=True):
            if not share:  # none, or not known (decimal numbers)
                continue
            planes = signal[(s.source_relative_path, channel)]
            above = sum(planes) / len(planes)
            judged = above >= LEAST_SIGNAL - ROUNDING and share <= above + ROUNDING
            of_signal = None
            if judged:
                of_signal = 1.0 if abs(share - above) <= ROUNDING else share / above
            images.append(
                {
                    "image": s.source_relative_path,
                    "channel": channel,
                    "saturated_fraction": share,
                    "signal_fraction": above,
                    "saturated_signal_fraction": of_signal,
                }
            )
    return images


def _tissue(tissue: Mapping[str, TissueShare], limit: float) -> dict | None:
    """Return each colour image's tissue as data; None when it was not measured."""
    if not tissue:
        return None
    images = [
        {
            "image": path,
            "tissue_fraction": found.share,
            "glass_found": found.glass_found,
            "glass": dict(found.glass),
            "median": dict(found.median),
        }
        for path, found in tissue.items()
    ]
    return {"rule": RULE, "glass_from": GLASS_FROM, "limit": limit, "images": images}


def recorded_tissue(
    data: Mapping | None, images: Mapping[str, Sequence[str]]
) -> dict[str, TissueShare]:
    """Return the tissue that :func:`signal_data` recorded of ``images`` (``{path: channels}``).

    Empty for values of another version or rule; an image that is not among them, or has
    other channels, is left out (the report's keys are sorted: their order says nothing).
    """
    found = (data or {}).get("tissue") or {}
    same = (data or {}).get("version") == SIGNAL_CHECKS_VERSION
    if not same or (found.get("rule"), found.get("glass_from")) != (RULE, GLASS_FROM):
        return {}
    return {
        i["image"]: TissueShare(i["tissue_fraction"], i["glass"], i["median"], i["glass_found"])
        for i in found["images"]
        if set(images.get(i["image"], ())) == set(i["glass"]) == set(i["median"])
    }


def signal_checked(
    report: IntensityReport, qc: Iterable[QcRow], image_type: str, tissue: Mapping[str, TissueShare]
) -> tuple[IntensityReport, dict]:
    """Return a run's intensity report with these findings, and the values it records."""
    data = signal_data(report.summaries, qc, tissue, colour=image_type == RGB,
                       limits=report.limits)  # fmt: skip
    return with_signal(report, data), data


def with_signal(report: IntensityReport, data: Mapping | None) -> IntensityReport:
    """Return ``report`` with the findings of the recorded values; unchanged without any.

    For colour images the summaries become those of the stained pixels (their median; no low or
    high percentile, which are the darkest nuclei and the glass), so everything the page says of
    an image's brightness is about its tissue. Saturation, spread and finite pixels stay those
    of the whole image. ``saturated_image`` is not given for a colour image: its pixels at the
    highest value are the bare glass, and a stain is dark there.
    """
    if not data or data.get("version") != SIGNAL_CHECKS_VERSION:
        return report
    if data["saturation"]:
        return replace(report, issues=(*report.issues, *_saturation_issues(data["saturation"])))
    report = replace(report, issues=tuple(i for i in report.issues if i.code != SATURATED_IMAGE))
    if not data["tissue"]:
        return report
    images = {i["image"]: i for i in data["tissue"]["images"]}
    summaries = tuple(_stained(s, images[s.source_relative_path]) for s in report.summaries)
    kept = [i for i in report.issues if i.code not in _COMPARED]
    compared = [
        replace(i, message=f"{i.message} Measured on the stained pixels, without the bare glass.")
        for i in intensity_checks(summaries, report.settings)
        if i.code in _COMPARED
    ]
    lost = _lost(summaries, images, report.settings.min_images, data["tissue"]["limit"])
    return replace(report, summaries=summaries, issues=(*compared, *lost, *kept), tissue=True)


def _stained(summary: ImageSummary, found: Mapping) -> ImageSummary:
    """Return an image's summary with the median of its stained pixels."""
    none = (None,) * len(summary.channels)
    values = tuple(found["median"][c] for c in summary.channels)
    return replace(summary, median=values, p_low=none, p_high=none)


def _saturation_issues(found: Mapping) -> list[Issue]:
    """Return a ``saturated_signal`` warning per image channel above the limit."""
    return [
        Issue(
            WARNING,
            SATURATED_SIGNAL,
            f"Image {i['image']}, channel {i['channel']}: "
            f"{100 * i['saturated_signal_fraction']:.3g} % of its signal is at the highest value "
            f"the files can hold, above the limit of {100 * found['limit']:g} %. The signal is "
            f"the pixels above the image's own threshold, {100 * i['signal_fraction']:.3g} % of "
            f"the image; of all its pixels, {100 * i['saturated_fraction']:.3g} % are saturated.",
            items=(i["image"],),
            action=SATURATED_ACTION,
            channel=i["channel"],
        )
        for i in found["images"]
        if (i["saturated_signal_fraction"] or 0.0) > found["limit"] + ROUNDING
    ]


def _lost(
    summaries: Iterable[ImageSummary], images: Mapping[str, Mapping], least: int, limit: float
) -> list[Issue]:
    """Return a ``tissue_mostly_lost`` warning per image with far less tissue than the others.

    Compared, as the intensities are, within a condition and biological repeat of ``least``
    images or more.
    """
    groups: dict[tuple[str, str], list[str]] = {}
    for s in summaries:
        groups.setdefault((s.condition, s.biological_repeat), []).append(s.source_relative_path)
    issues, percent = [], f"{100 * limit:g} %"
    part = "half of" if percent == "50 %" else f"{percent} of"
    for (condition, repeat), paths in groups.items():
        if len(paths) < least:
            continue
        for path in paths:
            own = images[path]["tissue_fraction"]
            others = median(images[p]["tissue_fraction"] for p in paths if p != path)
            if own < limit * others:
                message = (
                    f"Image {path}: tissue covers {100 * own:.3g} % of it, less than {part} the "
                    f"{100 * others:.3g} % in the middle one of the other {len(paths) - 1} images "
                    f"of condition '{condition}', biological repeat '{repeat}'."
                )
                if images[path]["glass_found"] is not True:
                    message += UNSURE_GLASS
                issues.append(
                    Issue(WARNING, TISSUE_MOSTLY_LOST, message, items=(path,), action=LOST_ACTION)
                )
    return issues


__all__ = [
    "CHECK_OUTLINES",
    "FIELD",
    "LEAST_SIGNAL",
    "SIGNAL_CHECKS_VERSION",
    "recorded_tissue",
    "signal_checked",
    "signal_data",
    "with_signal",
]
