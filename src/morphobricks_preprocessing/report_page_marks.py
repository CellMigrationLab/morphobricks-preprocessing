"""What the drawn plots of the report share: marks, a scale, a key, the figure and its values."""

from __future__ import annotations

import csv
import io
import math
from collections.abc import Iterable, Sequence

from .report_kit import esc


def number(value: float) -> str:
    """Return a recorded intensity for a label: whole above 100, else 3 digits."""
    return f"{value:,.0f}" if 100 <= abs(value) < 1e9 else f"{value:.3g}"


def tip_attribute(*lines: str) -> str:
    """Return a mark's hover text, one line per part."""
    return f' data-tip="{esc("|".join(line.replace("|", "/") for line in lines if line))}"'


def svg_html(width: float, height: float, body: Sequence[str], label: str, axis: str = "") -> str:
    """Return the plot; ``axis`` is what its vertical axis shows, written above it."""
    marks = "".join(body)
    if axis:
        height, width = height + 18, max(width, 6.2 * len(axis))
        marks = (
            f'{text_mark(0, 12, axis, "start", "soft")}<g transform="translate(0 18)">{marks}</g>'
        )
    return (
        f'<div class="plot"><svg viewBox="0 0 {width:.0f} {height:.0f}" width="{width:.0f}" '
        f'role="img" aria-label="{esc(label)}">{marks}</svg></div>'
    )


def rule(left: float, right: float, y: float, text: str) -> str:
    """Return a line across a plot with its value at the left."""
    line = f'<line class="rule" x1="{left:.0f}" x2="{right:.0f}" y1="{y:.1f}" y2="{y:.1f}"/>'
    return line + text_mark(left - 6, y + 4, text, "end", "soft")


def key_html(hot: str, calm: str, lead: str = "") -> str:
    """Return the line over a plot that names its orange and grey marks, after ``lead`` (markup)."""
    dots = "".join(
        f'<span><i class="dot {kind}"></i>{esc(text)}</span>'
        for kind, text in (("hot", hot), ("calm", calm))
    )
    return f'<p class="plot-key">{lead}{dots}</p>'


def figure_html(plot: str, legend: str, table: str = "", data: str = "") -> str:
    """Return a plot with its key, its legend and the place of its links to save it.

    ``table`` is the id of the table with its values, ``data`` the values themselves (CSV), for the
    link "Data (CSV)".
    """
    held = f' data-table="{esc(table)}"' if table else f' data-csv="{esc(data)}"' if data else ""
    return f'<div class="figure-block"{held}>{plot}{legend}<p class="tools"></p></div>'


def saved_html(name: str, data: str) -> str:
    """Return the line called ``name`` with a link to save values (CSV) that the page only holds."""
    return f'<p class="tools saved" data-csv="{esc(data)}">{esc(name)}: </p>'


def text_width(text: str) -> float:
    """Return about how wide ``text`` is drawn, rather too much than too little."""
    return sum(
        12.5 if c in "MWmw" else 10.0 if c.isupper() else 8.3 if c.isdigit() else 7.2 for c in text
    )


def text_mark(x: float, y: float, text: str, anchor: str = "middle", kind: str = "") -> str:
    """Return a text at a place of the plot."""
    style = f' class="{kind}"' if kind else ""
    return f'<text{style} x="{x:.1f}" y="{y:.1f}" text-anchor="{anchor}">{esc(text)}</text>'


def file_name(path: str) -> str:
    """Return an image's file name."""
    return path.rsplit("/", 1)[-1]


def ticks(top: float) -> list[float]:
    """Return round values from 0 to ``top``, about four apart."""
    if top <= 0:
        return [0.0]
    rough = top / 4
    unit = 10.0 ** math.floor(math.log10(rough))
    step = min((1, 2, 5, 10), key=lambda m: abs(rough - m * unit)) * unit
    return [step * i for i in range(int(top / step) + 1)]


def shortened(names: Sequence[str]) -> dict[str, str]:
    """Return names cut to 14 characters, when they stay different; else whole."""
    cut = {n: n if len(n) <= 14 else f"{n[:6]}…{n[-7:]}" for n in names}
    return cut if len(set(cut.values())) == len(cut) else {n: n for n in names}


def csv_text(rows: Iterable[Sequence[object]]) -> str:
    """Return the values of a plot as CSV; a missing or infinite number is an empty cell."""
    held = io.StringIO()
    writer = csv.writer(held, lineterminator="\n")
    for row in rows:
        writer.writerow([_cell(value) for value in row])
    return held.getvalue().rstrip("\n")


def _cell(value: object) -> object:
    if isinstance(value, float):
        return f"{value:.6g}" if math.isfinite(value) else ""
    return "" if value is None else value


__all__ = [
    "csv_text",
    "figure_html",
    "file_name",
    "key_html",
    "number",
    "rule",
    "saved_html",
    "shortened",
    "svg_html",
    "text_mark",
    "text_width",
    "ticks",
    "tip_attribute",
]
