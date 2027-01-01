"""Images with an unusual number of outlines, or an unusual share cut by the border of the image.

The outlines are those the page counts (:func:`.outline_checks.whole_outlines`), compared within
one condition, biological repeat and mask by the one rule of :mod:`.image_groups`. In a group
alone with few images what stands out is noted, and is no finding. Pure.
"""

from __future__ import annotations

from collections import defaultdict
from collections.abc import Mapping

from .image_checks_model import CheckResult, result_of
from .image_groups import (
    ALONE,
    NO_STANDARD,
    UNAVAILABLE,
    Group,
    alone,
    compared,
    far_flags,
    few_reasons,
    no_standard,
)
from .outline_checks import FEW, whole_outlines
from .report_page_model import PageInputs

FEW_OUTLINES = "few_outlines"
NUMBER, CUT = "outline_number_unlike_others", "cut_outlines_unlike_others"


def outline_checks(inputs: PageInputs) -> tuple[CheckResult, CheckResult]:
    """Return the images with an unusual number of outlines, and with an unusual share cut.

    The share is of the images with :data:`.outline_checks.FEW` outlines or more: that of three
    outlines says nothing.
    """
    labels = {f.relative_path: f.labels for f in inputs.manifest.files}
    intensity, masks = inputs.findings.intensity, inputs.masks
    if intensity is None or masks.relationships is None:
        none = dict.fromkeys(labels, UNAVAILABLE)
        return result_of(NUMBER, labels, none), result_of(CUT, labels, none)
    settings = intensity.settings
    number: dict[Group, dict[str, float]] = defaultdict(dict)
    share: dict[Group, dict[str, float]] = defaultdict(dict)
    for counts in whole_outlines(masks.relationships, masks.declared, labels)[0]:
        for path, objects in counts.objects.items():
            group = (*labels[path][:2], counts.name)
            number[group][path] = objects
            if objects >= FEW:
                share[group][path] = 1 - counts.whole[path] / objects

    def result(code: str, grouped: Mapping[Group, Mapping[str, float]]) -> CheckResult:
        """Return the check of one of the two."""
        flags = far_flags(grouped, settings, code)
        flags.sort(key=lambda f: (-abs(f.distance), f.images, f.channel))
        valued = {path for values in grouped.values() for path in values}
        lonely = alone(grouped, settings)
        reasons = dict.fromkeys(lonely, ALONE)
        reasons |= few_reasons(labels, {}, compared(grouped.values(), settings), valued)
        if code == CUT:
            counted = {path for values in number.values() for path in values} - valued
            reasons |= dict.fromkeys(counted, FEW_OUTLINES)
        unknown = no_standard(grouped.values(), {f.images[0] for f in flags})
        reasons |= dict.fromkeys(unknown, NO_STANDARD)
        flags = [f for f in flags if f.images[0] not in unknown]
        sure = [f for f in flags if f.images[0] not in lonely]
        noted = [f for f in flags if f.images[0] in lonely]
        return result_of(code, labels, reasons, sure, settings.outlier_limit, noted)

    return result(NUMBER, number), result(CUT, share)


__all__ = ["CUT", "NUMBER", "outline_checks"]
