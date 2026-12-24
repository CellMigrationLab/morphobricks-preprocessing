"""The H&E tissue mask's file: deflate-compressed strips, the same bytes on both routes.

Spec ADR 0015 I3 (a registered mask is written compressed, TIFF deflate) and F3 (the tissue mask
was written uncompressed up to preprocessing 0.10). Both routes of ``RunInputs.he_tissue_mask``
write the file through :func:`write_mask`, from row bands of any height, so the same pixels give
the same bytes whichever route computed them (Spec ADR 0005 TM1):

- one page, ``(Y, X)``, ``uint8``, one sample per pixel, the axes named ``YX`` in tifffile's
  shaped description, no time;
- strips of :func:`rows_per_strip` rows (``STRIP_BYTES // X``, at least one: about 256 KiB of
  pixels a strip, whatever the plane's width), each compressed on its own with deflate
  (``zlib.compress`` at :data:`DEFLATE_LEVEL`, TIFF compression 8, no predictor).

Memory: one strip and one band at a time, never the plane. :func:`check_written` checks a stored
file's header against that layout before its pixels are trusted, and names a mask of the earlier,
uncompressed layout (:class:`EarlierLayoutError`) with the rebuild it needs. As for every deflate
file (contract §23, §24), the decoded pixels are equal everywhere and the bytes are equal while
Python's zlib is the same deflate implementation.
"""

from __future__ import annotations

import math
import zlib
from collections.abc import Callable, Iterable, Iterator, Mapping
from pathlib import Path

import numpy as np
import tifffile

from .mask_lineage import content_sha256, publish_file, read_written

DEFLATE_LEVEL = 6
"""The deflate level of every strip (as the inspection files', contract §24)."""
STRIP_BYTES = 1 << 18
"""The pixels of one strip at most (256 KiB), unless one row is wider."""
DEFLATE = 8
"""TIFF compression 8 (Adobe deflate), what tifffile writes for ``"zlib"``."""
UNCOMPRESSED = 1


class EarlierLayoutError(ValueError):
    """A tissue mask stored uncompressed, as preprocessing 0.10 wrote it: never reused."""


def rows_per_strip(width: int) -> int:
    """Return the rows of one strip of a mask ``width`` pixels wide."""
    return max(1, STRIP_BYTES // int(width))


def _strips(
    shape: tuple[int, int], bands: Iterable[np.ndarray], dtype: type[np.integer] = np.uint8
) -> Iterator[bytes]:
    """Yield the compressed strips of the mask given by row bands, top to bottom.

    Raises
    ------
    ValueError
        For a band of another width or dtype, or bands that do not hold exactly ``shape[0]``
        rows.
    """
    height, width = shape
    rows = min(rows_per_strip(width), height)
    pending = np.empty((0, width), dtype)
    received = 0
    for band in bands:
        if band.ndim != 2 or band.shape[1] != width or band.dtype != dtype:
            raise ValueError(
                f"a band of the mask is {band.dtype} {band.shape}, not {np.dtype(dtype)} "
                f"(n, {width})"
            )
        received += len(band)
        if received > height:  # checked before anything of the extra rows is written
            raise ValueError(
                f"the bands of the mask do not hold exactly its {height} rows (more given)"
            )
        pending = np.concatenate([pending, band]) if len(pending) else band
        while len(pending) >= rows:
            strip, pending = pending[:rows], pending[rows:]
            yield zlib.compress(np.ascontiguousarray(strip).tobytes(), DEFLATE_LEVEL)
    if received != height:
        raise ValueError(
            f"the bands of the mask do not hold exactly its {height} rows ({received} given)"
        )
    if len(pending):  # the last, shorter strip
        yield zlib.compress(np.ascontiguousarray(pending).tobytes(), DEFLATE_LEVEL)


def write_mask(
    path: str | Path,
    shape: tuple[int, int],
    bands: Iterable[np.ndarray],
    dtype: type[np.integer] = np.uint8,
) -> None:
    """Write the ``(Y, X)`` mask given by row bands (top to bottom) at ``path``.

    The layout of the module docstring; the bands may have any heights. ``dtype`` is ``uint8``
    for a tissue mask and ``int32`` for its numbered cores (:mod:`.tissue_cores`).
    """
    height, width = (int(n) for n in shape)
    tifffile.imwrite(
        path,
        _strips((height, width), bands, dtype),
        shape=(height, width),
        dtype=dtype,
        photometric="minisblack",
        compression="zlib",
        rowsperstrip=rows_per_strip(width),
        metadata={"axes": "YX"},
    )


def array_bands(mask: np.ndarray) -> Iterator[np.ndarray]:
    """Yield a whole mask held in memory as its strips' row bands (the whole-plane route)."""
    rows = rows_per_strip(mask.shape[1])
    for y0 in range(0, mask.shape[0], rows):
        yield mask[y0 : y0 + rows]


def _header(path: Path) -> dict[str, object]:
    """Return the facts of a stored mask's TIFF header that its layout is checked on."""
    with tifffile.TiffFile(path) as tif:
        if not tif.pages:
            raise ValueError(f"{path.name} holds no image")
        page = tif.pages[0]
        return {
            "pages": len(tif.pages),
            "shape": tuple(int(n) for n in page.shape),
            "dtype": np.dtype(page.dtype).str if page.dtype is not None else None,
            "samples": int(page.samplesperpixel),
            "compression": int(page.compression),
            "predictor": int(page.predictor),
            "tiled": bool(page.is_tiled),
            "rows per strip": int(page.rowsperstrip),
            "strips": len(page.dataoffsets),
            "contiguous": page.is_contiguous is not None,
        }


def _layout(shape: tuple[int, int], *, compressed: bool) -> dict[str, object]:
    """Return the header facts of :func:`write_mask`'s layout, or of one uncompressed strip."""
    rows = min(rows_per_strip(shape[1]), shape[0]) if compressed else shape[0]
    found = {
        "pages": 1,
        "shape": tuple(shape),
        "dtype": "|u1",
        "samples": 1,
        "compression": DEFLATE if compressed else UNCOMPRESSED,
        "predictor": 1,
        "tiled": False,
        "rows per strip": rows,
        "strips": math.ceil(shape[0] / rows),
    }
    if not compressed:  # its bytes in one run, as the tiled route writes in place
        found["contiguous"] = True
    return found


def _problems(found: dict[str, object], wanted: dict[str, object]) -> list[str]:
    """Return each header fact that differs, as text."""
    return [f"{key} {found.get(key)!r}, not {value!r}" for key, value in wanted.items()
            if found.get(key) != value]  # fmt: skip


def check_written(path: Path, shape: tuple[int, int]) -> None:
    """Refuse a stored mask file that is not laid out as :func:`write_mask` writes it.

    Only the TIFF headers are read: one page of ``shape``, ``uint8``, one sample per pixel,
    deflate without predictor, in strips of :func:`rows_per_strip` rows.

    Raises
    ------
    EarlierLayoutError
        For the earlier layout (one uncompressed strip, preprocessing 0.10): never reused.
    ValueError
        Naming what differs (a missing or unreadable file is an ``OSError`` or ``ValueError``).
    """
    found = _header(path)
    if not _problems(found, _layout(shape, compressed=False)):
        raise EarlierLayoutError(
            f"{path.name} is stored uncompressed, as tissue-mask wrote its masks before they were "
            "compressed (Spec ADR 0015 I3); such a mask is never reused"
        )
    problems = _problems(found, _layout(shape, compressed=True))
    if problems:
        raise ValueError(
            f"{path.name} is not the mask the plan writes (its header has {'; '.join(problems)})"
        )


def check_scratch(path: Path, shape: tuple[int, int]) -> None:
    """Refuse a tiled route's working file that is not one uncompressed strip of ``shape``.

    The tiled route writes its tiles in place in such a file, then compresses it into the mask
    (:mod:`.he_tissue_tiles`); the file is never published.

    Raises
    ------
    ValueError
        Naming what differs.
    """
    problems = _problems(_header(path), _layout(shape, compressed=False))
    if problems:
        raise ValueError(
            f"{path.name} is not the working file the plan writes (its header has "
            f"{'; '.join(problems)})"
        )


def publish_mask(
    masks_root: Path,
    relative: str,
    mask: np.ndarray,
    record: Mapping[str, object],
    recheck: Callable[[], None] | None = None,
) -> None:
    """Publish a mask held whole and its lineage line (the whole-plane route).

    :func:`.mask_lineage.publish_file`'s three steps with :func:`write_mask`: the file is
    re-read, its layout checked and its pixels' digest compared with the line's before the line
    is written. ``recheck`` as there.

    Raises
    ------
    ValueError
        When the written file does not re-read as written; nothing is published.
    """
    shape = (int(mask.shape[0]), int(mask.shape[1]))

    def write(temporary: Path) -> None:
        write_mask(temporary, shape, array_bands(mask))

    def finish(temporary: Path) -> Mapping[str, object]:
        check_written(temporary, shape)
        if (
            content_sha256(read_written(temporary, "YX"), axes="YX")
            != (record["output"]["content_sha256"])
        ):
            raise ValueError(f"{relative} did not re-read as written; nothing was published")
        return record

    publish_file(masks_root, relative, write, finish, recheck)
