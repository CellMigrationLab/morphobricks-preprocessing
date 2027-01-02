"""The report page's sections on single images: focus, saturation, images unlike the others, copies.

Each function returns the :class:`.report_page_model.Part` of one section. The images a check names
are drawn by :mod:`.report_page_pair`, the same way in every one. Pure.
"""

from __future__ import annotations

import cmath
import math
from collections import Counter
from collections.abc import Collection, Mapping

from morphobricks_normalization.issues import (
    SATURATION_NOT_ASSESSABLE,
)

from ._report_text import texts
from .image_check_limits import LESS_SHARP_SHARE, UNLIKE_LIMIT
from .image_checks import beside_text, closest_pair, image_checks, pairs_compared
from .image_checks_model import Flag
from .image_focus import deciding_sharpness
from .image_groups import unlike_judged
from .image_type import RGB
from .image_unlike import Unlike
from .manifest_volume import VOLUME
from .report_kit import list_html, note_html, tabs_html
from .report_page_decided import Decided, decided_plot
from .report_page_design import (
    by_reason,
    named_projections,
    planes_projected,
    short_names,
)
from .report_page_design import named as listed
from .report_page_gallery import Shown, names_more, pictures_figure, pictures_legend
from .report_page_image_checks import flag_table, zero_images, zero_text
from .report_page_measures import measures_html
from .report_page_model import ALL_IMAGES, NO_REPEATS, PageInputs, Part
from .report_page_pair import pair_figure
from .report_page_plots import Figures
from .report_page_repeats import measures_note
from .report_page_saturation import (
    deciding_shares,
    glass_line,
    range_table,
    saturated,
    saturation_html,
    saturation_line,
)
from .report_page_shots import (
    Shot,
    closest_shots,
    cut_flags,
    sharp_flags,
    twice_flags,
    twice_shots,
    unlike_flags,
)
from .report_page_slices import over_limit
from .report_page_unlike import unlike_map
from .size_checks import role_size
from .stack_sum import summed

say = texts("images")

WHOLE = 0.9
"""Two images share this part of a field or more: the whole one, so no edge is drawn on them."""


def _messages(inputs: PageInputs, code: str) -> list[str]:
    """Return what the check of brightness noted under ``code``."""
    intensity = inputs.findings.intensity
    notes = intensity.notes if intensity else ()
    return by_reason(inputs, [i.message for i in notes if i.code == code])


def _focus_pictures(inputs: PageInputs) -> str:
    """Return the least sharp image of each channel beside a typical one, one tab each."""
    named = {f.images for f in image_checks(inputs).less_sharp.flags}
    panels, warned = [], []
    for i, (channel, flags) in enumerate(sharp_flags(inputs).items()):
        if any(flag.images in named for flag, _ in flags):
            warned.append(channel)
        if figure := pair_figure(inputs, f"focus-{i}", flags, calm=say("least_sharp")):
            panels.append((channel, figure))
    return tabs_html("focus-channel", panels, "Channels", warned) if panels else ""


def focus_part(inputs: PageInputs, figures: Figures) -> Part:
    """Return the sharpness every image is judged by, then the least sharp image by channel."""
    checks = image_checks(inputs)
    flagged = {flag.images[0] for flag in checks.less_sharp.flags}
    values = {
        path: Decided(100 * share, channel, path in flagged)
        for path, (share, channel) in deciding_sharpness(inputs).items()
    }
    plot = decided_plot(inputs, figures, "focus", values, 100 * LESS_SHARP_SHARE)
    details = ""
    if table := flag_table(inputs, checks.less_sharp_in_one_channel):
        details = f"<h3>{say('one_channel')}</h3>"
        details += note_html(beside_text(checks.less_sharp_in_one_channel)) + table
    details += measures_html(inputs, sharpness=True)
    several = any(len(f.channel_ids) > 1 for f in inputs.manifest.files)
    answer = beside_text(checks.less_sharp) if checks.less_sharp.checked and several else ""
    return Part((answer,), plot + _focus_pictures(inputs), "", details)


def bright_part(inputs: PageInputs, figures: Figures) -> Part:
    """Return every image's saturated share, the worst image, and the range each channel uses."""
    flags, _ = cut_flags(inputs)
    named = saturated(inputs) or zero_images(inputs) or inputs.groups.limits or over_limit(inputs)
    pair = pair_figure(
        inputs, "bright", flags, say("cut_pixels"), calm="" if named else say("most_saturated")
    )
    plots = "".join(
        decided_plot(inputs, figures, key, values, limit)
        for key, values, limit in deciding_shares(inputs)
    )
    if inputs.manifest.image_type == RGB:
        plots = note_html(say("no_plot_colour"))
    elif not plots and any(f.image_kind == VOLUME for f in inputs.manifest.files):
        plots = note_html(say("no_plot"))
    lines = [glass_line(inputs), say("zeros", said=zero_text(inputs))]
    lines += _messages(inputs, SATURATION_NOT_ASSESSABLE)
    details = list_html([line for line in lines if line]) + saturation_html(inputs)
    answer = [saturation_line(inputs)]
    if named_projections(inputs) or any(n > 1 for n in planes_projected(inputs)):
        answer.append(say("of_projection"))
    if len(saturated(inputs)) and zero_images(inputs):
        answer.append(say("both_ends"))
    return Part(tuple(answer), plots + pair + range_table(inputs), "", details)


def _one_well(inputs: PageInputs, paths: Collection[str]) -> str:
    """Return the well or dish that holds half of the images named or more; "" without one."""
    of = Counter(f.labels for f in inputs.manifest.files if f.relative_path in paths)
    labels, n = of.most_common(1)[0] if of else (None, 0)
    if n < 2 or 2 * n < len(paths) or len(of) < 2 and len(paths) < 3:
        return ""
    return say("one_well", n=n, total=len(paths), place=", ".join(inputs.place(labels)))


def unlike_part(inputs: PageInputs, figures: Figures) -> Part:
    """Return the distance of every image, the most unusual one, and the measures it is from."""
    intensity = inputs.findings.intensity
    planes = any(f.image_kind != VOLUME for f in inputs.manifest.files)
    if intensity is None or not (planes or summed(inputs.run_report)):
        return Part(details=measures_html(inputs, sharpness=False))
    judged = unlike_judged(inputs)
    values = {p: Decided(v.value, v.channel, v.named) for p, v in judged.items()}
    named = {p for p, v in judged.items() if v.named}
    plot = decided_plot(inputs, figures, "unlike", values, UNLIKE_LIMIT, log=True)
    flags = unlike_flags(inputs)
    calm = "" if named else say("most_unusual")
    pair = pair_figure(inputs, "unlike", flags, measures_note(intensity), calm=calm)
    figure = plot + pair + unlike_map(inputs, judged)
    details = measures_html(inputs, sharpness=False)
    if inputs.manifest.image_type == RGB:  # the page has no section on the focus
        details += measures_html(inputs, sharpness=True)
    return Part((*_compared(inputs, judged), _one_well(inputs, named)), figure, "", details)


def _compared(inputs: PageInputs, judged: Mapping[str, Unlike]) -> tuple[str, ...]:
    """Return what is compared with what, how many images are named, and the most unusual one."""
    if not judged:
        return ()
    path, most = next(iter(judged.items()))
    n, (name,) = sum(v.named for v in judged.values()), short_names(inputs, [path])
    return (
        say("compared_with"),
        say("named_of", n=n, total=len(judged), limit=UNLIKE_LIMIT),
        say("most", name=name, channel=most.channel, value=most.value),
    )


def _edges(inputs: PageInputs, flag: Flag) -> tuple[tuple, tuple]:
    """Return on each image of a pair the edge of the other, where only a part is in both."""
    of = {f.relative_path: role_size(f.shape, f.roles) for f in inputs.manifest.files
          if f.relative_path in flag.images}  # fmt: skip
    if flag.spots is None or flag.spots["share"] >= WHOLE and len({*of.values()}) == 1:
        return (), ()
    degrees, x, y = flag.spots["onto"]
    turn, start = cmath.rect(1, math.radians(degrees)), complex(x, y)
    (high, wide), (other_high, other_wide) = (of[path] for path in flag.images)

    def corners(high: int, wide: int) -> list[complex]:
        return [0j, complex(wide, 0), complex(wide, high), complex(0, high)]

    on_first = [(p - start) / turn for p in corners(other_high, other_wide)]
    on_second = [p * turn + start for p in corners(high, wide)]
    return (
        tuple((p.real / wide, p.imag / high) for p in on_first),
        tuple((p.real / other_wide, p.imag / other_high) for p in on_second),
    )


def _beside(inputs: PageInputs, shot: Shot, note: str, edge: tuple = ()) -> Shown:
    """Return an image of a pair under its condition, repeat and well or dish."""
    labels = next(f.labels for f in inputs.manifest.files if f.relative_path == shot.path)
    place = [p for p in inputs.place(labels) if p not in (ALL_IMAGES, NO_REPEATS)]
    name = short_names(inputs, [shot.path])[0]
    said = ", ".join([*place, name])
    picture = inputs.pictures.get(shot.key)
    return Shown(picture, ", ".join(place) or name, note, edge=edge, said=said)


def _closest(inputs: PageInputs) -> tuple[str, str]:
    """Return the most alike pair not named as one figure, and the pair in words."""
    flag = closest_pair(inputs)
    if flag is None:
        return "", ""
    spots = flag.spots
    value = say(
        "closest_value", matched=spots["matched"], shared=spots["shared"], limit=spots["needed"]
    )
    shots = zip(closest_shots(inputs), (value, ""), strict=True)
    items = [_beside(inputs, shot, note) for shot, note in shots]
    title = say("closest") + say("twice_compared", channels=flag.channel)
    told = note_html(f"{title}: {', '.join(flag.images)}. {value}.")
    legend = pictures_legend(title, items, say("closest_how"))
    return pictures_figure([items], legend, units=True), told


def twice_part(inputs: PageInputs, figures: Figures) -> Part:
    """Return the images that are there twice, side by side; else the most alike pair."""
    items = [
        _beside(inputs, shot, said, edge)
        for flag, score, pair in twice_shots(inputs)
        for shot, said, edge in zip(pair, (score, ""), _edges(inputs, flag), strict=True)
    ]  # fmt: skip
    checks, number = image_checks(inputs), pairs_compared(inputs)
    compared = (say("compared", n=number),) if number else ()
    details = note_html(beside_text(checks.same_field)) if checks.same_field.checked else ""
    if not items:
        figure, told = _closest(inputs)
        return Part(compared, figure, "", told + details)
    every = sum(len(r.flags) for r in (checks.same_file, checks.same_pixels, checks.same_field))
    how = say("twice_how") + (say("twice_edge") if any(i.edge for i in items) else "")
    title = say("twice", n=len(items) // 2)
    seen = {flag.channel for flag, *_ in twice_shots(inputs) if flag.spots and flag.channel}
    title += say("twice_compared", channels=listed(sorted(seen))) if seen else ""
    pairs = [items[i : i + 2] for i in range(0, len(items), 2)]
    figure = pictures_figure(pairs, pictures_legend(title, items, how), units=True)
    if len(items) < 2 * every:
        rest = [" = ".join(flag.images) for flag in twice_flags(inputs)[len(items) // 2 :]]
        figure += names_more(say("twice_some", shown=len(items) // 2, total=every), rest)
    return Part(compared, figure, "", details)


__all__ = ["bright_part", "focus_part", "twice_part", "unlike_part"]
