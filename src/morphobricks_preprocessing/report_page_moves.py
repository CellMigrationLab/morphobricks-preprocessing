"""What the report page says of films that move, and of time points that are there twice.

From the record of the run (:mod:`.slices_and_time`), for films of single planes and of Z-stacks
(their slices added up). The limit is provisional: a sample that grows or turns moves too. Pure.
"""

from __future__ import annotations

from collections.abc import Mapping

from ._report_text import texts
from .manifest_volume import VOLUME
from .report_kit import note_html, table_html
from .report_page_films import films
from .report_page_model import About, Action, PageInputs
from .report_page_svg import films_graph
from .slices_and_time import Series, film_move, series_of_report

say = texts("moves")

MOVES, TWICE = "film_moves", "time_point_twice"


def _names(inputs: PageInputs) -> dict[str, tuple[tuple[str, ...], tuple[int, ...]]]:
    """Return the images and the time points of every film, by its name."""
    found = {
        film.name: (tuple(dict.fromkeys(path for path, _ in film.points)), film.labels)
        for film in films(inputs.manifest.files)
    }
    for f in inputs.manifest.files:
        if f.image_kind == VOLUME and f.t_count > 1:
            found[f.relative_path] = (f.relative_path,), tuple(range(1, f.t_count + 1))
    return found


def _record(inputs: PageInputs) -> Series:
    return series_of_report(inputs.run_report) or Series((), {}, {})


def film_moves(inputs: PageInputs) -> Mapping[str, tuple[str, float, int]]:
    """Return how far each film moves that could be followed (:func:`.film_move`)."""
    names, moved = _names(inputs), _record(inputs).moved
    found = {name: film_move(moved[name]) for name in names if name in moved}
    return {name: move for name, move in found.items() if move is not None}


def moves_card(inputs: PageInputs) -> list[Action]:
    """Return the card on films whose picture lies far from the first time point; none without."""
    names, found, limit = _names(inputs), film_moves(inputs), inputs.limits.film_move_limit
    named = {name: move for name, move in found.items() if move[1] >= limit}
    if not named:
        return []
    rows = [
        (name, channel, f"{100 * far:.2g} %", str(names[name][1][at]))
        for name, (channel, far, at) in sorted(named.items(), key=lambda item: -item[1][1])
    ]
    told = say("film_moves", n=len(named), total=len(found), limit=100 * limit)
    columns, note = told.pop("columns"), told.pop("note")
    return [
        Action(
            **told,
            body=table_html(columns, rows, numeric=(2, 3)) + note_html(note),
            about=About(MOVES, images=tuple(path for name in named for path in names[name][0])),
            compare=False,
        )
    ]


def twice_card(inputs: PageInputs) -> list[Action]:
    """Return the card on time points with exactly the pixels of an earlier one; none without."""
    repeated = _record(inputs).repeated
    found = {name: repeated[name] for name in sorted(_names(inputs)) if repeated.get(name)}
    if not found:
        return []
    rows = [(name, str(t + 1), str(first + 1)) for name, of in found.items() for t, first in of]
    told = say("time_point_twice", points=len(rows), n=len(found))
    columns, note = told.pop("columns"), told.pop("note")
    pairs = tuple((name, t) for name, of in found.items() for t, _ in of)
    return [
        Action(
            **told,
            body=table_html(columns, rows, numeric=(1, 2)) + note_html(note),
            about=About(TWICE, images=tuple(found), pairs=pairs),
            compare=False,
        )
    ]


def moves_figure(inputs: PageInputs) -> str:
    """Return the distance of every time point from the first one, one line for each film."""
    names, moved, lines = _names(inputs), _record(inputs).moved, []
    for name, (channel, far, _) in sorted(film_moves(inputs).items()):
        known = [(t, 100 * m) for t, m in zip(names[name][1], moved[name][channel], strict=True)
                 if m is not None]  # fmt: skip
        times, values = zip(*known, strict=True)
        lines.append((name, times, values, far >= inputs.limits.film_move_limit))
    return films_graph("", lines, what="moves") if lines else ""


def followed(inputs: PageInputs) -> tuple[int, str]:
    """Return how many films could be followed, and what to say of the others; empty without any."""
    total, found = len(_names(inputs)), len(film_moves(inputs))
    return found, say("unmade", n=total - found, total=total) if found < total else ""


__all__ = ["film_moves", "followed", "moves_card", "moves_figure", "twice_card"]
