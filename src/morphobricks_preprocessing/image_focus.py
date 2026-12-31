"""Images less sharp than the others of their group, and repeats less sharp than the others.

Read from ``image_qc.csv``; no image is read again. Over one or two pixels the brightness of a
sharp image changes more than that of a blurred one: :func:`sharpness` is that fine change as a
share of the change over 16 pixels. ``laplacian_variance`` or ``tenengrad`` alone would not do: both
also fall with a weak stain or few cells. In a difference between two correlations the noise of the
camera, the gain and the offset cancel.

A blur of about 1 pixel is mostly missed, and one that a whole group shares is not found. Few cells
or bright debris can lower the value too. Films, stacks and colour images are not compared.

A blur in one part of the image is not looked for: ``local_focus_p10``, the recorded focus of the
worst tenth, is as low in a sharp image with a gap between its cells. Pure.
"""

from __future__ import annotations

from collections import Counter, defaultdict
from statistics import median

from .image_check_limits import LEAST_STRUCTURE, LESS_SHARP_SHARE, REPEAT_LESS_SHARP_SHARE
from .image_checks_model import CheckResult, Flag, result_of
from .image_groups import (
    Group,
    compared,
    few_reasons,
    single_images,
    typical_of,
    unavailable,
)
from .image_qc import ImageQc
from .image_qc_table import IDENTITY
from .report_page_model import PageInputs

LESS_SHARP, REPEAT = "image_less_sharp", "repeat_less_sharp"
ONE_CHANNEL = "less_sharp_in_one_channel"
FEWEST_REPEATS, SMALL_REPEATS = "few_repeats", "small_repeats"


def sharpness(qc: ImageQc) -> float | None:
    """Return the change over 1 to 2 pixels over that of 1 to 16; None where it says nothing.

    The correlation at 2 pixels follows from two recorded measures: ``tenengrad`` is
    ``normalized_variance * (1 - rho_2)`` (:mod:`.image_qc`). None for an image with almost nothing
    in it but noise (:data:`.image_check_limits.LEAST_STRUCTURE`).
    """
    near, far = qc.correlation_1, qc.correlation_16
    if None in (near, far, qc.tenengrad) or not qc.normalized_variance:
        return None
    if near - far < LEAST_STRUCTURE:
        return None
    return (near - 1 + qc.tenengrad / qc.normalized_variance) / (near - far)


def sharpness_by_group(inputs: PageInputs) -> dict[Group, dict[str, float]]:
    """Return the sharpness of each image that can be compared, by group."""
    reasons = single_images(inputs.manifest.files, inputs.manifest.image_type)
    condition, repeat = IDENTITY.index("condition"), IDENTITY.index("biological_repeat")
    groups: dict[Group, dict[str, float]] = defaultdict(dict)
    for row in inputs.qc_rows or ():
        if row.relative_path not in reasons and (value := sharpness(row.qc)) is not None:
            key = (row.identity[condition], row.identity[repeat], row.key[1])
            groups[key][row.relative_path] = value
    return groups


def focus_checks(inputs: PageInputs) -> tuple[CheckResult, CheckResult, CheckResult]:
    """Return the images less sharp than their group, a table, and the repeats less sharp.

    An image with several channels is a finding when two of them or more are less sharp. One that
    is less sharp in a single channel is in the table, for Details: few cells or debris give this
    far more often than a blur.

    The scores are shares of the usual sharpness: of the middle image
    of the group, and of the middle of the other repeats of the condition.
    """
    if none := unavailable(inputs, LESS_SHARP, ONE_CHANNEL, REPEAT):
        return none
    settings = inputs.findings.intensity.settings
    images = [f.relative_path for f in inputs.manifest.files]
    reasons = single_images(inputs.manifest.files, inputs.manifest.image_type)
    groups = sharpness_by_group(inputs)
    large = {g: v for g, v in groups.items() if len(v) >= settings.min_images}
    valued = {path for values in groups.values() for path in values}
    judged = compared(groups.values(), settings)
    why = few_reasons(images, reasons, judged, valued)
    low = _less_sharp(large)
    channels = Counter(row.relative_path for row in inputs.qc_rows or ())
    times = Counter(path for flag in low for path in flag.images)
    single = {path for path, count in times.items() if count == 1 < channels[path]}
    found = (
        result_of(code, images, why, flags, LESS_SHARP_SHARE)
        for code, flags in (
            (LESS_SHARP, [f for f in low if f.images[0] not in single]),
            (ONE_CHANNEL, [f for f in low if f.images[0] in single]),
        )
    )

    flags, judged = _repeats(large)
    repeats: dict[str, set[str]] = defaultdict(set)
    for condition, repeat, _ in groups:
        repeats[condition].add(repeat)
    left = {
        f.relative_path: SMALL_REPEATS if len(repeats[f.labels[0]]) > 1 else FEWEST_REPEATS
        for f in inputs.manifest.files
        if f.relative_path not in judged
    }
    return *found, result_of(REPEAT, images, {**left, **reasons}, flags, REPEAT_LESS_SHARP_SHARE)


def least_sharp(inputs: PageInputs) -> list[Flag]:
    """Return the least sharp of the images compared, with a typical one; none without any."""
    if unavailable(inputs, LESS_SHARP):
        return []
    least = inputs.findings.intensity.settings.min_images
    groups = sharpness_by_group(inputs)
    return _less_sharp({g: v for g, v in groups.items() if len(v) >= least}, float("inf"))[:1]


def _less_sharp(
    groups: dict[Group, dict[str, float]], limit: float = LESS_SHARP_SHARE
) -> list[Flag]:
    """Return a flag for each image and channel under the limit, the least sharp first."""
    flags = []
    for (_, _, channel), values in groups.items():
        middle = median(values.values())
        shares = {p: v / middle for p, v in values.items()} if middle > 0 else {}
        low = [path for path, share in shares.items() if share < limit]
        if low:
            typical = typical_of(shares, low)
            flags += [
                Flag((p,), channel, shares[p], typical, shares[typical], measure="sharpness")
                for p in low
            ]
    return sorted(flags, key=lambda f: (f.score, f.images, f.channel))


def _repeats(groups: dict[Group, dict[str, float]]) -> tuple[list[Flag], set[str]]:
    """Return a flag for each repeat and channel under the limit, and the images compared.

    A flag names the repeat's images; ``typical`` is the middle image of the other repeats.
    """
    flags, judged = [], set()
    for (condition, repeat, channel), values in groups.items():
        others = [
            v for (c, r, k), v in groups.items() if (c, k) == (condition, channel) and r != repeat
        ]
        if not others:
            continue
        judged |= set(values)
        usual = median(median(v.values()) for v in others)
        if usual > 0 and (share := median(values.values()) / usual) < REPEAT_LESS_SHARP_SHARE:
            every = {path: value for v in others for path, value in v.items()}
            flags.append(
                Flag(
                    tuple(sorted(values)),
                    channel,
                    share,
                    typical_of(every),
                    1.0,
                    measure="sharpness",
                )
            )
    return sorted(flags, key=lambda f: (f.score, f.images, f.channel)), judged


__all__ = [
    "LESS_SHARP",
    "ONE_CHANNEL",
    "REPEAT",
    "focus_checks",
    "least_sharp",
    "sharpness",
    "sharpness_by_group",
]
