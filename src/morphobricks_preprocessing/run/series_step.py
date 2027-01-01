"""Record what a run saw of the slices of its Z-stacks and of its films (:mod:`..slices_and_time`).

Nothing is read here: the slices were measured by the read check of each Z-stack, the small copies
of the time points and the histogram rows were made with the others of the run. A film taken over
from an earlier run keeps what that run's report says of it.
"""

from __future__ import annotations

from collections.abc import Mapping

from ..image_moves import moves
from ..plane_copies import same_times
from ..report_page_films import Film, films
from ..slices_and_time import FIELD, VERSION, places_text
from ..stack_sum import FIELD as SUMS
from .state import RunState
from .steps import Rows
from .twice_step import value_key

LEAST_SHARE = 0.001
"""Shares of cut-off pixels are recorded for a channel where one slice has this many or more."""


def series_step(run: RunState, rows: Rows) -> dict:
    """Return the record of a run, as a field of its report; empty without a stack or a film."""
    volumes = {path: v.evidence["series"] for path, v in rows.volumes.items()}
    names = {path: rows.entries[path].channel_ids for path in volumes}
    slices = {
        path: {name: _channel(found, c) for c, name in enumerate(names[path])}
        for path, found in volumes.items()
    }
    moved = {
        path: dict(zip(names[path], found["moved"], strict=True))
        for path, found in volumes.items()
        if found["moved"]
    }
    repeated = {path: found["repeated"] for path, found in volumes.items()}
    flat = films(rows.entries.values())
    told = run.earlier.get(FIELD) or {}
    told = told.get("moved", {}) if told.get("version") == VERSION else {}
    for film in flat:
        if found := _moved(film, rows, told):
            moved[film.name] = found
    repeated |= _repeated(rows, {film.name for film in flat if film.movie})
    if not volumes and not flat:
        return {}
    sums = {path: s for path, v in rows.volumes.items() if (s := v.evidence["sum"])}
    summed = {path: {"summary": s["summary"], "qc": s["qc"]} for path, s in sums.items()}
    moved = {
        name: {c: of if isinstance(of, str) else places_text(of) for c, of in channels.items()}
        for name, channels in sorted(moved.items())
    }
    repeated = {name: pairs for name, pairs in sorted(repeated.items()) if pairs}
    told = {"version": VERSION, "slices": slices, "moved": moved, "repeated": repeated}
    return {FIELD: told} | ({SUMS: summed} if summed else {})


def _channel(found: Mapping, c: int) -> dict:
    """Return the values of the slices of one channel."""
    return {"signal": found["signal"][c], **{k: _worth(found[k][c]) for k in ("high", "zero")}}


def _worth(rows: list[str]) -> list[str] | None:
    """Return the shares of a channel, None where all are next to nothing or none was counted."""
    values = [float(value) for row in rows for value in row.split()]
    return rows if any(value >= LEAST_SHARE for value in values) else None


def _moved(film: Film, rows: Rows, told: Mapping) -> Mapping:
    """Return how far a film of plane images moves, by channel; empty when it is not known."""
    copies = [rows.light.get(path) for path in dict.fromkeys(path for path, _ in film.points)]
    if None in copies:  # taken over: what the earlier run said, when it saw the same film
        return told.get(film.name, {}) if not any(copies) else {}
    if film.movie:
        return {name: copy.moved for name, copy in copies[0].items()}
    return {name: moves([c[name].tiles for c in copies if name in c]) for name in copies[0]}


def _repeated(rows: Rows, movies: set[str]) -> dict[str, list[list[int]]]:
    """Return the time points of each film whose values are those of an earlier one, by film."""
    keys: dict[str, dict[int, tuple]] = {path: {} for path in movies}
    for record in rows.records:
        path = record.source_relative_path
        if path in movies and (key := value_key(record)) is not None:
            keys[path][record.t or 0] = key
    return {path: same_times(of) for path, of in keys.items()}


__all__ = ["series_step"]
