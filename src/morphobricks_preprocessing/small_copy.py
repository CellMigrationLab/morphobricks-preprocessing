"""What a run keeps of each channel of an image it read: its tile means and its bright spots.

For the light check (:mod:`.illumination`) and the search for images there twice
(:mod:`.image_twice`), so that neither reads an image again. The staged record of a
file holds them for an interrupted run (:func:`packed`); of a finished run, its one report keeps the
spots. Pure.
"""

from __future__ import annotations

import base64
from collections.abc import Mapping
from dataclasses import dataclass

import numpy as np

from .illumination import GRID


@dataclass(frozen=True)
class SmallCopy:
    """One channel of an image: ``GRID`` x ``GRID`` tile means, and its bright spots.

    ``tiles`` is None where the light check cannot use the image. ``spots`` are those of an image
    of one plane (:func:`.image_points.spots`); none of a film or a stack. They were looked for in
    the image reduced by ``by`` (:func:`.image_points.reductions`). ``moved`` is how far each
    time point of a film lies from the first (:func:`.image_moves.moves`).
    """

    tiles: np.ndarray | None
    spots: np.ndarray
    by: int = 1
    moved: tuple[float | None, ...] = ()


def packed(copies: Mapping[str, SmallCopy]) -> dict[str, list]:
    """Return an image's small copies as JSON data (:func:`unpacked` reads them back)."""
    return {
        channel: [
            *(None if a is None else _text(a, kind) for a, kind in _parts(copy)),
            copy.by,
            *([list(copy.moved)] if copy.moved else []),
        ]
        for channel, copy in copies.items()
    }


def _parts(copy: SmallCopy) -> tuple[tuple[np.ndarray | None, str], ...]:
    """Return the arrays of a copy, each with its type; the spots are whole numbers of pixels."""
    return (copy.tiles, "<f2"), (copy.spots, "<u2")


def _text(values: np.ndarray, kind: str) -> str:
    return base64.b64encode(values.astype(kind).tobytes()).decode()


def unpacked(data: Mapping[str, list]) -> dict[str, SmallCopy]:
    """Return the small copies :func:`packed` gave; ValueError for anything else."""
    found = {}
    for channel, (tiles, spots, by, *moved) in data.items():
        grid = None
        if tiles is not None:
            raw = base64.b64decode(tiles, validate=True)
            grid = np.frombuffer(raw, "<f2").reshape(GRID, GRID).astype("f2")
        raw = base64.b64decode(spots, validate=True)
        places = np.frombuffer(raw, "<u2").reshape(-1, 2).astype("f4")
        found[channel] = SmallCopy(grid, places, int(by), tuple(moved[0]) if moved else ())
    return found


__all__ = ["SmallCopy", "packed", "unpacked"]
