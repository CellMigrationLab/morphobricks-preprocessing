"""Name, before a run, the OME-Zarr images whose chunks are too large for windowed reads (v0.10.1).

A later brick reads a large image in windows through ``RunInputs.window_reader``
(:mod:`.window_reader`), which decodes every OME-Zarr chunk a window touches whole and keeps
the chunks it decoded in a cache. A store in one chunk per plane (as ``convert --store
ome-zarr`` wrote before v0.10.1) is read whole for every window: preprocessing itself reads it
fine (its planes in blocks of rows), so nothing failed before the later brick's first window.

:func:`check_window_chunks` works out from the headers the least a window reader needs for any
window of each OME-Zarr image (:func:`.windows.smallest_window_memory`: a window of one pixel,
read through a cache that holds one chunk, the least that keeps a chunk for the next window)
and warns, ``chunks_too_large_for_windows``, when it is over the memory limit. The reader
refuses the same store when it is opened with a cache that leaves no room for it
(:class:`.window_reader.WindowReader`), with the same advice (:data:`.windows.CHUNK_FIX`).
TIFF images are not checked here: their strips and tiles have their own refusals
(``plane_over_memory_limit``, issue #356).
"""

from __future__ import annotations

import logging
import os
from collections.abc import Mapping
from pathlib import Path

from .axes import AxisMapping, AxisReview
from .plane_errors import PlaneReadError
from .planes import DEFAULT_MEMORY_LIMIT, format_bytes
from .validation import ValidationIssue, plural, warning
from .windows import CHUNK_FIX, _source, smallest_window_memory
from .zarr_input import is_zarr_store

logger = logging.getLogger(__name__)

CODE = "chunks_too_large_for_windows"


def window_chunk_need(
    path: str | os.PathLike, mapping: AxisMapping, memory_limit: int = DEFAULT_MEMORY_LIMIT
) -> int | None:
    """Return the least working memory of a window read of an OME-Zarr image, from its header.

    A window of one pixel through a window reader whose cache holds one chunk; None for a
    TIFF image.

    Raises
    ------
    PlaneReadError
        If the image cannot be read under ``mapping``.
    """
    if not is_zarr_store(path):
        return None
    with _source(path, mapping, memory_limit) as source:
        return smallest_window_memory(source, source.layout.blocking.piece_nbytes)


def check_window_chunks(
    experiment_root: str | os.PathLike,
    review: AxisReview | Mapping[str, AxisMapping],
    *,
    memory_limit: int = DEFAULT_MEMORY_LIMIT,
) -> list[ValidationIssue]:
    """Warn about OME-Zarr images that no window reader can read within ``memory_limit``.

    Parameters
    ----------
    experiment_root
        The experiment folder.
    review
        The axis review, or its per-file mappings keyed by relative path.
    memory_limit
        The working-memory limit of one read, in bytes.

    Returns
    -------
    list of ValidationIssue
        One warning, ``chunks_too_large_for_windows``, naming the images, or nothing. An image
        that cannot be read under its mapping is left to :func:`.planes.check_planes`.
    """
    mappings = review.file_mappings if isinstance(review, AxisReview) else review
    root = Path(experiment_root)
    found: list[tuple[str, int]] = []
    for rel in sorted(mappings):
        try:
            need = window_chunk_need(root / rel, mappings[rel], memory_limit)
        except PlaneReadError:
            logger.debug("Cannot plan windows of %s", rel, exc_info=True)
            continue
        if need is not None and need > memory_limit:
            found.append((rel, need))
    if not found:
        return []
    largest = max(need for _, need in found)
    return [
        warning(
            CODE,
            f"{plural(len(found), 'OME-Zarr image')} cannot be read in windows within the memory "
            f"limit of {format_bytes(memory_limit)}: the chunks are so large that even a window "
            f"of one pixel needs up to {format_bytes(largest)} (a chunk is decoded whole). "
            "Preprocessing reads them, but a later brick that reads windows (a patch-window "
            "route) will refuse them.",
            [rel for rel, _ in found],
            CHUNK_FIX,
        )
    ]


__all__ = ["CODE", "check_window_chunks", "window_chunk_need"]
