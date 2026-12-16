"""Find where the strips or tiles of one TIFF page are, from that page's own header.

``tifffile`` decides from a series' first page whether pixels are stored in one uncompressed run,
then reads every page as one run from its first offset. The later pages can be stored otherwise:
with gaps between their strips, in another order, or not at all (offset 0). It keeps the first
page's byte counts for them too. Here each page is judged by its own offsets
(:func:`stored_in_one_run`), and the header of one that is not a run is read again in full
(:func:`with_own_header`).
"""

from __future__ import annotations

import itertools
import math
import operator
from collections.abc import Iterable, Iterator, Sequence
from typing import TYPE_CHECKING

import tifffile

from .plane_errors import PlaneReadError

if TYPE_CHECKING:
    import os


def stored_in_one_run(page: tifffile.TiffPage | tifffile.TiffFrame) -> bool:
    """Return whether a page's pixels are one uncompressed run from its first offset.

    Every strip or tile must start where the pixels of the one before it end. Its size is worked
    out from its rows: the byte counts of a later page are the first page's, and those of a
    MetaMorph stack can be 0 or the whole stack's. One strip alone is a run; one at offset 0 is
    not stored.
    """
    if not page.keyframe.is_contiguous or len(page.dataoffsets) == 0 or page.dataoffsets[0] == 0:
        return False
    return _follow(page.dataoffsets, _piece_sizes(page.keyframe))


def _piece_sizes(keyframe: tifffile.TiffPage) -> Iterator[int]:
    """Return the bytes of each uncompressed strip or tile in turn, for pieces one across.

    The last one of each plane or channel holds the rows that are left. 0 rows per
    strip, as some headers may give, means all rows of the page.
    """
    rows = int(keyframe.tilelength if keyframe.is_tiled else keyframe.rowsperstrip)
    rows = rows or int(keyframe.imagelength) or 1  # a page without rows is refused elsewhere
    samples = keyframe.samplesperpixel if keyframe.planarconfig == 1 else 1
    row = keyframe.imagewidth * samples * keyframe.dtype.itemsize * max(keyframe.tiledepth, 1)
    whole, left = divmod(keyframe.imagelength, rows)
    return itertools.cycle([rows * row] * whole + [left * row] * (left > 0))


def _follow(offsets: Sequence[int], counts: Iterable[int]) -> bool:
    """Return whether each piece starts where the one before it ends."""
    ends = map(operator.add, offsets, counts)
    return all(end == start for end, start in zip(ends, offsets[1:], strict=False))


def with_own_header(
    page: tifffile.TiffPage | tifffile.TiffFrame, path: str | os.PathLike
) -> tifffile.TiffPage | tifffile.TiffFrame:
    """Return a page to read piece by piece, with the byte counts of its own header.

    The page itself, unless it took the byte counts of a first page stored in one run and is not
    a run itself: its header is then read in full, under the file's lock.

    Raises
    ------
    PlaneReadError
        If that header does not describe pixels of the first page's shape and type, or if the
        page's rows per strip hide some of its strips (:func:`_refuse_hidden`).
    """
    keyframe = page.keyframe
    if page is keyframe:
        _refuse_hidden(keyframe, path)
        return page
    if not keyframe.is_contiguous or page.is_virtual or stored_in_one_run(page):
        return page
    file = page.parent.filehandle
    try:
        with file.lock:
            closed = file.closed  # another file of a multi-file OME-TIFF
            if closed:
                file.open()
            try:
                own = page.aspage()
            finally:
                if closed:
                    file.close()
    except Exception as exc:  # a damaged header
        raise PlaneReadError(f"The header of a page of {path} cannot be read: {exc}") from exc
    if (own.shaped, own.dtype, own.compression) != (
        keyframe.shaped, keyframe.dtype, keyframe.compression,
    ):  # fmt: skip
        raise PlaneReadError(
            f"A page of {path} cannot be read: its size or pixel type is not that of the first "
            "page. Save the image again with pages of one size and type."
        )
    return own


def _refuse_hidden(page: tifffile.TiffPage, path: str | os.PathLike) -> None:
    """Refuse an uncompressed page with more strips than its rows per strip allow, unless a run.

    tifffile keeps as many strips as the rows per strip ask for, and reads one strip as a run:
    the others, when they are stored elsewhere, would be read from whatever follows the first.
    """
    if not page.is_contiguous or len(page.dataoffsets) != 1 or page.is_tiled:
        return
    tags = [page.tags.get(code) for code in (273, 279)]  # StripOffsets, StripByteCounts
    if None in tags or min(tag.count for tag in tags) < 2:
        return
    offsets, counts = (tag.value for tag in tags)
    if counts[0] >= page.nbytes or _follow(offsets, counts):
        return
    raise PlaneReadError(
        f"A page of {path} cannot be read: its header lists {len(offsets)} strips, but its rows "
        "per strip allow one. Copy the file again from the original, or open it in the program "
        "that wrote it and save it again."
    )


def piece_count(page: tifffile.TiffPage | tifffile.TiffFrame, path: str | os.PathLike) -> int:
    """Return how many strips or tiles a page has, refusing one whose header does not list them."""
    expected = math.prod(page.keyframe.chunked)
    listed = min(len(page.dataoffsets), len(page.databytecounts))
    if listed < expected:
        raise PlaneReadError(
            f"A page of {path} cannot be read: its header lists {listed} of its {expected} strips "
            "or tiles. The file is damaged or incomplete: copy it again from the original, or "
            "open it in the program that wrote it and save it again."
        )
    return expected


def check_tables(page: tifffile.TiffPage | tifffile.TiffFrame, path: str | os.PathLike) -> None:
    """Refuse a page whose header does not list every strip or tile (:func:`piece_count`).

    A page stored in one run may list one strip that holds all of it (some writers give another
    number of rows per strip). tifffile also reads MetaMorph and Zeiss LSM pages as one run from
    the first offset, whatever number of strips they list: so they are here, when the strips
    listed follow each other.
    """
    keyframe = page.keyframe
    if stored_in_one_run(page) and len(page.databytecounts):
        whole = len(page.databytecounts) == 1 and int(page.databytecounts[0]) >= keyframe.nbytes
        if whole or keyframe.is_stk or keyframe.is_lsm:
            return
    piece_count(page, path)
