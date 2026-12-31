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

from ._report_text import texts
from .mask_follow import FOLLOWS, ImageFollow
from .outline_checks import DEPTH
from .report_kit import esc, folded, list_html, note_html, table_html
from .report_page_design import condition_text, messages_html, named
from .report_page_gallery import Shown, gallery, pictures_legend
from .report_page_marks import number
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
from .report_page_objects import object_counts, percent_text
from .validation import plural

say = texts("masks")

_MASK_STATES = (  # state, changed, code, kind
    (REFUSED, False, "mask_refused", "problem"),
    (NO_LONGER, False, "mask_to_check_again", "check"),
    (NO_LONGER, True, "mask_changed", "check"),
)
_WHY = {
    LEAST: say("follows_least"),
    NONE_FOLLOWED: say("no_channel_clearly_differs"),
    DOUBTED: say("doubt_another_mask_image"),
}


def _mask_states(inputs: PageInputs) -> list[Action]:
    """Return a card for the refused masks, those to check again and those that changed."""
    files, found = inputs.masks.files, []
    for state, changed, code, kind in _MASK_STATES:
        those = [f for f in files if (f.state, f.changed) == (state, changed)]
        if those:
            found.append(
                Action(
                    kind,
                    **say(code, n=len(those), files=len(files)),
                    body=messages_html([f"{f.path}: {f.message}" for f in those], inputs.roots),
                    sections=("masks",),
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
            **say("empty", empty=named(empty)),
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
    return say(
        "astray_line",
        path=image.path,
        mask=mask,
        channel=channel,
        inside=number(here.inside),
        outside=number(here.outside),
        n=plural(len(others), "image") if len(others) > 1 else "image",
        others_inside=number(inside),
        others_outside=number(outside),
    )


def _other_masks(inputs: PageInputs, found: Sequence[ImageFollow]) -> str:
    """Return the sentence that doubts the images' other masks too; empty without any."""
    named_here = {(i.mask_id, i.path) for i in found}
    others = [(m, path) for m, path in in_doubt(inputs) if (m, path) not in named_here]
    if not others:
        return ""
    count = len({path for _, path in others})
    every = count == len({i.path for i in found})
    where = "there" if every else say("these_images", count=count)
    return say("astray_doubt", sorted=named(sorted({m for m, _ in others})), where=where)


def _pictures(inputs: PageInputs, shots: Sequence[MaskShot]) -> list[Shown]:
    """Return pictures of masks, each with its condition, channel and why it is shown."""
    found = []
    for m in shots:
        shown = say("colour") if len(m.shot.channels) > 1 else f" on {m.shot.channels[0]}"
        part = "closer" if m.shot.centre and m.shot.masks[0].region else ""
        note = " · ".join(p for p in (f"{m.mask_id}{shown}", part, _WHY.get(m.why, "")) if p)
        picture = inputs.pictures.get(m.shot.key)
        found.append(Shown(picture, condition_text(inputs, m.condition), note, m.why in IN_DOUBT))
    return found


def astray_card(inputs: PageInputs, shots: Sequence[MaskShot]) -> list[Action]:
    """Return the card naming the images in which a mask follows no channel; none without one."""
    found = inputs.follows.astray()
    if not found:
        return []
    paths = sorted({i.path for i in found})
    masks = sorted({mask for mask, _ in in_doubt(inputs)})
    compared = max(len(inputs.follows.of(i.mask_id)) for i in found)
    others = say("other_image") if compared == 2 else say("half_of_the_others")
    where = paths[0].rsplit("/", 1)[-1] if len(paths) == 1 else plural(len(paths), "image")
    lines = [
        _astray_line(inputs, i, {f.path for f in found if f.mask_id == i.mask_id}) for i in found
    ]
    pictures = _pictures(inputs, [m for m in shots if m.why in IN_DOUBT])
    body = messages_html(lines, inputs.roots)
    body += gallery(pictures, "large")
    body += pictures_legend(say("astray_title", masks=named(masks)), pictures)
    body += note_html(say("astray_note"))
    return [
        Action(
            "observe",
            **say(
                "astray",
                masks=named(masks),
                where=where,
                n=len(paths),
                others=others,
                other_masks=_other_masks(inputs, found),
            ),
            body=body,
            sections=("masks",),
            about=About(
                "outlines_may_not_match",
                tuple(paths),
                masks=tuple(masks),
                pairs=tuple((path, mask) for mask, path in in_doubt(inputs)),
            ),
        )
    ]


# The main numbers -----------------------------------------------------------------------------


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
                say(
                    "cut",
                    name=name,
                    cut=cut,
                    total=total,
                    share=percent_text(cut / total),
                    advice="" if found else say("cut_ones"),
                )
            )
        numbers = [p.objects for p in planes] + [n for o in mine for n in o.volume]
        if empty := numbers.count(0):
            movie = len(numbers) > len(mine)
            found.append(
                say(
                    "without_outline",
                    name=name,
                    empty=empty,
                    n=plural(len(numbers), "time point" if movie else "image"),
                )
            )
    if uncut := [c.name for c in counted if c.uncut]:
        found.append(say("uncut", uncut=named(uncut)))
    return found + [f"{line}." for line in empty_object_lines(inputs.masks)]


# The pictures of the outlines -------------------------------------------------------------------


def _choice(inputs: PageInputs, mask: str, shots: Sequence[MaskShot]) -> str:
    """Return which channel a mask is drawn on and why, in words."""
    entry = next(f for f in inputs.manifest.files if f.relative_path == shots[0].shot.path)
    (channel, *_), why = mask_channel(inputs, mask, entry)
    drawn = shots[0].shot.masks[0]
    colour = COLOURS[drawn.colour]
    how = (
        say("tinted", mask=mask, why="green" if why == COLOUR else "blue")
        if drawn.region
        else f"{colour} lines"
    )
    if why == COLOUR:
        return say("shown_colour", how=how)
    if why == DECLARED:
        return say("shown_made_from", channel=channel, how=how)
    if why != CONTRAST:
        return say("shown_first", channel=channel, how=how)
    value = dict(inputs.follows.channels(mask))[channel]
    if value >= FOLLOWS:
        return say("shown_most", channel=channel, how=how)
    covered = median(i.covered for i in inputs.follows.of(mask))
    return say("shown_little", channel=channel, how=how, covered=covered)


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
    headers = say("pairs_columns")
    some = "" if follows.compared == follows.images else f" of {follows.images:,}"
    images = "image" if follows.images == 1 else "images"
    note = say("pairs_note", compared=follows.compared, some=some, images=images)
    table = table_html(headers, rows, numeric=(2, 3, 4, 5))
    return folded(say("pairs_title"), table + note_html(note))


def _not_shown(inputs: PageInputs, shots: Sequence[MaskShot]) -> str:
    """Return which conditions have no picture, and why, or how many are shown."""
    conditions = {
        f.relative_path: condition_text(inputs, f.labels[0]) for f in inputs.manifest.files
    }
    masked = {conditions[p] for _, p in mask_files(inputs) if p in conditions}
    drawn = [m for m in shots if getattr(inputs.pictures.get(m.shot.key), "png", None)]
    shown, text = {condition_text(inputs, m.condition) for m in drawn}, ""
    if lacking := sorted(set(conditions.values()) - masked):
        text += say("not_shown", lacking=named(lacking))
    if without := sorted(masked - shown):
        text += say("conditions_left_out", n=len(shown), masked=len(masked), without=named(without))
    return text


def _look_for(inputs: PageInputs, shots: Sequence[MaskShot]) -> list[str]:
    """Return what to look for in the pictures: cells, tissue or numbered cores."""
    cores = {m.mask_id for m in shots} & set(inputs.masks.cores)
    others = [m for m in shots if m.mask_id not in cores]
    found = []
    if objects := dict.fromkeys(m.mask_id for m in others if not m.shot.masks[0].region):
        found.append(say("look_objects", objects=named(list(objects))))
    if any(m.shot.masks[0].region for m in others) and (cores or not found):
        found.append(say("look_regions"))
    if cores:
        found.append(say("look_cores", cores=named(sorted(cores))))
    return found


def _missed(inputs: PageInputs) -> str:
    """Return what no count holds: a core when every mask of objects is one of numbered cores."""
    objects = {mask for mask, _, kind in inputs.masks.declared if kind != "binary"}
    only_cores = objects and objects <= set(inputs.masks.cores)
    return say("core_without_number") if only_cores else say("missed_object")


def mask_cards(inputs: PageInputs, outliers: set[str]) -> list[Action]:
    """Return the masks' cards: images they do not follow, their states, then the outlines."""
    shots = mask_shots(inputs, outliers)
    follows, astray = inputs.follows, astray_card(inputs, shots)
    found = astray + _mask_states(inputs) + _empty_card(inputs)
    body = ""
    for mask in dict.fromkeys(m.mask_id for m in shots):
        mine = [m for m in shots if m.mask_id == mask and m.why not in IN_DOUBT]
        mine.sort(key=lambda m: m.why == LEAST)
        items = _pictures(inputs, mine)
        if pictures := gallery(items, "large"):
            body += f"<h3>{esc(mask)}</h3><p>{esc(_choice(inputs, mask, mine))}</p>{pictures}"
            tinted = any(d.region and d.mask_id == mask for m in mine for d in m.shot.masks)
            how = say("look_how_region") if tinted else say("look_how")
            title = say("masks_drawn", mask=mask)
            body += pictures_legend(title, items, how, say("look_assumes"))
    if not body:
        return found
    note = say("counts_note", missed=_missed(inputs))
    body += list_html(mask_content_lines(inputs.masks), say("counts_title"), note)
    legend = say("astray_elsewhere") if astray else ""
    legend += say("objects_shown_middle_image")
    if follows.compared < follows.images:
        legend += say("compared", compared=follows.compared, images=follows.images) + (
            "." if inputs.masks.relationships else say("compared_all")
        )
    legend += _not_shown(inputs, shots)
    body += note_html(say("picture_range", legend=legend)) + _compared(inputs)
    found.append(
        Action(
            "look",
            **say("look"),
            steps=(
                *_look_for(inputs, shots),
                say("compare_conditions")
                if len({f.labels[0] for f in inputs.manifest.files}) > 1
                else say("correct_first"),
            ),
            body=body,
            sections=("masks",),
        )
    )
    return found


__all__ = ["astray_card", "mask_cards", "mask_facts"]
