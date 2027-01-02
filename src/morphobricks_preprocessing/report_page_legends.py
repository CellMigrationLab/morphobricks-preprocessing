"""The text for a figure legend of each plot, as a paper gives it, from what the plot draws.

A title, what one mark is, what colours, lines and signs mean, then n and that no test was made. No
advice and no reading of the result: that is above the figure and under "How to read". Every
function returns one text, its title between ``**`` (:func:`.report_kit.legend_html`).
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from string import ascii_uppercase

from ._report_text import texts
from .intensity import IntensityReport
from .report_page_model import NO_REPEATS
from .report_page_repeats import HIGH, MEDIAN, measure_name, percentile_name

say = texts("figure_legend")

LISTED = 8
"""Names written in one legend at most; more are only beside the figure."""


def measured(intensity: IntensityReport | None, statistic: str) -> str:
    """Return the technical name of a measure of brightness: what of which pixels."""
    if intensity is None:
        return say("median")[0] if statistic == MEDIAN else measure_name(statistic)
    if statistic != MEDIAN:
        return say("percentile", name=percentile_name(intensity))
    return say("median")[intensity.tissue]


def sample(sizes: Mapping[tuple[str, str], int], one: str = "image") -> str:
    """Return the sentence on n: ``sizes`` counts the marks of each ``(condition, repeat)``."""
    sizes = {key: n for key, n in sizes.items() if n}
    if not sizes:
        return ""
    counts = span(list(sizes.values()))
    each = say("many", one=one, counts=counts, n=max(sizes.values()))
    if all(repeat == NO_REPEATS for _, repeat in sizes):
        return say("n_undescribed", each=each)
    repeats: dict[str, int] = {}
    for condition, _ in sizes:
        repeats[condition] = repeats.get(condition, 0) + 1
    most = max(repeats.values())
    return say("n", repeats=span(list(repeats.values())), most=most, each=each)


def span(counts: Sequence[int]) -> str:
    """Return one number, or the lowest to the highest."""
    low, high = min(counts), max(counts)
    return f"{low:,}" if low == high else f"{low:,} to {high:,}"


def points(
    title: str,
    sizes: Mapping[tuple[str, str], int],
    marks: Sequence[str] = (),
    kind: tuple[str, str] = ("image", ""),
    many: bool = False,
) -> str:
    """Return the legend of a plot with one point for each image, or each ``kind`` of thing.

    With ``many``, a summary of each repeat stands for its points
    (:func:`.report_page_plots.summary`).

    ``marks`` names what else is drawn (the table ``marks`` of the texts); ``kind`` is what a
    point is and the value it shows.
    """
    one, value = kind
    value = f" ({value})" if value else ""
    if many:
        said = say("points_many", title=title, one=one, value=value)
    else:
        said = say("points", title=title, one=one, value=value)
    said += say("apart") if any(repeat != NO_REPEATS for _, repeat in sizes) else "."
    known = say("marks")
    return said + "".join(known[mark] for mark in marks) + sample(sizes, one) + NO_TEST


def planes(images: int, drawn: int) -> str:
    """Return whose planes ``drawn`` planes are; empty when each is an image of its own."""
    return say("planes", n=images) if images < drawn else ""


def names_in_order(sizes: Mapping[tuple[str, str], int]) -> list[str]:
    """Return the repeats from left to right, when they are the same few in every condition."""
    found: dict[str, list[str]] = {}
    for condition, repeat in sizes:
        found.setdefault(condition, []).append(repeat)
    names = next(iter(found.values()), [])
    same = all(repeats == names for repeats in found.values())
    return names if same and 1 < len(names) <= LISTED else []


def order_of(sizes: Mapping[tuple[str, str], int]) -> str:
    """Return the sentence on the order of the repeats (:func:`names_in_order`); maybe empty."""
    names = names_in_order(sizes)
    return say("order", names=", ".join(names)) if names else ""


NO_TEST = say("no_test")


def bars(counts: tuple[int, int, int], cut: str, without: int, bound: bool, alone: bool) -> str:
    """Return the legend of the bars; ``counts`` are those in orange, all, and the images.

    ``without`` have no ratio; ``bound``: a ratio is only a limit; ``alone``: nobody described the
    biological repeats.
    """
    shown, total, images = counts
    said = say(
        "bars",
        group=say("bars_group")[alone],
        cut=cut,
        others=say("bars_others") if shown < total else "",
        none=say("bars_none", n=without) if without else "",
        bound=say("bars_bound") if bound else "",
        total=total,
        images=images,
    )
    return said + (say("n_none") if alone else "") + NO_TEST


def folds(values: str, limit: str, end: float, blank: bool, repeats: Mapping[str, int]) -> str:
    """Return the legend of the map of repeats; ``blank`` when a square has no ratio.

    ``end`` is the fold from which a square has the darkest blue.
    """
    said = say("folds", values=values, limit=limit, end=end) + (say("folds_blank") if blank else "")
    return said + _repeats(repeats)


def _definitions(intensity: IntensityReport) -> list[str]:
    """Return what each measure of the maps and of their plots is, in their order."""
    return say(
        "definitions",
        middle=measured(intensity, MEDIAN),
        high=measured(intensity, HIGH),
        low=intensity.summaries[0].percentile[0],
    )


def ratio_map(
    name: str,
    channel: str,
    intensity: IntensityReport,
    shown: tuple[float, int],
    repeats: Mapping[str, int],
) -> str:
    """Return the legend of the map called ``name``, of one channel's repeats or conditions.

    ``shown`` are the fold from which a square has the darkest blue, and how many rows are shown
    where only those with the largest differences are, else 0.
    """
    end, most = shown
    said = say("ratio_map", channel=channel)[name]
    bold = say("ratio_map_bold") if name == "repeat" else ""
    measures = "; ".join(_definitions(intensity))
    said += say("ratio_map_end", end=end, bold=bold, measures=measures)
    return said + (say("ratio_map_most", most=most) if most else "") + _repeats(repeats)


def strips(
    channel: str,
    intensity: IntensityReport,
    sizes: Mapping[tuple[str, str], int],
    marks: Sequence[str],
) -> str:
    """Return the legend of the images in every measure; ``marks``: ``named``, ``flagged``."""
    letters = zip(ascii_uppercase, _definitions(intensity), strict=False)
    names = names_in_order(sizes)
    said = say(
        "strips",
        channel=channel,
        letters="; ".join(f"({letter}) {what}" for letter, what in letters),
        order=say("strips_order", names=", ".join(names)) if names else "",
    )
    known = say("strips_marks")
    return said + "".join(known[mark] for mark in marks) + sample(sizes)


def squares(title: str, value: str, end: float, marks: Sequence[str], sizes: Mapping) -> str:
    """Return the legend of the map of images; ``marks`` as for :func:`points`."""
    blocks = say("blocks_repeats") if any(repeat != NO_REPEATS for _, repeat in sizes) else ""
    said = say("squares", title=title, value=value, end=end, blocks=blocks)
    known = say("marks")
    return said + "".join(known[mark] for mark in marks) + sample(sizes) + NO_TEST


def curves(channel: str, points: int, dashed: bool, repeats: Mapping[str, int]) -> str:
    """Return the legend of the curves of all pixels, one for each repeat, of ``points`` steps."""
    said = say("curves", channel=channel, one=_unit(repeats), points=points)
    return said + (say("curves_dashed") if dashed else "") + _repeats(repeats)


def medians(channel: str, value: str, repeats: Mapping[str, int]) -> str:
    """Return the legend of the pooled medians, one point for each repeat."""
    said = say("medians", channel=channel, one=_unit(repeats), value=value)
    return said + _repeats(repeats)


def _unit(repeats: Mapping[str, int]) -> str:
    return say("one_unit")[not any(repeats.values())]


def _repeats(repeats: Mapping[str, int]) -> str:
    """Return the sentence on n where one mark is a whole repeat, counted by condition."""
    if not any(repeats.values()):
        return say("n_none")
    return say("n_repeats", n=span(list(repeats.values())), most=max(repeats.values()))


def film(channel: str, name: str, points_of: int, values: tuple[str, str]) -> str:
    """Return the legend of one film's graph; ``values`` are its orange and its grey line."""
    high, middle = values
    return say("film", channel=channel, name=name, n=points_of, high=high, middle=middle) + NO_TEST


__all__ = [
    "bars",
    "curves",
    "film",
    "folds",
    "measured",
    "medians",
    "order_of",
    "planes",
    "points",
    "ratio_map",
    "sample",
    "span",
    "squares",
    "strips",
]
