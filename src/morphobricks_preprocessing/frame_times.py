"""The times of the frames an OME-TIFF records, and seconds per time unit (#749).

Kept apart from :mod:`.frame_intervals` so that :mod:`.physical_sizes` reads the frame times
with the rest of the OME-XML without importing the axis rules.
"""

from __future__ import annotations

import math
from xml.etree.ElementTree import Element

from .tiff_size_values import _TIME_UNITS

SECONDS = {
    "nanosecond": 1e-9,
    "microsecond": 1e-6,
    "millisecond": 1e-3,
    "second": 1.0,
    "minute": 60.0,
    "hour": 3600.0,
}
"""Seconds per time unit, by the OME-NGFF names a time step is recorded with."""


def plane_steps(pixels: Element) -> tuple[float, float, float] | None:
    """Return the shortest, mean and longest time between frames from OME ``Plane`` ``DeltaT``.

    In seconds, from the planes of the first channel and depth (``TheC`` and ``TheZ`` 0), in
    order of ``TheT``. None unless every one of the ``SizeT`` frames has exactly one such time
    (a missing, repeated or out-of-range ``TheT`` is refused, never bridged: a gap would turn
    a span of several frames into one step), the times strictly increase, and each is a finite
    number in a known time unit (``DeltaTUnit``, seconds when left out). Fewer than two frames
    have no step.
    """
    try:
        size = int(pixels.get("SizeT", ""))
    except ValueError:
        return None
    times: dict[int, float] = {}
    for plane in pixels:
        if plane.tag.rsplit("}", 1)[-1] != "Plane" or "DeltaT" not in plane.attrib:
            continue
        if plane.get("TheC", "0") != "0" or plane.get("TheZ", "0") != "0":
            continue
        factor = SECONDS.get(_TIME_UNITS.get(plane.get("DeltaTUnit", "s"), ""))
        try:
            frame, value = int(plane.get("TheT", "0")), float(plane.get("DeltaT"))
        except ValueError:
            return None
        if factor is None or not math.isfinite(value * factor):
            return None
        if frame in times:
            return None
        times[frame] = value * factor
    if size < 2 or sorted(times) != list(range(size)):
        return None
    ordered = [times[frame] for frame in range(size)]
    steps = [b - a for a, b in zip(ordered, ordered[1:], strict=False)]
    if any(not step > 0 for step in steps):
        return None
    found = min(steps), (ordered[-1] - ordered[0]) / len(steps), max(steps)
    return found if all(math.isfinite(step) for step in found) else None


__all__ = ["SECONDS", "plane_steps"]
