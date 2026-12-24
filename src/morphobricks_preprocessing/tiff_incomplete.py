"""Whether a TIFF stack that opens with fewer planes lost its end (masks #712, images #716).

An interrupted copy or download of an uncompressed ImageJ or OME-TIFF stack (or a full disk) can
still open, as its first plane alone: a 2-D image like any other. Its header shows what is
missing: the link to a next page that is not in the file, or the ImageJ count of several planes
over more pixels than the one page holds. A complete 2-D image whose description was copied from a
stack has neither. A stack of separate pages (OME-TIFF, or one without metadata) opens as well
with the pages before the cut, as a shorter stack; the same link shows it. Pixels missing from the
last page show in its own table of strips. Not noticed: an ImageJ stack with one page for all
planes that ends less than one row of pixels after its first plane.
"""

from __future__ import annotations

import os
import struct

import tifffile


def lost_end(tif: tifffile.TiffFile) -> bool:
    """Return whether an open TIFF file that reads as one plane should hold more.

    Call it once the first series is read; it reads a few header bytes, no pixels. Errors from a
    damaged header are left to the caller.
    """
    return _next_page_lost(tif) or _planes_lost(tif)


def refuse_cut_stack(tif: tifffile.TiffFile, series: tifffile.TiffPageSeries) -> None:
    """Refuse an image whose end is missing, though it opens.

    :func:`.metadata.inspect_tiff` reports the file as unreadable then.

    Raises
    ------
    ValueError
        If a page's header or the last page's pixels are not all in the file (:func:`_header_cut`,
        :func:`_pixels_cut`), or if the series holds one plane (Y, X and samples) and
        :func:`lost_end` says more should follow.
    """
    axes, shape = str(series.axes), tuple(series.shape)
    if all(n == 1 for a, n in zip(axes, shape, strict=True) if a not in "YXS"):
        lost, why = lost_end(tif), "it opens as one plane, but its header says more follow"
    else:
        lost, why = _header_cut(tif), "the header of one of its pages is missing or cut"
    if not lost:
        lost, why = _pixels_cut(tif), "the pixels of its last page are cut"
    if lost:
        raise ValueError(
            f"the file is incomplete: {why} and the end of the file is missing (an interrupted "
            "copy or download, or a full disk). Copy or save it again"
        )


def header_values_lost(path: str | os.PathLike) -> bool:
    """Return whether the first page's header names values that lie beyond the end of the file.

    Writers may put the image description (axes, channel names, pixel size) after the pixels. A
    copy that stops there opens, with every pixel, as a plain stack: ``tifffile`` leaves such a
    tag out and only logs it. Reads the page's list of tags, no pixels.
    """
    with tifffile.TiffFile(path) as tif:
        layout, handle = tif.tiff, tif.filehandle
        handle.seek(tif.pages.first.offset)
        (count,) = struct.unpack(layout.tagnoformat, handle.read(layout.tagnosize))
        entries = handle.read(count * layout.tagsize)
        size = handle.size
    order, wide = layout.byteorder, layout.is_bigtiff
    entry = struct.Struct(f"{order}HHQQ" if wide else f"{order}HHII")
    for _, kind, number, offset in entry.iter_unpack(entries):
        length = number * struct.calcsize(tifffile.TIFF.DATA_FORMATS.get(kind, "1B"))
        if length > layout.offsetsize and offset + length > size:
            return True
    return False


def _next_page_lost(tif: tifffile.TiffFile) -> bool:
    """Return whether the last page read links to another one, which the file does not hold."""
    size = tif.tiff.offsetsize
    tif.filehandle.seek(tif.pages.next_page_offset)
    link = tif.filehandle.read(size)
    return len(link) < size or struct.unpack(tif.tiff.offsetformat, link)[0] != 0


def _header_cut(tif: tifffile.TiffFile) -> bool:
    """Return whether the file ends before the end of a page's header, or before its start.

    Follows the links from page to page itself: tifffile takes the last bytes of a header that is
    cut for the link, and reads a page, with wrong pixels, wherever that leads. A link back to an
    earlier page ends the search: the file is damaged perhaps, but not cut.
    """
    layout, handle = tif.tiff, tif.filehandle
    offset, seen = tif.pages.first.offset, {0}
    while offset not in seen:
        seen.add(offset)
        handle.seek(offset)
        count = handle.read(layout.tagnosize)
        if len(count) < layout.tagnosize:
            return True
        entries = struct.unpack(layout.tagnoformat, count)[0] * layout.tagsize
        handle.seek(offset + layout.tagnosize + entries)
        link = handle.read(layout.offsetsize)
        if len(link) < layout.offsetsize:
            return True
        (offset,) = struct.unpack(layout.offsetformat, link)
    return False


def _pixels_cut(tif: tifffile.TiffFile) -> bool:
    """Return whether a strip or tile of the last page ends beyond the file, by its own header.

    Every read refuses such a page; strips not stored (offset or byte count 0) are left out there
    too.
    """
    page = tif.pages.get(len(tif.pages) - 1, aspage=True)
    pieces = zip(page.dataoffsets, page.databytecounts, strict=False)
    return any(at and count and at + count > tif.filehandle.size for at, count in pieces)


def _planes_lost(tif: tifffile.TiffFile) -> bool:
    """Return whether an ImageJ file counts several planes and holds part of a second one."""
    counts = tif.imagej_metadata
    if not counts or max(int(counts.get(k, 1)) for k in ("slices", "frames", "channels")) < 2:
        return False
    page = tif.pages.first
    ends = [o + n for o, n in zip(page.dataoffsets, page.databytecounts, strict=True)]
    ends += [tag.valueoffset + tag.valuebytecount for tag in page.tags]
    ends.append(tif.pages.next_page_offset + tif.tiff.offsetsize)
    return tif.filehandle.size - max(ends) >= page.nbytes // max(page.imagelength, 1)
