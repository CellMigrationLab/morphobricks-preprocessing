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

from .description_rules import SINGLE
from .mask_follow import ranked
from .report_kit import table_html
from .report_limits import ReportLimits
from .report_page_films import SLOW_CHANGE, Film, films, summaries_of
from .report_page_findings import near_zero, recorded_value, unbound_fold
from .report_page_front import is_projection
from .report_page_model import About, Action, PageInputs
from .report_page_repeats import HIGH
from .report_page_svg import number, times
from .validation import plural

LEAST_ODD = 9
"""Time points from which a film is judged: in a shorter one, the odd time point and its two
neighbours are so many of the steps that the usual step is that of the fault itself."""
ENDS = 3
"""Time points at each end whose middle value is compared; a film needs twice as many."""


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


def _brightest(inputs: PageInputs) -> list[tuple[Film, str, list[float], Sequence]]:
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
        for film, channel, values, summaries in _brightest(inputs)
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
            part = "every film" if len(every) == len(those) else "films"
            where = f", in {part} of {word} repeat {shown}"
            break
    of = "All" if count == len(points) else f"{count} of the {len(points)}"
    return (
        f"{of} are time point {label}{where}. The same time point in several films points "
        "to something done to all of them (the microscope, or adding a drug), not to one sample. "
    )


NOT_SEEN = (
    "Not found by this check: two dark time points in a row, a dark first or last time point, a "
    f"blurred one, and any in a film of fewer than {LEAST_ODD} time points. Play each film."
)


def odd_card(inputs: PageInputs) -> list[Action]:
    """Return the card naming the time points much darker than both neighbours; none without."""
    found = odd_points(inputs)
    if not found:
        return []
    points = len({(o.film.name, o.place) for o in found})
    where = plural(len({o.film.name for o in found}), "film")
    title = f"{plural(points, 'time point')} darker than the one before and after, in {where}"
    others = "Look at the other time points too: this check sees only the brightest pixels of each."
    if is_projection(inputs):
        others = (
            "The images are Z projections, which hide slices lost at other time points: go through "
            "the slices of the original stacks before you use the rest of these films."
        )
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
    headers = ("film", "channel", "time point", "brightest pixels", "before", "after",
               "of its darker neighbour")  # fmt: skip
    return [
        Action(
            "check",
            title,
            f"{_together(inputs, found)}The light, the shutter or the focus may have failed there, "
            "or the sample was moved. It can also be real: look before you decide.",
            (
                "Open the film at this time point and at the ones before and after it: is it "
                "empty, dark in some slices only, or shifted?",
                "If it is faulty, leave this time point out of what you measure over time.",
                others,
                "If the image is good, keep it.",
            ),
            table_html(headers, rows, numeric=range(2, len(headers)))
            + '<p><a href="#films">Go to the pictures of these films</a></p>'
            + f'<p class="note">Named when the brightest pixels are below '
            f"{100 * inputs.limits.dark_time_point_limit:g} % of both neighbours and the drop is "
            f"at least {inputs.limits.dark_time_point_steps:g} times the usual step of the film. "
            f"These limits are provisional. {NOT_SEEN}</p>",
            ("images",),
            f"{plural(points, 'time point')} darker than the ones before and after",
            about=About(
                "dark_time_point",
                images=tuple(o.film.points[o.place][0] for o in found),
                channels=tuple(o.channel for o in found),
            ),
        )
    ]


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


def steady_card(inputs: PageInputs) -> list[Action]:
    """Return the card on the films whose brightness grows or fades throughout; none without."""
    every, rows, names, ways, images = set(), [], set(), set(), []
    limits = inputs.limits
    for film, channel, values, summaries in _brightest(inputs):
        every.add(film.name)
        fold = steady_fold(values, limits)
        first, last = median(values[:ENDS]), median(values[-ENDS:])
        if fold is None or near_zero(limits, summaries[0], first, last):
            continue
        saturated = unbound_fold(limits, summaries[0], first, summaries[-1], last) is None
        size = ("at least " if saturated else "") + times(
            max(fold, 1 / fold), limits.film_change_fold_limit
        )
        way = "brighter" if fold > 1 else "dimmer"
        ways.add(way)
        rows.append((film.name, channel, number(first), number(last), way, size))
        names.add(film.name)
        images += [path for path, _ in film.points]
    if not rows:
        return []
    way = " or ".join(sorted(ways))
    title = f"{len(names)} of {plural(len(every), 'film')} grow{'s' if len(names) == 1 else ''} "
    title += f"steadily {way}, {limits.film_change_fold_limit:g}-fold or more"
    headers = ("film", "channel", "first time points", "last time points", "change", "how much")
    return [
        Action(
            "check",
            title,
            f"{SLOW_CHANGE} The images cannot say which it is.",
            (
                "Look up when the dye was added, and whether the light or the exposure was changed "
                "during the film.",
                "Compare shapes and positions rather than brightness, also at one time point: a "
                "dye can enter faster in one film or condition than in another.",
                "If a dye was still entering, let it settle before the first image next time.",
            ),
            table_html(headers, rows, numeric=(2, 3, 5))
            + f'<p class="note">The middle value of the brightest pixels in the first {ENDS} and '
            f"the last {ENDS} time points, the camera's offset and the background included. "
            f"Named from {limits.film_change_fold_limit:g}-fold, when the brightness goes the same "
            f"way through the film (rank correlation with time of {limits.film_trend_limit:g} or "
            "more). These limits are provisional.</p>",
            ("images",),
            f"{len(names)} of {plural(len(every), 'film')} steadily {way} over time",
            about=About(
                "steady_brightness_change",
                images=tuple(images),
                channels=tuple(channel for _, channel, *_ in rows),
            ),
        )
    ]


__all__ = [
    "LEAST_ODD",
    "NOT_SEEN",
    "OddPoint",
    "dark_points",
    "odd_card",
    "odd_places",
    "odd_points",
    "steady_card",
    "steady_fold",
    "usual_step",
]
