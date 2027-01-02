"""The figures of "Does every object have an outline?", for each mask.

The images a check names with their outlines, beside what they are compared with; the value that
decides whether outlines are missing, with its limit; and the number of outlines of each image.
Pure.
"""

from __future__ import annotations

from collections.abc import Callable, Mapping, Sequence
from statistics import median

from ._report_text import texts
from .image_checks import image_checks
from .outline_checks import Counts
from .report_kit import note_html
from .report_page_design import condition_text, sample_text
from .report_page_gallery import Shown, pictures_figure, pictures_legend
from .report_page_image_checks import scores
from .report_page_legends import kind_of, plot_legend, points
from .report_page_model import PageInputs
from .report_page_objects import count_text
from .report_page_outline_pairs import (
    EMPTY,
    MISSING,
    NUMBER,
    OutlinePair,
    outline_pairs,
    picture_key,
)
from .report_page_outlines import Missing, outlined
from .report_page_plots import (
    Cluster,
    Figures,
    Point,
    cluster_sizes,
    drawn_note,
    figure_block,
)

say = texts("outlined")


def clusters_of(
    inputs: PageInputs, values: Mapping[str, float], point: Callable[[str, float], Point]
) -> list[Cluster]:
    """Return one cluster of points for each condition and biological repeat with a value."""
    places: dict[tuple[str, str], list[str]] = {}
    for f in inputs.manifest.files:
        if f.relative_path in values:
            places.setdefault(f.labels[:2], []).append(f.relative_path)
    return [
        Cluster(
            inputs.condition(condition),
            inputs.repeat(condition, repeat),
            tuple(point(p, values[p]) for p in paths),
        )
        for (condition, repeat), paths in sorted(
            places.items(), key=lambda item: inputs.repeat_order(*item[0])
        )
    ]


def unusual(inputs: PageInputs) -> list[tuple[str, str, str]]:
    """Return ``(image, mask, score)`` of what the checks of the outlines name."""
    checks = image_checks(inputs)
    return [
        (flag.images[0], flag.channel or "", score)
        for result in (checks.outline_number, checks.outlines_cut)
        for flag, score in zip(result.flags, scores(inputs, result), strict=True)
    ]


def _number_plot(inputs: PageInputs, figures: Figures, counts: Counts, index: int) -> str:
    """Return the number of outlines of each image, by condition and repeat."""
    if len(counts.objects) < 2:  # one image: the answer says its number
        return ""
    told = dict.fromkeys((*counts.few, *counts.empty), say("few"))
    number = image_checks(inputs).outline_number.flags  # the figure shows no share that is cut
    odd = {flag.images[0] for flag in number if flag.channel == counts.name}
    told |= {path: score for path, _, score in unusual(inputs) if path in odd}

    def point(path: str, value: float) -> Point:
        return Point(float(value), figures.name(path), told.get(path, ""), path in odd)

    clusters, title = clusters_of(inputs, counts.objects, point), say("strip", name=counts.name)
    drawn, total, left_out = figures.add(f"outlines-{index}", title, clusters)
    how = say("strip_how") + (say("strip_few") if odd else "")
    value = (kind_of(inputs), say("strip_value", name=counts.name))
    marks = ["few"] if odd else []
    legend = points(title, cluster_sizes(clusters), marks, value, drawn < total)
    how += drawn_note(drawn, total, left_out, "images")
    return figure_block(f"outlines-{index}", plot_legend(how, legend))


def _ratio_plot(inputs: PageInputs, figures: Figures, found: Missing, index: int) -> str:
    """Return the value that decides whether outlines are missing, with its limit."""

    def point(path: str, value: float) -> Point:
        return Point(value, figures.name(path))

    clusters = clusters_of(inputs, found.each, point)
    middles = {inputs.condition(c): ratio for c, ratio in found.ratios.items()}
    limit = None
    if found.covers and middles:
        limit = found.named_from, say("ratio_limit_line", value=found.named_from)
    key = f"covered-{index}"
    ylabel = say("ratio", mask=found.mask, channel=found.channel)
    lines: dict = {"limit": limit, "middles": middles}
    drawn, total, left_out = figures.add(key, ylabel, clusters, **lines)
    how = say("ratio_how") + drawn_note(drawn, total, left_out, "images")
    how += say("ratio_limit", value=found.named_from) if limit else say("ratio_no_limit")
    value = kind_of(inputs), say("ratio_value", channel=found.channel)
    marks = ["limit"] * bool(limit) + ["middles"] * bool(middles)
    title = say("ratio_title", mask=found.mask, channel=found.channel)
    legend = points(title, cluster_sizes(clusters), marks, value, drawn < total)
    return figure_block(key, plot_legend(how, legend))


def _said(pair: OutlinePair, path: str, counts: Counts, found: Missing | None) -> str:
    """Return what stands under a picture: the value the check looks at."""
    if pair.why == MISSING and found is not None:
        return say("picture_ratio", ratio=found.each[path])
    n = counts.objects[path]
    return say("picture_number", n=n, count=count_text(n))


def _pictures(inputs: PageInputs, counts: Counts, found: Missing | None) -> str:
    """Return the image a check names beside the one it is compared with; empty without one."""
    pair = outline_pairs(inputs).get(counts.name)
    if pair is None:
        return ""
    names = {EMPTY: say("empty"), NUMBER: say("number")}
    labels, items = {f.relative_path: f.labels for f in inputs.manifest.files}, []
    for path, beside in ((pair.named, False), (pair.beside, True)):
        picture = inputs.pictures.get(picture_key(counts.name, beside))
        if path is None or picture is None:
            continue
        place = condition_text(inputs, labels[path][0])
        title = place if pair.why == MISSING else (say("beside") if beside else names[pair.why])
        note = f"{counts.name} {say('on')} {picture.shot.channels[0]}"
        if len(picture.shot.channels) > 1:
            note = counts.name
        where = "" if pair.why == MISSING else sample_text(inputs, path)
        note = " · ".join(t for t in (where, note, _said(pair, path, counts, found)) if t)
        items.append(Shown(picture, title, note, not beside, said=where or place))
    title = say("pictures_title", mask=counts.name)
    how = say("pictures_how")[pair.why == MISSING]
    if any(i.picture is not None and i.picture.shot.centre for i in items):
        how += say("pictures_middle")
    return pictures_figure(items, pictures_legend(title, items, how), "two")


def panels(inputs: PageInputs, figures: Figures, counts: Sequence[Counts]) -> list[tuple[str, str]]:
    """Return ``(mask, its figures)``: the pictures, the value with its limit, the numbers."""
    compared = {m.mask: m for m in outlined(inputs, [c.name for c in counts])}
    found = []
    for i, c in enumerate(counts):
        mine = compared.get(c.name)
        body = _pictures(inputs, c, mine)
        if mine is not None and len(mine.each) > 1:
            body += _ratio_plot(inputs, figures, mine, i)
        elif len(c.objects) > 1:
            body += note_html(say("no_ratio"))
        found.append((c.name, body + _number_plot(inputs, figures, c, i)))
    return [(name, body) for name, body in found if body]


def spread(values: Sequence[float]) -> str:
    """Return ``middle (lowest to highest)`` of counts; one value alone when all are equal."""
    if not values:
        return say("no_mask")
    low, high = min(values), max(values)
    text = count_text(median(values))
    return text if low == high else f"{text} ({count_text(low)} to {count_text(high)})"


__all__ = ["clusters_of", "panels", "spread", "unusual"]
