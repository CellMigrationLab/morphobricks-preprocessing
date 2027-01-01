"""The report page's card on films: three time points and the brightness over time (section 3c).

A film is an image with several time points, or a recording saved as one file per time point
(:func:`.report_page_front.named_series`). The first, the middle and the last time point of a few
films are shown, or a dark time point (:func:`.report_page_film_checks.dark_points`) between the
one before and the one after it, with the brightness of every time point: the same two measures as
everywhere on the page, of numbers the run recorded. Nothing is judged here:
:mod:`.report_page_film_checks` does that. Kept Z-stacks have no recorded brightness and are
left out, as said on the card.

Pure: :mod:`.report_page_shots` plans the pictures, :mod:`.report_page_groups` summarises the
histogram rows of the films :func:`film_paths` names.
"""

from __future__ import annotations

from collections import defaultdict
from collections.abc import Collection, Mapping, Sequence
from dataclasses import dataclass, replace

from morphobricks_normalization.summaries import ImageSummary

from ._report_text import texts
from .manifest_files import FileEntry
from .manifest_volume import VOLUME
from .report_kit import esc, legend_html, note_html
from .report_limits import ReportLimits
from .report_page_design import condition_text, messages_html, sample_text
from .report_page_findings import recorded_value, unbound_fold
from .report_page_front import listed_time_points, series_of, time_of
from .report_page_gallery import Shown, gallery, pictures_legend
from .report_page_legends import film as film_legend
from .report_page_legends import measured
from .report_page_marks import number
from .report_page_model import PageInputs
from .report_page_repeats import HIGH, MEDIAN
from .report_page_svg import time_graph, times

say = texts("films")

FILMS = 6
"""Films shown at most, unless there are more conditions."""
CONDITIONS = 12
"""Conditions shown with one film at most."""
CHANNELS = 4
"""Channels of a film whose brightness is drawn at most."""
SIDE = 256
"""Pixels on the long side of a film's pictures at most: three small ones for each film."""
SLOW_CHANGE = say("slow_change")
"""What a slow change can be, and what not to do before that is known: never called usual."""
_PLACES = {1: ("",), 2: ("First", "Last"), 3: ("First", "Middle", "Last")}


@dataclass(frozen=True)
class Film:
    """One recording: its images and time points, in the order of time.

    ``points`` is ``(path, time point in that file, from 0)``: one path for an image with several
    time points, one per file otherwise. ``labels`` says each point's number as its file does.
    ``repeats`` is the biological and the technical repeat, by folder; ``dark`` the place and the
    channel of a time point darker than both neighbours, in a film shown for it.
    """

    name: str
    condition: str
    points: tuple[tuple[str, int], ...]
    labels: tuple[int, ...]
    repeats: tuple[str, str] = ("", "")
    dark: tuple[int, str] | None = None

    @property
    def movie(self) -> bool:
        """True for one image with several time points."""
        return self.points[0][0] == self.points[-1][0]

    def holds(self, paths: Collection[str]) -> bool:
        """Return True when one of ``paths`` is a time point of the film."""
        return any(path in paths for path, _ in self.points)

    @property
    def shown(self) -> tuple[int, ...]:
        """The places shown: the first, middle and last, or a dark one and its neighbours."""
        if self.dark is not None:
            return self.dark[0] - 1, self.dark[0], self.dark[0] + 1
        last = len(self.points) - 1
        return tuple(sorted({0, last // 2, last}))


def films(files: Sequence[FileEntry], listed: Collection[str] = ()) -> list[Film]:
    """Return every film of plane images: one of each condition, one of each repeat, the others.

    The biological and technical repeats of the conditions take turns. Those with an image of
    ``listed``, the time points a card names, come first in each of the three.
    """
    planes = {f.relative_path: f for f in files if f.image_kind != VOLUME}
    found = [
        Film(
            path,
            f.labels[0],
            tuple((path, t) for t in range(f.t_count)),
            tuple(range(1, f.t_count + 1)),
            f.labels[1:3],
        )
        for path, f in planes.items()
        if f.t_count > 1
    ]
    single = [path for path, f in planes.items() if f.t_count == 1]
    for paths in series_of(single):
        found.append(
            Film(
                f"{paths[0]} to {paths[-1].rsplit('/', 1)[-1]}",
                planes[paths[0]].labels[0],
                tuple((path, 0) for path in paths),
                tuple(time_of(path) for path in paths),
                planes[paths[0]].labels[1:3],
            )
        )
    found.sort(key=lambda film: (not film.holds(listed), film.condition, film.name))
    groups: dict[str, dict[tuple[str, str], int]] = defaultdict(dict)
    order = []
    for film in found:
        mine = groups[film.condition]
        turn = list(mine).index(film.repeats) if film.repeats in mine else len(mine)
        again = mine[film.repeats] = mine.get(film.repeats, -1) + 1
        stage = 2 if again else min(turn, 1)
        order.append(((stage, not film.holds(listed), again, turn, film.condition), film))
    return [film for _, film in sorted(order, key=lambda pair: pair[0])]


Dark = Mapping[str, tuple[int, str]]
"""The place and the channel of a dark time point by film, the darkest first."""


def shown_films(
    files: Sequence[FileEntry], listed: Collection[str] = (), dark: Dark | None = None
) -> list[Film]:
    """Return the films the page shows: :data:`FILMS`, or one per condition when there are more.

    Those of ``dark`` come first, and have room up to :data:`CONDITIONS`.
    """
    found, dark = films(files, listed), dark or {}
    named = {film.name: replace(film, dark=dark[film.name]) for film in found if film.name in dark}
    wanted = max(len({film.condition for film in found}), len(named))
    first = [named[name] for name in dark if name in named]
    others = [film for film in found if film.name not in named]
    return [*first, *others][: max(FILMS, min(CONDITIONS, wanted))]


def unseen_films(inputs: PageInputs, dark: Dark | None = None) -> list[str]:
    """Return the films with a listed time point that the page has no room for."""
    files, listed = inputs.manifest.files, listed_time_points(inputs)
    shown = {film.name for film in shown_films(files, listed, dark)}
    return [f.name for f in films(files, listed) if f.holds(listed) and f.name not in shown]


def film_paths(files: Sequence[FileEntry]) -> set[str]:
    """Return the images with several time points: every one is judged, shown or not."""
    return {film.name for film in films(files) if film.movie}


def film_key(film: int, place: int) -> str:
    """Return the key of one picture: the film's place on the page, then the time point's."""
    return f"film-{film}-{place}"


def summaries_of(inputs: PageInputs, film: Film) -> Sequence[ImageSummary]:
    """Return the recorded values of each time point; empty when one is not known."""
    if film.movie:
        found = inputs.groups.times.get(film.name, ())
    else:
        intensity = inputs.findings.intensity
        known = {s.source_relative_path: s for s in (intensity.summaries if intensity else ())}
        found = [known[path] for path, _ in film.points if path in known]
    if len(found) != len(film.points) or len({s.channels for s in found}) != 1:
        return ()
    return found


def _change(limits: ReportLimits, film: Film, channel: str, found: Sequence[ImageSummary]) -> str:
    """Return how the brightest pixels of ``channel`` change from the first to the last value.

    With the lowest and the highest value in between. A ratio is given only where it says
    something (:func:`.report_page_findings.unbound_fold`); nothing is judged.
    """
    known = [
        (value, at, s)
        for s, at in zip(found, film.labels, strict=True)
        if (value := recorded_value(s, channel, HIGH)) is not None
    ]
    if len(known) < 2:
        return ""
    (first, start, one), (last, end, other) = known[0], known[-1]
    low, high = min(known, key=lambda k: k[0]), max(known, key=lambda k: k[0])
    fold = unbound_fold(limits, one, first, other, last)
    change = "" if fold is None else f" ({times(fold, limits.film_change_fold_limit)})"
    return say(
        "graph_label",
        channel=channel,
        first=number(first),
        start=start,
        last=number(last),
        end=end,
        change=change,
        low=number(low[0]),
        low_place=low[1],
        high=number(high[0]),
        high_place=high[1],
    )


def _legend_title(inputs: PageInputs, film: Film) -> str:
    """Return which film the pictures are of: its condition, its repeat and its name."""
    place = sample_text(inputs, film.points[0][0])
    return say("pictures_legend", name=", ".join(part for part in (place, film.name) if part))


def _film(inputs: PageInputs, index: int, film: Film) -> str:
    """Return one film's pictures and graphs; empty when it has neither."""
    count = say("of_time_points", n=len(film.points))
    places = [f"{word} {count}" for word in _PLACES[len(film.shown)]]
    if film.dark is not None:
        places = list(say("dark_pictures", dark=film.dark[1]))
    items = [
        Shown(
            inputs.pictures.get(film_key(index, i)),
            word,
            hot=bool(film.dark) and i == 1,
            said=say("point", label=film.labels[at]),
        )
        for i, (word, at) in enumerate(zip(places, film.shown, strict=True))
    ]
    pictures = gallery(items)
    found = summaries_of(inputs, film)
    channels, graphs = found[0].channels if found else (), ""
    for i, channel in enumerate(channels[:CHANNELS]):
        middle, high = [s.median[i] for s in found], [s.p_high[i] for s in found]
        names = tuple(measured(inputs.findings.intensity, m) for m in (HIGH, MEDIAN))
        text = film_legend(channel, film.name, len(found), names)
        legend = legend_html(say("graphs"), text)
        if graph := time_graph(channel, film.labels, middle, high, legend):
            change = _change(inputs.limits, film, channel, found)
            graphs += (f"<p>{esc(change)}</p>" if change else "") + graph
    if not pictures and not graphs:
        return ""
    body = f"<h3>{esc(film.name)}</h3><p>{esc(condition_text(inputs, film.condition))}</p>"
    body += pictures + pictures_legend(_legend_title(inputs, film), items, films=1)
    if len(channels) > CHANNELS:
        graphs += note_html(say("channels_left_out", channels=CHANNELS, n=len(channels)))
    return body + (graphs or note_html(say("no_graph")))


def films_details(inputs: PageInputs, dark: Dark | None = None) -> str:
    """Return the pictures and the graphs of the films shown, and the names of the others."""
    files = inputs.manifest.files
    shown, every = shown_films(files, listed_time_points(inputs), dark), films(files)
    body = "".join(_film(inputs, i, film) for i, film in enumerate(shown))
    if not shown:
        return note_html(say("only_stacks"))
    how = say("intro") + (say("dark_first") if any(film.dark for film in shown) else "")
    if any(f.image_kind == VOLUME and f.t_count > 1 for f in files):
        how += say("stacks_not_shown")
    if left := sorted({film.name for film in every} - {film.name for film in shown}):
        how += say("films_left_out", n=len(shown), every=len(every))
        body += f"<h3>{say('not_shown', n=len(left))}</h3>" + messages_html(left, inputs.roots)
    return note_html(how) + body


__all__ = [
    "Film",
    "SIDE",
    "film_key",
    "film_paths",
    "films",
    "films_details",
    "shown_films",
    "summaries_of",
    "unseen_films",
]
