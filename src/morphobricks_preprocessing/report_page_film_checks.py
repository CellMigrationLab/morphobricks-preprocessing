"""What the report page asks to check in a film: one time point much darker than its neighbours.

Only the brightest pixels of each time point are read, of numbers the run recorded
(:mod:`.report_page_films`), one channel at a time. Provisional limits (owner decision of
24 December 2026, tried on the films at hand, which held one fault only). Something to look at,
never a verdict: no warning code, table, exit code or exclusion depends on it.

Not covered, and said on the card: two dark time points in a row, the first and the last one, blur,
and films of fewer than :data:`LEAST_ODD` time points. Pure: no file is read.
"""

from __future__ import annotations

import math
from collections.abc import Sequence
from dataclasses import dataclass
from statistics import median

from .report_kit import table_html
from .report_page_films import Film, films, summaries_of
from .report_page_findings import near_zero, recorded_value
from .report_page_model import Action, PageInputs
from .report_page_repeats import HIGH
from .report_page_svg import number
from .validation import plural

DARKER = 0.85
"""A time point is odd when its brightest pixels are below this share of both neighbours."""
USUAL_STEPS = 5.0
"""And when the drop is at least this many usual steps of the film (:func:`usual_step`)."""
LEAST_ODD = 9
"""Time points from which a film is judged: in a shorter one, the odd time point and its two
neighbours are so many of the steps that the usual step is that of the fault itself."""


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


def odd_places(values: Sequence[float]) -> list[int]:
    """Return the places of the time points much darker than both neighbours (from 0)."""
    if len(values) < LEAST_ODD:
        return []
    usual, found = usual_step(values), []
    for i in range(1, len(values) - 1):
        value, darker = values[i], min(values[i - 1], values[i + 1])
        if darker > 0 and value < DARKER * darker:
            drop = -math.log(value / darker) if value > 0 else math.inf
            if usual < math.inf and drop >= USUAL_STEPS * usual:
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
    """Return the odd time points of every film, of all films and not only those shown."""
    return [
        OddPoint(film, channel, i, tuple(values[i - 1 : i + 2]))
        for film, channel, values, summaries in _brightest(inputs)
        for i in odd_places(values)
        if not near_zero(summaries[i], *values[i - 1 : i + 2])
    ]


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
    title = f"{plural(points, 'time point')} much darker than the one before and after, in {where}"
    rows = [
        (
            o.film.name,
            o.channel,
            o.film.labels[o.place],
            *(number(v) for v in (o.values[1], o.values[0], o.values[2])),
            f"{100 * o.share:.0f} %",
        )
        for o in found
    ]
    headers = ("film", "channel", "time point", "brightest pixels", "before", "after",
               "of its darker neighbour")  # fmt: skip
    return [
        Action(
            "check",
            title,
            "The light, the shutter or the focus may have failed there, or the sample was moved. "
            "It can also be real: look before you decide.",
            (
                "Open the film at this time point and at the ones before and after it: is it "
                "empty, dark in some slices only, or shifted?",
                "If it is faulty, leave this time point out of what you measure over time. The "
                "other time points can be used.",
                "If the image is good, keep it.",
            ),
            table_html(headers, rows, numeric=range(2, len(headers)))
            + f'<p class="note">Named when the brightest pixels are below {100 * DARKER:.0f} % of '
            f"both neighbours and the drop is at least {USUAL_STEPS:g} times the usual step of the "
            f"film. These limits are provisional. {NOT_SEEN}</p>",
            ("images",),
            f"{plural(points, 'time point')} much darker than the others around it",
        )
    ]


__all__ = [
    "DARKER",
    "LEAST_ODD",
    "NOT_SEEN",
    "USUAL_STEPS",
    "OddPoint",
    "odd_card",
    "odd_places",
    "odd_points",
    "usual_step",
]
