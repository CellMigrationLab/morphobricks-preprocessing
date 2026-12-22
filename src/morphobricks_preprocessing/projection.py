"""Z projections as pure arithmetic: the method, the output type and the running plane.

A recorded projection copy (issue #176) turns a Z-stack into a 2-D image, one (t, c) at a
time, with the maximum, the mean or the sum of its slices. This module decides what that
arithmetic is and never reads or writes a file:

- :class:`Projection` is the request: a method and an optional slice range.
- :func:`projection_dtype` gives the output pixel type, decided only by the input type, the
  method and the number of slices (never by the data), with the arithmetic that makes the
  result exact. A projection that could not be exact is refused here, before any pixel is
  read: nothing wraps, nothing clips.
- :class:`PlaneAccumulator` adds slices, in ascending order, into one running plane. The
  order is fixed, so the bytes are deterministic.
- :func:`project_stack` does it for a stack already in memory, for any brick: the same values and
  type as a projected copy.

The output type (``Z`` slices of the input type in the column, summed or averaged exactly):

========================  =======  =======================  =========
Input                     max      sum                      mean
========================  =======  =======================  =========
uint8, uint16             same     uint32 (exact integer)   float64
int8, int16               same     int32 (exact integer)    float64
uint32, int32             same     float64 (exact integer)  float64
float32, float64          same     float64                  float64
int64, uint64             refused  refused                  refused
========================  =======  =======================  =========

A NaN in a slice makes that pixel NaN; infinities are kept. A finite input that sums to
infinity, or an infinity added to its opposite, is refused (``projection_overflow`` and
``projection_undefined``), never written.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Literal

import numpy as np

COPY_FOLDER_PREFIX = "projected_"
"""The beginning of the name of a folder of projected copies the notebook writes in the output
folder (``projected_max``, ``projected_mean_z2-5_zarr``: ``notebook_projection.copies_folder``).
Here, outside the notebook, so that :mod:`.log_target` protects it without a UI import."""

METHODS = ("max", "mean", "sum")
"""The projection methods, in the order they are listed to the user."""

EXACT_FLOAT_INTEGER = 2**53
"""The largest integer a float64 holds exactly together with every integer below it."""

_SPECIAL_NAN = 1
_SPECIAL_INF = 2

FLAG_BLOCK_PIXELS = 2**15
"""The most pixels whose special-value flags are worked out at once (issue #435).

The NaN and infinity flags of a float sum or mean are set, and checked, block by block, so
their temporary masks are bounded by this size and not by the plane's."""

SCRATCH_BYTES = 2**18
"""The bytes one projection may use besides its whole planes (issue #435): the flag masks of
one block (at most 4 bytes per pixel of :data:`FLAG_BLOCK_PIXELS`, 128 KiB), NumPy's casting
buffer of an addition into a wider type (8192 items of at most 8 bytes, 64 KiB) and the
array headers. It is an upper bound with about 2x headroom: the review of PR #694 measured
these temporaries at 100 to 126 KiB. :meth:`ProjectionDtype.working_nbytes` counts it for every
projection."""

_INTEGER_SUM_OUTPUT = {
    "uint8": "uint32",
    "uint16": "uint32",
    "int8": "int32",
    "int16": "int32",
    "uint32": "float64",
    "int32": "float64",
}
"""The type an exact integer sum is written in, by input type."""

_INTEGER_ACCUMULATOR = {"u": "uint64", "i": "int64"}
_FLOAT_INPUTS = frozenset({"float32", "float64"})
_INTEGER_INPUTS = frozenset(_INTEGER_SUM_OUTPUT)


class ProjectionRefused(ValueError):  # noqa: N818 (a refusal, named for what it says)
    """Raised when a projection cannot be made exactly; ``code`` is the refusal's code."""

    def __init__(self, code: str, message: str) -> None:
        """Keep the code with the plain-language message."""
        super().__init__(message)
        self.code = code


@dataclass(frozen=True)
class Projection:
    """What the user asked for: a method and, optionally, the slices to use.

    Attributes
    ----------
    method
        ``"max"``, ``"mean"`` or ``"sum"``. There is no default.
    z_range
        ``(start, stop)``, zero-based and half-open, the same for every image; None for
        every slice.
    """

    method: Literal["max", "mean", "sum"]
    z_range: tuple[int, int] | None = None

    def __post_init__(self) -> None:
        """Refuse a method or range that makes no sense, before anything is read."""
        if self.method not in METHODS:
            raise ValueError(
                "--project needs a method: max, mean or sum. There is no default: choose "
                f"the one that fits your analysis (got {self.method!r})."
            )
        if self.z_range is None:
            return
        bounds = tuple(self.z_range)
        valid = len(bounds) == 2 and all(type(b) is int for b in bounds)
        if not valid or not 0 <= bounds[0] < bounds[1]:
            raise ValueError(
                f"The slice range must be two whole numbers START:STOP with 0 <= START < STOP "
                f"(zero-based, STOP excluded), not {self.z_range!r}."
            )
        object.__setattr__(self, "z_range", bounds)

    def resolve(self, size: int) -> tuple[int, int]:
        """Return the slices ``(start, stop)`` used for an image with ``size`` slices.

        Raises
        ------
        ValueError
            If the range reaches past the image (a range is never shortened to fit).
        """
        if self.z_range is None:
            return 0, size
        start, stop = self.z_range
        if stop > size:
            raise ValueError(f"the slice range {start}:{stop} does not fit {size} slices")
        return start, stop


@dataclass(frozen=True)
class ProjectionDtype:
    """How one (input type, method, slice count) is computed and written.

    Attributes
    ----------
    method
        The projection method.
    source_dtype
        The input type's name.
    output_dtype
        The type of the written plane.
    accumulator_dtype
        The type the running plane is held in.
    slices
        The slice count this was decided for.
    max_slices
        The most slices the type holds exactly, or None for a maximum.
    dtype_rule
        One line saying how the type was decided, recorded with the copy.
    rounding
        ``"none"``, ``"float64, one division"`` or ``"float64 addition, z ascending"``.
    significant_bits_dropped
        Why the source's significant bits are not kept, or None when they are.
    """

    method: str
    source_dtype: str
    output_dtype: np.dtype
    accumulator_dtype: np.dtype
    slices: int
    max_slices: int | None
    dtype_rule: str
    rounding: str
    significant_bits_dropped: str | None

    def working_nbytes(self, plane_shape: tuple[int, int]) -> int:
        """Return the bytes one projection holds at its peak.

        That is one input plane, the running plane, the output plane when it is another
        type than the running one, a one-byte flag per pixel for floats added up, and
        :data:`SCRATCH_BYTES` for the temporaries of the arithmetic (issue #435: the flags'
        masks are made block by block, never for the whole plane at once).
        """
        pixels = int(plane_shape[0]) * int(plane_shape[1])
        total = np.dtype(self.source_dtype).itemsize + self.accumulator_dtype.itemsize
        if self.output_dtype != self.accumulator_dtype:
            total += self.output_dtype.itemsize
        if self.source_dtype in _FLOAT_INPUTS and self.method != "max":
            total += 1
        return pixels * total + SCRATCH_BYTES


def _slice_bound(dtype: np.dtype, low: int, high: int) -> int:
    """Return the most slices of ``dtype`` whose sum stays inside ``low``..``high``."""
    info = np.iinfo(dtype)
    bound = high // int(info.max)
    if info.min < 0:
        bound = min(bound, low // int(info.min))
    return bound


def _refuse_pixel_type(dtype: np.dtype) -> ProjectionRefused:
    """Return the refusal of a pixel type no copy can hold."""
    return ProjectionRefused(
        "cannot_convert_pixel_type",
        f"The pixel type {dtype} cannot be projected: an OME-TIFF copy cannot hold 64-bit "
        "integers, and pixel values are never changed to fit.",
    )


def _refuse_inexact(method: str, dtype: str, slices: int, bound: int) -> ProjectionRefused:
    """Return the refusal of a sum or mean that could not be exact."""
    return ProjectionRefused(
        "projection_cannot_be_exact",
        f"{method.capitalize()} of {slices} slices of {dtype} images can exceed what the copy "
        f"holds exactly (at most {bound} slices); nothing was written.",
    )


def projection_dtype(dtype: np.dtype | str, method: str, slices: int) -> ProjectionDtype:
    """Decide the output type of a projection, and refuse one that could not be exact.

    Parameters
    ----------
    dtype
        The input pixel type.
    method
        ``"max"``, ``"mean"`` or ``"sum"``.
    slices
        How many slices are projected (at least 1).

    Returns
    -------
    ProjectionDtype

    Raises
    ------
    ProjectionRefused
        ``cannot_convert_pixel_type`` for a type outside the table (64-bit integers among
        them), ``projection_cannot_be_exact`` when the worst case (the type's extreme times
        ``slices``) could not be held exactly.
    ValueError
        For an unknown method or fewer than one slice.
    """
    dtype = np.dtype(dtype).newbyteorder("=")
    name = dtype.name
    if method not in METHODS:
        raise ValueError(f"unknown projection method {method!r}")
    if type(slices) is not int or slices < 1:
        raise ValueError(f"a projection needs at least one slice, not {slices!r}")
    if name not in _INTEGER_INPUTS | _FLOAT_INPUTS:
        raise _refuse_pixel_type(dtype)
    float64 = np.dtype("float64")
    if method == "max":
        return ProjectionDtype(
            method, name, dtype, dtype, slices, None, f"max {name}->{name}", "none", None
        )
    reason = (
        "a sum can exceed the range the source's significant bits describe"
        if method == "sum"
        else "a mean is not an integer of the range the source's significant bits describe"
    )
    if name in _FLOAT_INPUTS:
        return ProjectionDtype(
            method,
            name,
            float64,
            float64,
            slices,
            None,
            f"{method} {name}->float64",
            "float64 addition, z ascending",
            reason,
        )
    return _integer_dtype(dtype, method, slices, reason)


def _integer_dtype(dtype: np.dtype, method: str, slices: int, reason: str) -> ProjectionDtype:
    """Decide the type of an integer sum or mean (exact, or refused)."""
    name = dtype.name
    float64 = np.dtype("float64")
    held = np.dtype(_INTEGER_ACCUMULATOR[dtype.kind])
    if method == "sum":
        output = np.dtype(_INTEGER_SUM_OUTPUT[name])
        if output.kind == "f":
            low, high = -EXACT_FLOAT_INTEGER, EXACT_FLOAT_INTEGER
            what = f"sum {name}->float64 exact integer within 2**53"
        else:
            info = np.iinfo(output)
            low, high = int(info.min), int(info.max)
            held, what = output, f"sum {name}->{output.name} exact"
        rounding = "none"
    else:
        output = float64
        low, high = -EXACT_FLOAT_INTEGER, EXACT_FLOAT_INTEGER
        what = f"mean {name}->float64 exact integer sum within 2**53, divided once"
        rounding = "float64, one division"
    bound = _slice_bound(dtype, low, high)
    if slices > bound:
        raise _refuse_inexact(method, name, slices, bound)
    return ProjectionDtype(
        method, name, output, held, slices, bound, f"{what}, bound Z<={bound}", rounding, reason
    )


class PlaneAccumulator:
    """Add the slices of one (t, c) into a running plane and give the projection.

    Parameters
    ----------
    plane_shape
        ``(rows, columns)`` of every slice.
    dtype
        The input pixel type; a slice of another type is refused, never cast.
    method
        ``"max"``, ``"mean"`` or ``"sum"``.
    slices
        How many slices will be added.

    Raises
    ------
    ProjectionRefused
        As :func:`projection_dtype`.
    """

    def __init__(
        self, plane_shape: tuple[int, int], dtype: np.dtype | str, method: str, slices: int
    ) -> None:
        """Decide the arithmetic and start the running plane."""
        self.rule = projection_dtype(dtype, method, slices)
        self._shape = (int(plane_shape[0]), int(plane_shape[1]))
        self._source = np.dtype(self.rule.source_dtype)
        self._count = 0
        self._running: np.ndarray | None = None
        self._special: np.ndarray | None = None
        self._result: np.ndarray | None = None
        if self.rule.source_dtype in _FLOAT_INPUTS and method != "max":
            self._special = np.zeros(self._shape, dtype=np.uint8)

    def add(self, plane: np.ndarray) -> None:
        """Add the next slice (ascending z).

        Raises
        ------
        ValueError
            If the slice has another shape or type than declared, or more slices than
            declared are added.
        """
        plane = np.asarray(plane)
        if plane.dtype != self._source or plane.shape != self._shape:
            raise ValueError(
                f"a slice is {plane.shape} {plane.dtype}, not {self._shape} {self._source} "
                "as declared"
            )
        self._check_room()
        self._add_piece((slice(None), slice(None)), plane)
        self._count += 1

    def add_block(self, y: int, x: int, pixels: np.ndarray) -> None:
        """Add one block of the current slice at row ``y``, column ``x`` (ascending z).

        The same arithmetic as :meth:`add`, a block at a time, so a slice read in blocks
        (:class:`.plane_blocks.Block`) is never held whole: the result is the same, byte for
        byte. Call :meth:`end_slice` after the slice's last block; the blocks of one slice
        must cover it once.

        Raises
        ------
        ValueError
            If the block has another type than declared, lies outside the plane, or more
            slices than declared are added.
        """
        pixels = np.asarray(pixels)
        rows, columns = self._shape
        if pixels.dtype != self._source or pixels.ndim != 2:
            raise ValueError(f"a block is {pixels.ndim}-D {pixels.dtype}, not 2-D {self._source}")
        height, width = pixels.shape
        if y < 0 or x < 0 or y + height > rows or x + width > columns:
            raise ValueError(f"a block at ({y}, {x}) of {pixels.shape} is outside {self._shape}")
        self._check_room()
        self._add_piece((slice(y, y + height), slice(x, x + width)), pixels)

    def end_slice(self) -> None:
        """Count the slice whose blocks :meth:`add_block` just added."""
        self._check_room()
        self._count += 1

    def _check_room(self) -> None:
        if self._count >= self.rule.slices:
            raise ValueError(f"more than the declared {self.rule.slices} slices were added")

    def _add_piece(self, place: tuple[slice, slice], piece: np.ndarray) -> None:
        """Add ``piece`` of the current slice at ``place`` of the running plane."""
        if self._special is not None:
            flags = self._special[place]
            for block in _blocks(piece.shape):
                flags[block] |= np.isnan(piece[block]).astype(np.uint8) * _SPECIAL_NAN
                flags[block] |= np.isinf(piece[block]).astype(np.uint8) * _SPECIAL_INF
        if self._running is None:
            self._running = np.zeros(self._shape, dtype=self.rule.accumulator_dtype)
        running = self._running[place]
        if self.rule.method == "max":
            if self._count == 0:
                running[...] = piece
            else:
                np.maximum(running, piece, out=running)
        else:
            # An infinity from finite numbers is found and refused in result(), not warned.
            with np.errstate(over="ignore", invalid="ignore"):
                np.add(running, piece, out=running, casting="safe")

    def result(self) -> np.ndarray:
        """Return the projected plane, in the output type.

        The plane is made once; every later call returns that same plane, so a mean is
        never divided twice (issue #434).

        Raises
        ------
        ValueError
            If fewer slices than declared were added.
        ProjectionRefused
            ``projection_overflow`` or ``projection_undefined`` for a float sum the
            arithmetic made infinite or undefined from finite numbers.
        """
        if self._running is None or self._count != self.rule.slices:
            raise ValueError(f"{self._count} of {self.rule.slices} declared slices were added")
        if self._result is not None:
            return self._result
        running = self._running
        if self._special is not None:
            self._check_floats(running)
        if self.rule.method == "mean":
            if running.dtype != self.rule.output_dtype:
                running = running.astype(self.rule.output_dtype)
            running /= self.rule.slices
        elif running.dtype != self.rule.output_dtype:
            running = running.astype(self.rule.output_dtype)
        self._result = running
        return running

    def _check_floats(self, running: np.ndarray) -> None:
        """Refuse a float sum that is infinite or undefined without an input to explain it."""
        overflow = undefined = 0
        for block in _blocks(self._shape):
            special, total = self._special[block], running[block]
            overflow += int(np.count_nonzero(np.isinf(total) & ((special & _SPECIAL_INF) == 0)))
            undefined += int(np.count_nonzero(np.isnan(total) & ((special & _SPECIAL_NAN) == 0)))
        if overflow:
            raise ProjectionRefused(
                "projection_overflow",
                f"The sum overflows to infinity (float64) at {overflow} pixels.",
            )
        if undefined:
            raise ProjectionRefused(
                "projection_undefined",
                f"The sum adds an infinity to its opposite at {undefined} pixels, "
                "which is undefined.",
            )


def _blocks(shape: tuple[int, int]) -> list[tuple[slice, slice]]:
    """Return the blocks of a plane, in order, each of at most :data:`FLAG_BLOCK_PIXELS`."""
    rows, columns = shape
    width = max(1, min(columns, FLAG_BLOCK_PIXELS))
    height = max(1, FLAG_BLOCK_PIXELS // width)
    return [
        (slice(y, y + height), slice(x, x + width))
        for y in range(0, rows, height)
        for x in range(0, columns, width)
    ]


def project_stack(stack: np.ndarray, method: str, *, axis: int) -> np.ndarray:
    """Project one axis of an array in memory, as a projected copy of it would be.

    The arithmetic is :class:`PlaneAccumulator`'s, the one ``convert --project`` uses, so a brick
    given an array gets what a run on the projected copy of the same pixels reads.

    Parameters
    ----------
    stack
        The array, with at least three axes (Z and a plane; any others, such as channels, are
        kept). It is only read.
    method
        ``"max"``, ``"mean"`` or ``"sum"``.
    axis
        The axis to project (Z). It is never guessed. For a range of slices, give that part of
        the array.

    Returns
    -------
    numpy.ndarray
        A new array without ``axis``, the other axes in their order, in the type of the table in
        the module's docstring (a mean, and a sum of floats, is float64).

    Raises
    ------
    ProjectionRefused
        ``cannot_convert_pixel_type`` (64-bit integers among others),
        ``projection_cannot_be_exact``, ``projection_overflow`` or ``projection_undefined``, as for
        a projected copy.
    TypeError
        If ``stack`` is not a plain NumPy array (a masked array's mask would be ignored), or
        ``axis`` is not one integer (a boolean is not one).
    ValueError
        For an unknown method, an axis the array does not have, fewer than three axes or no slice.
    """
    if not isinstance(stack, np.ndarray) or isinstance(stack, np.ma.MaskedArray):
        raise TypeError(f"a stack must be a plain NumPy array, not {type(stack).__name__}")
    if isinstance(axis, bool | np.bool_) or not isinstance(axis, int | np.integer):
        raise TypeError(f"axis must be one integer, not {axis!r}")
    if stack.ndim < 3:
        raise ValueError(f"a stack needs Z and a plane, at least 3 axes, not shape {stack.shape}")
    slices = np.moveaxis(stack, axis, 0)
    kept = slices.shape[1:]
    # The arithmetic is per pixel, so the kept axes are one plane of (all but the last, last).
    plane_shape = (int(np.prod(kept[:-1], dtype=np.int64)), kept[-1])
    running = PlaneAccumulator(plane_shape, stack.dtype, method, len(slices))
    native = stack.dtype.newbyteorder("=")
    for plane in slices:
        running.add(plane.reshape(plane_shape).astype(native, copy=False))
    return running.result().reshape(kept)
