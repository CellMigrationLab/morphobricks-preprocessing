"""What the report page asks to check in single images: focus, a cut-off at 0, copies.

- :func:`focus_card`: images less sharp than the others of their group, in two channels or more;
- :func:`zero_card`: images whose weak signal is cut off at 0 (:mod:`.zero_cut`);
- :func:`twice_card`: the same file under two names;
- :func:`image_checks_html`: what each check looked at, also when it found nothing.

Only values the run recorded are read. Something to look at, never a verdict: the limits are
provisional (:mod:`.image_check_limits`), and no image is left out. Pure.
"""

from __future__ import annotations

from collections import defaultdict
from collections.abc import Mapping
from dataclasses import dataclass
from statistics import median

from .image_check_limits import (
    FOCUS_CHANNELS,
    FOCUS_GROUP,
    FOCUS_SHARE,
    ZERO_SHARE,
)
from .image_qc_table import IDENTITY
from .image_type import RGB
from .manifest_volume import VOLUME
from .report_kit import esc
from .report_page_depth import ROWS, first_rows
from .report_page_design import condition_text, named
from .report_page_front import in_named_series
from .report_page_model import Action, PageInputs
from .report_page_objects import percent_text
from .validation import plural

MEASURES = ("laplacian_variance", "tenengrad")
"""The recorded measures of sharpness; the channels of an image must agree in one of them."""
_CONDITION, _REPEAT = IDENTITY.index("condition"), IDENTITY.index("biological_repeat")


@dataclass(frozen=True)
class Blurred:
    """One image less sharp than its group: by channel, its sharpness over the group's middle."""

    path: str
    condition: str
    repeat: str
    shares: Mapping[str, float]


def _stacks(inputs: PageInputs, joined: str) -> str:
    """Return the Z-stacks kept in 3-D after ``joined``, in a run that has some; else empty."""
    kept = any(f.image_kind == VOLUME for f in inputs.manifest.files)
    return f"{joined}Z-stacks kept in 3-D" if kept else ""


# Focus --------------------------------------------------------------------------------------


def _shares(inputs: PageInputs) -> dict[str, dict[str, dict[str, float]]]:
    """Return each judged image's sharpness over its group's middle, by measure and channel."""
    moving, sizes = in_named_series(inputs), {}
    for f in inputs.manifest.files:
        if f.shape is None or f.image_kind == VOLUME:  # an older manifest records no shape
            continue
        if f.plane_count == 1 and f.relative_path not in moving:
            by_role = dict(zip(f.roles, f.shape, strict=True))
            sizes[f.relative_path] = (by_role["Y"], by_role["X"])
    groups: dict[tuple, list[tuple[str, float]]] = defaultdict(list)
    for row in inputs.qc_rows or ():
        if row.relative_path not in sizes:
            continue
        where = (*row.identity[_CONDITION : _REPEAT + 1], row.key[1], sizes[row.relative_path])
        for measure in MEASURES:
            if (value := getattr(row.qc, measure)) is not None:
                groups[(measure, *where)].append((row.relative_path, value))
    found: dict[str, dict[str, dict[str, float]]] = {}
    for (measure, _, _, channel, _), members in groups.items():
        middle = median(value for _, value in members)
        if len(members) < FOCUS_GROUP or middle <= 0:
            continue
        for path, value in members:
            by_channel = found.setdefault(path, {}).setdefault(measure, {})
            by_channel[channel] = value / middle
    return {
        path: measures
        for path, measures in found.items()
        if any(len(channels) >= FOCUS_CHANNELS for channels in measures.values())
    }


def blurred(inputs: PageInputs) -> tuple[list[Blurred], int]:
    """Return the images less sharp than their group, and how many images were judged."""
    if inputs.manifest.image_type == RGB:
        return [], 0
    judged, found = _shares(inputs), []
    labels = {f.relative_path: f.labels for f in inputs.manifest.files}
    for path, measures in sorted(judged.items()):
        low = [
            {c: share for c, share in measures[m].items() if share < FOCUS_SHARE}
            for m in MEASURES
            if m in measures
        ]
        worst = max(low, key=lambda shares: (len(shares), -min(shares.values(), default=1.0)))
        if len(worst) >= FOCUS_CHANNELS:
            found.append(Blurred(path, *labels[path][:2], worst))
    return found, len(judged)


def focus_card(inputs: PageInputs) -> list[Action]:
    """Return the card on images that may be out of focus; none without any."""
    found, _ = blurred(inputs)
    if not found:
        return []
    images = plural(len(found), "image")
    rows = [
        (
            b.path,
            condition_text(inputs, b.condition),
            inputs.repeat(b.condition, b.repeat),
            ", ".join(f"{c} {percent_text(share)}" for c, share in sorted(b.shares.items())),
        )
        for b in found
    ]
    return [
        Action(
            "check",
            f"{images} may be out of focus",
            f"In {FOCUS_CHANNELS} channels or more, the sharpness is less than half of that of "
            "the other images of the same condition and repeat. Few cells, or cells that round "
            "up, can give the same.",
            (
                "Open each image beside another one of its condition and repeat.",
                "If it is blurred, consider leaving it out, and say so when you report the "
                "results. If it is sharp, keep it.",
            ),
            first_rows(
                ("image", "condition", "repeat", "sharpness, of the group's middle"), rows, range(0)
            )
            + f'<p class="note">Named below {percent_text(FOCUS_SHARE)} of the middle value of at '
            f"least {FOCUS_GROUP} images, in the same measure (laplacian_variance or tenengrad of "
            "image_qc.csv). These limits are provisional.</p>",
            ("images",),
            f"{images} may be out of focus",
        )
    ]


def focus_text(inputs: PageInputs) -> str:
    """Return what the focus check looked at."""
    if inputs.manifest.image_type == RGB:
        return "not judged: this check is not made for colour images."
    found, judged = blurred(inputs)
    every = len(inputs.manifest.files)
    needs = (
        f"The check needs {FOCUS_CHANNELS} channels or more and {FOCUS_GROUP} images or more of "
        f"one condition and repeat, and leaves out films{_stacks(inputs, ' and ')}. With one "
        "channel, a blurred image cannot be told from one with few cells."
    )
    if not judged:
        return f"not judged. {needs}"
    said = f"{plural(len(found), 'image')} to look at" if found else "no image stands out"
    text = f"{said}, of {judged:,} compared with their group. A slight blur is not found."
    return text if judged == every else f"{text} {every - judged:,} not judged. {needs}"


# Cut off at 0 -------------------------------------------------------------------------------


def zero_card(inputs: PageInputs) -> list[Action]:
    """Return the card on images whose weak signal is cut off at 0; none without any."""
    if inputs.manifest.image_type == RGB:
        return []
    found = [z for z in inputs.groups.zeros if not z.filled]
    if not found:
        return []
    images = plural(len({z.path for z in found}), "image")
    channels = named(sorted({z.channel for z in found}))
    found.sort(key=lambda z: (-z.share, z.path, z.channel))
    return [
        Action(
            "check",
            f"Weak signal may be cut off at 0 in {images} ({channels})",
            "Many pixels are exactly 0, and many just above it. What was weaker than that is "
            "lost, and the background cannot be measured. Some detectors count single photons "
            "and give true zeros.",
            (
                "Were these images masked, stitched or turned before preprocessing? Then the "
                "zeros can be the empty part around the sample, and nothing needs to be done.",
                "If not, do not subtract a background and do not compare weak signals in this "
                "channel. Bright structures can still be measured.",
                "If you image again: raise the offset of the detector until the empty background "
                "is above 0.",
            ),
            first_rows(
                ("image", "channel", "pixels at 0"),
                [(z.path, z.channel, percent_text(z.share)) for z in found],
                range(2, 3),
            )
            + f'<p class="note">Named from {percent_text(ZERO_SHARE)} of the pixels. This limit is '
            "provisional. A film counts as one image.</p>",
            ("images",),
            f"weak signal may be cut off at 0 in {images}",
        )
    ]


def zero_text(inputs: PageInputs) -> str:
    """Return what the check of pixels at 0 looked at."""
    if inputs.manifest.image_type == RGB:
        return "not looked for in colour images."
    if not inputs.groups.summaries and not inputs.groups.zeros:
        return "not looked for: there are no histograms to read it from."
    cut = {z.path for z in inputs.groups.zeros if not z.filled}
    filled = {z.path for z in inputs.groups.zeros if z.filled} - cut
    text = f"{plural(len(cut), 'image')} to look at." if cut else "none found."
    if filled:
        text += (
            f" In {plural(len(filled), 'image')} many pixels are 0 but almost none just above "
            "it: they look filled in, as outside a mask or around a stitched image, and are not "
            "named."
        )
    return f"{text} Not looked for in decimal numbers{_stacks(inputs, ' and in ')}."


# The same image twice -----------------------------------------------------------------------


def copies(inputs: PageInputs) -> list[list[str]]:
    """Return the images whose files hold exactly the same bytes, together."""
    same: dict[str, list[str]] = defaultdict(list)
    for f in inputs.manifest.files:
        if f.content_sha256 is not None:
            same[f.content_sha256].append(f.relative_path)
    return sorted(sorted(paths) for paths in same.values() if len(paths) > 1)


def twice_card(inputs: PageInputs) -> list[Action]:
    """Return the card on files that are copies of each other; none without any."""
    found = copies(inputs)
    if not found:
        return []
    more = len(found) - ROWS
    items = "".join(f"<li>{esc(' = '.join(paths))}</li>" for paths in found[:ROWS])
    items += f"<li>and {more:,} more</li>" if more > 0 else ""
    count = plural(sum(map(len, found)), "file")
    title = (
        f"The same image is there {len(found[0])} times"
        if len(found) == 1
        else f"{len(found):,} images are there more than once"
    )
    return [
        Action(
            "check",
            title,
            f"{count} are exact copies of each other. The same cells are then counted more than "
            "once, and where the copies lie in different conditions or repeats, one of them is in "
            "the wrong place.",
            (
                "Find out which name is right, and whether another image was lost when the files "
                "were copied.",
                "Put the missing image back or leave the extra copy out, then run preprocessing "
                "again.",
            ),
            f"<ul>{items}</ul>",
            ("images",),
            title[0].lower() + title[1:],
        )
    ]


def twice_text(inputs: PageInputs) -> str:
    """Return what the search for copies looked at."""
    known = sum(f.content_sha256 is not None for f in inputs.manifest.files)
    if not known:
        return "not looked for: the run did not record the fingerprints of the files."
    found = copies(inputs)
    said = f"{plural(sum(map(len, found)), 'file')} to look at" if found else "none found"
    return (
        f"{said}, of {plural(known, 'file')}. Only exact copies of a file are found, not an image "
        "saved again by another program."
    )


def image_checks_html(inputs: PageInputs) -> str:
    """Return one line per check of single images: what it found and what it did not look at."""
    lines = (
        ("Focus", focus_text(inputs)),
        ("Weak signal cut off at 0", zero_text(inputs)),
        ("The same image twice", twice_text(inputs)),
    )
    return "".join(f"<p><strong>{esc(name)}:</strong> {esc(text)}</p>" for name, text in lines)


def image_check_cards(inputs: PageInputs) -> list[Action]:
    """Return the cards of the checks of single images."""
    return [*twice_card(inputs), *focus_card(inputs), *zero_card(inputs)]


__all__ = [
    "blurred",
    "copies",
    "focus_card",
    "image_check_cards",
    "image_checks_html",
    "twice_card",
    "zero_card",
]
