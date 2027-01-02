"""The report page's cards about the masks (design ``html-report.md`` section 3b).

- :func:`astray_card`: images in which a mask follows no channel although it does in others: an
  observation to look at, never a warning of the run (:mod:`.mask_follow`);
- :func:`state_cards`: these, and masks refused, to check again or changed since the run;
- :func:`masks_part`: the pictures of the outlines, each mask on the channel it follows best.

Pure: the measurements and pictures were made by :mod:`.report_page_pictures`.
"""

from __future__ import annotations

from collections.abc import Sequence
from statistics import median

from ._report_text import texts
from .image_checks import set_apart
from .mask_follow import FOLLOWS, ImageFollow
from .outline_checks import DEPTH
from .report_kit import folded, note_html, table_html, tabs_html
from .report_page_design import condition_text, messages_html, named, short_names
from .report_page_example import nearest_first
from .report_page_gallery import Shown, pictures_figure, pictures_legend
from .report_page_marks import number
from .report_page_mask_files import files_html
from .report_page_mask_shots import (
    COLOUR,
    COLOURS,
    CONTRAST,
    DECLARED,
    DOUBTED,
    IN_DOUBT,
    LEAST,
    NONE_FOLLOWED,
    UNKNOWN,
    MaskShot,
    drawn_masks,
    in_doubt,
    mask_channel,
    mask_files,
    mask_shots,
)
from .report_page_model import NO_LONGER, REFUSED, About, Action, PageInputs, Part
from .report_page_objects import object_counts, percent_text
from .validation import plural

say = texts("masks")

FEW_NAMED = 3
"""Images without outlines named in the sentence itself at most."""
_MASK_STATES = (  # state, changed, code
    (REFUSED, False, "mask_refused"),
    (NO_LONGER, False, "mask_to_check_again"),
    (NO_LONGER, True, "mask_changed"),
)
_WHY = {
    LEAST: say("follows_least"),
    NONE_FOLLOWED: say("no_channel_clearly_differs"),
    DOUBTED: say("doubt_another_mask_image"),
}


def _mask_states(inputs: PageInputs) -> list[Action]:
    """Return a card for the refused masks, those to check again and those that changed."""
    files, found = inputs.masks.files, []
    for state, changed, code in _MASK_STATES:
        those = [f for f in files if (f.state, f.changed) == (state, changed)]
        if those:
            found.append(
                Action(
                    **say(code, n=len(those), files=len(files)),
                    body=messages_html([f"{f.path}: {f.message}" for f in those], inputs.roots),
                    about=About(
                        code,
                        masks=tuple(f.mask_id for f in those),
                        paths=tuple(f.image for f in those),
                    ),
                )
            )
    return found


def empty_card(inputs: PageInputs) -> list[Action]:
    """Return a card for the masks without an outline in any image, and one for single images."""
    counted, found = [c for c in object_counts(inputs)[0] if c.objects], []
    if empty := [c.name for c in counted if not any(c.objects.values())]:
        about = About("mask_without_outline", masks=tuple(empty))
        found.append(Action(**say("empty", empty=named(empty)), about=about))
    some = {
        c.name: [path for path, n in sorted(c.objects.items()) if not n]
        for c in counted
        if c.name not in empty and not all(c.objects.values())
    }
    if some:
        images = tuple(dict.fromkeys(path for paths in some.values() for path in paths))
        lines = [f"{mask}: {path}" for mask, paths in some.items() for path in paths]
        pairs = tuple((path, mask) for mask, paths in some.items() for path in paths)
        about = About("mask_without_outline", masks=tuple(some), images=images, pairs=pairs)
        few = f": {named(short_names(inputs, images))}" if len(images) <= FEW_NAMED else ""
        text = say("empty_images", n=len(images), masks=named(list(some)), names=few)
        found.append(Action(**text, body=messages_html(lines, inputs.roots), about=about))
    return found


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


def astray_card(inputs: PageInputs) -> list[Action]:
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
    return [
        Action(
            **say(
                "astray",
                masks=named(masks),
                where=where,
                n=len(paths),
                others=others,
                other_masks=_other_masks(inputs, found),
            ),
            body=messages_html(lines, inputs.roots) + note_html(say("astray_note")),
            about=About(
                "outlines_may_not_match",
                tuple(paths),
                masks=tuple(masks),
                pairs=tuple((path, mask) for mask, path in in_doubt(inputs)),
            ),
        )
    ]


def crowded_card(inputs: PageInputs) -> list[Action]:
    """Return the note on the images whose outlines leave too little outside to compare with."""
    found = inputs.follows.crowded()
    lines = [say("crowded_line", path=i.path, mask=i.mask_id, covered=i.covered) for i in found]
    images = tuple(dict.fromkeys(i.path for i in found))
    about = About("outlines_cover_image", images, masks=tuple(i.mask_id for i in found))
    words = say("crowded", n=len(images))
    note = Action(**words, body=messages_html(lines, inputs.roots), about=about, compare=False)
    return [note] if found else []


# The main numbers -----------------------------------------------------------------------------


def mask_facts(inputs: PageInputs) -> list[str]:
    """Return the main numbers of the masks: the outlines that are cut, and none at all."""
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
    return found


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
    """Return the table of every mask and channel compared."""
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


def _not_shown(inputs: PageInputs, shots: Sequence[MaskShot]) -> list[str]:
    """Return which conditions have no picture, and why: no mask, or too many to show."""
    conditions = {
        f.relative_path: condition_text(inputs, f.labels[0]) for f in inputs.manifest.files
    }
    masked = {conditions[p] for _, p in mask_files(inputs) if p in conditions}
    drawn = [m for m in shots if getattr(inputs.pictures.get(m.shot.key), "png", None)]
    shown, said = {condition_text(inputs, m.condition) for m in drawn}, []
    if lacking := sorted(set(conditions.values()) - masked):
        said.append(say("not_shown", lacking=named(lacking)))
    if shown and masked - shown:
        said.append(say("conditions_left_out", n=len(shown), masked=len(masked)))
    return said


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


def state_cards(inputs: PageInputs) -> list[Action]:
    """Return the findings about the masks: images they do not follow, their states, empty ones."""
    cards = (astray_card, crowded_card, _mask_states, empty_card)
    return [card for of in cards for card in of(inputs)]


def _guessed(inputs: PageInputs, shots: Sequence[MaskShot]) -> str:
    """Return on which channel each mask is drawn, where the description does not say its own."""
    drawn = {}
    for shot in (m.shot for m in shots):
        entry = next(f for f in inputs.manifest.files if f.relative_path == shot.path)
        for m in shot.masks:
            channel, why = mask_channel(inputs, m.mask_id, entry)
            if why in (CONTRAST, UNKNOWN) and len(entry.channel_ids) > 1:
                drawn[m.mask_id] = say("drawn_on_one", mask=m.mask_id, channel=channel[0])
    return say("drawn_on", each=named(list(drawn.values())), n=len(drawn)) if drawn else ""


def _title(inputs: PageInputs, shots: Sequence[MaskShot]) -> str:
    """Return what the pictures show, as the title of their legend."""
    drawn = {m.mask_id: m.region for shot in shots for m in shot.shot.masks}
    each = len({f.labels[0] for f in inputs.manifest.files}) > 1
    where = "doubt" if any(m.why in IN_DOUBT for m in shots) else "each"
    where = say("where")[where if each else "one"]
    if lines := [m for m, region in drawn.items() if not region]:
        return say("lines_title", masks=named(lines), where=where)
    return say("tint_title", masks=named(list(drawn)), where=where)


def _panel(inputs: PageInputs, mask: str, mine: Sequence[MaskShot]) -> str:
    """Return the pictures of one mask, those in doubt first, and on which channel it is drawn."""
    items = _pictures(inputs, mine)
    lines = any(not m.region for s in mine for m in s.shot.masks)
    how = " ".join([*_look_for(inputs, mine), say("look_how")[lines], say("look_part")])
    legend = pictures_legend(_title(inputs, mine), items, how)
    return note_html(_choice(inputs, mask, mine)) + pictures_figure(items, legend, "large")


def masks_part(inputs: PageInputs, figures: object = None) -> Part:
    """Return, for each mask, its outlines on one image of each condition, those in doubt first."""
    order = [f.relative_path for f in nearest_first(inputs)]
    shots, follows = mask_shots(inputs, set_apart(inputs), order), inputs.follows
    seen: set[tuple[str, str]] = set()
    chosen, more = [], []
    for m in shots:  # a closer look at a region stays beside the picture of its image
        first = (
            m.why in IN_DOUBT
            or (m.mask_id, m.condition) not in seen
            or m.shot.key.endswith("-close")
        )
        (chosen if first else more).append(m)
        if m.why not in IN_DOUBT:
            seen.add((m.mask_id, m.condition))
    panels = [
        (mask, _panel(inputs, mask, [m for m in chosen if m.mask_id == mask]))
        for mask in sorted({m.mask_id for m in chosen}, key=drawn_masks(inputs).index)
    ]
    warned = [m for m, _ in in_doubt(inputs)]
    figure = tabs_html("outlines-of", panels, "Masks", warned) if len(panels) > 1 else ""
    figure = figure or "".join(body for _, body in panels)
    details = ""
    if items := _pictures(inputs, more):
        legend = pictures_legend(say("more_title"), items, say("look_part"))
        details += f"<h3>{say('more_title')}</h3>{pictures_figure(items, legend, 'large')}"
    if follows.compared < follows.images:
        said = say("compared", compared=follows.compared, images=follows.images)
        details += note_html(
            said.strip() + ("." if inputs.masks.relationships else say("compared_all"))
        )
    details += _compared(inputs) + files_html(inputs)
    return Part((_guessed(inputs, shots), *_not_shown(inputs, shots)), figure, details=details)


__all__ = ["astray_card", "empty_card", "mask_facts", "masks_part", "state_cards"]
