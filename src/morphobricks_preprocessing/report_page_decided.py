"""The value that decides in a check: every image, with the limit as a line.

One dot is one image, in the column of its condition and biological repeat, for every check alike:
:func:`decided_plot`. The values are the check's own; nothing is computed here. What was not judged
has no dot, and is counted below the plot. Pure.
"""

from __future__ import annotations

from collections import defaultdict
from collections.abc import Mapping
from dataclasses import dataclass

from ._report_text import texts
from .report_kit import note_html
from .report_page_design import several_channels
from .report_page_legends import kind_of, plot_legend, points
from .report_page_model import PageInputs
from .report_page_plots import Cluster, Figures, Point, cluster_sizes, drawn_note, figure_block

say = texts("decided")

LABELLED = 12
"""Named images with their channel written beside the dot, the furthest from the limit first."""


@dataclass(frozen=True)
class Decided:
    """The value a check judges an image by, the channel it is of, and whether it is named.

    ``said`` is what the dot says more when it is pointed at.
    """

    value: float
    channel: str | None = None
    named: bool = False
    said: str = ""


def decided_plot(
    inputs: PageInputs,
    figures: Figures,
    key: str,
    values: Mapping[str, Decided],
    limit: float | None = None,
    log: bool = False,
    words: Mapping[str, str] | None = None,
    middles: Mapping[str, float] | None = None,
) -> str:
    """Return the plot of ``values``, by image, and its legend; empty without a value.

    ``key`` is its table of ``checks`` in ``report_text/decided.toml``, unless ``words`` gives
    those texts. ``limit`` is on the scale of the values. ``middles`` are the medians by condition,
    a line each, for a check that judges the conditions.
    """
    if not values:
        return ""
    words = words or say("checks", limit=limit)[key]
    named = sorted(
        (p for p, v in values.items() if v.named),
        key=lambda p: (-abs(values[p].value - (limit or 0)), p),
    )
    labelled = (
        {p for p in named[:LABELLED] if values[p].channel} if several_channels(inputs) else ()
    )
    groups: dict[tuple[str, str], list[Point]] = defaultdict(list)
    for f in inputs.manifest.files:
        if (own := values.get(f.relative_path)) is not None:
            channel = own.channel or ""
            label = channel if f.relative_path in labelled else ""
            name = figures.name(f.relative_path)
            groups[f.labels[:2]].append(
                Point(own.value, name, own.said or channel, own.named, label)
            )
    clusters = [
        Cluster(inputs.condition(c), inputs.repeat(c, r), tuple(groups[c, r]))
        for c, r in sorted(groups, key=lambda place: inputs.repeat_order(*place))
    ]
    figure_id, kind = f"decided-{key}", kind_of(inputs)
    line = None if limit is None else (limit, words["line"])
    drawn, total, left_out = figures.add(figure_id, words["axis"], clusters, log, line, middles)
    if any(v.said for v in values.values()):
        figures.specs[-1]["noted"] = "note"  # the column of the saved values; else the channel
    sizes = cluster_sizes(clusters, log)
    seen = {"named": named, "middles": middles, "log": log}
    marks = [mark for mark, some in seen.items() if some]
    figure = points(words["title"], sizes, marks, (kind, words["value"]), drawn < total)
    figure += say("limit", limit=words["line"]) if line else ""
    figure += say("labels") if labelled else ""
    how = f"{words['how']}{say('log') if log else ''}{drawn_note(drawn, total, left_out, 'images')}"
    images = len(inputs.manifest.files)
    notes = [say("no_value", n=images - len(values), total=images)] * (len(values) < images)
    if zeros := len(values) - total:
        notes.append(say("zeros", n=zeros))
    return figure_block(figure_id, plot_legend(how, figure)) + "".join(map(note_html, notes))


__all__ = ["Decided", "decided_plot"]
