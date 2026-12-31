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

from ._report_text import texts
from .image_check_limits import ZERO_SHARE
from .image_type import RGB
from .manifest_volume import VOLUME
from .report_kit import esc, list_html, note_html
from .report_page_depth import ROWS, first_rows
from .report_page_design import condition_text, named
from .report_page_model import About, Action, PageInputs
from .report_page_objects import percent_text
from .validation import plural

say = texts("image_checks")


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
            **say("zeros", images=images, channels=channels),
            body=first_rows(
                say("zeros_columns"),
                [(z.path, z.channel, percent_text(z.share)) for z in found],
                range(2, 3),
            )
            + note_html(say("zeros_note", zero_share=percent_text(ZERO_SHARE))),
            sections=("images",),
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
        return say("zeros_colour")
    if not inputs.groups.summaries and not inputs.groups.zeros:
        return say("zeros_no_histograms")
    cut = {z.path for z in inputs.groups.zeros if not z.filled}
    filled = {z.path for z in inputs.groups.zeros if z.filled} - cut
    text = say("zeros_look", n=len(cut)) if cut else f"{say('none_found')}."
    if filled:
        text += say("zeros_filled", names=named(sorted(filled)))
    decimal = not inputs.manifest.dtype.startswith(("uint", "int"))
    stacks = any(f.image_kind == VOLUME for f in inputs.manifest.files)
    unread = [say("decimal")] * decimal + [say("z_stacks_in_3d")] * stacks
    return text + (say("zeros_decimal", those=" and in ".join(unread)) if unread else "")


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
            return say("copies_across", alike=alike, word=word)
        count = len(_spread(inputs, found[0])[worst])
        return say("copies_two", count="two" if count == 2 else count, word=word)
    if len(found) > 1:
        return say("copies_many", n=len(found))
    return say("copies_one", n=len(found[0]))


def _twice_item(inputs: PageInputs, paths: Sequence[str]) -> str:
    """Return one image's copies as a line, with the conditions or repeats they are in."""
    worst = _rank(inputs, paths)
    where = f" ({('conditions', 'repeats')[worst]} " if worst < 2 else ""
    where += f"{named(_spread(inputs, paths)[worst])})" if where else ""
    return " = ".join(paths) + where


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
    items = [_twice_item(inputs, paths) for paths in found[:ROWS]]
    items += [say("more", more=more)] if more > 0 else []
    count = plural(sum(map(len, found)), "file")
    title = _twice_title(inputs, found)
    return [
        Action(
            "check",
            **say("copies", count=count),
            title=title,
            body=list_html(items),
            sections=("images",),
            short=title[0].lower() + title[1:],
            about=About(
                "same_image_twice",
                images=tuple(p for paths in found for p in paths),
                pairs=tuple((p, "repeat") for ps in found if _rank(inputs, ps) < 2 for p in ps),
            ),
        )
    ]


def twice_text(inputs: PageInputs) -> str:
    """Return what the search for copies looked at."""
    known = sum(f.content_sha256 is not None for f in inputs.manifest.files)
    if not known:
        return say("copies_not_known")
    found = copies(inputs)
    said = say("copies_look", n=sum(map(len, found))) if found else say("none_found")
    return say("copies_note", said=said, known=known)


def image_checks_html(inputs: PageInputs) -> str:
    """Return one line per check of single images: what it found and what it did not look at."""
    lines = (
        (say("zeros_check"), zero_text(inputs)),
        (say("copies_check"), twice_text(inputs)),
    )
    return "".join(f"<p><strong>{esc(name)}:</strong> {esc(text)}</p>" for name, text in lines)


__all__ = [
    "copies",
    "image_checks_html",
    "twice_card",
    "zero_card",
]
