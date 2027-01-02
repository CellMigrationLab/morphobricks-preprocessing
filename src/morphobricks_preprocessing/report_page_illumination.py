"""The report page's part on uneven light and fixed shadows (:mod:`.illumination`).

:func:`light_card` is the finding, and :func:`light_part` the section: the picture of the pattern of
each repeat that has a finding, then what was assessed, in a table. Both read the run's own report
only, so the page the mask step writes again shows the same. Pure.
"""

from __future__ import annotations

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
    observations,
    weak_limits,
    what_to_do,
)
from .image_check_limits import LIGHT_CORNER
from .manifest_files import FileEntry
from .manifest_volume import VOLUME
from .report_kit import esc, note_html, table_html
from .report_page_design import named
from .report_page_legends import kind_of, plot_legend, sample, series, units
from .report_page_model import NO_REPEATS, About, Action, PageInputs, Part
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
    """Return the strongest finding, or the darkest corner, with its number; then every value.

    The strongest is the darkest, shadow or corner; the number is that of the picture shown.
    """
    light = _light(inputs)
    if light is None:
        return Part()
    drawn = [e for e in light["groups"] if e.get("picture")]
    assessed = [e for e in light["groups"] if e.get("darkest_corner")]
    worst = max(drawn or assessed, key=strength, default=None)
    if worst is None:
        return Part(details=_body(inputs, light, drawn))
    where, channel = in_repeats([worst["repeat_group"]]), worst["channel"]
    if strength(worst)[-1]:
        share = percent_text(worst["shadow_depth"])
        answer = say("deepest", share=share, where=where, channel=channel)
    else:
        share = percent_text(worst["darkest_corner"])
        answer = say("darkest", share=share, where=where, channel=channel)
    few = say("few_images", percent=100 * (1 - LIGHT_CORNER)) if few_images(light) else ""
    figure = legend = ""
    if drawn:
        figure = _picture(worst)
        legend = _legend(inputs, [worst])
    return Part((answer, few), figure, legend, _body(inputs, light, drawn))


def _legend(inputs: PageInputs, drawn: Sequence[Mapping]) -> str:
    """Return the legend of the pictures of the light: how to read them, and what each shows."""
    kind = kind_of(inputs)
    picture, channels = drawn[0]["picture"], list(dict.fromkeys(e["channel"] for e in drawn))
    groups = {e["repeat_group"]: in_repeats([e["repeat_group"]]) for e in drawn}
    sizes = {
        (e["channel"], NO_REPEATS if e["repeat_group"] == SINGLE else e["repeat_group"]): e[
            "images_used"
        ]
        for e in drawn
    }
    each = [f"{groups[e['repeat_group']]}, {e['channel']}" for e in drawn]
    figure = say(
        "figure_legend",
        channels=series(channels),
        n=len(channels),
        ones=units(kind)[1],
        each="; ".join(each if len(channels) > 1 else groups.values()),
        low=picture["low"],
        high=picture["high"],
        numbers=sample(sizes, kind),
    )
    return plot_legend(say("how"), figure)


def _body(inputs: PageInputs, light: Mapping, drawn: Sequence[Mapping]) -> str:
    """Return the observations, every other picture, what was not assessed, and the values."""
    found = observations(light)
    assessed = any(entry["status"] == ASSESSED for entry in light["groups"])
    body = note_html(nothing(light)) if assessed and not found else ""
    for told in found:
        body += f"<h3>{esc(told.title)}</h3>"
        body += "".join(f"<p>{esc(sentence)}</p>" for sentence in told.sentences)
        body += note_html(NO_ROOM) if told.picture is None and told.picture_channel else ""
    if len(drawn) > 1:
        pictures = (_picture(entry) for entry in drawn)
        body += f'<div class="pairs">{"".join(pictures)}</div>' + _legend(inputs, drawn)
    notes = (*few_images(light), *weak_limits(light), *not_assessed(light))
    body += "".join(note_html(line) for line in notes)
    if rows := [_row(entry) for entry in light["groups"] if "shadow" in entry]:
        body += "".join(note_html(line) for line in LIMITS)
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


def _picture(entry: Mapping) -> str:
    """Return the pattern's picture, its corners marked, with what black and white stand for."""
    picture, where = entry["picture"], in_repeats([entry["repeat_group"]])
    caption = say(
        "picture",
        upper=where[0].upper(),
        where=where[1:],
        channel=entry["channel"],
        low=picture["low"],
        high=picture["high"],
    )
    limit = LIGHT_CORNER if entry["shadow"] is None else CORNER_LIMIT  # that of the check
    corners = "".join(
        f'<span class="number corner {name}{" low" * (value < limit)}">{100 * value:.0f} %</span>'
        for name, value in corner_values(entry).items()
    )
    return (
        '<figure class="shown"><span class="view light">'
        f'<img src="data:image/png;base64,{esc(picture["png"])}" alt="{esc(caption)}">'
        f"{corners}</span><figcaption>{esc(caption)}</figcaption></figure>"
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
