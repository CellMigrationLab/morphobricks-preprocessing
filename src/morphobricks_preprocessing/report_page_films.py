"""The report page's card on films: three time points and the brightness over time (section 3c).

A film is an image with several time points, or a recording saved as one file per time point
(:func:`.report_page_front.named_series`). The first, the middle and the last time point of a few
films are shown, with the brightness of every time point: the same two measures as everywhere on
the page, of numbers the run recorded. Nothing is judged: no limit, no warning. Kept Z-stacks
have no recorded brightness and are left out, as said on the card.

Pure: :mod:`.report_page_shots` plans the pictures, :mod:`.report_page_groups` summarises the
histogram rows of the films :func:`shown_films` names.
"""

from __future__ import annotations

from collections.abc import Collection, Sequence
from dataclasses import dataclass

from .manifest_files import FileEntry
from .manifest_volume import VOLUME
from .report_kit import esc
from .report_page_design import condition_text, named, picture_html
from .report_page_front import listed_time_points, series_of, time_of
from .report_page_model import PageInputs
from .report_page_svg import time_graph
from .validation import plural

FILMS = 6
"""Films shown at most, unless there are more conditions."""
CONDITIONS = 12
"""Conditions shown with one film at most."""
CHANNELS = 4
"""Channels of a film whose brightness is drawn at most."""
SIDE = 256
"""Pixels on the long side of a film's pictures at most: three small ones for each film."""
_PLACES = {1: ("",), 2: ("First", "Last"), 3: ("First", "Middle", "Last")}


@dataclass(frozen=True)
class Film:
    """One recording: its images and time points, in the order of time.

    ``points`` is ``(path, time point in that file, from 0)``: one path for an image with several
    time points, one per file otherwise. ``labels`` says each point's number as its file does.
    """

    name: str
    condition: str
    points: tuple[tuple[str, int], ...]
    labels: tuple[int, ...]

    @property
    def movie(self) -> bool:
        """True for one image with several time points."""
        return self.points[0][0] == self.points[-1][0]

    def holds(self, paths: Collection[str]) -> bool:
        """Return True when one of ``paths`` is a time point of the film."""
        return any(path in paths for path, _ in self.points)

    @property
    def shown(self) -> tuple[int, ...]:
        """The places of the first, the middle and the last time point."""
        last = len(self.points) - 1
        return tuple(sorted({0, last // 2, last}))


def films(files: Sequence[FileEntry], listed: Collection[str] = ()) -> list[Film]:
    """Return every film of plane images: one of each condition first, then the others.

    Those with an image of ``listed``, the time points a card names, come first in both.
    """
    planes = {f.relative_path: f for f in files if f.image_kind != VOLUME}
    found = [
        Film(
            path,
            f.labels[0],
            tuple((path, t) for t in range(f.t_count)),
            tuple(range(1, f.t_count + 1)),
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
            )
        )
    found.sort(key=lambda film: (not film.holds(listed), film.condition, film.name))
    first: dict[str, Film] = {}
    for film in found:
        first.setdefault(film.condition, film)
    leading = [film for _, film in sorted(first.items())]
    return [*leading, *(film for film in found if first[film.condition] is not film)]


def shown_films(files: Sequence[FileEntry], listed: Collection[str] = ()) -> list[Film]:
    """Return the films the page shows: :data:`FILMS`, or one per condition when there are more."""
    found = films(files, listed)
    conditions = len({film.condition for film in found})
    return found[: max(FILMS, min(CONDITIONS, conditions))]


def unseen_films(inputs: PageInputs) -> list[str]:
    """Return the films with a listed time point that the page has no room for."""
    files, listed = inputs.manifest.files, listed_time_points(inputs)
    shown = shown_films(files, listed)
    return [f.name for f in films(files, listed) if f.holds(listed) and f not in shown]


def film_paths(files: Sequence[FileEntry]) -> set[str]:
    """Return the images with several time points among the films shown."""
    return {film.name for film in shown_films(files) if film.movie}


def film_key(film: int, place: int) -> str:
    """Return the key of one picture: the film's place on the page, then the time point's."""
    return f"film-{film}-{place}"


def _lines(inputs: PageInputs, film: Film) -> dict[str, tuple[list, list]]:
    """Return, by channel, the middle brightness and the brightest pixels at each time point."""
    if film.movie:
        found = inputs.groups.times.get(film.name, ())
    else:
        intensity = inputs.findings.intensity
        known = {s.source_relative_path: s for s in (intensity.summaries if intensity else ())}
        found = [known[path] for path, _ in film.points if path in known]
    if len(found) != len(film.points) or len({s.channels for s in found}) != 1:
        return {}
    return {
        channel: ([s.median[i] for s in found], [s.p_high[i] for s in found])
        for i, channel in enumerate(found[0].channels)
    }


def _film(inputs: PageInputs, index: int, film: Film) -> str:
    """Return one film's pictures and graphs; empty when it has neither."""
    places = _PLACES[len(film.shown)]
    pictures = "".join(
        picture_html(
            inputs.pictures.get(film_key(index, i)), f"{word} of {len(film.points)} time points"
        )
        for i, word in enumerate(places)
    )
    lines = _lines(inputs, film)
    graphs = "".join(
        time_graph(channel, film.labels, *values)
        for channel, values in list(lines.items())[:CHANNELS]
    )
    if not pictures and not graphs:
        return ""
    body = f"<h3>{esc(film.name)}</h3><p>{esc(condition_text(inputs, film.condition))}</p>"
    body += f'<div class="pictures">{pictures}</div>' if pictures else ""
    if len(lines) > CHANNELS:
        graphs += f'<p class="note">The first {CHANNELS} of {len(lines)} channels.</p>'
    return body + (graphs or '<p class="note">No brightness over time: not recorded.</p>')


def films_overview(inputs: PageInputs) -> tuple[str, str, str, str] | None:
    """Return ``(anchor, title, intro, body)`` of the card on films; None without one."""
    files = inputs.manifest.files
    shown, every = shown_films(files, listed_time_points(inputs)), films(files)
    body = "".join(_film(inputs, i, film) for i, film in enumerate(shown))
    if not body:
        return None
    intro = (
        "Look for a time point that is dark, blurred, shifted or empty, and for a signal that "
        "fades or grows. The pictures are small and show three time points only, and nothing was "
        "checked over time: play each film from start to end. The pictures of one film share one "
        "grey range."
    )
    if len(shown) < len(every):
        intro += f" {len(shown)} of {plural(len(every), 'film')} are shown."
        first = {film.condition for film in shown}
        left = sorted({condition_text(inputs, f.condition) for f in every
                       if f.condition not in first})  # fmt: skip
        intro += f" None of: {named(left)}." if left else ""
    if any(f.image_kind == VOLUME and f.t_count > 1 for f in files):
        intro += " Z-stacks over time are not shown here: only their first time point is pictured."
    body += (
        '<p class="note">Each point of a graph is one time point: all pixels of the image, '
        "background included. A slow change is usual, for example when cells divide. A sudden "
        "one can be a fault; steady fading can be bleaching.</p>"
    )
    return "films", "Films: first, middle and last time point", intro, body


__all__ = [
    "Film",
    "SIDE",
    "film_key",
    "film_paths",
    "films",
    "films_overview",
    "shown_films",
    "unseen_films",
]
