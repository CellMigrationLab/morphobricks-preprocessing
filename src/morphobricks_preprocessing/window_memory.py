"""The working memory of a window read beyond its pixels and pieces (review of #339, finding 1).

:func:`.windows.window_plan` estimates a window read from the header before any pixel is read.
The estimate is meant as an **upper bound** of the read's peak working memory, so a consumer can
plan with it. For OME-Zarr it is an estimate held by the measured stores, not an upper bound
(owner, 19 December 2026): a sharded array's whole shard index, codec pipelines other than the
measured ones and memory outside Python's allocators are not counted (contract §9.1,
*Codecs*). Besides the result and the stored pieces, a read holds:

- **the open file's header** (:func:`header_bytes`): tifffile's parsed pages and tags, and the
  offsets and byte counts of every strip or tile of the page (Python integers); zarr's metadata;
- **the decode's buffers** (:func:`tiff_piece_work`, :func:`zarr_piece_work`): a compressed TIFF
  piece is held encoded, decompressed, as an array, reshaped and, with a predictor, undone,
  and the previous piece is still referenced while the next one is decoded; a zarr chunk is
  held compressed and decoded;
- **the codec's own state** (:data:`CODEC_STATE`): deflate's window, LZMA's dictionary, LZW's
  code table, libjpeg's decompressor; and, for JPEG, libjpeg's buffers for the piece
  (:func:`native_piece_work`);
- with a window cache, the immutable copy of a piece the cache keeps (:data:`FROZEN_COPIES`).

A zarr 3 read runs with threads of its own, joined before it returns
(``zarr_input.read_selection``, #354): zarr's shared worker threads could keep a chunk's
buffers alive after its read had returned when the CPU was busy, which no estimate made before
the read bounds. So the zarr buffers counted here are all a read holds, and none outlives it.

The constants are bounds checked by measuring peaks (``tracemalloc``) over a matrix of layouts,
pixel types, codecs and window geometries (``tests/test_window_memory.py``): uncompressed,
deflate with and without a predictor and LZMA (presets up to 9) TIFF, in tiles and strips, one
channel and interleaved RGB; OME-Zarr 0.4 and 0.5 with the default compressors.

**LZW and JPEG** (#356, owner decision of 18 November 2026) are decoded by imagecodecs, whose
own memory is allocated outside Python's allocators (a C library's ``malloc``), unseen by
``tracemalloc``; so their terms are measured as the peak resident memory (RSS) of the read in a
fresh process, and their native parts alone as the peak of the C heap during one decode
(``tests/test_codec_memory.py``, ``tests/codec_peaks.py``):

- LZW (``imagecodecs.lzw_decode``) decodes into a buffer of the piece's size given by tifffile,
  as deflate does, so the same :data:`TIFF_DECODE_COPIES` hold; its own state, in
  :data:`CODEC_STATE`, is its code table: 4096 entries of a pointer and a length (40 KiB) from
  imagecodecs 2026.11; up to 2026.3 (the last for Python 3.11) 5120 entries and a string buffer
  of 64 KiB, which grows only when tifffile gives no output size (about 150 KiB measured, the
  same for blank, smooth and noisy pieces).
- JPEG (libjpeg-turbo alone, imagecodecs' compiled decoder called directly: :mod:`.jpeg_piece`,
  never retried with LJPEG) decodes a piece into one new array
  (:data:`JPEG_DECODE_COPIES`: it, the previous piece still referenced, and a freed piece's
  buffer still resident in the C heap, where the first pieces landed before later pieces settled
  into two alternating addresses; :data:`JPEG_ENCODED_PIECES` likewise for the encoded bytes).
  libjpeg's own
  memory is its state (pools, Huffman and quantisation tables: :data:`CODEC_STATE`) and, per
  piece (:func:`native_piece_work`), its row buffers (:data:`JPEG_ROWS` rows of the piece's
  width: the main buffer's row groups with the upsampler's context rows, and the upsampler's
  colour rows, at libjpeg's largest vertical sampling factor, whatever the header says) and, for
  a multi-scan (progressive) JPEG, the coefficients of the whole piece, two bytes per 8-bit
  sample (:data:`JPEG_COEFFICIENT_BYTES`). Which a piece is cannot be told from the TIFF
  header, so every JPEG piece is charged for both, and for the previous piece's too
  (:data:`JPEG_NATIVE_PIECES`), which the C allocator may still hold. libjpeg sizes
  all of it from the piece's own JPEG stream: a piece that decodes to more than the TIFF header
  says is refused once decoded (:mod:`.jpeg_piece`), so the plan does not cover such a file.

Every compressed codec is decoded by imagecodecs (a required dependency): deflate and LZMA
too, through ``imagecodecs.deflate_decode`` and ``lzma_decode`` rather than the standard
library's, which ``codec_bounds.decoder_unmeasured`` checks before any read.
A codec outside that matrix (Zstandard, WebP, JPEG 2000... through imagecodecs) is refused
before any pixel is read (:mod:`.codec_bounds`, issue #356): no bound is invented for it.
"""

from __future__ import annotations

from dataclasses import dataclass

KIB = 2**10
MIB = 2**20
OPEN_BYTES = 256 * KIB
"""The parsed header of an open file and the reader's bookkeeping, whatever its size."""
PAGE_BYTES = 2 * KIB
"""tifffile's parsed page (or frame) and its tags, per page of the series."""
PIECE_ENTRY_BYTES = 80
"""One strip or tile's offset and byte count, as tifffile holds them (two Python integers)."""
TIFF_DECODE_COPIES = 5
"""Buffers of a decoded compressed TIFF piece held at once (module docstring)."""
ZARR_DECODE_COPIES = 2
"""Buffers of a zarr chunk held at once besides the chunk itself: compressed and decoded."""
ZARR_OPEN_BYTES = 768 * KIB
"""What zarr reads hold whatever their size (:func:`zarr_objects`): the open store, and what a
read leaves in reference cycles until Python collects them, when many reads follow each other."""
ZARR_CHUNK_BYTES = 3 * KIB
"""zarr's Python objects for one chunk of a read (:func:`zarr_objects`), at most."""
ZARR_BATCH_BYTES = 32 * MIB
"""A large plane read from zarr decodes this many bytes of chunks at once, or one larger chunk
(:func:`zarr_batch`), so that it needs about the memory a TIFF does."""
FROZEN_COPIES = 1
"""The immutable copy a window cache makes of a piece it keeps (``block_cache``)."""
NO_COMPRESSION = 1
LZW = 5
"""TIFF compression code of LZW."""
JPEG = 7
"""TIFF compression code of JPEG ("new-style", TIFF 6.0 technical note 2)."""
IMAGECODECS = (LZW, JPEG)
"""The bounded TIFF codecs decoded in C by imagecodecs, measured by RSS (#356)."""
DEFLATE = (8, 32946)
"""TIFF compression codes of deflate (zlib): ``ADOBE_DEFLATE`` and ``DEFLATE``."""
LZMA = 34925
CODEC_STATE = {
    NO_COMPRESSION: 0,
    LZW: 192 * KIB,
    JPEG: 64 * KIB,
    **dict.fromkeys(DEFLATE, 64 * KIB),
    LZMA: 66 * MIB,
}
"""A decoder's own state by TIFF compression code: LZW's code table and string buffer (40 KiB
from imagecodecs 2026.11, about 150 KiB before: 5120 entries and a 64 KiB buffer), libjpeg's
decompressor, memory pools and tables (about 27 KiB measured), deflate's window and tables,
LZMA's dictionary (at most 64 MiB for the presets 0 to 9) and its tables."""
JPEG_DECODE_COPIES = 3
"""Decoded JPEG pieces resident at once: the one decoded, the previous one, still referenced,
and a freed one still in the C heap. In the traced whole-plane read the first pieces landed at
their own addresses and later pieces alternated between two others, so the first pieces' freed
buffers stayed resident beside them (:data:`JPEG_ENCODED_PIECES`)."""
JPEG_ENCODED_PIECES = 2
"""Encoded JPEG pieces resident at once: the one decoded and the previous one's, freed.

glibc's ``free`` gives memory back to the system only from the top of its heap (past its trim
threshold); a freed buffer inside the heap stays resident. A piece's buffers (encoded bytes,
decoded array, libjpeg's coefficients and pools) are of other sizes than the holes the
previous piece's left, so best fit places them partly elsewhere: the heap holds the buffers of
two consecutive pieces, not of one (glibc 2.43, Python 3.13, a progressive RGB plane in tiles of
256: the addresses of 16 pieces' buffers rotate between two layouts, and the pages they touch
exceed the live peak by up to 0.42 MB, by heap state; on GitHub's runner, peak RSS 0.08 to
0.23 MB over an estimate counting the previous piece's libjpeg buffers but not its encoded
bytes nor the decoded piece before it, #356). :data:`JPEG_NATIVE_PIECES` counts libjpeg's
buffers so; this counts the encoded bytes, :data:`JPEG_DECODE_COPIES` the decoded arrays.
Not mutation-covered, as :data:`JPEG_NATIVE_PIECES`: with 0, no local test fails."""
JPEG_NATIVE_PIECES = 2
"""libjpeg's buffers of pieces counted at once: the piece decoded and the previous one's, which
the C allocator (glibc) may keep in its heap, where the next piece's buffers of other sizes need
not fit (peak RSS up to 1.005 of an estimate counting one, on Python 3.11's imagecodecs, about
one run in four). Not mutation-covered: with 1, no test fails reliably (#356, review)."""
JPEG_COEFFICIENT_BYTES = 2
"""libjpeg's coefficients of a multi-scan (progressive) JPEG piece, per 8-bit sample."""
JPEG_ROWS = 44
"""libjpeg's rows of a piece's width (times its samples): (8 + 2 context + 1 colour) row groups
of up to 4 rows (libjpeg's largest vertical sampling factor)."""
JPEG_MCU = 32
"""libjpeg's largest MCU side (4 × 8 pixels), to which it pads a piece's rows and columns."""


@dataclass(frozen=True)
class PieceDecode:
    """How one stored strip or tile of a TIFF page is decoded, from the page's header.

    ``rows`` and ``columns`` are the piece's, ``samples`` its decoded samples per pixel.
    """

    compression: int
    rows: int = 0
    columns: int = 0
    samples: int = 1


def header_bytes(pages: int, pieces_per_page: int) -> int:
    """Return the bound of an open TIFF's parsed header: ``pages`` pages of ``pieces`` pieces."""
    return OPEN_BYTES + pages * PAGE_BYTES + pieces_per_page * PIECE_ENTRY_BYTES


def codec_state(compression: int) -> int:
    """Return the bound of a TIFF decoder's state (a codec not in the table is refused, #356)."""
    return CODEC_STATE[int(compression)]


def decode_copies(compression: int) -> int:
    """Return the decoded copies of a compressed TIFF piece held at once by its decode."""
    return JPEG_DECODE_COPIES if int(compression) == JPEG else TIFF_DECODE_COPIES


def native_piece_work(decode: PieceDecode) -> int:
    """Return what a codec's C library holds for one piece beside its state (JPEG only).

    libjpeg pads the piece to whole MCUs (:data:`JPEG_MCU`); a multi-scan JPEG keeps the
    coefficients of all of it (:data:`JPEG_COEFFICIENT_BYTES`), and every JPEG its row buffers
    (:data:`JPEG_ROWS`).
    """
    if decode.compression != JPEG:
        return 0
    columns = -(-decode.columns // JPEG_MCU) * JPEG_MCU * decode.samples
    rows = -(-decode.rows // JPEG_MCU) * JPEG_MCU
    return JPEG_COEFFICIENT_BYTES * rows * columns + JPEG_ROWS * columns


def tiff_piece_work(
    piece_nbytes: int, encoded_nbytes: int, cached: bool, decode: PieceDecode
) -> int:
    """Return the working memory of decoding compressed TIFF pieces one at a time.

    The piece held encoded, its decoded copies (:func:`decode_copies`, and the frozen copy of
    a cache) and the codec's own buffers for it (:func:`native_piece_work`); the codec's
    state is counted apart (:func:`codec_state`), once per decoding thread.
    """
    copies = decode_copies(decode.compression) + (FROZEN_COPIES if cached else 0)
    encoded = (JPEG_ENCODED_PIECES if decode.compression == JPEG else 1) * encoded_nbytes
    return encoded + copies * piece_nbytes + JPEG_NATIVE_PIECES * native_piece_work(decode)


def block_piece_work(piece_nbytes: int, encoded_nbytes: int, decode: PieceDecode) -> int:
    """Return the working memory of decoding the compressed pieces of a block, one at a time.

    LZW and JPEG (:data:`IMAGECODECS`, #356) count what a window read does: the decode's
    buffers, the C library's and the codec's state. The other codecs count the piece decoded
    and its encoded bytes, the block reader's estimate before #356 (its bound is #342's).
    """
    if decode.compression not in IMAGECODECS:
        return piece_nbytes + encoded_nbytes
    work = tiff_piece_work(piece_nbytes, encoded_nbytes, cached=False, decode=decode)
    return work + codec_state(decode.compression)


def zarr_objects(pieces: int, piece_nbytes: int) -> int:
    """Return what zarr's own objects for ``pieces`` chunks need beside the chunks' buffers.

    zarr makes its objects (a task, locks, index tuples, array headers) for every chunk of a
    read before it decodes the first, so they grow with the chunks and never level off:
    measured after a garbage collection, 1.3 to 2.7 KiB a chunk over the buffers counted, with
    zarr 3.1.6 and 3.4.2, two to five axes, sharded or not (#701).

    Only chunks smaller than :data:`ZARR_CHUNK_BYTES` add anything. These plans count three
    buffers for every chunk (stored, decompressed, decoded), but a read of many chunks holds
    all three only for the few being decoded: the third buffer of the others is room for their
    objects, as soon as a chunk is as large as its objects. The room is smallest there: with
    pixels that do not compress, chunks of 56 x 56 bytes and up to 1,024 of them, the highest
    peak was 0.75 of the plan for a plane, 0.79 for a window and 0.96 for
    :func:`.plane_channels.read_xyc_plane`. ``tests/test_zarr_objects_memory.py`` checks this
    point, so a zarr that holds all three buffers of every chunk at once is noticed.
    A plane's plan that counts only the chunks decoded at once has no such room:
    :func:`_in_flight` counts the objects of every chunk.
    """
    return pieces * max(0, ZARR_CHUNK_BYTES - piece_nbytes)


def zarr_piece_work(pieces: int, piece_nbytes: int, cached: bool) -> int:
    """Return the working memory of ``pieces`` zarr chunks decoded for one window."""
    objects = zarr_objects(pieces, piece_nbytes)
    if cached:  # chunk by chunk through the cache: one chunk in flight, and its frozen copy
        return objects + (1 + ZARR_DECODE_COPIES + FROZEN_COPIES) * piece_nbytes
    return objects + pieces * (1 + ZARR_DECODE_COPIES) * piece_nbytes


def zarr_batch(pieces: int, piece_nbytes: int) -> int:
    """Return how many of a plane's ``pieces`` zarr chunks its read decodes at once.

    All of them unless they are at least two batches of :data:`ZARR_BATCH_BYTES`: a batch's
    pixels are held beside the result, so a split read of fewer would need more, not less.
    """
    most = max(1, ZARR_BATCH_BYTES // piece_nbytes)
    return pieces if pieces < 2 * most else most


@dataclass(frozen=True)
class ZarrFlight:
    """How much of a plane read zarr holds at once (:func:`.plane_memory.zarr_flight`, #693).

    ``decoding`` chunks are decoded at once; ``fetched`` chunks of the shards read at once hold
    their stored bytes (None without shards), whose indexes take ``index_nbytes``. ``copied`` is
    True when the plane is copied once read: to native byte order, or to Y before X.
    """

    decoding: int
    fetched: int | None = None
    index_nbytes: int = 0
    copied: bool = False


def _in_flight(result_nbytes: int, held: int, piece_nbytes: int, flight: ZarrFlight) -> int:
    """Return what reading ``held`` chunks holds beside their ``result_nbytes`` of pixels.

    The chunks being decoded, zarr's objects for every chunk (:data:`ZARR_CHUNK_BYTES`: chunks
    that wait leave no buffer to hide them in), and for a sharded array the stored bytes, the
    output and the index of every shard in flight. The copy made once the read is over is never
    held with the chunks, but the objects may be, until Python collects them.
    """
    decoding = min(held, flight.decoding) * piece_nbytes
    if flight.fetched is None:
        chunks = (1 + ZARR_DECODE_COPIES) * decoding
    else:
        fetched = min(held, flight.fetched) * piece_nbytes
        chunks = ZARR_DECODE_COPIES * decoding + fetched + min(result_nbytes, fetched)
    copy = result_nbytes if flight.copied else 0
    return held * ZARR_CHUNK_BYTES + max(chunks + flight.index_nbytes, copy)


def zarr_read_work(
    result_nbytes: int,
    pieces: int,
    piece_nbytes: int,
    measured: bool,
    flight: ZarrFlight | None = None,
) -> int:
    """Return what one zarr read of a plane or block holds beside the result it returns.

    The read touches ``pieces`` chunks of ``piece_nbytes`` decoded bytes. A read only
    (``measured`` False: ``planes.read_plane``, a reduced preview and its blocks, #569) counts
    what a window read counts: each chunk with its decode's copies (:func:`zarr_piece_work`) and
    a second buffer of the result's size. That buffer is a sharded array's output for each shard
    read (zarr fills it from the shard's chunks, then copies it into the result), or the copy
    that turns the result to native byte order or to Y before X; never two at once. With a
    histogram (a run's planes and blocks), the chunks are counted once, as before #569: those
    estimates also count the binning's arrays, which are not alive during the read and are larger
    than what the read holds beyond that term (measured 0.29 to 0.59 of the estimate, #529; a
    block smaller than its chunks counts its read apart, :func:`.plane_memory.block_memory`,
    #721), and their block shapes set the image QC values (contract §19). A read only also counts
    :data:`ZARR_OPEN_BYTES`, as a window does: what zarr reads hold whatever their size.

    Of more chunks than :func:`zarr_batch`, only one batch is held at a time, with its own pixels
    before they are copied into the result; the second buffer is then the batch's too.

    With ``flight`` (a plane read only, #693), the decode's copies count only for the chunks zarr
    decodes at once, and the second buffer only where there is one (:func:`_in_flight`), when that
    is less than counting them for every chunk. A run's plan never changes with it.
    """
    held = zarr_batch(pieces, piece_nbytes)
    if measured:
        return held * piece_nbytes
    beside = result_nbytes if held == pieces else 2 * min(result_nbytes, held * piece_nbytes)
    work = beside + zarr_piece_work(held, piece_nbytes, cached=False)
    if flight is not None:
        part = min(result_nbytes, held * piece_nbytes)
        # A split read still holds the part before while it reads the next.
        parts = 0 if held == pieces else 2 * part
        work = min(work, parts + _in_flight(part, held, piece_nbytes, flight))
    return ZARR_OPEN_BYTES + work


def grid_cache_bytes(
    unit: tuple[int, int],
    stored_shape: tuple[int, int],
    span: int,
    piece_nbytes: int,
    groups: int,
) -> tuple[int, int, int]:
    """Return the cache a grid of windows read row after row needs: bytes, piece rows, per row.

    ``unit`` is a piece's ``(rows, columns)`` and ``stored_shape`` the plane's, both in stored
    order; ``span`` is one window's extent along the stored rows, its margins included. A
    window touches at most ``ceil(span / unit_rows) + 1`` rows of pieces (one more when it is
    not aligned on them), and the next row of windows reuses them, so the cache must hold that
    many rows of pieces across the whole plane, for every group of channels stored apart.
    """
    piece_rows = min(-(-span // unit[0]) + 1, -(-stored_shape[0] // unit[0]))
    per_row = -(-stored_shape[1] // unit[1])
    return piece_rows * per_row * piece_nbytes * groups, piece_rows, per_row
