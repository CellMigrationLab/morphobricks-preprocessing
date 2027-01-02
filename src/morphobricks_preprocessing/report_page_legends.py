"""The text for a figure legend of each plot, in the style of a paper, from what the plot draws.

A title, what one mark is, what colours, lines and signs mean, and the numbers in brackets. No
advice and no reading of the result: that is above the figure and under "How to read this", where
:func:`plot_legend` also says that no test was made. Every other function returns one text, its
title between ``**``. The pieces that all legends share, those of the pictures too, are here:
:func:`sample`, :func:`scale`, :func:`mixed`, :func:`selected` and :func:`kind_of`.
"""

from __future__ import annotations

from collections import Counter
from collections.abc import Mapping, Sequence
from string import ascii_uppercase

from ._report_text import texts
from .image_type import RGB
from .inspection_display import MIX
from .intensity import IntensityReport
from .report_kit import legend_html
from .report_page_model import NO_REPEATS, PageInputs
from .report_page_repeats import HIGH, MEDIAN, measure_name, percentile_name

say = texts("figure_legend")

TO_FILL_IN = say("to_fill_in")
"""Of an example image: what the program cannot know, in square brackets."""
LISTED = 8
"""Names written in one legend at most; more are only beside the figure."""


def measured(intensity: IntensityReport | None, statistic: str) -> str:
    """Return the technical name of a measure of brightness: what of which pixels."""
    if intensity is None:
        return say("median")[0] if statistic == MEDIAN else measure_name(statistic)
    if statistic != MEDIAN:
        return say("percentile", name=percentile_name(intensity))
    return say("median")[intensity.tissue]


def plot_legend(how: str, figure: str, assumes: str = "") -> str:
    """Return the panel "Legend" of a plot: ``how`` to read it, and that no test was made."""
    return legend_html(f"{how} {say('no_test')}".strip(), figure, assumes)


def kind_of(inputs: PageInputs) -> str:
    """Return what one image is called in a legend, as a key of the texts ``units``.

    A field of view is a plain image; films and Z-stacks keep their name, and colour images and
    stained tissue, which can be whole slides, are images.
    """
    files, intensity = inputs.manifest.files, inputs.findings.intensity
    if all(f.t_count > 1 for f in files):
        return "film"
    if all(f.z_count > 1 and f.t_count == 1 for f in files):
        return "stack"
    tissue = intensity is not None and bool(intensity.tissue)
    plain = all(f.z_count == f.t_count == 1 for f in files)
    return "field" if plain and not tissue and inputs.manifest.image_type != RGB else "image"


def series(names: Sequence[str]) -> str:
    """Return names as a sentence has them: ``DNA, ER and RNA``."""
    *first, last = names
    return say("series", first=", ".join(first), last=last) if first else last


def units(kind: str) -> tuple[str, str]:
    """Return the word for one and for several of ``kind``."""
    return say("units")[kind]


def counted(counts: Sequence[int], kind: str) -> str:
    """Return a number of ``kind``, or the lowest to the highest: ``25-36 fields of view``."""
    return f"{span(counts, '-')} {units(kind)[max(counts) != 1]}"


def _repeats_of(counts: Sequence[int]) -> str:
    """Return how many biological repeats, a small number in words."""
    words, low, high = say("words"), min(counts), max(counts)
    number = words[low] if low == high < len(words) else span(counts, "-")
    return say("biological", number=number, n=high)


def _by_condition(sizes: Mapping[tuple[str, str], int]) -> list[int]:
    return list(Counter(condition for condition, _ in sizes).values())


def sample(sizes: Mapping[tuple[str, str], int], kind: str = "image") -> str:
    """Return the numbers in brackets: ``sizes`` counts the marks of each (condition, repeat)."""
    sizes = {key: n for key, n in sizes.items() if n}
    if not sizes:
        return ""
    each = counted(list(sizes.values()), kind)
    if all(repeat == NO_REPEATS for _, repeat in sizes):
        return say("n_undescribed", each=each)
    return say("n", each=each, repeats=_repeats_of(_by_condition(sizes)))


def selected(sizes: Mapping[tuple[str, str], int], kind: str) -> str:
    """Return from how many images of one condition, in which repeats, an example was chosen."""
    told = say("selected", each=counted([sum(sizes.values())], kind))
    named = {key: n for key, n in sizes.items() if key[1] != NO_REPEATS}
    repeats = f", {_repeats_of(_by_condition(named))}" if named else ""
    return f"{told[kind if kind in told else 'image']}{repeats}."


def scale(bars: Sequence[str], some: bool = False) -> str:
    """Return the sentence on the scale bars; ``some`` pictures have none."""
    if not bars:
        return say("no_scale")
    return say("scale", n=len(bars), bars=", ".join(bars)) + (say("scale_some") if some else "")


def mixed(channels: Sequence[str]) -> str:
    """Return the channels of a merged image, each with its colour, in brackets."""
    return f"({'; '.join(f'{c}, {colour}' for c, colour in zip(channels, MIX, strict=False))})"


def span(counts: Sequence[int], to: str = " to ") -> str:
    """Return one number, or the lowest to the highest."""
    low, high = min(counts), max(counts)
    return f"{low:,}" if low == high else f"{low:,}{to}{high:,}"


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
    point is (a key of ``units``) and the value it shows.
    """
    unit, value = kind
    one, ones = units(unit)
    value, apart = f" ({value})" if value else "", ""
    if any(repeat != NO_REPEATS for _, repeat in sizes):
        apart = say("apart", order=order_of(sizes))
    told = say(
        "points", title=title, one=one, ones=ones, value=value, apart=apart, n=sample(sizes, unit)
    )
    known = say("marks", ones=ones)
    return told[many] + "".join(known[mark] for mark in marks)


def planes(images: int, drawn: int) -> str:
    """Return whose planes ``drawn`` planes are; empty when each is an image of its own."""
    return say("planes", n=images) if images < drawn else ""


def order_of(sizes: Mapping[tuple[str, str], int]) -> str:
    """Return the repeats from left to right, when they are the same few in every condition."""
    found: dict[str, list[str]] = {}
    for condition, repeat in sizes:
        found.setdefault(condition, []).append(repeat)
    names = next(iter(found.values()), [])
    same = all(repeats == names for repeats in found.values())
    return say("order", names=", ".join(names)) if same and 1 < len(names) <= LISTED else ""


def folds(values: str, limit: str, end: float, blank: bool, repeats: Mapping[str, int]) -> str:
    """Return the legend of the map of repeats; ``blank`` when a square has no ratio.

    ``end`` is the fold from which a square has the darkest blue.
    """
    said = say("folds", values=values, limit=limit, end=end, n=_repeats(repeats))
    return said + (say("folds_blank") if blank else "")


def _definitions(intensity: IntensityReport) -> list[str]:
    """Return what each measure of the maps and of their plots is, in their order."""
    return say(
        "definitions",
        middle=measured(intensity, MEDIAN),
        high=measured(intensity, HIGH),
        low=intensity.summaries[0].percentile[0],
    )


def ratio_map(
    kind: tuple[str, str, str],
    channel: str,
    intensity: IntensityReport,
    shown: tuple[float, int],
    repeats: Mapping[str, int],
) -> str:
    """Return the legend of the map of one channel's repeats or conditions.

    ``kind`` is the name of its texts and the two conditions of a pair, or nothing and the controls.
    ``shown`` are the fold from which a square has the darkest blue, and how many rows are shown
    where only those with the largest differences are, else 0.
    """
    (name, one, other), (end, most) = kind, shown
    bold = say("ratio_map_bold") if name == "repeat" else ""
    measures, numbers = "; ".join(_definitions(intensity)), _repeats(repeats)
    said = say("ratio_map", channel=channel, one=one, other=other)[name]
    said += say("ratio_map_end", end=end, bold=bold, measures=measures, n=numbers)
    return said + (say("ratio_map_most", most=most) if most else "")


def strips(
    channel: str,
    intensity: IntensityReport,
    sizes: Mapping[tuple[str, str], int],
    marks: Sequence[str],
    kind: str,
) -> str:
    """Return the legend of the images in every measure, a panel each.

    ``marks``: ``named``, ``flagged``; ``kind`` as for :func:`points`.
    """
    (one, ones), letters = units(kind), zip(ascii_uppercase, _definitions(intensity), strict=False)
    said = say(
        "strips",
        channel=channel,
        one=one,
        n=sample(sizes, kind),
        letters="; ".join(f"({letter}) {what}" for letter, what in letters),
        order=order_of(sizes),
    )
    known = say("strips_marks", ones=ones[0].upper() + ones[1:])
    return said + "".join(known[mark] for mark in marks)


def squares(
    title: str, value: str, end: float, marks: Sequence[str], sizes: Mapping, kind: str
) -> str:
    """Return the legend of the map of images; ``marks`` and ``kind`` as for :func:`points`."""
    one, ones = units(kind)
    blocks = say("blocks_repeats") if any(repeat != NO_REPEATS for _, repeat in sizes) else ""
    numbers, known = sample(sizes, kind), say("marks", ones=ones)
    said = say(
        "squares", title=title, value=value, end=end, blocks=blocks, one=one, ones=ones, n=numbers
    )
    return said + "".join(known[mark] for mark in marks)


def curves(channel: str, points: int, dashed: bool, repeats: Mapping[str, int]) -> str:
    """Return the legend of the curves of all pixels, one for each repeat, of ``points`` steps."""
    numbers = _repeats(repeats)
    said = say("curves", channel=channel, one=_unit(repeats), points=points, n=numbers)
    return said + (say("curves_dashed") if dashed else "")


def medians(channel: str, value: str, repeats: Mapping[str, int], order: str) -> str:
    """Return the legend of the pooled medians, one point for each repeat; ``order`` of them."""
    numbers = _repeats(repeats)
    said = say("medians", channel=channel, one=_unit(repeats), value=value, n=numbers)
    return said + (say("apart", order=order) if any(repeats.values()) else "")


def _unit(repeats: Mapping[str, int]) -> str:
    return say("one_unit")[not any(repeats.values())]


def _repeats(repeats: Mapping[str, int]) -> str:
    """Return the numbers in brackets where one mark is a whole repeat, counted by condition."""
    if not any(repeats.values()):
        return say("n_none")
    return say("n_repeats", repeats=_repeats_of(list(repeats.values())))


def film(channel: str, name: str, points_of: int, values: tuple[str, str]) -> str:
    """Return the legend of one film's graph; ``values`` are its orange and its grey line."""
    high, middle = values
    return say("film", channel=channel, name=name, n=points_of, high=high, middle=middle)


__all__ = [
    "counted",
    "curves",
    "film",
    "folds",
    "kind_of",
    "measured",
    "medians",
    "mixed",
    "order_of",
    "planes",
    "plot_legend",
    "points",
    "ratio_map",
    "sample",
    "scale",
    "selected",
    "series",
    "span",
    "squares",
    "strips",
    "units",
]
