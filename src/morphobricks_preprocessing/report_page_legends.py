"""The text for a figure legend of each plot, as a paper gives it, from what the plot draws.

A title, what one mark is, what colours, lines and signs mean, then n and that no test was made. No
advice and no reading of the result: that is above the figure and under "How to read". Every
function returns one text, its title between ``**`` (:func:`.report_kit.legend_html`).
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence

from ._report_text import texts
from .intensity import IntensityReport
from .report_page_model import NO_REPEATS
from .report_page_repeats import MEDIAN, measure_name, percentile_name

say = texts("figure_legend")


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
    counts = _span(list(sizes.values()))
    each = say("many", one=one, counts=counts, n=max(sizes.values()))
    if all(repeat == NO_REPEATS for _, repeat in sizes):
        return say("n_undescribed", each=each)
    repeats: dict[str, int] = {}
    for condition, _ in sizes:
        repeats[condition] = repeats.get(condition, 0) + 1
    most = max(repeats.values())
    return say("n", repeats=_span(list(repeats.values())), most=most, each=each)


def _span(counts: Sequence[int]) -> str:
    """Return one number, or the lowest to the highest."""
    low, high = min(counts), max(counts)
    return f"{low:,}" if low == high else f"{low:,} to {high:,}"


def points(
    title: str,
    sizes: Mapping[tuple[str, str], int],
    marks: Sequence[str] = (),
    kind: tuple[str, str] = ("image", ""),
) -> str:
    """Return the legend of a plot with one point for each image, or each ``kind`` of thing.

    ``marks`` names what else is drawn (the table ``marks`` of the texts); ``kind`` is what a
    point is and the value it shows.
    """
    one, value = kind
    said = say("points", title=title, one=one, value=f" ({value})" if value else "")
    said += say("apart") if any(repeat != NO_REPEATS for _, repeat in sizes) else "."
    known = say("marks")
    return said + "".join(known[mark] for mark in marks) + sample(sizes, one) + NO_TEST


def strip(channel: str, value: str, repeat: str, means: int, sizes: Mapping) -> str:
    """Return the legend of the images of each repeat, ``repeat`` in orange.

    ``means`` is how many repeats have a line at their mean.
    """
    said = say("strip", channel=channel, value=value, repeat=repeat)
    if means:
        said += say("means")[means < len(sizes)]
    return said + sample(sizes) + NO_TEST


NO_TEST = say("no_test")


def bars(shown: int, total: int, images: int, cut: str) -> str:
    """Return the legend of the bars: ``shown`` in orange, ``total`` of ``images`` stand out."""
    others = say("bars_others") if shown < total else ""
    return say("bars", cut=cut, others=others, total=total, images=images) + NO_TEST


def folds(values: str, limit: str, blank: bool, repeats: Mapping[str, int]) -> str:
    """Return the legend of the map of repeats; ``blank`` when a square has no ratio."""
    said = say("folds", values=values, limit=limit) + (say("folds_blank") if blank else "")
    return said + _repeats(repeats) + NO_TEST


def squares(title: str, value: str, end: float, marks: Sequence[str], sizes: Mapping) -> str:
    """Return the legend of the map of images; ``marks`` as for :func:`points`."""
    said, known = say("squares", title=title, value=value, end=end), say("marks")
    return said + "".join(known[mark] for mark in marks) + sample(sizes) + NO_TEST


def curves(channel: str, dashed: bool, repeats: Mapping[str, int]) -> str:
    """Return the legend of the curves of all pixels, one for each repeat."""
    said = say("curves", channel=channel, one=_unit(repeats))
    return said + (say("curves_dashed") if dashed else "") + _repeats(repeats) + NO_TEST


def medians(channel: str, value: str, repeats: Mapping[str, int]) -> str:
    """Return the legend of the pooled medians, one point for each repeat."""
    said = say("medians", channel=channel, one=_unit(repeats), value=value)
    return said + _repeats(repeats) + NO_TEST


def _unit(repeats: Mapping[str, int]) -> str:
    return say("one_unit")[not any(repeats.values())]


def _repeats(repeats: Mapping[str, int]) -> str:
    """Return the sentence on n where one mark is a whole repeat, counted by condition."""
    if not any(repeats.values()):
        return say("n_none")
    return say("n_repeats", n=_span(list(repeats.values())), most=max(repeats.values()))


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
    "points",
    "sample",
    "squares",
    "strip",
]
