"""The working memory of reading a plane, or one block of it, as :mod:`.planes` plans it.

Two kinds of plan:

- **A run's** (with a histogram and image QC: ``binning.histogram``). The binning's arrays are
  not alive while a piece is decoded, so the larger of the two counts. The binning is the larger
  one, but for pieces that hold many planes or are much larger than the block
  (:func:`block_memory`; for OME-Zarr #721; owner, 23 December 2026).
  These plans choose a run's blocks, and the blocks set the last bits of the image QC values
  (contract §19), so they change only when a plan is wrong.
- **A read only** (``measure=False``, and the blocks of a reduced preview, #798). Nothing hides
  what the read holds, so everything is counted: the block and the block before it, which the
  caller still holds while the next is read; the open file's header; one piece's stored bytes
  and decoded copies and the codec's state (:func:`piece_decode_memory`). Before #798 a
  compressed piece counted once and the block before it not at all, and a read peaked at up to
  2.7 times its limit.

For planes read whole and only read, :func:`whole_page_memory` counts the decode in every
thread. :func:`.planes.read_plane` keeps the simpler estimate of ``PlaneLayout.memory_estimate``
for its choice between a whole plane and a reduced preview, so that choice does not depend on
the machine's thread count.

``tests/test_plane_block_memory.py`` measures the peaks against these plans.
"""

from __future__ import annotations

import math
from typing import TYPE_CHECKING

import numpy as np
import tifffile

from . import window_memory
from .tiff_pieces import _Blocking, _largest, piece_decode, whole_samples
from .tiff_runs import stored_in_one_run
from .zarr_input import _zarr, _zarr_major

if TYPE_CHECKING:
    import zarr

    from .plane_binning import Binning
    from .planes import PlaneLayout

PIECE_COPIES = 2
"""Decoded copies of a TIFF piece of whole samples held at once: as decompressed, then in native
byte order, or cut or padded to its size. Measured for LZW, deflate, PackBits, LZMA and no
compression, with tifffile 2026.3.3 and 2026.12.12 (``tests/test_plane_channels.py``)."""


JPEG_2000 = frozenset({33003, 33004, 33005, 34712})
"""TIFF compression codes of JPEG 2000, whose decoder (OpenJPEG) holds 32-bit samples beside the
page: without them, reads peaked at up to twice their plan (4096 x 4096, grey and RGB, 8-bit)."""


ZARR_PIPELINE = "zarr.core.codec_pipeline.BatchedCodecPipeline"
"""zarr 3's default codec pipeline, the one whose reads :func:`zarr_flight` describes."""
ZARR_WORKERS = 32
"""The most worker threads Python gives a pool by default, on any machine."""
ZARR_INDEX_BYTES = 32
"""A shard's index entry (two 8-byte integers), stored and decoded."""


def piece_decode_memory(keyframe: tifffile.TiffPage, largest: int) -> int:
    """Bound what decoding one strip or tile of at most ``largest`` stored bytes holds.

    Its stored bytes, its decoded copies and the codec's state. The state of a codec that is not
    measured is not known: 0 here, and the reads that promise a bound refuse such a file (#356).
    """
    piece = math.prod(int(n) for n in keyframe.chunks) * np.dtype(keyframe.dtype).itemsize
    decode = piece_decode(keyframe)
    if whole_samples(keyframe):
        work = largest + PIECE_COPIES * piece
    else:
        work = window_memory.tiff_piece_work(piece, largest, cached=False, decode=decode)
    return work + window_memory.CODEC_STATE.get(decode.compression, 0)


def whole_page_memory(series: tifffile.TiffPageSeries, page_nbytes: int, plane_nbytes: int) -> int:
    """Bound a read of whole planes from the pages of a series, one plane held at a time.

    The decoded page, the open file's header and the larger of the decode's buffers in every
    thread and the plane's own copy (made once the page is decoded, for a page that holds
    several planes). Only the first page's header is looked at: another page's pieces may be
    stored larger, so a piece counts at least its decoded size as stored.
    """
    keyframe = series.keyframe
    decode = 0  # a page stored in one run is read straight into its array
    if not stored_in_one_run(keyframe):
        piece = math.prod(int(n) for n in keyframe.chunks) * np.dtype(keyframe.dtype).itemsize
        threads = max(1, min(int(keyframe.maxworkers), len(keyframe.databytecounts)))
        decode = threads * piece_decode_memory(keyframe, max(piece, _largest(keyframe)))
    return page_nbytes + _header(series) + max(plane_nbytes, decode) + _native(keyframe)


def block_memory(
    layout: PlaneLayout, blocking: _Blocking, rows: int, cols: int, binning: Binning
) -> int:
    """Return the working memory of one block of ``rows`` x ``cols`` stored pixels."""
    block = rows * cols * layout.dtype.itemsize
    held = block + binning.finished(layout.dtype, layout.channel_count)
    memory = held + binning.memory(rows, cols, layout.dtype, plane_cols=layout.shape[blocking.cols])
    unit_rows, unit_cols = blocking.unit
    if blocking.kind == "zarr":
        # zarr decodes every chunk the block touches; the block before it is still held (#569).
        bands = math.ceil(rows / unit_rows) if rows >= unit_rows else 1
        chunks, size = bands * math.ceil(cols / unit_cols), blocking.piece_nbytes
        if not binning.histogram:
            return memory + block + window_memory.zarr_read_work(block, chunks, size, False)
        # The read, which holds each chunk stored and decoded, then the binning: the larger (#721).
        # What zarr holds whatever the size counts up to the chunks' own size: a plane of a few
        # kilobytes would otherwise cost more in blocks than whole.
        decoded = chunks * size
        read = 2 * decoded + block + min(window_memory.ZARR_OPEN_BYTES, decoded)
        return max(held + block + read, memory + block + decoded)
    if binning.histogram:
        measuring = memory + tiff_piece_memory(blocking, rows)
        if blocking.partial_rows:
            return measuring
        # Read beside the block before it, which the caller still holds.
        piece = blocking.encoded_nbytes + PIECE_COPIES * blocking.piece_nbytes
        return max(measuring, held + block + piece)
    if blocking.partial_rows:
        return memory + block + blocking.read_only + tiff_piece_memory(blocking, rows)
    return memory + block + blocking.read_only


def tiff_piece_memory(blocking: _Blocking, rows: int) -> int:
    """Return the working memory of reading TIFF pieces for ``rows`` rows, one at a time.

    The figure of a run's blocks, and of any read of uncompressed rows.
    """
    if blocking.partial_rows:
        # Uncompressed rows are read straight from the file, then copied into the block.
        return 2 * min(rows, blocking.unit[0]) * blocking.row_nbytes
    # One compressed piece at a time is read and decoded, then copied into the block.
    return window_memory.block_piece_work(
        blocking.piece_nbytes, blocking.encoded_nbytes, blocking.decode
    )


def page_decode_copies(keyframe: tifffile.TiffPage, page_nbytes: int) -> int:
    """Return what decoding a whole page for a run holds beside the page and its stored bytes.

    More than the binning only for a page of several planes. Every piece counts, as if all were
    decoded at once, so that a run's plan does not depend on the machine's threads.
    """
    if stored_in_one_run(keyframe):
        return 0
    return PIECE_COPIES * page_nbytes + _native(keyframe)


def _native(keyframe: tifffile.TiffPage) -> int:
    """Return what the decoder of :data:`JPEG_2000` holds for a page, 0 for the others."""
    return 4 * int(keyframe.size) if int(keyframe.compression) in JPEG_2000 else 0


def zarr_measured_read(plane_nbytes: int, chunks: int, size: int) -> int:
    """Return what reading a whole OME-Zarr plane for a run holds beside the plane.

    More than the binning only for chunks of several planes. As for a block, what zarr holds
    whatever the size counts up to the size of the chunks held.
    """
    read = window_memory.zarr_read_work(plane_nbytes, chunks, size, False)
    held = window_memory.zarr_read_work(plane_nbytes, chunks, size, True)
    return read - max(0, window_memory.ZARR_OPEN_BYTES - held)


def zarr_flight(array: zarr.Array, y: int, x: int) -> window_memory.ZarrFlight | None:
    """Return how much of a plane (dimensions ``y`` and ``x``) zarr holds at once (#693).

    zarr 3 reads ``async.concurrency`` chunks or shards at once, and as many chunks of each shard.
    A worker thread that waits for the processor may still hold the last chunk it decoded, so one
    chunk counts for each (:data:`ZARR_WORKERS`: the plan must not depend on the machine). None,
    every chunk counted, where that is not how it reads: zarr 2, another codec pipeline, no
    limit, or shards inside another codec, which are decoded whole.
    """
    if _zarr_major() < 3:
        return None
    config = _zarr().config
    at_once = config.get("async.concurrency", None)
    if at_once is None or config.get("codec_pipeline.path", "") != ZARR_PIPELINE:
        return None
    at_once *= config.get("codec_pipeline.batch_size", 1)
    workers = config.get("threading.max_workers", None) or ZARR_WORKERS
    copied = x < y or not np.dtype(array.dtype).isnative
    if array.shards is None:
        return window_memory.ZarrFlight(at_once + workers, copied=copied)
    if len(array.metadata.codecs) > 1:
        return None
    shards = min(at_once, math.prod(math.ceil(array.shape[d] / array.shards[d]) for d in (y, x)))
    inside = [side // chunk for side, chunk in zip(array.shards, array.chunks, strict=True)]
    return window_memory.ZarrFlight(
        decoding=shards * at_once + workers,
        fetched=shards * inside[y] * inside[x],
        index_nbytes=shards * math.prod(inside) * ZARR_INDEX_BYTES,
        copied=copied,
    )


def read_only_memory(series: tifffile.TiffPageSeries, largest: int, partial_rows: bool) -> int:
    """Return what reading blocks of a TIFF holds beside the blocks (``_Blocking.read_only``).

    The open file's header and, unless its rows are read straight from the file, the decode of
    one piece of at most ``largest`` stored bytes.
    """
    header = _header(series)
    return header if partial_rows else header + piece_decode_memory(series.keyframe, largest)


def _header(series: tifffile.TiffPageSeries) -> int:
    """Bound the parsed header of a file whose every page is read.

    tifffile keeps the offsets and byte counts of every page read until the file is closed, so
    they count for every page, not for one as in a window's plan.
    """
    pages = len(series.pages)
    return window_memory.header_bytes(pages, pages * len(series.keyframe.databytecounts))
