"""The times of the frames an OME-TIFF records, and seconds per time unit (#749).

Kept apart from :mod:`.frame_intervals` so that :mod:`.physical_sizes` reads the frame times
with the rest of the OME-XML without importing the axis rules.
"""

from __future__ import annotations

import math
import re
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


_INTEGER = re.compile(r"[ \t\r\n]*([+-]?[0-9]+)[ \t\r\n]*")
"""An XML Schema integer: ``int`` alone would also take ``1_0`` and the digits of other scripts."""


def _integer(text: str | None) -> int | None:
    """Return the integer an XML attribute holds, or None when it is missing or not one."""
    found = _INTEGER.fullmatch(text or "")
    try:
        return None if found is None else int(found[1])
    except ValueError:  # more digits than Python converts
        return None


def plane_steps(pixels: Element) -> tuple[float, float, float] | None:
    """Return the shortest, mean and longest time between frames from OME ``Plane`` ``DeltaT``.

    In seconds, from the planes of the first channel and depth (``TheC`` and ``TheZ`` 0), in
    order of ``TheT``. None unless every one of the ``SizeT`` frames has exactly one such time
    (a missing, repeated or out-of-range ``TheT`` is refused, never bridged: a gap would turn
    a span of several frames into one step; a plane without ``TheC``, ``TheZ`` or ``TheT``, all
    required by the OME schema, is not timed), the times strictly increase, and each is a finite
    number in a known time unit (``DeltaTUnit``, seconds when left out). Fewer than two frames
    have no step.
    """
    size = _integer(pixels.get("SizeT"))
    if size is None:
        return None
    times: dict[int, float] = {}
    for plane in pixels:
        if plane.tag.rsplit("}", 1)[-1] != "Plane" or "DeltaT" not in plane.attrib:
            continue
        channel, depth, frame = (_integer(plane.get(name)) for name in ("TheC", "TheZ", "TheT"))
        if channel != 0 or depth != 0 or plane.get("TheT") is None:
            continue  # the OME schema requires all three: a plane without one is not timed
        if frame is None:
            return None  # a frame number that is not an integer
        factor = SECONDS.get(_TIME_UNITS.get(plane.get("DeltaTUnit", "s"), ""))
        try:
            value = float(plane.get("DeltaT"))
        except ValueError:
            return None
        if factor is None or not math.isfinite(value * factor):
            return None
        if frame in times:
            return None
        times[frame] = value * factor
    # SizeT is untrusted: compare counts and ranges, never build a list of SizeT items.
    if size < 2 or len(times) != size or any(not 0 <= frame < size for frame in times):
        return None
    ordered = [times[frame] for frame in sorted(times)]
    steps = [b - a for a, b in zip(ordered, ordered[1:], strict=False)]
    if any(not step > 0 for step in steps):
        return None
    found = min(steps), (ordered[-1] - ordered[0]) / len(steps), max(steps)
    return found if all(math.isfinite(step) for step in found) else None


__all__ = ["SECONDS", "plane_steps"]
