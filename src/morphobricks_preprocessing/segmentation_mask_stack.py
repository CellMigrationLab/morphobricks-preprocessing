"""The labels a segmentation tool hands over, checked, and the time-lapse mask built plane by plane.

Split from :mod:`.segmentation_handoff`, which uses both and re-exports :data:`INT32_MAX`:

- :func:`checked_labels`: one 2D label plane checked against its image (size, integer type,
  0 to 2,147,483,647) and given as ``int32``; nothing is filled, rescaled or converted other
  than the integer width;
- :func:`stage_stack`: the mask of a time-lapse image (T > 1, #744), written to a temporary
  file beside its target, **one plane at a time**: one label plane per time point, in the
  order of the time points, each checked as it arrives and compressed straight into the file,
  so at most one plane is in memory whatever the number of time points. The file is a
  zlib-compressed ``int32`` TIFF with one page per time point and its axes named ``TYX``, the
  layout the mask step reads without a stated ``mask_axes`` (contract §15).

Labels are never linked across time points: each plane is the labels of its own time point.
"""

from __future__ import annotations

import os
import tempfile
from collections.abc import Callable, Iterable, Iterator
from pathlib import Path

import numpy as np
import tifffile

from .segmentation_record import SegmentationError

INT32_MAX = 2_147_483_647
"""The largest label every brick accepts (contract §15, §16)."""
_BIGTIFF_AT = 2**32 - 2**25
"""The uncompressed size from which tifffile itself writes a BigTIFF; used here too, because a
stack streamed plane by plane is compressed before its size is known."""


def checked_labels(labels: np.ndarray, shape: tuple[int, int], image: str) -> np.ndarray:
    """Return ``labels`` as an int32 array, or refuse them.

    Raises
    ------
    SegmentationError
        For labels that are not 2D, not ``shape``, floating point or complex, negative or
        above :data:`INT32_MAX`; ``image`` names the image (and the time point) refused.
    """
    array = np.asarray(labels)
    if array.ndim != 2:
        raise SegmentationError(
            f"The labels for {image} have {array.ndim} dimension(s); a mask is 2D (Y, X)."
        )
    if array.shape != tuple(shape):
        raise SegmentationError(
            f"The labels for {image} are {array.shape[0]} x {array.shape[1]} (Y x X) but the "
            f"image is {shape[0]} x {shape[1]}. Segment the image as it is; never resize a mask."
        )
    if array.dtype.kind not in "iub":
        raise SegmentationError(
            f"The labels for {image} are {array.dtype}; a mask holds integer labels (or "
            "boolean). Convert them yourself if they really are whole numbers."
        )
    low, high = int(array.min()), int(array.max())
    if low < 0:
        raise SegmentationError(f"The labels for {image} hold a negative value ({low}).")
    if high > INT32_MAX:
        raise SegmentationError(
            f"The labels for {image} hold {high}, above the limit {INT32_MAX:,} (int32) that "
            "every brick shares."
        )
    return array.astype(np.int32)


def stage_stack(
    target: Path,
    planes: Iterable[np.ndarray] | np.ndarray,
    count: int,
    shape: tuple[int, int],
    image: str,
) -> Path:
    """Write the ``count`` label planes of a time-lapse mask to a temporary file beside ``target``.

    ``planes`` is a ``(T, Y, X)`` array or any iterable of ``(Y, X)`` planes, one per time
    point in order; an iterable is read one plane at a time, as the file is written (a
    generator that segments each time point when asked keeps one plane in memory). The
    temporary file is ``.<name>.<random>.tmp`` in ``target``'s folder (created if missing), so
    the publish is one move on the same file system; the caller publishes or removes it.

    Returns
    -------
    Path
        The temporary file, finished and closed.

    Raises
    ------
    SegmentationError
        For an array that is not ``(count, Y, X)``, fewer or more planes than ``count``, or a
        plane :func:`checked_labels` refuses (naming its time point). The temporary file is
        removed on any failure, an interrupt too.
    """
    if isinstance(planes, np.ndarray) and (planes.ndim != 3 or planes.shape[0] != count):
        raise SegmentationError(
            f"The labels for {image} are {planes.shape}; this time-lapse needs one label plane "
            f"per time point, ({count}, Y, X)."
        )
    target.parent.mkdir(parents=True, exist_ok=True)
    handle, temporary = tempfile.mkstemp(
        prefix=f".{target.name}.", suffix=".tmp", dir=target.parent
    )
    os.close(handle)
    size = count * shape[0] * shape[1] * np.dtype(np.int32).itemsize
    given = iter(planes)
    try:
        tifffile.imwrite(
            temporary,
            _checked_planes(given, count, shape, image),
            shape=(count, *shape),
            dtype=np.int32,
            photometric="minisblack",
            compression="zlib",
            metadata={"axes": "TYX"},
            bigtiff=size >= _BIGTIFF_AT,
            # One thread: tifffile's compression pool reads the whole iterator before it writes
            # a page, which would hold every plane in memory (and segment them all first).
            maxworkers=1,
        )
        # Asked only once every page is written, so a generator's "done" comes after the last.
        if next(given, None) is not None:
            raise SegmentationError(
                f"More than {count} label planes were given for {image}, which has {count} "
                "time points: a time-lapse mask has one label plane per time point."
            )
    except BaseException:
        Path(temporary).unlink(missing_ok=True)
        raise
    return Path(temporary)


def _checked_planes(
    given: Iterator[np.ndarray], count: int, shape: tuple[int, int], image: str
) -> Iterator[np.ndarray]:
    """Yield exactly ``count`` checked planes, refusing fewer (more: :func:`stage_stack`)."""
    for t in range(count):
        plane = next(given, None)
        if plane is None:
            raise SegmentationError(
                f"Only {t} label plane(s) were given for {image}, which has {count} time "
                "points: a time-lapse mask has one label plane per time point."
            )
        yield checked_labels(plane, shape, f"{image} (time point {t + 1} of {count})")


def time_points(
    segment: Callable[[int], np.ndarray],
    count: int,
    progress: Callable[[int, int], None] | None = None,
) -> Iterator[np.ndarray]:
    """Yield ``segment(t)`` for each time point ``t`` in order, computed only when asked.

    Given to :func:`.segmentation_handoff.write_mask` as a time-lapse's labels, it segments one
    time point as each page is written. ``progress(done, count)`` is called before each time
    point and once after the last.
    """
    for t in range(count):
        if progress is not None:
            progress(t, count)
        yield segment(t)
    if progress is not None:
        progress(count, count)


def time_lapse_note(count: int) -> str:
    """Return what the record says of a time-lapse mask written: its planes, never linked."""
    return (
        f"{count} time points, one label plane each, each segmented on its own: labels are "
        "not linked across time points (not tracks)"
    )
