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

from .manifest_files import FileEntry
from .manifest_volume import VOLUME
from .report_kit import esc
from .report_limits import ReportLimits
from .report_page_design import condition_text, messages_html, picture_html
from .report_page_findings import recorded_value, unbound_fold
from .report_page_front import listed_time_points, series_of, time_of
from .report_page_model import PageInputs
from .report_page_repeats import HIGH
from .report_page_svg import number, time_graph, times
from .validation import plural

FILMS = 6
"""Films shown at most, unless there are more conditions."""
CONDITIONS = 12
"""Conditions shown with one film at most."""
CHANNELS = 4
"""Channels of a film whose brightness is drawn at most."""
SIDE = 256
"""Pixels on the long side of a film's pictures at most: three small ones for each film."""
SLOW_CHANGE = (
    "A signal that grows or fades slowly can be a dye still entering the sample, bleaching, or the "
    "biology. Do not compare brightness between time points until you know which."
)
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
    return (
        f"{channel}, brightest pixels: {number(first)} at time point {start} and {number(last)} at "
        f"time point {end}{change}. Lowest "
        f"{number(low[0])} (time point {low[1]}), highest {number(high[0])} (time point {high[1]})."
    )


def _film(inputs: PageInputs, index: int, film: Film) -> str:
    """Return one film's pictures and graphs; empty when it has neither."""
    count = f"of {len(film.points)} time points"
    places = [f"{word} {count}" for word in _PLACES[len(film.shown)]]
    if film.dark is not None:
        places = ["The one before", f"Dark in {film.dark[1]}", "The one after"]
    pictures = "".join(
        picture_html(inputs.pictures.get(film_key(index, i)), word, hot=bool(film.dark) and i == 1)
        for i, word in enumerate(places)
    )
    found = summaries_of(inputs, film)
    channels, graphs = found[0].channels if found else (), ""
    for i, channel in enumerate(channels[:CHANNELS]):
        middle, high = [s.median[i] for s in found], [s.p_high[i] for s in found]
        if graph := time_graph(channel, film.labels, middle, high):
            change = _change(inputs.limits, film, channel, found)
            graphs += graph + (f'<p class="figure-legend">{esc(change)}</p>' if change else "")
    if not pictures and not graphs:
        return ""
    body = f"<h3>{esc(film.name)}</h3><p>{esc(condition_text(inputs, film.condition))}</p>"
    body += f'<div class="pictures">{pictures}</div>' if pictures else ""
    if len(channels) > CHANNELS:
        graphs += f'<p class="note">The first {CHANNELS} of {len(channels)} channels.</p>'
    return body + (graphs or '<p class="note">No brightness over time: not recorded.</p>')


def films_overview(
    inputs: PageInputs, dark: Dark | None = None
) -> tuple[str, str, str, str] | None:
    """Return ``(anchor, title, intro, body)`` of the card on films; None without one."""
    files = inputs.manifest.files
    shown, every = shown_films(files, listed_time_points(inputs), dark), films(files)
    body = "".join(_film(inputs, i, film) for i, film in enumerate(shown))
    if not body:
        return None
    intro = (
        "Look for a time point that is dark, blurred, shifted or empty, and for a signal that "
        "fades or grows. The pictures are small and show three time points only, and only the "
        "brightness was checked over time: play each film from start to end. The pictures of one "
        "film share one grey range."
    )
    if any(film.dark for film in shown):
        intro += " Films with a dark time point come first, with the ones before and after it."
    if len(shown) < len(every):
        intro += (
            f" {len(shown)} of {plural(len(every), 'film')} are shown, from as many conditions and "
            "repeats as there is room for; the others are named below."
        )
    if any(f.image_kind == VOLUME and f.t_count > 1 for f in files):
        intro += " Z-stacks over time are not shown here: only their first time point is pictured."
    left = sorted({film.name for film in every} - {film.name for film in shown})
    if left:
        body += f"<h3>Not shown: {plural(len(left), 'film')}</h3>"
        body += messages_html(left, inputs.roots)
    body += (
        '<p class="note">Each point of a graph is one time point: all pixels of the image, '
        f"background included. {SLOW_CHANGE} A sudden change can be a fault.</p>"
    )
    title = "Films: first, middle and last time point"
    if any(film.dark for film in shown):
        title += ", or a dark one and its neighbours"
    return "films", title, intro, body


__all__ = [
    "Film",
    "SIDE",
    "film_key",
    "film_paths",
    "films",
    "films_overview",
    "shown_films",
    "summaries_of",
    "unseen_films",
]
