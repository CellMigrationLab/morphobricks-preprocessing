"""The report page's part on uneven light and fixed shadows (:mod:`.illumination`).

:func:`light_card` is the finding, and :func:`light_part` the section: the picture of the pattern of
each repeat that has a finding, then what was assessed, in a table. Both read the run's own report
only, so the page the mask step writes again shows the same. Pure.
"""

from __future__ import annotations

from collections import Counter
from collections.abc import Mapping, Sequence
from dataclasses import replace

from ._report_text import texts
from .description_rules import SINGLE
from .illumination import ASSESSED, CORNER_LIMIT, FIELD, flagged, strength
from .illumination_text import (
    EVERY,
    LIMITS,
    MEANING,
    corner_values,
    dark_corners,
    few_images,
    in_repeats,
    not_assessed,
    nothing,
    weak_limits,
    what_to_do,
)
from .image_check_limits import LIGHT_CORNER
from .manifest_files import FileEntry
from .manifest_volume import VOLUME
from .report_kit import esc, list_html, note_html, table_html, tabs_html
from .report_page_design import named
from .report_page_legends import LISTED, counted, kind_of, plot_legend, series, units
from .report_page_marks import csv_text, figure_html
from .report_page_model import NO_REPEATS, About, Action, PageInputs, Part
from .report_page_number_map import Square, number_map
from .report_page_objects import percent_text
from .size_checks import role_size
from .stack_sum import summed
from .validation import plural

say = texts("illumination")

KEY, TITLE = "light", say("uneven_light_fixed_shadows")


NO_ROOM = say("no_room")


def _light(inputs: PageInputs) -> Mapping | None:
    light = None if inputs.run_report is None else inputs.run_report.get(FIELD)
    return light if isinstance(light, Mapping) else None


def has_light_pictures(inputs: PageInputs) -> bool:
    """Return whether the card has pictures to leave out."""
    light = _light(inputs)
    return light is not None and any(entry.get("picture") for entry in light["groups"])


def without_light_pictures(inputs: PageInputs) -> PageInputs:
    """Return ``inputs`` without the card's pictures, for a page with no room for them."""
    light = _light(inputs)
    if light is None:
        return inputs
    groups = [{**e, "picture": None} if "picture" in e else e for e in light["groups"]]
    return replace(inputs, run_report={**inputs.run_report, FIELD: {**light, "groups": groups}})


def _found(light: Mapping) -> tuple[list[Mapping], list[Mapping]]:
    """Return the repeats and channels with uneven light, and those with a fixed shadow."""
    entries = [entry for entry in light["groups"] if flagged(entry)]
    return [e for e in entries if e["uneven"]], [e for e in entries if e["shadow"]]


def _what(light: Mapping, counted: bool = False) -> str:
    """Return what was found, in a few words; empty without a finding.

    ``counted`` adds in how many repeats, for each: they need not be the same repeats.
    """
    names = zip(say("uneven_light"), _found(light), strict=True)
    return " and ".join(
        f"{name} {_counted(_repeats(entries))}" if counted else name
        for name, entries in names
        if entries
    )


def _counted(groups: Sequence[str]) -> str:
    """Return in how many repeats, or that nobody described them."""
    return f"over {EVERY}" if groups == [SINGLE] else f"in {plural(len(groups), 'repeat')}"


def _repeats(entries: Sequence[Mapping]) -> list[str]:
    return sorted({entry["repeat_group"] for entry in entries})


def _where(entries: Sequence[Mapping]) -> str:
    """Return the repeats of ``entries``, a few by name, or that nobody described them."""
    groups = _repeats(entries)
    return f"over {EVERY}" if groups == [SINGLE] else say("in_repeats", groups=named(groups))


def _place(uneven: Sequence[Mapping], worst: Mapping) -> str:
    """Return which part of the image is dark, where that is the same in every repeat named.

    Only the pictured channels are known by side: without ``worst``, the channel named, among
    them, no side is said.
    """
    known = {dark_corners(entry) for entry in uneven if entry.get("picture")}
    pictured = {entry["repeat_group"] for entry in uneven if entry.get("picture")}
    if worst.get("picture") and len(known) == 1 and pictured == set(_repeats(uneven)):
        return known.pop()
    return dark_corners({})


def light_card(inputs: PageInputs) -> list[Action]:
    """Return the card on uneven light and fixed shadows; none without a finding."""
    light = _light(inputs)
    if light is None or not (what := _what(light)):
        return []
    uneven, shadows = _found(light)
    text = ""
    if uneven:
        worst = min(uneven, key=lambda entry: entry["darkest_corner"])
        text += say(
            "uneven",
            uneven=_place(uneven, worst),
            repeats=_where(uneven),
            corner=worst["darkest_corner"],
            channel=worst["channel"],
        )
    if shadows:
        worst = max(shadows, key=lambda entry: entry["shadow_depth"])
        text += say(
            "shadow",
            repeats=_where(shadows),
            percent=100 * worst["shadow_depth"],
            channel=worst["channel"],
        )
    text += MEANING[0]
    if any(entry["shadow"] is None for entry in uneven):
        text = " ".join([text, *few_images(light)])
    return [
        Action(
            say("title", capitalize=what.capitalize()),
            text,
            what_to_do("", light),
            about=_about(inputs, [*uneven, *shadows]),
        )
    ]


def _about(inputs: PageInputs, entries: Sequence[Mapping]) -> About:
    """Return the finding as data: the conditions are those with an image in a group named.

    The groups are the check's (:func:`.illumination.illumination_data`): the images of one
    repeat and size that have the channel, Z-stacks kept in 3-D apart (never assessed).
    """
    mine = [f for f in inputs.manifest.files if any(is_in(inputs, f, e) for e in entries)]
    conditions, within = (tuple(f.labels[0] for f in mine), tuple(f.relative_path for f in mine))
    channels = tuple(entry["channel"] for entry in entries)
    return About("uneven_light", channels=channels, conditions=conditions, within=within)


def is_in(inputs: PageInputs, file: FileEntry, entry: Mapping) -> bool:
    """Return whether an image is one of those a group of the check was measured on."""
    known = file.shape is not None and file.roles is not None
    return (
        (file.image_kind != VOLUME or file.relative_path in summed(inputs.run_report))
        and inputs.repeat_names.get(file.labels[:2], file.labels[1]) == entry["repeat_group"]
        and entry["channel"] in file.channel_ids
        and (not known or role_size(file.shape, file.roles) == tuple(entry["size"]))
    )


def light_part(inputs: PageInputs, figures: object = None) -> Part:
    """Return the darkest corner or shadow with its number, the light in every repeat, and a map."""
    light = _light(inputs)
    if light is None:
        return Part()
    assessed = [e for e in light["groups"] if e.get("darkest_corner")]
    worst = max(assessed, key=strength, default=None)
    if worst is None:
        return Part(details=_body(light))
    where, channel = in_repeats([worst["repeat_group"]]), worst["channel"]
    if strength(worst)[-1]:
        share = percent_text(worst["shadow_depth"])
        answer = say("deepest", share=share, where=where, channel=channel)
    else:
        share = percent_text(worst["darkest_corner"])
        answer = say("darkest", share=share, where=where, channel=channel)
    few = say("few_images", percent=100 * (1 - LIGHT_CORNER)) if few_images(light) else ""
    figure = _profiles(assessed, kind_of(inputs)) + _corner_map(assessed, kind_of(inputs))
    return Part((answer, few), figure, "", _body(light))


def _names(entries: Sequence[Mapping]) -> dict[tuple, str]:
    """Return each repeat and image size as it is named: the size only where a repeat has two."""
    places = dict.fromkeys((e["repeat_group"], *e["size"]) for e in entries)
    sizes = Counter(group for group, *_ in places)
    return {
        place: (say("of_all_images") if place[0] == SINGLE else place[0])
        + (say("size", height=place[1], width=place[2]) if sizes[place[0]] > 1 else "")
        for place in places
    }


def _profiles(assessed: Sequence[Mapping], kind: str) -> str:
    """Return the usual light of every repeat side by side, one tab for each channel."""
    names, channels = _names(assessed), dict.fromkeys(e["channel"] for e in assessed)
    panels, warned = [], []
    for channel in channels:
        mine = [e for e in assessed if e["channel"] == channel]
        if any(map(flagged, mine)):
            warned.append(channel)
        if drawn := [e for e in mine if e.get("picture")]:
            each = [names[e["repeat_group"], *e["size"]] for e in drawn]
            pictures = "".join(map(_picture, drawn, each))
            left = len(mine) - len(drawn)
            note = note_html(say("no_picture", n=left)) if left else ""
            body = f'{_key(drawn[0]["picture"])}<div class="pictures profiles">{pictures}</div>'
            corners = zip(each, map(corner_values, drawn), strict=True)
            rows = [(name, c, value) for name, of in corners for c, value in of.items()]
            data = csv_text([say("profile_csv"), *rows])
            figure = figure_html(body + note, _legend(drawn, each, kind), data=data)
            panels.append((channel, figure))
    if not panels:
        return note_html(NO_ROOM)
    return tabs_html("light-channel", panels, "Channels", warned)


def _key(picture: Mapping) -> str:
    """Return the grey scale all the pictures have, with its ends and the centre's own grey."""
    low, high = picture["low"], picture["high"]
    return (
        f'<p class="plot-key"><span>{low:g}× <i class="ramp"></i> {high:g}× '
        f"{esc(say('key'))}</span></p>"
    )


def _legend(drawn: Sequence[Mapping], names: Sequence[str], kind: str) -> str:
    """Return the legend of the pictures of one channel; ``kind`` is what one image is called."""
    picture = drawn[0]["picture"]
    sizes = {
        (name, NO_REPEATS if e["repeat_group"] == SINGLE else name): e["images_used"]
        for name, e in zip(names, drawn, strict=True)
    }
    numbers = counted(list(sizes.values()), kind)
    figure = say(
        "figure_legend",
        channel=drawn[0]["channel"],
        ones=units(kind)[1],
        each=series(names) if len(names) <= LISTED else say("each_repeat"),
        low=picture["low"],
        high=picture["high"],
        numbers=numbers,
    )
    return plot_legend(say("how"), figure)


def _corner_map(assessed: Sequence[Mapping], kind: str) -> str:
    """Return the darkest corner over the centre as a map: a row a channel, a column a repeat."""
    names = _names(assessed)
    rows = list(dict.fromkeys(e["channel"] for e in assessed))
    places, squares = list(names), {}
    for e in assessed:
        value, place = e["darkest_corner"], (e["repeat_group"], *e["size"])
        shade = min(5, max(0, int((1 - value) * 10)))
        tip = say("corner_tip", channel=e["channel"], where=names[place], n=e["images_used"])
        at = rows.index(e["channel"]), places.index(place)
        squares[at] = Square(f"{100 * value:.0f} %", f"q{shade}", tip, bool(e["uneven"]))
    title = say("corner_title")
    plot = number_map(rows, [names[p] for p in places], squares, title)
    limits = say("corner_limits", least=100 * CORNER_LIMIT, few=100 * LIGHT_CORNER)
    legend = plot_legend(f"{say('corner_how')} {limits}", say("corner_figure", ones=units(kind)[1]))
    saved = [
        (e["channel"], names[e["repeat_group"], *e["size"]], e["images_used"], e["darkest_corner"])
        for e in assessed
    ]
    data = csv_text([say("corner_csv"), *saved])
    return f"<h3>{esc(title)}</h3>" + figure_html(plot, legend, data=data)


def _body(light: Mapping) -> str:
    """Return what was not found or not assessed, and the values."""
    assessed = any(entry["status"] == ASSESSED for entry in light["groups"])
    lines = [nothing(light)] if assessed and not any(map(flagged, light["groups"])) else []
    lines += [*few_images(light), *weak_limits(light), *not_assessed(light)]
    rows = [_row(entry) for entry in light["groups"] if "shadow" in entry]
    body = list_html([*lines, *(LIMITS if rows else ())])
    if rows:
        body += table_html(
            say("columns"), rows, numeric=(2, 3, 4, 5), where="discovery_report.json"
        )
    return body


def _row(entry: Mapping) -> tuple[object, ...]:
    """Return one assessed repeat and channel as a row of the table."""
    shadow = (say("not_judged") if entry["shadow"] is None else "none", "-")
    if entry["shadow"]:
        shadow = (f"{100 * entry['shadow_depth']:.0f} %", f"{100 * entry['shadow_area']:.1f} %")
    corner = f"{entry['darkest_corner']:.2f}"
    group = say("of_all_images") if entry["repeat_group"] == SINGLE else entry["repeat_group"]
    return (group, entry["channel"], entry["images_used"], corner, *shadow)


def _picture(entry: Mapping, name: str) -> str:
    """Return the picture of the light in the repeat called ``name``, its corners with numbers."""
    picture, caption = entry["picture"], say("picture", name=name, n=entry["images_used"])
    limit = LIGHT_CORNER if entry["shadow"] is None else CORNER_LIMIT  # that of the check
    corners = "".join(
        f'<span class="number corner {name}{" low" * (value < limit)}">{100 * value:.0f} %</span>'
        for name, value in corner_values(entry).items()
    )
    return (
        '<figure class="shown"><span class="view light">'
        f'<img src="data:image/png;base64,{esc(picture["png"])}" alt="{esc(caption)}">'
        f"{corners}</span><figcaption><strong>{esc(caption)}</strong></figcaption></figure>"
    )


__all__ = [
    "KEY",
    "TITLE",
    "has_light_pictures",
    "is_in",
    "light_card",
    "light_part",
    "without_light_pictures",
]
