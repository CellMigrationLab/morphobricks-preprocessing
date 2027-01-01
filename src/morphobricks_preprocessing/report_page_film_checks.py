"""What the report page asks to check in a film: an odd time point, and a steady change.

Only the brightest pixels of each time point are read, of numbers the run recorded
(:mod:`.report_page_films`), one channel at a time. Provisional limits (owner decision of
24 December 2026, tried on the films at hand, which held one fault only). Something to look at,
never a verdict: no warning code, table, exit code or exclusion depends on it.

:func:`odd_card` names one time point darker than both neighbours, :func:`steady_card` the films
that grow brighter or fade throughout. Not covered, and said on the card: two dark time points in a
row, the first and the last one, blur, and films of fewer than :data:`LEAST_ODD` time points. Pure:
no file is read.
"""

from __future__ import annotations

import math
from collections import Counter
from collections.abc import Sequence
from dataclasses import dataclass
from statistics import correlation, median

import numpy as np

from ._report_text import texts
from .description_rules import SINGLE
from .frame_intervals import FIELD, time_text
from .mask_follow import ranked
from .report_kit import note_html, table_html
from .report_limits import ReportLimits
from .report_page_design import named as listed
from .report_page_design import short_names
from .report_page_films import SLOW_CHANGE, Film, films, films_details, summaries_of
from .report_page_findings import near_zero, recorded_value, unbound_fold
from .report_page_front import is_projection, listed_time_points
from .report_page_marks import number
from .report_page_model import About, Action, PageInputs, Part
from .report_page_moves import moves_card, moves_figure
from .report_page_repeats import HIGH
from .report_page_svg import films_graph, times
from .validation import plural

say = texts("film_checks")

LEAST_ODD = 9
"""Time points from which a film is judged: in a shorter one, the odd time point and its two
neighbours are so many of the steps that the usual step is that of the fault itself."""
BRIGHTNESS_VARIES = "film_brightness_varies"
FEW_OTHERS = 3
"""Films without a finding named at most, where most of them have one."""
ENDS = 3
"""Time points at each end whose middle value is compared; a film needs twice as many."""
WORTH_SAYING = 1.1
"""The largest change of brightness is said from this fold on: under it nothing changes."""


@dataclass(frozen=True)
class OddPoint:
    """One time point darker than both neighbours: its value, theirs, and where it is."""

    film: Film
    channel: str
    place: int
    values: tuple[float, float, float]

    @property
    def share(self) -> float:
        """Its brightest pixels over those of its darker neighbour."""
        return self.values[1] / min(self.values[0], self.values[2])


def usual_step(values: Sequence[float]) -> float:
    """Return how far a time point usually lies from the middle of its two neighbours.

    The median, over the time points with two neighbours, of ``|ln(value / middle)|``, the middle
    being the geometric mean of the two. Where a value is 0 or below it is infinite.
    """
    steps = [
        abs(math.log(b / math.sqrt(a * c))) if min(a, b, c) > 0 else math.inf
        for a, b, c in zip(values, values[1:], values[2:], strict=False)
    ]
    return median(steps) if steps else math.inf


def odd_places(values: Sequence[float], limits: ReportLimits) -> list[int]:
    """Return the places of the time points much darker than both neighbours (from 0).

    Below ``dark_time_point_limit`` of both, and by ``dark_time_point_steps`` times the
    :func:`usual_step` of the film or more.
    """
    if len(values) < LEAST_ODD:
        return []
    usual, found = usual_step(values), []
    for i in range(1, len(values) - 1):
        value, darker = values[i], min(values[i - 1], values[i + 1])
        if darker > 0 and value < limits.dark_time_point_limit * darker:
            drop = -math.log(value / darker) if value > 0 else math.inf
            if usual < math.inf and drop >= limits.dark_time_point_steps * usual:
                found.append(i)
    return found


def brightest(inputs: PageInputs) -> list[tuple[Film, str, list[float], Sequence]]:
    """Return each film and channel whose brightest pixels are known at every time point."""
    found = []
    for film in films(inputs.manifest.files):
        summaries = summaries_of(inputs, film)
        for channel in summaries[0].channels if summaries else ():
            values = [recorded_value(s, channel, HIGH) for s in summaries]
            if None not in values:
                found.append((film, channel, values, summaries))
    return sorted(found, key=lambda f: (f[0].condition, f[0].name))


def odd_points(inputs: PageInputs) -> list[OddPoint]:
    """Return the odd time points of every film, shown or not, the darkest first."""
    found = [
        OddPoint(film, channel, i, tuple(values[i - 1 : i + 2]))
        for film, channel, values, summaries in brightest(inputs)
        for i in odd_places(values, inputs.limits)
        if not near_zero(inputs.limits, summaries[i], *values[i - 1 : i + 2])
    ]
    return sorted(found, key=lambda o: o.share)


def dark_points(inputs: PageInputs) -> dict[str, tuple[int, str]]:
    """Return the place and the channel of the darkest odd time point of each film that has one."""
    found: dict[str, tuple[int, str]] = {}
    for o in odd_points(inputs):
        found.setdefault(o.film.name, (o.place, o.channel))
    return found


def _together(inputs: PageInputs, found: Sequence[OddPoint]) -> str:
    """Return that most of the odd time points are at one moment, and in one repeat; else empty."""
    points = {(o.film.name, o.place): o for o in found}.values()
    (label, count), *_ = Counter(o.film.labels[o.place] for o in points).most_common(1)
    if count < 2 or 2 * count <= len(points):
        return ""
    those = [o.film for o in points if o.film.labels[o.place] == label]
    where = ""
    # The technical repeat says most, where all of them share a described one.
    for place, word in ((1, "technical"), (0, "biological")):
        names = {film.repeats[place] for film in those}
        if len(names) == 1 and (name := names.pop()) != SINGLE:
            every = [f for f in films(inputs.manifest.files) if f.repeats[place] == name]
            shown = name if place else inputs.repeat(those[0].condition, name)
            part = say("every_film") if len(every) == len(those) else say("films")
            where = say("in_repeats", part=part, word=word, shown=shown)
            break
    of = say("all") if count == len(points) else say("count_of", count=count, n=len(points))
    return say("together", of=of, label=label, where=where)


NOT_SEEN = say("not_seen", least_odd=LEAST_ODD)


def odd_card(inputs: PageInputs) -> list[Action]:
    """Return the card naming the time points much darker than both neighbours; none without."""
    found = odd_points(inputs)
    if not found:
        return []
    points = len({(o.film.name, o.place) for o in found})
    where = plural(len({o.film.name for o in found}), "film")
    title = say("dark_title", points=points, where=where)
    others = say("look_at_others")
    if is_projection(inputs):
        others = say("projections")
    rows = [
        (
            o.film.name,
            o.channel,
            o.film.labels[o.place],
            *(number(v) for v in (o.values[1], o.values[0], o.values[2])),
            f"{100 * o.share:.3g} %",
        )
        for o in found
    ]
    headers = say("dark_columns")  # fmt: skip
    return [
        Action(
            **say("dark", together=_together(inputs, found)),
            title=title,
            steps=(
                say("dark_open"),
                say("dark_faulty"),
                others,
                say("dark_keep"),
            ),
            body=table_html(headers, rows, numeric=range(2, len(headers)))
            + note_html(
                say(
                    "dark_note",
                    percent=100 * inputs.limits.dark_time_point_limit,
                    dark_time_point_steps=inputs.limits.dark_time_point_steps,
                    not_seen=NOT_SEEN,
                )
            ),
            about=About(
                "dark_time_point",
                images=tuple(o.film.points[o.place][0] for o in found),
                channels=tuple(o.channel for o in found),
                pairs=tuple(o.film.points[o.place] for o in found),
            ),
        )
    ]


def judged_films(inputs: PageInputs) -> set[str]:
    """Return the films long enough, with a known brightness, for the checks over time."""
    return {film.name for film, _, values, _ in brightest(inputs) if len(values) >= LEAST_ODD}


def steady_fold(values: Sequence[float], limits: ReportLimits) -> float | None:
    """Return the last values over the first where the change is steady; else None.

    The middle of the last :data:`ENDS` over that of the first, when that is
    ``film_change_fold_limit``-fold or more either way and the values go the same way through
    the film (``film_trend_limit``).
    """
    if len(values) < 2 * ENDS:
        return None
    first, last = median(values[:ENDS]), median(values[-ENDS:])
    if min(first, last) <= 0 or max(first / last, last / first) < limits.film_change_fold_limit:
        return None
    ranks = ranked(np.asarray(values)).tolist()
    follows = correlation(range(len(values)), ranks)  # not constant: the ends differ
    return last / first if abs(follows) >= limits.film_trend_limit else None


def _steady(inputs: PageInputs) -> list[tuple]:
    """Return the films whose brightness grows or fades throughout, and how much.

    Each as ``(film, channel, summaries, first value, last value, last over first)``.
    """
    found = []
    for film, channel, values, summaries in brightest(inputs):
        fold = steady_fold(values, inputs.limits)
        first, last = median(values[:ENDS]), median(values[-ENDS:])
        if fold is not None and not near_zero(inputs.limits, summaries[0], first, last):
            found.append((film, channel, summaries, first, last, fold))
    return found


def steady_card(inputs: PageInputs) -> list[Action]:
    """Return the card on the films whose brightness grows or fades throughout; none without."""
    rows, names, ways, images = [], set(), set(), []
    every, limits = {film.name for film, *_ in brightest(inputs)}, inputs.limits
    for film, channel, summaries, first, last, fold in _steady(inputs):
        saturated = unbound_fold(limits, summaries[0], first, summaries[-1], last) is None
        size = (say("at_least") if saturated else "") + times(
            max(fold, 1 / fold), limits.film_change_fold_limit
        )
        way = say("became")[fold > 1]
        ways.add(way)
        rows.append((film.name, channel, number(first), number(last), way, size))
        names.add(film.name)
        images += [path for path, _ in film.points]
    if not rows:
        return []
    way = " or ".join(sorted(ways))
    fold = limits.film_change_fold_limit
    title = say("growing", n=len(names), every=len(every), way=way, film_change_fold_limit=fold)
    headers = say("change_columns")
    return [
        Action(
            **say("change_card", slow_change=SLOW_CHANGE),
            title=title,
            body=table_html(headers, rows, numeric=(2, 3, 5))
            + note_html(
                say(
                    "change_note",
                    ends=ENDS,
                    film_change_fold_limit=limits.film_change_fold_limit,
                    film_trend_limit=limits.film_trend_limit,
                )
            ),
            about=About(
                "steady_brightness_change",
                images=tuple(images),
                channels=tuple(channel for _, channel, *_ in rows),
            ),
        )
    ]


def _largest(inputs: PageInputs) -> tuple[float, str]:
    """Return the largest change of brightness in any film, highest over lowest, and its text.

    ``(1.0, "")`` where no ratio says anything.
    """
    most, text = 1.0, ""
    for film, channel, values, summaries in brightest(inputs):
        low, high = (values.index(of(values)) for of in (min, max))
        fold = unbound_fold(
            inputs.limits, summaries[low], values[low], summaries[high], values[high]
        )
        if fold is not None and fold > most:
            first, last = sorted((low, high))
            (name,) = short_names(inputs, [film.points[0][0]])
            most, text = (
                fold,
                say(
                    "largest_change",
                    channel=channel,
                    name=name if film.movie else film.name,
                    way=say("ways")[last == high],
                    fold=times(fold, inputs.limits.film_change_fold_limit),
                    first=number(values[first]),
                    start=film.labels[first],
                    last=number(values[last]),
                    end=film.labels[last],
                ),
            )
    return most, text


def varies_card(inputs: PageInputs) -> list[Action]:
    """Return the note on films whose brightness changes much, but not steadily; none without."""
    most, text = _largest(inputs)
    told = odd_points(inputs) or _steady(inputs) or listed_time_points(inputs)
    if most < inputs.limits.film_change_fold_limit or told:
        return []
    fold = inputs.limits.film_change_fold_limit
    return [
        Action(**say("varies", fold=fold, text=text), about=About(BRIGHTNESS_VARIES), compare=False)
    ]


def _step(inputs: PageInputs, shown: Sequence[Film]) -> str:
    """Return the time between two time points where the files of every film say the same one."""
    images = (inputs.run_report or {}).get(FIELD, {}).get("images", {})
    known = {images.get(film.points[0][0], {}).get("seconds") for film in shown if film.movie}
    same = len(known) == 1 and all(film.movie for film in shown)
    return time_text(seconds) if same and (seconds := known.pop()) else ""


def films_part(inputs: PageInputs, figures: object = None) -> Part:
    """Return the brightness of every film over time, in one graph for the channel shown."""
    every = brightest(inputs)
    flagged = {(o.film.name, o.channel) for o in odd_points(inputs)}
    flagged |= {(film.name, channel) for film, channel, *_ in _steady(inputs)}
    channels = Counter(channel for _, channel in flagged) or Counter(c for _, c, *_ in every)
    figure = ""
    if channels:
        shown = channels.most_common(1)[0][0]
        lines = [
            (film.name, film.labels, values, (film.name, shown) in flagged)
            for film, channel, values, _ in every
            if channel == shown
        ]
        figure = films_graph(shown, lines, _step(inputs, [film for film, *_ in every]))
    slides = bool(moves_card(inputs))
    graphs = {say("brightness_title"): figure, say("moves_title"): moves_figure(inputs)}
    drawn = [(title, graph) for title, graph in graphs.items() if graph]
    if slides:  # what a check names is seen first
        drawn.reverse()
    seen = 2 if slides and flagged else 1
    titled = [f"<h3>{title}</h3>{graph}" for title, graph in drawn]
    figure = "".join([graph for _, graph in drawn[:1]] + titled[1:seen])
    details = "".join(titled[seen:]) + films_details(inputs, dark_points(inputs))
    details += note_html(NOT_SEEN)
    most, largest = _largest(inputs)
    limit = inputs.limits.film_change_fold_limit
    if most < WORTH_SAYING:
        largest = ""
    elif not flagged:
        largest += say("from_limit", fold=limit) if most < limit else say("not_steady")
    return Part(f"{largest} {_apart(inputs)}".strip(), figure, details=details)


def _apart(inputs: PageInputs) -> str:
    """Return the films that do not change as nearly all others do; empty without a few."""
    named = {film.name for film, *_ in _steady(inputs)}
    others = sorted({film.name for film, *_ in brightest(inputs)} - named)
    if len(named) < 2 or not 0 < len(others) <= FEW_OTHERS:
        return ""
    return say("others", names=listed(short_names(inputs, others)), n=len(others))


__all__ = [
    "BRIGHTNESS_VARIES",
    "LEAST_ODD",
    "NOT_SEEN",
    "OddPoint",
    "dark_points",
    "brightest",
    "films_part",
    "judged_films",
    "odd_card",
    "odd_places",
    "odd_points",
    "steady_card",
    "varies_card",
    "steady_fold",
    "usual_step",
]
