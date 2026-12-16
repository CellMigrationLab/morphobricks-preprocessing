"""Find where the strips or tiles of one TIFF page are, from that page's own header.

``tifffile`` decides from a series' first page whether pixels are stored in one uncompressed run,
then reads every page as one run from its first offset. The later pages can be stored otherwise:
with gaps between their strips, in another order, or not at all (offset 0). It keeps the first
page's byte counts for them too. Here each page is judged by its own offsets
(:func:`stored_in_one_run`), and the header of one that is not a run is read again in full
(:func:`with_own_header`).
"""

from __future__ import annotations

import contextlib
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


def series_in_one_run(series: tifffile.TiffPageSeries) -> bool:
    """Return whether all pages of a series are one uncompressed run in one file.

    tifffile compares where each page starts, not the strips (issue #728), nor the files of an
    image stored over several.
    """
    file = series.keyframe.parent
    return series.dataoffset is not None and all(
        page is not None and page.parent is file and stored_in_one_run(page)
        for page in series.pages
    )


def strip_rows(keyframe: tifffile.TiffPage) -> int:
    """Return the rows of a full strip; 0 in the header, as some may give, means all rows."""
    return int(min(keyframe.rowsperstrip or keyframe.imagelength, keyframe.imagelength))


def _piece_sizes(keyframe: tifffile.TiffPage) -> Iterator[int]:
    """Return the bytes of each uncompressed strip or tile in turn, for pieces one across.

    The last one of each plane or channel holds the rows that are left.
    """
    rows = int(keyframe.tilelength) if keyframe.is_tiled else strip_rows(keyframe)
    rows = rows or 1  # a page without rows is refused elsewhere
    samples = keyframe.samplesperpixel if keyframe.planarconfig == 1 else 1
    row = keyframe.imagewidth * samples * keyframe.dtype.itemsize * max(keyframe.tiledepth, 1)
    whole, left = divmod(keyframe.imagelength, rows)
    return itertools.cycle([rows * row] * whole + [left * row] * (left > 0))


def _follow(offsets: Sequence[int], counts: Iterable[int]) -> bool:
    """Return whether each piece starts where the one before it ends."""
    ends = map(operator.add, offsets, counts)
    return all(end == start for end, start in zip(ends, offsets[1:], strict=False))


NOT_STORED = (
    "one of its pages stores no pixels (its header gives no place for them in the file), so it "
    "would read as a mask without any object. Save the mask again in the program that made it"
)
"""Why a mask page without stored pixels is refused, after "the mask ... cannot be read: "."""


def stores_nothing(page: tifffile.TiffPage | tifffile.TiffFrame) -> bool:
    """Return whether a page has pixels by its size, and none of its strips or tiles is stored.

    TIFF lets a writer leave out strips and tiles that hold only the background (offset or byte
    count 0); in a page where all are left out, nothing tells that from a failed save.
    """
    if 0 in page.keyframe.shaped or stored_in_one_run(page):
        return False
    pieces = zip(page.dataoffsets, page.databytecounts, strict=False)
    return not any(offset and count for offset, count in pieces)


@contextlib.contextmanager
def opened(page: tifffile.TiffPage | tifffile.TiffFrame) -> Iterator[tifffile.FileHandle]:
    """Open the file of a page for a read, if it is closed, and close it again after.

    tifffile closes the other files of an OME-TIFF image stored over several files. Not for one
    open image shared by several threads: every read of this package opens the image itself.
    """
    file = page.parent.filehandle
    closed = file.closed
    if closed:
        file.open()
    try:
        yield file
    finally:
        if closed:
            file.close()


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
    try:
        with page.parent.filehandle.lock, opened(page):
            own = page.aspage()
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
    keyframe = page.keyframe
    if keyframe.rowsperstrip or keyframe.is_tiled:
        expected = math.prod(keyframe.chunked)
    elif keyframe.compression == 1:
        expected = math.prod(keyframe.shaped[:2])  # one strip for each channel and depth
    else:  # tifffile does not decode it
        raise PlaneReadError(
            f"A page of {path} cannot be read: it is compressed and its header gives 0 rows per "
            "strip. Open it in the program that wrote it and save it again."
        )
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
