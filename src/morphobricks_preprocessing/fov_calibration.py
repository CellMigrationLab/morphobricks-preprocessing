"""One image's pixel calibration as a provider is given it: calibration version 1, read once.

MorphoFeature gives each provider the pixel size of the image it measures, per axis and already in
micrometres, with the source the run recorded for it (owner decisions of 2 November 2026)::

    {"version": 1,
     "y": {"size_um": 0.65, "source": "header"},
     "x": {"size_um": 0.65, "source": "stated"}}

``source`` is ``"header"`` or ``"stated"`` with a positive finite ``size_um``, ``"pixels"`` (stated
as deliberately uncalibrated) without one, or None (nothing gives the size) without one.
:func:`read_fov_calibration` is the one reader of that mapping for every brick, and
:func:`recorded_fov_calibration` makes the same value from ``RunInputs.pixel_sizes``.

**The reader reports; the caller decides.** :attr:`FovCalibration.status` says what was found:

- :data:`LENGTH`: both axes have a size, kept **exact**. Whether they are square is
  :func:`.pixel_shapes.square_pixels`; they are never averaged (Spec register CAL-016);
- :data:`PIXELS`: both axes are stated as pixels;
- :data:`UNKNOWN`: no axis has a size and nothing gives the size of at least one. An unknown size
  never blocks unless the brick declares that it needs one (CAL-011), so some bricks measure in
  pixels and record it as unknown, and a brick that picks its settings by the unit refuses
  (CAL-017);
- :data:`PARTIAL`: one axis has a size and the other has none (every brick refuses it);
- :data:`ABSENT`: no calibration was given at all (None: arrays with nothing said about them).

Unknown and absent are never turned into stated pixels, nor into a size of 1. A mapping that is not
a calibration (another shape or version, a size that is not positive and finite, a size its source
does not allow, two sizes whose product is not a normal float64) is a :class:`FovCalibrationError`.

The package exports this module as the namespace ``morphobricks_preprocessing.fov_calibration``::

    from morphobricks_preprocessing import fov_calibration

    found = fov_calibration.read_fov_calibration(calibration)
    if found.status in (fov_calibration.PARTIAL, fov_calibration.UNKNOWN):  # this brick's rule
        raise MyBrickError(found.reason)  # the brick's own coded refusal
"""

from __future__ import annotations

import math
import numbers
import sys
from collections.abc import Mapping
from dataclasses import dataclass

from .physical_sizes import UnsupportedUnitError, to_micrometers
from .pixel_shapes import PARTIAL, UNKNOWN, square_pixels
from .recorded_sizes import HEADER, PIXELS, STATED, RecordedSize

__all__ = [
    "ABSENT",
    "FOV_CALIBRATION_STATUSES",
    "FOV_CALIBRATION_VERSION",
    "LENGTH",
    "PARTIAL",
    "PIXELS",
    "UNKNOWN",
    "FovCalibration",
    "FovCalibrationError",
    "read_fov_calibration",
    "recorded_fov_calibration",
]

FOV_CALIBRATION_VERSION = 1
"""The version of the mapping :func:`read_fov_calibration` reads (the integer 1 only)."""

LENGTH = "length"
ABSENT = "absent"
FOV_CALIBRATION_STATUSES = (LENGTH, PIXELS, UNKNOWN, PARTIAL, ABSENT)
"""What :attr:`FovCalibration.status` can say (module docstring)."""

_LENGTH_SOURCES = (HEADER, STATED)
_SOURCES = (*_LENGTH_SOURCES, PIXELS, None)
_SHAPE = (
    '{"version": 1, "y": {"size_um", "source"}, "x": {"size_um", "source"}} with sizes in '
    "micrometres"
)
_STATE_BOTH = (
    "State both X and Y in calibration.csv (the 'calibrate' command), as lengths or both as "
    "pixels, and run preprocessing again."
)


class FovCalibrationError(ValueError):
    """A value that is not a calibration; the caller raises its own coded error with the message."""


@dataclass(frozen=True)
class FovCalibration:
    """What is known of one image's pixel size.

    Checked when it is made, so one built directly is held to the same rules as a mapping.

    Attributes
    ----------
    y_um, x_um
        The exact size of one pixel step in micrometres, or None without one.
    y_source, x_source
        ``"header"`` or ``"stated"`` with a size, ``"pixels"`` without; None when nothing gives it.
    given
        False only when no calibration was given at all (:data:`ABSENT`).

    Raises
    ------
    FovCalibrationError
        For an unknown source, a size its source does not allow or that is not positive and
        finite, sizes whose product is not a normal float64, or a size or source with ``given``
        False.
    """

    y_um: float | None = None
    x_um: float | None = None
    y_source: str | None = None
    x_source: str | None = None
    given: bool = True

    def __post_init__(self) -> None:
        """Refuse what is not a calibration; store the sizes as float."""
        y = _checked_size(self.y_um, self.y_source, "y")
        x = _checked_size(self.x_um, self.x_source, "x")
        if not self.given and (self.y_source, self.x_source) != (None, None):
            raise FovCalibrationError("a calibration that was not given has no size and no source")
        if y is not None and x is not None and not sys.float_info.min <= y * x < math.inf:
            raise FovCalibrationError(
                f"pixel sizes Y {y!r} um and X {x!r} um: their product is not a normal float64, "
                "so lengths and areas would underflow or overflow"
            )
        object.__setattr__(self, "y_um", y)
        object.__setattr__(self, "x_um", x)

    @property
    def status(self) -> str:
        """What was found, one of :data:`FOV_CALIBRATION_STATUSES` (module docstring)."""
        if not self.given:
            return ABSENT
        sizes = (self.y_um is not None, self.x_um is not None)
        if any(sizes):
            return LENGTH if all(sizes) else PARTIAL
        return PIXELS if self.y_source == self.x_source == PIXELS else UNKNOWN

    @property
    def size_um(self) -> tuple[float, float] | None:
        """``(Y, X)`` in micrometres, exact, for :data:`LENGTH`; None for every other status."""
        return None if self.y_um is None or self.x_um is None else (self.y_um, self.x_um)

    @property
    def square(self) -> bool | None:
        """Whether two sizes are square (:func:`.pixel_shapes.square_pixels`), else None."""
        return None if self.size_um is None else square_pixels(*self.size_um)

    @property
    def reason(self) -> str | None:
        """Why there is no usable size and what to do, for a caller that refuses; else None.

        A sentence for :data:`UNKNOWN`, :data:`PARTIAL` and :data:`ABSENT`.
        """
        if self.status == ABSENT:
            return f"no calibration was given: the pixel size is not known. Give {_SHAPE}."
        if self.status == PARTIAL:
            known, other = ("Y", self.x_source) if self.x_um is None else ("X", self.y_source)
            return (
                f"partial calibration: {known} has a size but the other axis "
                f"{'is stated as pixels' if other else 'has no size'}. {_STATE_BOTH}"
            )
        if self.status == UNKNOWN:
            axes = (("Y", self.y_source), ("X", self.x_source))
            named = " and ".join(name for name, source in axes if source is None)
            return f"unknown pixel size: nothing gives the {named} size. {_STATE_BOTH}"
        return None

    def as_mapping(self) -> dict[str, object] | None:
        """Return the calibration version 1 mapping, as a provider is given it.

        None for :data:`ABSENT`. An axis nothing gives keeps the source None.
        """
        if not self.given:
            return None
        return {
            "version": FOV_CALIBRATION_VERSION,
            "y": {"size_um": self.y_um, "source": self.y_source},
            "x": {"size_um": self.x_um, "source": self.x_source},
        }


def read_fov_calibration(value: Mapping[str, object] | None) -> FovCalibration:
    """Return what a calibration version 1 mapping says of one image's pixel size.

    Parameters
    ----------
    value
        The mapping (module docstring), or None when no calibration was given.

    Returns
    -------
    FovCalibration
        The exact sizes, their sources and the :attr:`~FovCalibration.status`. An unknown, partial
        or absent size is reported, never refused here: the caller applies its brick's rule.

    Raises
    ------
    FovCalibrationError
        For a value that is not a calibration (module docstring).
    """
    if value is None:
        return FovCalibration(given=False)
    if not isinstance(value, Mapping):
        raise FovCalibrationError(
            f"a calibration must be a mapping, {_SHAPE}; got {type(value).__name__}"
        )
    if set(value) != {"version", "y", "x"}:
        raise FovCalibrationError(
            f"a calibration must be {_SHAPE}; got the fields {sorted(value, key=str)}"
        )
    version = value["version"]
    if type(version) is not int or version != FOV_CALIBRATION_VERSION:
        raise FovCalibrationError(f"calibration version {version!r}; version 1 is read")
    (y_um, y_source), (x_um, x_source) = _axis(value["y"], "y"), _axis(value["x"], "x")
    return FovCalibration(y_um, x_um, y_source, x_source)


def recorded_fov_calibration(sizes: Mapping[str, RecordedSize]) -> FovCalibration:
    """Return what a run records of one image's pixel size, as a provider is given it.

    Parameters
    ----------
    sizes
        The recorded sizes by role, as ``RunInputs.pixel_sizes(fov)`` returns them; only
        ``"Y"`` and ``"X"`` are read.

    Returns
    -------
    FovCalibration
        Its :meth:`FovCalibration.as_mapping` is the provider's mapping. A source recorded as
        ``"unknown"`` (version 7) is None there, as calibration version 1 writes it.

    Raises
    ------
    FovCalibrationError
        For a size that cannot be converted to micrometres, or a missing role.
    """
    found = {}
    for axis in ("y", "x"):
        size = sizes.get(axis.upper())
        if not isinstance(size, RecordedSize):
            raise FovCalibrationError(f"the recorded sizes give no {axis.upper()} size: {size!r}")
        try:
            value = to_micrometers(size.value, size.unit)
        except (UnsupportedUnitError, ValueError) as error:
            raise FovCalibrationError(f"the {axis.upper()} pixel size: {error}") from error
        found[f"{axis}_um"] = value
        found[f"{axis}_source"] = None if size.source == UNKNOWN else size.source
    return FovCalibration(**found)


def _axis(entry: object, axis: str) -> tuple[object, object]:
    """Return one axis entry's size and source, unchecked, or refuse its shape."""
    if not isinstance(entry, Mapping) or set(entry) != {"size_um", "source"}:
        raise FovCalibrationError(
            f"calibration {axis} must be {{'size_um', 'source'}}, not {entry!r}"
        )
    return entry["size_um"], entry["source"]


def _checked_size(size: object, source: object, axis: str) -> float | None:
    """Return one axis's size as float (None without one), or refuse the size or its source."""
    if not isinstance(source, str | None) or source not in _SOURCES:
        raise FovCalibrationError(f"calibration {axis}: source {source!r} is not one of {_SOURCES}")
    if source not in _LENGTH_SOURCES:
        if size is not None:
            raise FovCalibrationError(f"calibration {axis}: a size from source {source!r}")
        return None
    if isinstance(size, bool) or not isinstance(size, numbers.Real) or not 0 < size < math.inf:
        raise FovCalibrationError(
            f"calibration {axis}: size_um must be a positive finite number in micrometres "
            f"(source {source!r}), not {size!r}"
        )
    try:
        return float(size)
    except OverflowError as error:
        raise FovCalibrationError(f"calibration {axis}: size_um {size!r} is too large") from error
