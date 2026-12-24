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
import logging
import math
import operator
import struct
from collections.abc import Iterable, Iterator, Sequence
from typing import TYPE_CHECKING

import tifffile

from .plane_errors import PlaneReadError

if TYPE_CHECKING:
    import os

logger = logging.getLogger(__name__)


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


def _layout(keyframe: tifffile.TiffPage, pieces: bool) -> tuple:
    """Return what a page's header says of its pixels; with ``pieces``, of its strips or tiles."""
    kind = (tuple(keyframe.shaped), keyframe.dtype)
    if not pieces:
        return kind
    unit = keyframe.tile if keyframe.is_tiled else (strip_rows(keyframe),)
    codec = (keyframe.compression, keyframe.predictor, keyframe.planarconfig)
    return (*kind, *codec, tuple(unit))


def refuse_other_layout(
    page: tifffile.TiffPage | tifffile.TiffFrame,
    keyframe: tifffile.TiffPage,
    path: str | os.PathLike,
    *,
    pieces: bool = False,
) -> None:
    """Refuse a page whose own header describes other pixels than the image's first page.

    A page in another file of an image stored over several files has a header of its own, and so
    has a page of a stack that tifffile looks for only when it is read, as in a damaged file;
    read with the first page's layout, it would fail without a reason, or with ``pieces``
    (read in windows or blocks) be cut into strips or tiles of the wrong size.

    Raises
    ------
    PlaneReadError
        If its shape, pixel type or, with ``pieces``, the way it is stored differs.
    """
    own = page.keyframe
    if own is keyframe or _layout(own, pieces) == _layout(keyframe, pieces):
        return
    rows, columns = int(own.shaped[2]), int(own.shaped[3])
    where, damaged = "its header", "The file may be damaged"
    if own.parent is not keyframe.parent:
        where = "it is stored in another file of the image, whose header"
        damaged = "One of the files may be damaged, or not of this image"
    raise PlaneReadError(
        f"A page of {path} cannot be read: {where} gives it {rows} x {columns} pixels of type "
        f"{own.dtype}, stored {'in tiles' if own.is_tiled else 'in strips'}, unlike the image's "
        f"first page. {damaged}. Open the image in the program that wrote it and save it again."
    )


def has_series(tif: tifffile.TiffFile, path: str | os.PathLike) -> bool:
    """Return whether an open TIFF file holds an image series; the file is closed on a refusal.

    Raises
    ------
    PlaneReadError
        If tifffile cannot find the series, as when the metadata gives a size and the pages have
        0 rows or columns (``ZeroDivisionError`` in tifffile).
    """
    try:
        return bool(tif.series)
    except Exception as exc:  # tifffile's own errors change with its versions
        tif.close()
        raise PlaneReadError(
            f"{path} cannot be read: its header does not describe one image ({exc!r}). One of its "
            "pages may have no rows or columns. Open it in the program that wrote it and save it "
            "again."
        ) from exc


CUT_SHORT = (
    " The file is damaged or incomplete: copy it again from the original, or open it in the "
    "program that wrote it and save it again."
)
"""What to do about a page missing from the file; a run's message says it once per image."""


def _find_page(
    series: tifffile.TiffPageSeries, index: int
) -> tuple[tifffile.TiffPage | tifffile.TiffFrame | None, str]:
    """Return page ``index`` of a series, or None and why its header cannot be used.

    The first page can announce more pages than a file cut short still holds: tifffile looks for
    a page's header only when the page is asked for, and fails then (#910). Only the errors of a
    header that is lost or not like the first page's are caught: any other is a fault of a
    program, or of the disk, and says nothing of the file.
    """
    missing = f"is missing from the file.{CUT_SHORT}"
    try:
        return series.pages[index], missing  # None: OME metadata lists it and no file holds it
    except (IndexError, struct.error, tifffile.TiffFileError):
        logger.debug("Page %d of a TIFF series cannot be found", index, exc_info=True)
        return None, missing
    except RuntimeError as exc:
        if "incompatible keyframe" not in str(exc):
            raise
        return None, (
            "is stored differently from the first page. Open the file in the program that wrote "
            "it and save it again, with every page of one size and stored in the same way."
        )


def stored_page(
    series: tifffile.TiffPageSeries, index: int
) -> tifffile.TiffPage | tifffile.TiffFrame | None:
    """Return the header of a page to plan its read, or None if :func:`page_to_read` refuses it."""
    return _find_page(series, index)[0]


def page_to_read(
    series: tifffile.TiffPageSeries, index: int, path: str | os.PathLike, *, pieces: bool = False
) -> tifffile.TiffPage | tifffile.TiffFrame:
    """Return page ``index`` of a series, refusing one missing or of another layout.

    Raises
    ------
    PlaneReadError
        If the page is missing or its header is not like the first one's, or as
        :func:`refuse_other_layout`.
    """
    page, why = _find_page(series, index)
    if page is None:
        raise PlaneReadError(f"Page {index} of {path} {why}")
    refuse_other_layout(page, series.keyframe, path, pieces=pieces)
    return page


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
