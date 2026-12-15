"""One size or unit as image metadata write it, and what reading TIFF metadata may raise.

The helpers :mod:`.physical_sizes` reads each value of OME, ImageJ and OME-NGFF metadata
with (moved from there), and the exceptions it reports as an unusable calibration rather
than as no calibration (round-2 audit A-m6): before, any exception while reading a TIFF's
sizes was logged at debug level and the image read as merely uncalibrated.
"""

from __future__ import annotations

import math
import struct

import tifffile

from .length_units import UnsupportedUnitError, _decode_escapes, space_unit

TIFF_OPEN_ERRORS = (OSError, ValueError, TypeError, struct.error)
"""What opening a file with ``tifffile.TiffFile`` raises when it cannot be read as a TIFF.

``OSError``: missing, not permitted, an I/O error. ``ValueError``: ``tifffile.TiffFileError``
(not a TIFF, a corrupt structure). ``TypeError`` and ``struct.error``: raised by tifffile
itself on some damaged headers and IFDs (seen in tifffile 2026.10 on truncated and
byte-flipped files). Only the opening is guarded by these, never this brick's own code;
:func:`.physical_sizes.read_physical_sizes` gives such a file no sizes, with the reason in
``PhysicalSizes.invalid``."""

METADATA_READ_ERRORS = (OSError, struct.error, tifffile.TiffFileError)
"""What reading an open TIFF's metadata may raise when its bytes cannot be read: tifffile
reads some tag values on access. The sizes are then unknown with the reason in
``PhysicalSizes.invalid``. Any other exception (``KeyError``, ``AttributeError``, a plain
``ValueError`` or ``TypeError``, ...) is a defect and is raised, never read as uncalibrated."""


_TIME_UNITS = {
    "ns": "nanosecond",
    "µs": "microsecond",
    "μs": "microsecond",
    "us": "microsecond",
    "ms": "millisecond",
    "s": "second",
    "sec": "second",
    "min": "minute",
    "h": "hour",
}
"""The time units a step is read in, as OME-NGFF (UDUNITS-2) names, by their spellings."""

# ImageJ's own spellings (tunit), never read in OME-XML: ImageJ documents "sec" and "msec"
# (ij.measure.Calibration) and writes a typed "usec" as "\u00B5sec" (ij.plugin.filter.
# ImageProperties), so a bare "usec" is not ImageJ's; "hr" and "minute" by owner decision of
# 13 December 2026. Matched exactly after _imagej_text (escapes decoded), except the names in
# _ANY_CASE_TIME_UNITS.
_IMAGEJ_TIME_UNITS = {
    **_TIME_UNITS,
    "msec": "millisecond",
    "µsec": "microsecond",
    "minute": "minute",
    "hr": "hour",
}

# The ImageJ spellings read in any case (owner decision of 13 December 2026, the time twin of
# #554): those no case variant of which means another unit. Every other spelling is a symbol
# or carries an SI prefix, and its case is its meaning: "ms" is a millisecond and "Ms" a
# megasecond, "msec" and "Msec" likewise, "s" a second and "S" a siemens, "h" an hour and "H"
# a henry, "us", "µs" and "µsec" against the microsiemens "uS" and "µS", "ns" against "Ns"
# (a newton second). Those are matched exactly, so "MSEC" (milli or mega) is not read.
_ANY_CASE_TIME_UNITS = frozenset({"sec", "min", "minute", "hr"})

TIME_NAMES = frozenset(_TIME_UNITS.values())
"""The names a time step's unit is recorded by."""
# OME-NGFF writes the UDUNITS-2 names themselves ("second"); "day" is none of them (#555).
_NGFF_TIME_UNITS = {**_TIME_UNITS, **{name: name for name in TIME_NAMES}}


def _header_size(axis: str, value: object) -> tuple[float | None, str | None]:
    """Read a size given in TIFF metadata, with what is wrong when it is not usable (#93).

    None and no problem when it is not given; None and the problem for ``inf``, ``NaN``,
    zero, a negative number or text that is not a number, never silently unknown.
    """
    number = _number(value)
    if value is None or number is not None:
        return number, None
    return None, f"{axis}: the size {value!r} is not a positive finite number"


def _ngff_unit(value: object, table: dict[str, str]) -> str | None:
    """Return an OME-NGFF axis unit with common spellings as UDUNITS-2 names.

    ``"µm"``, ``"um"`` and ``"micron"`` become ``"micrometer"``, ``"s"``
    becomes ``"second"``; other units are kept as written, and spellings of two
    letters or fewer are matched exactly (``"Mm"`` is not ``"mm"``).
    """
    if not isinstance(value, str) or not value.strip():
        return None
    text = value.strip()
    known = table.get(text) or (table.get(text.lower()) if len(text) > 2 else None)
    return known or text


def _time_step(
    value: object, unit: str | None, given: object
) -> tuple[tuple[float | None, str | None], list[tuple[str, str]]]:
    """Read a TIFF time step, always validated, and the unknown unit it is given in (#555).

    A valid step in a unit that is not a known time unit is None (never read as seconds),
    with ``("T", unit as written)`` to report as unsupported; an invalid one is named
    whatever its unit.
    """
    size, problem = _header_size("T", value)
    if size is None or unit is not None:
        return (size, problem), []
    return (None, None), [("T", _written(given) or "")]


def _ngff_time_step(
    size: float | None, unit: object
) -> tuple[float | None, str | None, list[tuple[str, str]]]:
    """Return an OME-NGFF time step, its unit and the unsupported unit to name (#155, #555).

    ``size`` is the level-0 scale along T, already validated (:mod:`.ngff_scale`). A step
    without a unit is kept with the unit None and named as ``""`` (the run records it as
    unknown, #155). Without a step, the unit is kept only when it is a known time unit. A
    step in a unit that is not a known time unit (``"day"``) is None, as
    for TIFF: never read as seconds nor kept in that unit, and the unit is named as written.
    """
    name = _ngff_unit(unit, _NGFF_TIME_UNITS)
    if size is None or name in TIME_NAMES:  # no step: a known unit only, as for TIFF
        return size, name if name in TIME_NAMES else None, []
    if name is None:
        return size, None, [("T", "")]
    return None, None, [("T", name)]


def _written(value: object) -> str | None:
    """Return a unit as the metadata write it (escapes decoded); None when blank."""
    if value is None:
        return None
    text = _decode_escapes(str(value)).strip()
    return text or None


def _imagej_unit(value: object) -> str | None:
    """Return the OME-NGFF name of an ImageJ length unit; None when not a supported one.

    The shared rule of every length reader (:func:`.length_units.space_unit`): symbols of two
    letters or fewer match exactly, so ``Mm`` (megametre) is never read as ``mm`` and ``UM``
    is not ``um``; longer names match in any case (#554). An unsupported unit gives None, and
    the caller keeps the unit as written and reports it as unsupported.
    """
    try:
        return space_unit(str(value or ""))
    except UnsupportedUnitError:
        return None


def _imagej_text(value: object) -> str:
    r"""Return an ImageJ time unit with its ``\uXXXX`` escapes decoded, in its own case.

    Length units are read by ``space_unit``, with their exact short symbols (#554).

    ImageJ writes non-ASCII characters as ``\u00B5`` in the TIFF description, and
    tifffile returns them as written, so ``\u00B5sec`` is a microsecond.
    """
    return _decode_escapes(str(value or "")).strip()


def _imagej_time_unit(value: object) -> str | None:
    """Return the OME-NGFF name of an ImageJ time unit; None when not a known one.

    Matched exactly (``Ms`` is a megasecond, never read as ``ms``), except the names of
    :data:`_ANY_CASE_TIME_UNITS` (``SEC``, ``Min``, ``HR``), which no other unit is spelled
    as in another case. An unknown unit gives None, and the caller names it as written
    (``unsupported_pixel_size_unit``).
    """
    text = _imagej_text(value)
    known = _IMAGEJ_TIME_UNITS.get(text)
    if known is None and text.lower() in _ANY_CASE_TIME_UNITS:
        known = _IMAGEJ_TIME_UNITS[text.lower()]
    return known


def _resolution(axis: str, tag: tifffile.TiffTag | None) -> tuple[float | None, str | None]:
    """Read a resolution tag as a pixel size, with what is wrong when it is malformed."""
    value = None if tag is None else tag.value
    if isinstance(value, tuple) and len(value) == 2 and all(isinstance(n, int) for n in value):
        return value[1] / value[0] if value[0] else math.inf, None  # 0 pixels per unit (#93)
    return None, None if tag is None else f"{axis}: the {tag.name} tag {value!r} is malformed"


def _missing_resolution(tags: tifffile.TiffTags, unit: str | None = None) -> str | None:
    """Say which resolution tag is missing when the unit is given (audit A-m6, rc5).

    ImageJ writes both. tifffile drops a tag it cannot read (a value beyond the end of the
    file, an unknown type) with only a log message, so a lone one means the other was lost:
    never read as an axis that is merely uncalibrated. A unit with neither tag (owner, 3
    November 2026) is a calibration without its sizes, never read as no calibration
    either; ``unit`` is the unit as written, for the message.
    """
    present = {axis: tags.get(f"{axis}Resolution") is not None for axis in "XY"}
    if not any(present.values()):
        return (
            f"X, Y: the unit {unit!r} is given but neither the XResolution nor the "
            "YResolution tag is (a unit without a resolution)"
        )
    if all(present.values()):
        return None
    lost, kept = ("Y", "X") if present["X"] else ("X", "Y")
    return f"{lost}: the {lost}Resolution tag is missing or unreadable, {kept}Resolution is given"


def _number(value: object) -> float | None:
    """Return a positive finite number, or None for anything else (a bool, text, inf, ...)."""
    if isinstance(value, bool):  # True would otherwise read as a size of 1
        return None
    try:
        number = float(value)
    except (TypeError, ValueError, OverflowError):  # 10**400 overflows a float
        return None
    return number if math.isfinite(number) and number > 0 else None
