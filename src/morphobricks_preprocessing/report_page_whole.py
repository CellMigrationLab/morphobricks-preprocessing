"""What a picture of the page is made of when no window of one plane will do.

- :func:`plane_shown`: a plane whose file cannot be read in parts, read whole within the limit;
- :class:`StackMaxima`: the maximum projection of a Z-stack, read slice by slice. The shots of one
  Z-stack are read one after the other (:meth:`StackMaxima.in_turn`), in every channel they show
  at once, so that the Z-stack is read once for the page.

The maximum is taken at full size in the source pixel type (:class:`.projection.PlaneAccumulator`),
then reduced as any plane is.
"""

from __future__ import annotations

import math
from collections.abc import Mapping, Sequence
from pathlib import Path

import numpy as np

from ._report_text import texts
from .axes import AxisMapping
from .inspection_display import ShownChannel, read_shown
from .inspection_reduce import Grid
from .manifest_files import FileEntry
from .plane_issues import format_bytes
from .planes import PlaneLayout, PlaneMemoryError, read_plane
from .projection import PlaneAccumulator
from .report_page_model import Shot
from .windows import Bounds

say = texts("pictures")

ROWS = 1024
"""Rows of a plane in memory reduced at once."""


def _shown(pixels: np.ndarray, box: Bounds, grid: Grid) -> tuple[ShownChannel, ...]:
    """Reduce the ``box`` of a ``(C, Y, X)`` image in memory."""
    return read_shown(lambda b: pixels[:, b[0] : b[1], b[2] : b[3]], box, grid, ROWS)


def plane_shown(
    path: Path, mapping: AxisMapping, at: Mapping[str, int | None], part: tuple[Bounds, Grid],
    memory_limit: int,
) -> tuple[ShownChannel, ...]:  # fmt: skip
    """Reduce a part of one plane, ``at`` its z, c and t, that is read whole."""
    plane = read_plane(path, mapping, **at, memory_limit=memory_limit).pixels
    return _shown(plane[None], *part)


class StackMaxima:
    """The maximum projections of the Z-stacks among ``shots``; the last one read is kept."""

    def __init__(self, shots: Sequence[Shot], memory_limit: int) -> None:
        self.memory_limit = memory_limit
        self.wanted: dict[tuple[str, int], dict[str, None]] = {}
        for shot in shots:
            if shot.maximum:
                self.wanted.setdefault((shot.path, shot.t), {}).update(dict.fromkeys(shot.channels))
        self._last: tuple = (None, {})

    @staticmethod
    def in_turn(shots: Sequence[Shot]) -> list[Shot]:
        """Return the shots in their order, those of one Z-stack right after its first."""
        first: dict[object, int] = {}
        keys = [(s.path, s.t) if s.maximum else s.key for s in shots]
        for place, key in enumerate(keys):
            first.setdefault(key, place)
        order = sorted(range(len(shots)), key=lambda i: first[keys[i]])
        return [shots[i] for i in order]

    def shown(
        self, shot: Shot, entry: FileEntry, path: Path, layout: PlaneLayout,
        part: tuple[Bounds, Grid],
    ) -> tuple[ShownChannel, ...]:  # fmt: skip
        """Return the channels of a shot, reduced, from the maximum over every slice."""
        key = shot.path, shot.t
        if self._last[0] != key:
            self._last = None, {}  # let go before the next is read
            names = list(self.wanted.get(key, shot.channels))
            self._last = key, self._read(entry, path, layout, names, shot.t)
        return tuple(c for name in shot.channels for c in _shown(self._last[1][name][None], *part))

    def _read(
        self, entry: FileEntry, path: Path, layout: PlaneLayout, names: list[str], t: int
    ) -> dict[str, np.ndarray]:
        """Return the maximum of each channel at one time point, read one slice at a time."""
        kept = math.prod(layout.plane_shape) * layout.dtype.itemsize * len(names)
        needed = kept + layout.memory_estimate
        if needed > self.memory_limit:
            raise PlaneMemoryError(say("too_large", needed=format_bytes(needed)))
        mapping, ids = entry.mapping, list(entry.channel_ids)
        where = {"t": t if mapping.index_of("T") is not None else None}
        found = {}
        for name in names:
            c = ids.index(name) if mapping.index_of("C") is not None else None
            running = PlaneAccumulator(layout.plane_shape, layout.dtype, "max", entry.z_count)
            for z in range(entry.z_count):
                plane = read_plane(path, mapping, z=z, c=c, **where, memory_limit=self.memory_limit)
                running.add(plane.pixels)
            found[name] = running.result()
        return found


__all__ = ["StackMaxima", "plane_shown"]
