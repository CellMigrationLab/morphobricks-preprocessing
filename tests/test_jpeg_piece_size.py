"""A damaged JPEG tile is refused, and so is one that decodes to more than its tile (#356)."""

import numpy as np
import pytest
import tifffile

from morphobricks_preprocessing import iter_planes, plane_layout, prefill_mapping
from morphobricks_preprocessing.plane_channels import read_xyc_plane
from morphobricks_preprocessing.plane_errors import PlaneReadError
from morphobricks_preprocessing.windows import read_window

imagecodecs = pytest.importorskip("imagecodecs")

SIDE = 16
LAST = (SIDE, 2 * SIDE, SIDE, 2 * SIDE)  # the odd tile, bottom right


def _stream(shape=(SIDE, SIDE), seed=0):
    pixels = np.random.default_rng(seed).integers(0, 256, shape, dtype=np.uint8)
    return bytes(imagecodecs.jpeg8_encode(pixels, level=90))


def _tiff(path, last):
    tifffile.imwrite(
        path,
        iter([_stream(seed=i) for i in range(3)] + [last]),
        shape=(2 * SIDE, 2 * SIDE),
        dtype=np.uint8,
        tile=(SIDE, SIDE),
        compression=7,
        photometric="minisblack",
    )
    return path


def _blocks(path, mapping):
    limit = plane_layout(path, mapping, memory_limit=1).block_memory_estimate
    for plane in iter_planes(path, mapping, memory_limit=limit):
        for _ in plane.blocks():
            pass


READS = {
    "window": lambda p, m: read_window(p, m, bounds=LAST, channels=[0]),
    "every channel of a plane": read_xyc_plane,
    "blocks": _blocks,
}
GOOD = _stream(seed=3)
SOF, SOS = GOOD.index(b"\xff\xc0"), GOOD.index(b"\xff\xda")
DAMAGED = {
    "larger": (_stream((64, 64)), "64 × 64 × 1"),
    "as many pixels, wider": (_stream((8, 32)), "8 × 32 × 1"),
    "colour": (_stream((SIDE, SIDE, 3)), "16 × 16 × 3"),
    "12-bit": (GOOD[: SOF + 4] + b"\x0c" + GOOD[SOF + 5 :], "uint16"),
    "smaller": (_stream((8, 8)), "does not fit"),
    "no start": (GOOD[2:], "libjpeg cannot decode it"),
    "cut before the pixels": (GOOD[:SOS], "libjpeg cannot decode it"),
    "zeros": (bytes(len(GOOD)), "libjpeg cannot decode it"),
    "two frame headers": (GOOD[: SOF + 13] + GOOD[SOF:], "libjpeg cannot decode it"),
    "a lossless frame": (GOOD.replace(b"\xff\xc0", b"\xff\xc3", 1), "libjpeg cannot decode it"),
}


@pytest.mark.parametrize("read", sorted(READS))
@pytest.mark.parametrize("case", sorted(DAMAGED))
def test_a_damaged_or_oversized_tile_is_refused_by_every_read(tmp_path, case, read):
    last, why = DAMAGED[case]
    path = _tiff(tmp_path / "a.tif", last)
    with pytest.raises(PlaneReadError, match=f"Part 3 of a page of .*{why}"):
        READS[read](path, prefill_mapping("YX"))


def test_the_good_tiles_beside_it_still_read(tmp_path):
    mapping = prefill_mapping("YX")
    path = _tiff(tmp_path / "a.tif", _stream((64, 64)))
    good = read_window(path, mapping, bounds=(0, SIDE, 0, 2 * SIDE), channels=[0])
    reference = _tiff(tmp_path / "good.tif", GOOD)
    np.testing.assert_array_equal(good[0], tifffile.imread(reference)[:SIDE])
