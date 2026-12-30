"""The report page's cards about the masks (design ``html-report.md`` section 3b).

- :func:`astray_card`: images in which a mask follows no channel although it does in others: an
  observation to look at, never a warning of the run (:mod:`.mask_follow`);
- :func:`mask_cards`: masks refused, to check again or changed since the run, then the pictures of
  the outlines, each mask on the channel it follows best.

Pure: the measurements and pictures were made by :mod:`.report_page_pictures`.
"""

from __future__ import annotations

from collections.abc import Sequence
from statistics import median

from .mask_follow import FOLLOWS, ImageFollow
from .outline_checks import DEPTH
from .report_kit import esc, table_html
from .report_page_design import condition_text, messages_html, named, picture_html
from .report_page_mask_shots import (
    COLOUR,
    COLOURS,
    CONTRAST,
    DECLARED,
    DOUBTED,
    IN_DOUBT,
    LEAST,
    NONE_FOLLOWED,
    MaskShot,
    drawn_masks,
    in_doubt,
    mask_channel,
    mask_files,
    mask_shots,
)
from .report_page_model import NO_LONGER, REFUSED, About, Action, PageInputs
from .report_page_more import empty_object_lines, mask_content_lines
from .report_page_objects import object_counts
from .report_page_svg import number
from .validation import plural

_MASK_STATES = (  # state, changed, code, kind, title, steps
    (
        REFUSED,
        False,
        "mask_refused",
        "problem",
        "{} refused",
        ("Read the reason below and correct the mask files.", "Run the mask step again."),
    ),
    (
        NO_LONGER,
        False,
        "mask_to_check_again",
        "check",
        "{} to check again",
        ("Run the mask step again: the files are the ones this run recorded.",),
    ),
    (
        NO_LONGER,
        True,
        "mask_changed",
        "check",
        "{} no longer as recorded",
        (
            "If the change is right, run preprocessing again, then the mask step.",
            "If it is not, put the earlier files back.",
        ),
    ),
)
_WHY = {
    LEAST: "the image these outlines follow least",
    NONE_FOLLOWED: "no channel clearly differs inside these outlines",
    DOUBTED: "in doubt: another mask of this image does not match it",
}


def _mask_states(inputs: PageInputs) -> list[Action]:
    """Return a card for the refused masks, those to check again and those that changed."""
    files, found = inputs.masks.files, []
    for state, changed, code, kind, title, steps in _MASK_STATES:
        those = [f for f in files if (f.state, f.changed) == (state, changed)]
        if those:
            found.append(
                Action(
                    kind,
                    title.format(plural(len(those), "mask file")),
                    f"{len(those)} of {plural(len(files), 'mask file')}.",
                    steps,
                    messages_html([f"{f.path}: {f.message}" for f in those], inputs.roots),
                    ("masks",),
                    about=About(
                        code,
                        masks=tuple(f.mask_id for f in those),
                        paths=tuple(f.image for f in those),
                    ),
                )
            )
    return found


def _empty_card(inputs: PageInputs) -> list[Action]:
    """Return a card for the masks without any outline in any image; none without one."""
    counted = [*object_counts(inputs)[0]]
    empty = [c.name for c in counted if c.objects and not any(c.objects.values())]
    if not empty:
        return []
    return [
        Action(
            "check",
            f"No outline in any image: {named(empty)}",
            "The mask files can be read, but every pixel in them is 0 (background).",
            (
                "Open one of the mask files: does it hold outlines?",
                "If the segmentation or the export failed, make the masks again, then run "
                "preprocessing and the mask step again.",
            ),
            sections=("masks",),
            about=About("mask_without_outline", masks=tuple(empty)),
        )
    ]


# The images a mask does not follow --------------------------------------------------------------


def _astray_line(inputs: PageInputs, image: ImageFollow, astray: set[str]) -> str:
    """Return what one mask shows in one image, beside what it shows in the others."""
    mask, follows = image.mask_id, inputs.follows
    channel = follows.channel(mask, tuple(image.channels)) or image.strongest[0]
    here = image.channels[channel]
    others = [
        i.channels[channel]
        for i in follows.of(mask)
        if channel in i.channels and i.path not in astray
    ]
    inside, outside = (median(getattr(o, k) for o in others) for k in ("inside", "outside"))
    return (
        f"{image.path}: {mask}. In {channel} the mean of the reduced picture is "
        f"{number(here.inside)} inside the outlines and {number(here.outside)} outside. In the "
        f"other {plural(len(others), 'image') if len(others) > 1 else 'image'}: "
        f"{number(inside)} inside and {number(outside)} outside."
    )


def _other_masks(inputs: PageInputs, found: Sequence[ImageFollow]) -> str:
    """Return the sentence that doubts the images' other masks too; empty without any."""
    named_here = {(i.mask_id, i.path) for i in found}
    others = [(m, path) for m, path in in_doubt(inputs) if (m, path) not in named_here]
    if not others:
        return ""
    count = len({path for _, path in others})
    every = count == len({i.path for i in found})
    where = "there" if every else f"in {count} of these images"
    return (
        f" Doubt also {named(sorted({m for m, _ in others}))} {where}: no clear match with their "
        "channel either."
    )


def _pictures(inputs: PageInputs, shots: Sequence[MaskShot]) -> str:
    """Return pictures of masks, each with its condition, channel and why it is shown."""
    found = []
    for m in shots:
        shown = ", in colour" if len(m.shot.channels) > 1 else f" on {m.shot.channels[0]}"
        part = "closer" if m.shot.centre and m.shot.masks[0].region else ""
        note = " · ".join(p for p in (f"{m.mask_id}{shown}", part, _WHY.get(m.why, "")) if p)
        picture = inputs.pictures.get(m.shot.key)
        found.append(
            picture_html(picture, condition_text(inputs, m.condition), note, m.why in IN_DOUBT)
        )
    return "".join(found)


def astray_card(inputs: PageInputs, shots: Sequence[MaskShot]) -> list[Action]:
    """Return the card naming the images in which a mask follows no channel; none without one."""
    found = inputs.follows.astray()
    if not found:
        return []
    paths = sorted({i.path for i in found})
    masks = sorted({mask for mask, _ in in_doubt(inputs)})
    compared = max(len(inputs.follows.of(i.mask_id)) for i in found)
    others = "the other image" if compared == 2 else "at least half of the other images"
    where = paths[0].rsplit("/", 1)[-1] if len(paths) == 1 else plural(len(paths), "image")
    lines = [
        _astray_line(inputs, i, {f.path for f in found if f.mask_id == i.mask_id}) for i in found
    ]
    pictures = _pictures(inputs, [m for m in shots if m.why in IN_DOUBT])
    body = messages_html(lines, inputs.roots)
    if pictures:
        body += f'<div class="pictures large">{pictures}</div>'
    body += (
        '<p class="note">Seen by comparing the pixels inside and outside the outlines in every '
        "channel. It is not a warning of the run and excludes nothing. It needs most masks of a "
        "kind to be right: if most were wrong, this page could not see it.</p>"
    )
    return [
        Action(
            "observe",
            f"The outlines of {named(masks)} may not match the image in {where}",
            f"In {'this image' if len(paths) == 1 else 'these images'}, no channel is clearly "
            f"brighter or dimmer inside the outlines than outside. In {others} one is. "
            "This is expected where the stain is weak or absent, such as in a negative control or "
            "a knock-out. Otherwise the mask file may belong to another image, or be shifted or "
            f"turned; or most cells may have no outline.{_other_masks(inputs, found)}",
            (
                "Open the image with its mask: do the outlines lie on the cells, and do most cells "
                "have one?",
                "If not, find the right mask file or segment the image again, then run "
                "preprocessing and the mask step again. Do not measure with this mask.",
                "If they lie on the cells but many cells have none, correct the segmentation "
                "before you count or measure.",
                "If the outlines are right, for example where the stain is absent or failed, keep "
                "the mask.",
            ),
            body,
            ("masks",),
            about=About("outlines_may_not_match", tuple(paths), masks=tuple(masks)),
        )
    ]


# The main numbers -----------------------------------------------------------------------------


CUT_ONES = (
    " A cut outline shows only a part of its object, so leave it out of sizes and shapes. Large "
    "ones are cut more often, so measuring only whole ones leaves out more large ones."
)


def mask_facts(inputs: PageInputs) -> list[str]:
    """Return the main numbers of the masks: cut, empty, and objects without a partner."""
    report = inputs.masks.relationships
    if report is None:
        return []
    images = {f.relative_path for f in inputs.manifest.files}
    counted, not_counted = object_counts(inputs)
    names = {c.name for c in counted} | {name for name, why in not_counted if why == DEPTH}
    found = []
    for name, source, _ in inputs.masks.declared:
        mine = [o for o in report.objects if o.mask_type == source and o.image in images]
        if name not in names or not mine:
            continue
        planes = [p for o in mine for p in o.planes or ()]
        total, cut = sum(p.objects for p in planes), sum(p.cut for p in planes)
        if cut:
            found.append(
                f"{name}: the image border cuts {cut:,} of {total:,} outlines "
                f"({_share(cut, total)}).{'' if found else CUT_ONES}"
            )
        numbers = [p.objects for p in planes] + [n for o in mine for n in o.volume]
        if empty := numbers.count(0):
            movie = len(numbers) > len(mine)
            found.append(
                f"{name}: no outline in {empty:,} of "
                f"{plural(len(numbers), 'time point' if movie else 'image')}."
            )
    if uncut := [c.name for c in counted if c.uncut]:
        found.append(
            f"{named(uncut)}: no outline touches the image border in any image with a checked "
            "mask. Objects at the border may have been removed before this run."
        )
    return found + [f"{line}." for line in empty_object_lines(inputs.masks)]


def _share(n: int, of: int) -> str:
    share = round(100 * n / of)
    return "less than 1 %" if share == 0 else f"{share} %"


# The pictures of the outlines -------------------------------------------------------------------


def _choice(inputs: PageInputs, mask: str, shots: Sequence[MaskShot]) -> str:
    """Return which channel a mask is drawn on and why, in words."""
    entry = next(f for f in inputs.manifest.files if f.relative_path == shots[0].shot.path)
    (channel, *_), why = mask_channel(inputs, mask, entry)
    drawn = shots[0].shot.masks[0]
    colour = COLOURS[drawn.colour]
    how = (
        f"what is outside {mask} is tinted {'green' if why == COLOUR else 'blue'}"
        if drawn.region
        else f"{colour} lines"
    )
    if why == COLOUR:
        return f"Shown in colour; {how}."
    if why == DECLARED:
        return f"Shown on {channel}, the channel this mask was made from (as described); {how}."
    if why != CONTRAST:
        return f"Shown on {channel}, the first channel: no channel could be compared; {how}."
    value = dict(inputs.follows.channels(mask))[channel]
    if value >= FOLLOWS:
        return f"Shown on {channel}, where inside and outside the outlines differ most; {how}."
    covered = median(i.covered for i in inputs.follows.of(mask))
    return (
        f"Shown on {channel}; {how}. Inside and outside the outlines differ little in every "
        f"channel (they cover {covered:.0%} of the image), so only your eyes can tell whether "
        "they fit. Look in the other channels too."
    )


def _compared(inputs: PageInputs) -> str:
    """Return the table of every mask and channel compared, for image analysts."""
    follows, rows = inputs.follows, []
    for mask in drawn_masks(inputs):
        images = follows.of(mask)
        for channel, value in follows.channels(mask):
            those = [i.channels[channel] for i in images if channel in i.channels]
            rows.append(
                (
                    mask,
                    channel,
                    f"{50 + 50 * value:.0f}",
                    number(median(s.inside for s in those)),
                    number(median(s.outside for s in those)),
                    len(those),
                )
            )
    if not rows:
        return ""
    headers = ("mask", "channel", "pairs of 100", "mean inside", "mean outside", "images")
    some = "" if follows.compared == follows.images else f" of {follows.images:,}"
    images = "image" if follows.images == 1 else "images"
    note = (
        f"Middle values over {follows.compared:,}{some} {images}. Pairs of 100: of 100 random "
        "pairs of one pixel inside the outlines and one outside, how many differ in the same "
        "direction (a pair of equal pixels counts as half). "
        "50 is no difference, 100 a complete one. In a large run, most images are compared in "
        "the chosen channel only. It chooses the channel shown and says nothing "
        "about the quality of the masks. Compared on reduced pixels, the first time point, and "
        "the middle of very large images."
    )
    return (
        "<details><summary>For image analysts: every mask against every channel</summary>"
        + table_html(headers, rows, numeric=(2, 3, 4, 5))
        + f'<p class="note">{esc(note)}</p></details>'
    )


def _not_shown(inputs: PageInputs, shots: Sequence[MaskShot]) -> str:
    """Return which conditions have no picture, and why, or how many are shown."""
    conditions = {
        f.relative_path: condition_text(inputs, f.labels[0]) for f in inputs.manifest.files
    }
    masked = {conditions[p] for _, p in mask_files(inputs) if p in conditions}
    drawn = [m for m in shots if getattr(inputs.pictures.get(m.shot.key), "png", None)]
    shown, text = {condition_text(inputs, m.condition) for m in drawn}, ""
    if lacking := sorted(set(conditions.values()) - masked):
        text += f" No picture of {named(lacking)}: none of the masks can be shown there."
    if without := sorted(masked - shown):
        text += (
            f" {len(shown)} of {len(masked)} conditions with masks are shown, for want of room or "
            f"because no picture could be made; without one: {named(without)}."
        )
    return text


def _look_for(inputs: PageInputs, shots: Sequence[MaskShot]) -> list[str]:
    """Return what to look for in the pictures: cells, tissue or numbered cores."""
    cores = {m.mask_id for m in shots} & set(inputs.masks.cores)
    others = [m for m in shots if m.mask_id not in cores]
    found = []
    if any(not m.shot.masks[0].region for m in others):
        found.append("Look for cells that are merged, split, missed or drawn on the background.")
    if any(m.shot.masks[0].region for m in others) and (cores or not found):
        found.append("Look for tissue that is left out, and for background that is taken in.")
    if cores:
        found.append(
            f"In {named(sorted(cores))}, look for dirt with a number, two cores with one number, "
            "and one core with two numbers."
        )
    return found


def _missed(inputs: PageInputs) -> str:
    """Return what no count holds: a core when every mask of objects is one of numbered cores."""
    objects = {mask for mask, _, kind in inputs.masks.declared if kind != "binary"}
    only_cores = objects and objects <= set(inputs.masks.cores)
    return "A core without a number" if only_cores else "A cell without any outline"


def mask_cards(inputs: PageInputs, outliers: set[str]) -> list[Action]:
    """Return the masks' cards: images they do not follow, their states, then the outlines."""
    shots = mask_shots(inputs, outliers)
    follows, astray = inputs.follows, astray_card(inputs, shots)
    found = astray + _mask_states(inputs) + _empty_card(inputs)
    body = ""
    for mask in dict.fromkeys(m.mask_id for m in shots):
        mine = [m for m in shots if m.mask_id == mask and m.why not in IN_DOUBT]
        mine.sort(key=lambda m: m.why == LEAST)
        if pictures := _pictures(inputs, mine):
            body += f"<h3>{esc(mask)}</h3><p>{esc(_choice(inputs, mask, mine))}</p>"
            body += f'<div class="pictures large">{pictures}</div>'
    if not body:
        return found
    lines = mask_content_lines(inputs.masks)
    if lines:
        body += "<h3>Outlines compared with outlines</h3><ul>"
        body += "".join(f"<li>{esc(i)}</li>" for i in lines) + "</ul>"
        body += (
            f'<p class="note">Only outlines are counted here. {_missed(inputs)} is in '
            "none of these counts: look for it in the pictures.</p>"
        )
    legend = "Images whose outlines may not match are in the card on them. " if astray else ""
    legend += "Objects are shown on the middle of the image, regions on the whole image."
    if follows.compared < follows.images:
        legend += (
            f" {follows.compared:,} of {follows.images:,} images were compared with their outlines"
            + ("." if inputs.masks.relationships else "; the mask step compares them all.")
        )
    body += f'<p class="figure-legend">{esc(legend + _not_shown(inputs, shots))} Each picture has '
    body += f"its own display range.</p>{_compared(inputs)}"
    found.append(
        Action(
            "look",
            "See whether the masks follow the image",
            "Whether a mask file can be used is checked; whether its outlines fit the image is "
            "for you to see. The page names an image only when most masks of its kind are right.",
            (
                *_look_for(inputs, shots),
                "Compare the conditions: an error in one condition only looks like an effect "
                "of that condition. Correct the segmentation before measuring."
                if len({f.labels[0] for f in inputs.manifest.files}) > 1
                else "Correct the segmentation before measuring.",
            ),
            body,
            ("masks",),
        )
    )
    return found


__all__ = ["astray_card", "mask_cards", "mask_facts"]
