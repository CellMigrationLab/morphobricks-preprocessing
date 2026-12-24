"""The words of :func:`.planes.check_planes` about planes over the memory limit.

Moved from :mod:`.planes`, with :func:`format_bytes`. What to do is completed for a run and for a
conversion by :mod:`.over_limit_advice`.
"""

from __future__ import annotations

from typing import TYPE_CHECKING

from .codec_bounds import FIX
from .validation import ValidationIssue, error, plural, warning

if TYPE_CHECKING:
    from .planes import PlaneLayout


def _blocks_issue(
    blocked: list[tuple[str, PlaneLayout]], memory_limit: int, measure: bool
) -> ValidationIssue:
    """Return the warning naming images whose planes are read in blocks."""
    largest = format_bytes(max(layout.memory_estimate for _, layout in blocked))
    images, limit = plural(len(blocked), "image"), format_bytes(memory_limit)
    if measure:
        message = (
            f"The planes of {images} are too large to measure whole "
            f"within the limit of {limit}: one channel and its histogram "
            f"would need up to {largest}, so blocks are read (exactly the same "
            "histograms). Reading all channels without a histogram needs another amount."
        )
    else:
        message = (
            f"The planes of {images} are too large to read whole within the limit of {limit}: "
            f"one plane would need up to {largest}, so blocks are read (exactly the same pixels)."
        )
    return warning(
        "planes_read_in_blocks",
        message,
        [rel for rel, _ in blocked],
        "Nothing needs to be done. To read the planes whole, which is faster, raise "
        f"the memory limit to {largest} or more if this computer has enough memory.",
    )


def _too_large(images: list[tuple[str, PlaneLayout]], memory_limit: int) -> str:
    """Return ``"2 images are too large to open within ..., because each was saved"``."""
    need = format_bytes(max(layout.min_memory_estimate for _, layout in images))
    one = len(images) == 1
    return (
        f"{plural(len(images), 'image')} {'is' if one else 'are'} too large to open within the "
        f"memory limit of {format_bytes(memory_limit)} ({need} needed), because "
        f"{'it' if one else 'each'} was saved"
    )


def _over_issue(over: list[tuple[str, PlaneLayout]], memory_limit: int) -> ValidationIssue:
    """Return the error naming images whose planes cannot be read within the limit at all."""
    whole = all(layout.blocking is None for _, layout in over)
    return error(
        "plane_over_memory_limit",
        f"{_too_large(over, memory_limit)} "
        f"{'compressed in one piece' if whole else 'in very large pieces'}.",
        [rel for rel, _ in over],
        "Raise the memory limit if this computer has enough memory, or save the "
        "images again as tiled or uncompressed TIFF files or as OME-Zarr with smaller "
        "chunks.",
    )


def _codec_issue(refused: list[tuple[str, PlaneLayout]], memory_limit: int) -> ValidationIssue:
    """Return the error naming images over the limit whose codec has no measured bound."""
    codecs = sorted({layout.unbounded_codec for _, layout in refused})
    return error(
        "compression_not_bounded",
        f"{_too_large(refused, memory_limit)} with {', '.join(codecs)}, which is only read whole.",
        [rel for rel, _ in refused],
        f"{FIX} Or raise the memory limit so that their planes are read whole, if this "
        "computer has enough memory.",
    )


def format_bytes(n: int) -> str:
    """Return a size such as ``"1.5 GiB"`` for messages."""
    if n < 1024:
        return f"{n:,} bytes"
    size = n / 1024
    for unit in ("KiB", "MiB"):
        if size < 1024:
            return f"{size:.1f} {unit}"
        size /= 1024
    return f"{size:.1f} GiB"
