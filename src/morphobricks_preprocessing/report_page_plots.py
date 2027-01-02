"""The HTML report's figure specifications (design ``html-report.md`` sections 2, 8, 10).

Python decides everything a figure shows: which values, where each point sits, which points are
named by a warning, which are left out past the budget; the page's script
(:data:`.report_kit_script.PLOTLY_SCRIPT`) only draws them with plotly.js. No statistic is
computed: a strip figure draws recorded values, one point each, grouped by condition and
biological repeat, as MorphoCoverage's feature figures group their observations.

- **Colours:** MorphoCoverage's condition palette (``_palette.COLOURS``, ``8019a9c``): up to 12
  conditions each its own colour, in their sorted order; past 12, the others grey.
- **Budget:** at most :data:`MAX_POINTS` points per figure (MorphoCoverage's), and the page's
  figures share :data:`PAGE_POINTS`; neither is ever exceeded. A figure over it draws no point for
  each value but a summary of each cluster (:func:`summary`: lowest, quarters, middle, highest),
  with the points named by a warning over it (in cluster order, while they fit). So a frame is
  never empty, and nothing is left out without a word.
- **Determinism:** no randomness; a point's horizontal place in its cluster is set by its rank;
  values are written with 6 significant digits.
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field

import numpy as np

from ._report_text import texts
from .report_kit import esc

say = texts("common")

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
    label: str = ""
    """Written beside the point."""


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


def summary(points: Sequence[Point]) -> list[float]:
    """Return the lowest value, the lower quarter, the middle, the upper quarter and the highest."""
    values = [p.value for p in points]
    return [_number(v) for v in np.percentile(values, (0, 25, 50, 75, 100))] if values else []


def strip_figure(
    figure_id: str,
    ylabel: str,
    clusters: Sequence[Cluster],
    cap: int,
    log: bool = False,
    limit: tuple[float, str] | None = None,
) -> tuple[dict, int, int]:
    """Return a strip figure's specification, the points it draws and the points it holds.

    ``clusters`` are drawn in the given order, grouped by condition. ``cap`` is the budget of
    points of this figure (at most :data:`MAX_POINTS`). Non-finite values are never drawn
    (a blank value is counted by the caller, never drawn as 0); a log figure leaves out
    values that are not positive, and its caller says so. With more
    points than ``cap``, each cluster is its :func:`summary` and only flagged points are drawn.
    ``limit`` is a line across the figure: its value and what is written on it.
    """
    usable = [_usable(k, log) for k in clusters]
    total = sum(len(points) for points in usable)
    cap = max(0, min(cap, MAX_POINTS))
    many = total > cap
    named = [[p for p in points if p.flagged] for points in usable] if many else usable
    chosen, left_out = allocate(named, cap)
    conditions = list(dict.fromkeys(k.condition for k in clusters))
    colours = condition_colours(conditions)
    spec: dict = {"id": figure_id, "ylabel": ylabel, "log": log}
    spec |= {"limit": limit and {"y": _number(limit[0]), "text": limit[1]}}
    spec |= {"clusters": [], "conditions": []}
    xs: dict[str, list[float]] = {c: [] for c in conditions}
    points = {"x": [], "y": [], "cluster": [], "name": [], "note": [], "flag": [], "label": []}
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
            | ({"summary": summary(usable[index])} if many else {})
        )
        for rank, point in enumerate(drawn):
            offset = 0.0 if len(drawn) == 1 else SPREAD * ((rank + 0.5) / len(drawn) - 0.5)
            points["x"].append(round(x + offset, 3))
            points["y"].append(_number(point.value))
            points["cluster"].append(index)
            points["name"].append(point.name)
            points["note"].append(point.note)
            points["flag"].append(point.flagged)
            points["label"].append(point.label)
    spec["conditions"] = [
        {"name": c, "colour": colours[c], "centre": round(sum(xs[c]) / len(xs[c]), 3)}
        for c in conditions
    ]
    # What is said of no point is left out, so that the page has room for its pictures.
    said = {"note", "flag", "label"}
    spec["points"] = {key: v for key, v in points.items() if key not in said or any(v)}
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

    ``curves`` are ``(condition, label, x, y, marked)``; marked curves (the repeats
    named as different) are kept first past the budget, then the others in their order. Each
    curve is thinned evenly so that the figure draws at most ``cap`` points (and
    :data:`MAX_POINTS`), at least :data:`CURVE_LEAST` per curve drawn.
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


def cluster_sizes(clusters: Sequence[Cluster], log: bool = False) -> dict[tuple[str, str], int]:
    """Return how many values each condition and repeat has to draw, for the figure legend."""
    return {(k.condition, k.repeat): len(_usable(k, log)) for k in clusters}


def _usable(cluster: Cluster, log: bool) -> list[Point]:
    """Return the points that can be drawn: a value, above 0 on a log scale."""
    return [p for p in cluster.points if np.isfinite(p.value) and (p.value > 0 or not log)]


@dataclass
class Figures:
    """The page's figure specifications, the image names they index and the point budget."""

    names: list[str]
    budget: int
    specs: list[dict]
    most: int = MAX_POINTS
    """The points of one strip figure at most; one with more is a summary of each cluster."""
    room: int = 0
    """The bytes for more conditions in the plots of the repeats than one width holds."""
    lacking: bool = False
    """Whether those plots lack conditions."""

    def __post_init__(self) -> None:
        self._index = {name: i for i, name in enumerate(self.names)}

    def name(self, path: str) -> int:
        """Return the index of ``path`` in :attr:`names`, adding it when new."""
        if path not in self._index:
            self._index[path] = len(self.names)
            self.names.append(path)
        return self._index[path]

    def add(
        self,
        figure_id: str,
        ylabel: str,
        clusters: Sequence[Cluster],
        log: bool = False,
        limit: tuple[float, str] | None = None,
        middles: Mapping[str, float] | None = None,
    ) -> tuple[int, int, int]:
        """Add a strip figure within the remaining budget.

        ``middles`` are values by condition, a short black line each: for a check that judges
        the middle image of a condition, not each point.

        Returns ``(drawn, total, flagged left out)``; the budget never goes below 0, so the
        page's figures together never draw more than its budget.
        """
        cap = min(self.budget, self.most)
        spec, drawn, total = strip_figure(figure_id, ylabel, clusters, cap, log, limit)
        self.budget = max(0, self.budget - drawn)
        if middles:
            judged = [middles.get(k["name"]) for k in spec["conditions"]]
            spec["middles"] = [None if v is None else _number(v) for v in judged]
        self.specs.append(spec)
        return drawn, total, spec["flagged_left_out"]

    def add_curves(
        self,
        figure_id: str,
        xlabel: str,
        curves: Sequence[tuple[str, str, tuple[float, ...], tuple[float, ...], bool]],
    ) -> int:
        """Add a curves figure within the remaining budget; return the curves it draws."""
        spec, points, drawn = curves_figure(figure_id, xlabel, curves, self.budget)
        self.budget = max(0, self.budget - points)
        self.specs.append(spec)
        return drawn


def drawn_note(drawn: int, total: int, left_out: int, unit: str) -> str:
    """Return how to read a figure that is a summary of too many points (empty for the others)."""
    if drawn >= total:
        return ""
    note = say("points_summary", total=total, unit=unit)
    return note + (say("points_flagged_left_out", n=left_out, unit=unit) if left_out else "")


def figure_block(figure_id: str, legend: str) -> str:
    """Return the markup a figure is drawn into; ``legend`` is :func:`.legend_html`'s."""
    return (
        f'<div class="feature figure-block" data-spec="{esc(figure_id)}">'
        f'<div class="pl-room"><div class="pl-plot"><p class="needs-js">{say("needs_javascript")}'
        f'</p></div></div>{legend}<p class="tools"></p></div>'
    )


__all__ = [
    "COLOURS",
    "CURVE_LEAST",
    "GREY",
    "MAX_POINTS",
    "PAGE_POINTS",
    "Cluster",
    "Figures",
    "Point",
    "allocate",
    "cluster_sizes",
    "condition_colours",
    "curves_figure",
    "drawn_note",
    "figure_block",
    "strip_figure",
]
