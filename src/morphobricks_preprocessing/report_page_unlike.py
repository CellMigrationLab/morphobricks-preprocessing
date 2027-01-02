"""The most unusual images against the measures they were compared by, for the report page.

:func:`unlike_map` has one row for each image above the limit, and for a few under it, called so;
one column for each of the ten measures (:data:`.image_unlike.MEASURES`). A square says by how many
spreads the image is above or below the other images of its repeat. Pure.
"""

from __future__ import annotations

from collections.abc import Mapping
from pathlib import PurePosixPath

from ._report_text import texts
from .image_unlike import MEASURES, Unlike
from .report_kit import esc, note_html
from .report_page_design import short_names
from .report_page_legends import kind_of, plot_legend, units
from .report_page_marks import csv_text, figure_html
from .report_page_model import PageInputs
from .report_page_number_map import Square, number_map

say = texts("unlike")
shared = texts("repeat_map")
SHARED = {
    "tile_mean_cv": "evenness",
    "foreground_fraction": "amount",
    "correlation_4": "texture",
    "median": "brightness",
    "p_high": "brightest",
}
"""The measures that the maps of repeats and conditions have too, with their name there."""

NAMED, NEXT = 20, 5
"""Images above the limit, and under it, in the map at most; its CSV file has every image."""
STEPS = (1.5, 3.0, 6.0)
"""The spreads from which a square is a shade stronger."""


def _square(spread: float, name: str) -> Square:
    """Return the square of one measure: its signed number of spreads."""
    shade = sum(abs(spread) >= step for step in STEPS)
    text = f"{spread:+.1f}" if abs(spread) < 100 else f"{spread:+,.0f}"
    text = "0.0" if text == "-0.0" else text
    tip = name.replace("|", "/")
    return Square(text.replace("-", "−"), f"d{3 + shade if spread > 0 else 3 - shade}", tip)


def _columns() -> list[str]:
    """Return the names of the measures on the page, each from its one place."""
    own, others = say("measures"), shared("columns")
    return [others[SHARED[m]] if m in SHARED else own[m] for m in MEASURES]


def _map(inputs: PageInputs, found: Mapping[str, Unlike], title: str) -> str:
    """Return the rows of ``found`` under ``title``; empty without any."""
    if not found:
        return ""
    names = [PurePosixPath(name).stem for name in short_names(inputs, found)]
    columns, squares = _columns(), {}
    for r, (path, own) in enumerate(found.items()):
        for c, spread in enumerate(own.spreads):
            if spread is not None:
                tip = say("tip", image=path, channel=own.channel, measure=columns[c])
                squares[r, c] = _square(spread, tip)
    rows = [
        say(
            "row",
            name=PurePosixPath(name).stem.removesuffix(".ome"),
            channel=own.channel,
            value=own.value,
        )
        for name, own in zip(names, found.values(), strict=True)
    ]
    return f"<h4>{esc(title)}</h4>{number_map(rows, columns, squares, title)}"


def unlike_map(inputs: PageInputs, judged: Mapping[str, Unlike]) -> str:
    """Return the map of the most unusual images of ``judged``, which has the most unusual first."""
    if not judged:
        return ""
    above = {p: v for p, v in judged.items() if v.named}
    under = {p: v for p, v in judged.items() if not v.named}
    plot = _map(inputs, dict([*above.items()][:NAMED]), say("above"))
    plot += _map(inputs, dict([*under.items()][:NEXT]), say("under"))
    labels = {
        s.source_relative_path: inputs.place((s.condition, s.biological_repeat, ""))[:2]
        for s in inputs.findings.intensity.summaries
    }
    rows = [
        (path, *labels[path], v.channel, v.value, "yes" if v.named else "no", *v.spreads)
        for path, v in judged.items()
    ]
    key = "".join(f'<i class="swatch d{i}"></i>' for i in range(7))
    head = f'<p class="plot-key"><span>{say("below")} {key} {say("higher")}</span></p>'
    notes = [say("more", shown=NAMED, total=len(above))] if len(above) > NAMED else []
    (one, ones), (low, middle, high) = units(kind_of(inputs)), STEPS
    legend = plot_legend(
        say("how", percentile=inputs.findings.intensity.high_percentile),
        say("figure", one=one, ones=ones, low=low, middle=middle, high=high),
    )
    data = csv_text([(*say("csv"), *MEASURES), *rows])
    return figure_html(head + plot + "".join(map(note_html, notes)), legend, data=data)


__all__ = ["unlike_map"]
