"""What the report page asks to check in single images: a cut-off at 0, and copies.

- :func:`zero_card`: images whose weak signal is cut off at 0 (:mod:`.zero_cut`);
- :func:`twice_card`: the same file under two names;
- :func:`image_checks_html`: what each check looked at, also when it found nothing.

Only values the run recorded are read. Something to look at, never a verdict: the limits are
provisional (:mod:`.image_check_limits`), and no image is left out. Pure.
"""

from __future__ import annotations

from collections import defaultdict
from collections.abc import Sequence

from .image_check_limits import ZERO_SHARE
from .image_type import RGB
from .manifest_volume import VOLUME
from .report_kit import esc
from .report_page_depth import ROWS, first_rows
from .report_page_design import condition_text, named
from .report_page_model import About, Action, PageInputs
from .report_page_objects import percent_text
from .report_page_sharpness_card import sharpness_text
from .validation import plural


def _stacks(inputs: PageInputs, joined: str) -> str:
    """Return the Z-stacks kept in 3-D after ``joined``, in a run that has some; else empty."""
    kept = any(f.image_kind == VOLUME for f in inputs.manifest.files)
    return f"{joined}Z-stacks kept in 3-D" if kept else ""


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
            "Many pixels are exactly 0, and many just above it. What was weaker than that may "
            "be lost, and the background may not be measurable. Some detectors count single "
            "photons and give true zeros.",
            (
                "Is part of the image empty, for example around a tissue core, or was it masked, "
                "stitched or turned? Then zeros there are normal.",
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
            about=About(
                "signal_cut_at_zero",
                images=tuple(z.path for z in found),
                channels=tuple(z.channel for z in found),
            ),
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


def _spread(inputs: PageInputs, paths: Sequence[str]) -> tuple[list[str], list[str]]:
    """Return the conditions that hold ``paths``, and the repeats when it is one condition."""
    labels = {f.relative_path: f.labels for f in inputs.manifest.files}
    places = sorted({labels[path][:2] for path in paths})
    conditions = sorted({condition for condition, _ in places})
    repeats = [inputs.repeat(*place) for place in places] if len(conditions) == 1 else []
    return [condition_text(inputs, condition) for condition in conditions], repeats


def _rank(inputs: PageInputs, paths: Sequence[str]) -> int:
    """Return 0 for copies in several conditions, 1 in several repeats of one, 2 in one repeat."""
    conditions, repeats = _spread(inputs, paths)
    return 0 if len(conditions) > 1 else 1 if len(repeats) > 1 else 2


def _twice_title(inputs: PageInputs, found: Sequence[Sequence[str]]) -> str:
    """Return the title of the card: the worst place of the copies, the first in ``found``."""
    worst = _rank(inputs, found[0])
    if worst < 2:
        alike = sum(_rank(inputs, paths) == worst for paths in found)
        word = ("condition", "repeat")[worst]
        if alike > 1:
            return f"{alike:,} images are in more than one {word}"
        count = len(_spread(inputs, found[0])[worst])
        return f"The same image is in {'two' if count == 2 else count} {word}s"
    if len(found) > 1:
        return f"{len(found):,} images are there more than once"
    return f"The same image is there {len(found[0])} times"


def _twice_item(inputs: PageInputs, paths: Sequence[str]) -> str:
    """Return one image's copies as a line, with the conditions or repeats they are in."""
    worst = _rank(inputs, paths)
    where = f" ({('conditions', 'repeats')[worst]} " if worst < 2 else ""
    where += f"{named(_spread(inputs, paths)[worst])})" if where else ""
    return f"<li>{esc(' = '.join(paths) + where)}</li>"


def copies(inputs: PageInputs) -> list[list[str]]:
    """Return the images whose files hold exactly the same bytes, together.

    Copies in several conditions come first, then those in several repeats of one condition.
    """
    same: dict[str, list[str]] = defaultdict(list)
    for f in inputs.manifest.files:
        if f.content_sha256 is not None:
            same[f.content_sha256].append(f.relative_path)
    found = [sorted(paths) for paths in same.values() if len(paths) > 1]
    return sorted(found, key=lambda paths: (_rank(inputs, paths), paths))


def twice_card(inputs: PageInputs) -> list[Action]:
    """Return the card on files that are copies of each other; none without any."""
    found = copies(inputs)
    if not found:
        return []
    more = len(found) - ROWS
    items = "".join(_twice_item(inputs, paths) for paths in found[:ROWS])
    items += f"<li>and {more:,} more</li>" if more > 0 else ""
    count = plural(sum(map(len, found)), "file")
    title = _twice_title(inputs, found)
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
            about=About("same_image_twice", images=tuple(p for paths in found for p in paths)),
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
        ("Less sharp than the others", sharpness_text(inputs)),
        ("Weak signal cut off at 0", zero_text(inputs)),
        ("The same image twice", twice_text(inputs)),
    )
    return "".join(f"<p><strong>{esc(name)}:</strong> {esc(text)}</p>" for name, text in lines)


__all__ = [
    "copies",
    "image_checks_html",
    "twice_card",
    "zero_card",
]
