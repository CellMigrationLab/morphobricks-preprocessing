"""A map of numbers: one row and one column for each name, each square with its value and a shade.

Used by the sections on uneven light and on images unlike the others. The caller gives the shade
(a class of the page's style: ``q0`` to ``q5`` from pale to strong, ``d0`` to ``d6`` from blue over
grey to red), so that a number is never told by its colour alone. Pure.
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from typing import NamedTuple

from .report_page_marks import svg_html, text_mark, tip_attribute

ROW, LEAST = 30, 54
"""The height of a row, and the least width of a column."""


class Square(NamedTuple):
    """One value as it is written, its shade, what it is when pointed at; ``strong`` frames it."""

    text: str
    shade: str
    tip: str = ""
    strong: bool = False


def _width(text: str) -> float:
    """Return about how wide ``text`` is drawn: figures and capitals are wider than the rest."""
    return sum(7.8 if c.isdigit() or c.isupper() else 6.4 for c in text)


def number_map(
    rows: Sequence[str],
    columns: Sequence[str],
    squares: Mapping[tuple[int, int], Square],
    label: str,
) -> str:
    """Return the map; a dash where ``squares``, by row and column, has nothing."""
    heads = [column.split(" ") for column in columns]
    wide = [max(LEAST, 9 + max(map(_width, words))) for words in heads]
    left, top = 8 + max(map(_width, rows)), 10 + 14 * max(map(len, heads))
    starts = [left + sum(wide[:i]) for i in range(len(wide))]
    body = [
        text_mark(x + width / 2, top - 8 - 14 * (len(words) - 1 - line), word)
        for x, width, words in zip(starts, wide, heads, strict=True)
        for line, word in enumerate(words)
    ]
    for r, name in enumerate(rows):
        y = top + ROW * r
        body.append(text_mark(left - 8, y + 19, name, "end"))
        for c, (x, width) in enumerate(zip(starts, wide, strict=True)):
            square = squares.get((r, c))
            box = f'x="{x + 1:.1f}" y="{y}" width="{width - 2:.1f}" height="{ROW - 2}" rx="4"'
            if square is None:
                body += [f'<rect class="blank" {box}/>', text_mark(x + width / 2, y + 19, "–")]
                continue
            framed, tip = " named" * square.strong, tip_attribute(square.tip)
            body.append(f'<rect class="{square.shade}{framed}" {box}{tip}/>')
            kind = f"on-{square.shade}{' strong' * square.strong}"
            body.append(text_mark(x + width / 2, y + 19, square.text, kind=kind))
    return svg_html(left + sum(wide) + 4, top + 4 + ROW * len(rows), body, label)


__all__ = ["Square", "number_map"]
