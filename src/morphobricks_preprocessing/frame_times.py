"""The times of the frames and heights of the planes an OME-TIFF records (#749, #750).

Kept apart from :mod:`.frame_intervals` so that :mod:`.physical_sizes` reads the frame times
with the rest of the OME-XML without importing the axis rules. The steps are taken in decimal
numbers, as the file writes them: 5012.39 - 5012.2 is 0.19, not 0.19000000000050932.
"""

from __future__ import annotations

import math
import re
from decimal import Decimal
from xml.etree.ElementTree import Element

from .length_units import _SPACE_UNITS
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
    found = _along(pixels, "T", "DeltaT")
    if found is None:
        return None
    seconds = []
    for text, unit in found:
        factor = SECONDS.get(_TIME_UNITS.get("s" if unit is None else unit, ""))
        value = _number(text)
        if factor is None or value is None:
            return None
        seconds.append(value * Decimal(repr(factor)))
    steps = [b - a for a, b in zip(seconds, seconds[1:], strict=False)]
    return _summary(steps, seconds)


def plane_spacing(pixels: Element) -> tuple[float, float, float, str | None] | None:
    """Return the shortest, mean and longest distance between planes from OME ``PositionZ``.

    From the planes of the first channel and time point, in order of ``TheZ``, by the rules of
    :func:`plane_steps`; the stage may move up or down, but only one way. The fourth value is
    the unit as an OME-NGFF name, or None when it is no known length: OME's default unit is
    ``reference frame``, whose size is not given, so such distances can be compared with each
    other only. None when the planes' units differ.
    """
    found = _along(pixels, "Z", "PositionZ")
    if found is None or len({unit for _, unit in found}) > 1:
        return None
    heights = [_number(text) for text, _ in found]
    if None in heights:
        return None
    steps = [b - a for a, b in zip(heights, heights[1:], strict=False)]
    if steps[0] < 0:
        steps, heights = [-step for step in steps], [-height for height in heights]
    summary = _summary(steps, heights)
    return None if summary is None else (*summary, _SPACE_UNITS.get(found[0][1]))


def _summary(steps: list[Decimal], values: list[Decimal]) -> tuple[float, float, float] | None:
    """Return the shortest, mean and longest step; None unless every step is above zero."""
    if any(not step > 0 for step in steps):
        return None
    if not all(math.isfinite(float(value)) for value in values):
        return None
    return float(min(steps)), float((values[-1] - values[0]) / len(steps)), float(max(steps))


def _number(text: str) -> Decimal | None:
    """Return the finite number an XML attribute holds, as written, else None."""
    try:
        value = float(text)
    except ValueError:
        return None
    return Decimal(repr(value)) if math.isfinite(value) else None


def _along(pixels: Element, axis: str, name: str) -> list[tuple[str, str | None]] | None:
    """Return the attribute ``name`` and its unit of every plane along ``axis`` (T or Z), in order.

    Of the planes at 0 on the two other axes. None unless each of the axis's two or more
    positions has exactly one.
    """
    size = _integer(pixels.get(f"Size{axis}"))
    others = [f"The{other}" for other in "CZT" if other != axis]
    found: dict[int, tuple[str, str | None]] = {}
    for plane in pixels:
        if plane.tag.rsplit("}", 1)[-1] != "Plane" or name not in plane.attrib:
            continue
        if any(_integer(plane.get(o)) != 0 for o in others) or plane.get(f"The{axis}") is None:
            continue  # the OME schema requires all three: a plane without one is not used
        index = _integer(plane.get(f"The{axis}"))
        if index is None or index in found:
            return None  # a number that is not an integer, or given twice
        found[index] = plane.get(name), plane.get(f"{name}Unit")
    # The size is untrusted: compare counts and ranges, never build a list of that many items.
    if size is None or size < 2 or len(found) != size or any(not 0 <= i < size for i in found):
        return None
    return [found[index] for index in sorted(found)]


__all__ = ["SECONDS", "plane_spacing", "plane_steps"]
