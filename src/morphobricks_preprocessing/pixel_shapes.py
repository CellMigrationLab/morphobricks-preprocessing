"""Whether a run's pixels are square: the one reader every brick shares (D4, B1, B2).

Owner decisions of 21 December 2026, binding for every brick that measures lengths:

- **D4, the threshold.** X and Y pixels are square when ``|x - y| <= 1e-3 * max(x, y)`` in
  micrometres (:data:`SQUARE_PIXEL_TOLERANCE`, the relative-to-the-larger rule of decision D-a,
  :func:`.physical_sizes.same_pixel_size`). Not the mean, not exact equality.
- **B2, what is computed inside it.** Square pixels are measured at their **exact per-axis
  sizes**, and both are recorded: :class:`PixelShape` carries ``x`` and ``y`` as the run records
  them, and nothing here (or in a brick) replaces them by their mean or by either one.
- **B1, declared pixels.** X and Y both stated as ``pixels`` (deliberately uncalibrated,
  ``calibration.csv``) are allowed: the status is :data:`PIXELS` and lengths are in pixels.
  Pixels are never mixed with lengths: one axis a length and the other ``pixels`` is partial.
- **Partly calibrated: refused by every brick.** One axis a length and the other unknown or
  ``pixels`` is :data:`PARTIAL`, never completed from the other axis.
- **Unknown: reported, and the brick decides.** No axis a length and at least one that nothing
  gives a size is :data:`UNKNOWN`, never reported as :data:`PIXELS` nor as a size of 1. It blocks
  only a brick that declares it needs a size (Spec register CAL-011): some bricks measure in
  pixels and record the size as unknown, and one that chooses its settings by the unit refuses
  (CAL-017, ADR 0010 I6).

The reader classifies; it does not raise for :data:`UNKNOWN` or :data:`PARTIAL`, because no
MorphoBricks refusal code exists for them yet (a new code is an owner decision). The caller
refuses when :attr:`PixelShape.refused` is true (:data:`PARTIAL` only), and for :data:`UNKNOWN`
when its brick needs a size, with its own coded error and :attr:`PixelShape.reason` as the
message. A record that is not a size at all (zero, negative,
NaN, infinite, a boolean, a value in a unit that is not a length) is a ``ValueError``.

The package exports this module as the namespace ``morphobricks_preprocessing.pixel_shapes``::

    from morphobricks_preprocessing import pixel_shapes

    shape = pixel_shapes.pixel_shape(run.pixel_sizes(fov))
    if shape.refused or (needs_a_size and shape.status == pixel_shapes.UNKNOWN):
        raise MyBrickError(shape.reason)  # the brick's own coded refusal
"""

from __future__ import annotations

import math
import numbers
import sys
from collections.abc import Mapping
from dataclasses import dataclass

from .physical_sizes import PIXEL_SIZE_TOLERANCE
from .recorded_sizes import HEADER, PIXELS, STATED, RecordedSize

__all__ = [
    "NOT_SQUARE",
    "PARTIAL",
    "PIXELS",
    "PIXEL_SHAPES",
    "SQUARE",
    "SQUARE_PIXEL_TOLERANCE",
    "UNKNOWN",
    "PixelShape",
    "pixel_shape",
    "square_pixels",
]

SQUARE_PIXEL_TOLERANCE = PIXEL_SIZE_TOLERANCE
"""Relative tolerance of :func:`square_pixels` (decision D4): 0.1 % of the larger size."""

SQUARE = "square"
NOT_SQUARE = "not_square"
UNKNOWN = "unknown"
PARTIAL = "partial"
PIXEL_SHAPES = (SQUARE, NOT_SQUARE, PIXELS, UNKNOWN, PARTIAL)
"""The statuses of :func:`pixel_shape`; only :data:`PARTIAL` is always refused."""

_LENGTH_SOURCES = (HEADER, STATED)
_UNKNOWN_SOURCES = (None, "unknown")  # a version 6 run writes None, a version 7 run "unknown"


@dataclass(frozen=True)
class PixelShape:
    """The X and Y pixel size of one image, as a brick that measures lengths must take it.

    Attributes
    ----------
    status
        One of :data:`PIXEL_SHAPES`: ``"square"`` or ``"not_square"`` (both axes lengths),
        ``"pixels"`` (both stated as pixels), ``"unknown"`` (the caller decides) or
        ``"partial"`` (refused).
    x, y
        The exact recorded sizes in micrometres (``"square"`` and ``"not_square"``), else None.
        Never averaged: inside the tolerance a brick computes at these per-axis sizes (B2).
    unit
        ``"micrometer"`` for lengths, ``"pixel"`` for declared pixels, None for
        ``"unknown"`` and ``"partial"``.
    reason
        For ``"unknown"`` and ``"partial"``, what is missing and what to do (plain text for the
        caller's message); else None.
    """

    status: str
    x: float | None = None
    y: float | None = None
    unit: str | None = None
    reason: str | None = None

    @property
    def square(self) -> bool | None:
        """True for square lengths or declared pixels, False when not square, else None."""
        return {SQUARE: True, PIXELS: True, NOT_SQUARE: False}.get(self.status)

    @property
    def refused(self) -> bool:
        """True when every brick must refuse this image: a partial calibration.

        False for ``"unknown"``: a brick that needs a size refuses it by its status.
        """
        return self.status == PARTIAL


def square_pixels(x: float, y: float) -> bool:
    """Return True when the sizes ``x`` and ``y`` (one length unit) make square pixels (D4).

    The rule is ``|x - y| <= 1e-3 * max(x, y)`` (:data:`SQUARE_PIXEL_TOLERANCE`): 1.0 and 1.001
    are square, 1.0 and 1.0011 are not. It says only whether they are square; a caller then
    computes at ``x`` and ``y`` as they are, never at their mean (B2).

    Raises
    ------
    ValueError
        If a size is not a positive finite number (zero, negative, NaN, infinite, a boolean).
    """
    for value in (x, y):
        if isinstance(value, bool) or not isinstance(value, numbers.Real):
            raise ValueError(f"the pixel size {value!r} is not a positive finite number")
        if not 0 < value < math.inf:
            raise ValueError(f"the pixel size {value!r} is not a positive finite number")
    x, y = float(x), float(y)
    return abs(x - y) <= SQUARE_PIXEL_TOLERANCE * max(x, y)


def pixel_shape(sizes: Mapping[str, RecordedSize]) -> PixelShape:
    """Return whether one image's pixels are square, from the sizes its run records.

    Parameters
    ----------
    sizes
        The recorded sizes by role, as ``RunInputs.pixel_sizes(fov)`` returns them; only
        ``"X"`` and ``"Y"`` are read.

    Returns
    -------
    PixelShape
        ``"square"``/``"not_square"`` with the exact sizes in micrometres; ``"pixels"`` when
        both axes are stated as pixels; ``"unknown"`` when either has no size and neither is a
        length; ``"partial"`` when one is a length and the other is not. The caller refuses
        ``"partial"`` (:attr:`PixelShape.refused`) and decides on ``"unknown"``.

    Raises
    ------
    ValueError
        If ``X`` or ``Y`` is missing, a source is not one a run records, a length is not a
        positive finite size in a length unit, an axis without a length has a value, or the
        product of the two sizes is not a normal float64 (areas would underflow or overflow).
    """
    x, y = (_role(sizes, role) for role in ("X", "Y"))
    x_um, y_um = _micrometres(x), _micrometres(y)
    if x_um is not None and y_um is not None:
        if not sys.float_info.min <= x_um * y_um < math.inf:
            raise ValueError(
                f"pixel sizes X {x_um!r} um and Y {y_um!r} um: their product is not a normal "
                "float64, so lengths and areas would underflow or overflow"
            )
        status = SQUARE if square_pixels(x_um, y_um) else NOT_SQUARE
        return PixelShape(status, x_um, y_um, "micrometer")
    if x_um is not None or y_um is not None:
        return PixelShape(PARTIAL, reason=_partial_reason(x, y))
    if x.source == PIXELS and y.source == PIXELS:
        return PixelShape(PIXELS, unit="pixel")
    unknown = ", ".join(s.role for s in (x, y) if s.source in _UNKNOWN_SOURCES)
    return PixelShape(
        UNKNOWN,
        reason=(
            f"unknown pixel size: nothing gives the size along {unknown}. State both X and Y in "
            "calibration.csv (the 'calibrate' command), as lengths or both as pixels, and run "
            "preprocessing again."
        ),
    )


def _role(sizes: Mapping[str, RecordedSize], role: str) -> RecordedSize:
    """Return the recorded size of ``role``, refusing a missing one or an unknown source."""
    size = sizes.get(role)
    if not isinstance(size, RecordedSize):
        raise ValueError(f"the recorded pixel sizes give no {role} size: {size!r}")
    if size.source not in (*_LENGTH_SOURCES, PIXELS, *_UNKNOWN_SOURCES):
        raise ValueError(f"the {role} pixel size has the unknown source {size.source!r}")
    return size


def _micrometres(size: RecordedSize) -> float | None:
    """Return a length's exact size in micrometres, None without one; refuse a size that is not."""
    if size.source not in _LENGTH_SOURCES:
        if size.value is not None:
            raise ValueError(f"the {size.role} pixel size has a value from source {size.source!r}")
        return None
    if isinstance(size.value, bool) or not isinstance(size.value, numbers.Real):
        raise ValueError(f"the {size.role} pixel size {size.value!r} is not a number")
    if not 0 < size.value < math.inf:
        raise ValueError(f"the {size.role} pixel size {size.value!r} is not positive and finite")
    value = size.micrometers()
    if value is None or not 0 < value < math.inf:
        raise ValueError(
            f"the {size.role} pixel size {size.value!r} {size.unit} is not a length in micrometres"
        )
    return value


def _partial_reason(x: RecordedSize, y: RecordedSize) -> str:
    """Say which axis is a length and which is not, and what to do."""
    words = {PIXELS: "stated as pixels", None: "unknown", "unknown": "unknown"}
    length, other = (x, y) if x.source in _LENGTH_SOURCES else (y, x)
    return (
        f"the pixel size is a length along {length.role} but {words[other.source]} along "
        f"{other.role}: a partial calibration is never completed or approximated, and pixels "
        "are never mixed with lengths. State both X and Y in calibration.csv (the 'calibrate' "
        "command), as lengths or both as pixels, and run preprocessing again."
    )
