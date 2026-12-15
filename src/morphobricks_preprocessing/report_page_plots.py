"""The HTML report's figure specifications (design ``html-report.md`` sections 2, 8, 10).

Python decides everything a figure shows: which values, where each point sits, which points are
named by a warning, which are left out past the budget; the page's script
(:data:`.report_kit_script.PLOTLY_SCRIPT`) only draws them with plotly.js. No statistic is
computed: a strip figure draws recorded values, one point each, grouped by condition and
biological repeat, as MorphoCoverage's feature figures group their observations.

- **Colours:** MorphoCoverage's condition palette (``_palette.COLOURS``, ``8019a9c``): up to 12
  conditions each its own colour, in their sorted order; past 12, the others grey.
- **Budget:** at most :data:`MAX_POINTS` points per figure (MorphoCoverage's), and the page's
  figures share :data:`PAGE_POINTS`; neither is ever exceeded. Past the budget the points named
  by a warning are kept first (in cluster order, while they fit), then the other points share
  what is left in proportion to each cluster's size (largest remainders, so a small cluster may
  draw none), chosen evenly along the cluster; the figure says how many it draws and how many
  flagged points it had to leave out.
- **Determinism:** no randomness; a point's horizontal place in its cluster is set by its rank;
  values are written with 6 significant digits.
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass, field

import numpy as np

from .report_kit import esc

COLOURS = (
    "#2a78d6",
    "#eb6834",
    "#1baf7a",
    "#eda100",
    "#e87ba4",
    "#008300",
    "#4a3aa7",
    "#e34948",
    "#00a3b4",
    "#8c564b",
    "#b0469c",
    "#6b7f00",
)
"""MorphoCoverage's condition colours (``src/morphocoverage/_palette.py`` at ``8019a9c``)."""
GREY = "#bdbcb6"
MAX_POINTS = 4000
"""Points drawn in one figure at most (MorphoCoverage's ``_html_plotly.MAX_POINTS``)."""
PAGE_POINTS = 60000
"""Points drawn in all the page's figures together at most."""
SPREAD = 0.6
"""The width a cluster's points spread over, in units of the distance between clusters."""
CONDITION_GAP = 0.6
"""Extra room between the clusters of two conditions."""


@dataclass(frozen=True)
class Point:
    """One recorded value: ``name`` indexes the page's list of image paths."""

    value: float
    name: int
    note: str = ""
    flagged: bool = False
    in_blocks: bool = False
    """True for a plane read in blocks: drawn as a square, never only named in hover text."""


@dataclass(frozen=True)
class Cluster:
    """The points of one condition and biological repeat; ``marked`` flags the repeat itself."""

    condition: str
    repeat: str
    points: tuple[Point, ...] = field(default=())
    marked: bool = False


def condition_colours(conditions: Sequence[str]) -> dict[str, str]:
    """Return a colour per condition: its own up to 12, grey past (MorphoCoverage's rule)."""
    return {c: COLOURS[i] if i < len(COLOURS) else GREY for i, c in enumerate(conditions)}


def _number(value: float) -> float:
    """Return ``value`` with 6 significant digits (the same bytes on every run)."""
    return float(f"{value:.6g}")


def _even(points: Sequence[Point], quota: int) -> list[Point]:
    """Return ``quota`` of ``points`` chosen evenly along them, in their order."""
    if quota >= len(points):
        return list(points)
    if quota <= 0:
        return []
    chosen = set(np.linspace(0, len(points) - 1, quota).round().astype(int).tolist())
    return [p for i, p in enumerate(points) if i in chosen]


def allocate(usable: Sequence[Sequence[Point]], cap: int) -> tuple[list[list[Point]], int]:
    """Return the points each cluster draws within ``cap``, and the flagged points left out.

    Flagged points first, in cluster order, while they fit; the rest of the budget is shared by
    the other points in proportion to each cluster's count, by largest remainder (ties to the
    earlier cluster). The result never holds more than ``cap`` points.
    """
    cap = max(0, cap)
    if sum(len(points) for points in usable) <= cap:
        return [list(points) for points in usable], 0
    flagged = [[p for p in points if p.flagged] for points in usable]
    plain = [[p for p in points if not p.flagged] for points in usable]
    room, kept, left_out = cap, [], 0
    for points in flagged:
        kept.append(points[:room])
        left_out += max(0, len(points) - room)
        room -= len(kept[-1])
    total = sum(len(points) for points in plain)
    shares = [room * len(points) / total if total else 0.0 for points in plain]
    quotas = [int(share) for share in shares]
    order = sorted(range(len(plain)), key=lambda i: (-(shares[i] - quotas[i]), i))
    for i in order[: room - sum(quotas)]:
        quotas[i] += 1
    drawn = []
    for mine, points, quota in zip(kept, plain, quotas, strict=True):
        keep = {id(p) for p in mine} | {id(p) for p in _even(points, quota)}
        drawn.append([p for p in usable[len(drawn)] if id(p) in keep])
    return drawn, left_out


def strip_figure(
    figure_id: str, ylabel: str, clusters: Sequence[Cluster], cap: int, log: bool = False
) -> tuple[dict, int, int]:
    """Return a strip figure's specification, the points it draws and the points it holds.

    ``clusters`` are drawn in the given order, grouped by condition. ``cap`` is the budget of
    points of this figure (at most :data:`MAX_POINTS`). Non-finite values are never drawn
    (a blank value is counted by the caller, never drawn as 0); a log figure leaves out
    values that are not positive, and its caller says so.
    """
    usable = [
        [p for p in k.points if np.isfinite(p.value) and (p.value > 0 or not log)] for k in clusters
    ]
    total = sum(len(points) for points in usable)
    cap = max(0, min(cap, MAX_POINTS))
    chosen, left_out = allocate(usable, cap)
    conditions = list(dict.fromkeys(k.condition for k in clusters))
    colours = condition_colours(conditions)
    spec: dict = {"id": figure_id, "ylabel": ylabel, "log": log, "clusters": [], "conditions": []}
    xs: dict[str, list[float]] = {c: [] for c in conditions}
    points = {"x": [], "y": [], "cluster": [], "name": [], "note": [], "flag": [], "block": []}
    x, last = 0.0, None
    for index, (found, drawn) in enumerate(zip(clusters, chosen, strict=True)):
        if last is not None:
            x += 1.0 + (CONDITION_GAP if found.condition != last else 0.0)
        last = found.condition
        xs[found.condition].append(x)
        spec["clusters"].append(
            {
                "x": round(x, 3),
                "condition": conditions.index(found.condition),
                "repeat": found.repeat,
                "marked": found.marked,
            }
        )
        for rank, point in enumerate(drawn):
            offset = 0.0 if len(drawn) == 1 else SPREAD * ((rank + 0.5) / len(drawn) - 0.5)
            points["x"].append(round(x + offset, 3))
            points["y"].append(_number(point.value))
            points["cluster"].append(index)
            points["name"].append(point.name)
            points["note"].append(point.note)
            points["flag"].append(point.flagged)
            points["block"].append(point.in_blocks)
    spec["conditions"] = [
        {"name": c, "colour": colours[c], "centre": round(sum(xs[c]) / len(xs[c]), 3)}
        for c in conditions
    ]
    spec["points"] = points
    spec["flagged_left_out"] = left_out
    return spec, len(points["x"]), total


CURVE_LEAST = 16
"""Points of one curve at least; past the budget whole curves are left out instead."""


def curves_figure(
    figure_id: str,
    xlabel: str,
    curves: Sequence[tuple[str, str, tuple[float, ...], tuple[float, ...], bool]],
    cap: int,
) -> tuple[dict, int, int]:
    """Return a curves figure's specification, the points it draws and the curves it draws.

    ``curves`` are ``(condition, label, x, y, marked)``; marked curves (the dimmest and the
    brightest repeats) are kept first past the budget, then the others in their order. Each
    curve is thinned evenly so that the figure draws at most ``cap`` points (and :data:`MAX_POINTS`), at least
    :data:`CURVE_LEAST` per curve drawn.
    """
    cap = max(0, min(cap, MAX_POINTS))
    order = sorted(range(len(curves)), key=lambda i: (not curves[i][4], i))
    lengths = [len(curves[i][2]) for i in order]
    keep = len(order)
    while keep and sum(min(n, max(CURVE_LEAST, cap // keep)) for n in lengths[:keep]) > cap:
        keep -= 1
    kept = sorted(order[:keep])
    each = max(CURVE_LEAST, cap // keep) if keep else 0
    conditions = list(dict.fromkeys(c[0] for c in curves))
    colours = condition_colours(conditions)
    drawn: list[dict] = []
    for i in kept:
        condition, label, x, y, marked = curves[i]
        chosen = _even(list(range(len(x))), max(1, each))
        drawn.append(
            {
                "condition": conditions.index(condition),
                "name": label,
                "dash": marked,
                "x": [_number(x[j]) for j in chosen],
                "y": [_number(y[j]) for j in chosen],
            }
        )
    spec = {
        "kind": "curves",
        "id": figure_id,
        "xlabel": xlabel,
        "conditions": [{"name": c, "colour": colours[c]} for c in conditions],
        "curves": drawn,
    }
    return spec, sum(len(c["x"]) for c in drawn), len(drawn)


def figure_block(figure_id: str, caption: str) -> str:
    """Return the markup a figure is drawn into, with its caption (plain text, escaped)."""
    return (
        f'<div class="feature figure-block" data-spec="{esc(figure_id)}">'
        f'<div class="pl-plot"><p class="needs-js">This figure needs JavaScript; its numbers '
        f"are in the table below it.</p></div>"
        f'<p class="figure-legend">{esc(caption)}</p></div>'
    )


__all__ = [
    "COLOURS",
    "CURVE_LEAST",
    "GREY",
    "MAX_POINTS",
    "PAGE_POINTS",
    "Cluster",
    "Point",
    "allocate",
    "condition_colours",
    "curves_figure",
    "figure_block",
    "strip_figure",
]
