"""Windows and blocks of an image stored over several TIFF files, and of 0 rows per strip (#731).

tifffile closes the other files of a set once their headers are read. Read plane by plane they
were opened again; read in windows or blocks they were not, and every such read failed.
"""

from concurrent.futures import ThreadPoolExecutor

import numpy as np
import pytest
import tifffile

from described_tree import run_described
from file_sets import position_images, write_micromanager, write_ome
from morphobricks_preprocessing import prefill_mapping
from morphobricks_preprocessing.masks import read_mask_file
from morphobricks_preprocessing.planes import PlaneReadError, iter_planes, read_plane
from morphobricks_preprocessing.tiff_pieces import series_array
from morphobricks_preprocessing.window_reader import WindowReader
from morphobricks_preprocessing.windows import read_window

TCYX = prefill_mapping("TCYX")
IMAGE = position_images(t=3, c=2)[0][:, 0]  # T, C, Y, X; 32 x 32 pixels
SIDE = 1200  # pixels: large enough for planes that are read in blocks under this limit
LIMIT = 8 * 2**20
STORED = {
    "one strip": {},
    "strips": {"rowsperstrip": 8},
    "tiles": {"tile": (16, 16)},
    "deflate tiles": {"tile": (16, 16), "compression": "zlib"},
}


def _set(folder, side=32, **how):
    """Write an image over two files: the first holds four planes, the second two."""
    write_ome(
        folder,
        position_images(t=3, c=2, side=side),
        lambda p, t, z, c: f"a{(2 * t + c) // 4}.ome.tif",
        **how,
    )
    return folder / "a0.ome.tif", folder / "a1.ome.tif"


@pytest.mark.parametrize("how", STORED.values(), ids=STORED)
def test_windows_of_every_file_of_a_set_are_those_of_the_image(tmp_path, how):
    bounds = (5, 27, 3, 30)
    for path in _set(tmp_path, **how):
        with WindowReader(path, TCYX, cache_bytes=4096) as reader:
            for t in range(3):
                wanted = IMAGE[t, :, 5:27, 3:30]
                window = read_window(path, TCYX, bounds=bounds, channels=(0, 1), t=t)
                np.testing.assert_array_equal(window, wanted)
                for _ in range(2):  # the second time from the cache, when compressed
                    again = reader.read_window(bounds=bounds, channels=(0, 1), t=t)
                    np.testing.assert_array_equal(again, wanted)


def test_windows_of_a_micromanager_image_over_two_files(tmp_path):
    write_micromanager(tmp_path, position_images(t=3, c=2), 4)
    path = tmp_path / "exp_MMStack_Pos0.ome.tif"
    window = read_window(path, TCYX, bounds=(1, 31, 2, 9), channels=(1, 0), t=2)
    np.testing.assert_array_equal(window, IMAGE[2, ::-1, 1:31, 2:9])


@pytest.mark.parametrize("how", STORED.values(), ids=STORED)
def test_planes_of_a_set_are_read_in_blocks(tmp_path, how):
    path, _ = _set(tmp_path, SIDE, **how)
    image = position_images(t=3, c=2, side=SIDE)[0][:, 0]
    for plane in iter_planes(path, TCYX, memory_limit=LIMIT):
        assert plane.pixels is None
        pixels = np.zeros((SIDE, SIDE), np.uint16)
        for block in plane.blocks():
            rows, cols = block.pixels.shape
            pixels[block.y : block.y + rows, block.x : block.x + cols] = block.pixels
        np.testing.assert_array_equal(pixels, image[plane.t, plane.c])


def test_one_reader_shared_by_threads_reads_every_file_right(tmp_path):
    path, _ = _set(tmp_path, tile=(16, 16), compression="zlib")
    places = [(t, y) for t in range(3) for y in range(0, 32, 4)] * 8
    with WindowReader(path, TCYX, cache_bytes=600) as reader, ThreadPoolExecutor(8) as pool:

        def read(place):
            t, y = place
            return reader.read_window(bounds=(y, y + 4, 0, 32), channels=(0, 1), t=t)

        for (t, y), window in zip(places, pool.map(read, places), strict=True):
            np.testing.assert_array_equal(window, IMAGE[t, :, y : y + 4])


def test_no_file_of_a_set_stays_open(tmp_path, monkeypatch):
    handles = []
    opened = tifffile.FileHandle.open

    def spy(self):
        handles.append(self)
        return opened(self)

    monkeypatch.setattr(tifffile.FileHandle, "open", spy)
    path, _ = _set(tmp_path)
    read_window(path, TCYX, bounds=(0, 32, 0, 32), channels=(0, 1), t=2)
    assert handles and all(handle.closed for handle in handles)


def test_a_run_reads_one_part_of_a_set_in_blocks_as_it_reads_one_file(tmp_path):
    """One part listed, the other outside the experiment: the image is there once."""
    root, rest = tmp_path / "exp", tmp_path / "exp/ctrl"
    images = position_images(t=3, c=2, side=SIDE)
    write_ome(
        rest,
        images,
        lambda p, t, z, c: ("a.ome.tif", "../../more/b.ome.tif")[(2 * t + c) // 4],
        rowsperstrip=8,
    )
    single = tmp_path / "single/ctrl/a.ome.tif"
    single.parent.mkdir(parents=True)
    tifffile.imwrite(single, images[0][:, 0], metadata={"axes": "TCYX"}, rowsperstrip=8)
    tables = []
    for folder in (root, tmp_path / "single"):
        output = tmp_path / f"{folder.name}_out"
        result = run_described(folder, TCYX, output_folder=output, memory_limit=LIMIT)
        assert not [i for i in result.issues if i.severity == "error"]
        assert "planes_read_in_blocks" in {i.code for i in result.issues}
        (table,) = output.rglob("image_qc.csv")
        tables.append(table.read_text(encoding="utf-8").splitlines())
    assert tables[0] == tables[1] and len(tables[0]) > 1


def test_pages_of_two_files_are_never_one_run(tmp_path):
    """The second file's pixels start where the first file's end, counted from the file's start."""
    images = position_images(t=2)
    write_ome(tmp_path, images, lambda p, t, z, c: f"m{t}.ome.tif")
    with tifffile.TiffFile(tmp_path / "m1.ome.tif") as tif:
        start = tif.pages[0].dataoffsets[0]
    with tifffile.TiffFile(tmp_path / "m0.ome.tif") as tif:
        end = tif.pages[0].dataoffsets[0] + tif.pages[0].nbytes
    content = (tmp_path / "m1.ome.tif").read_bytes()
    (tmp_path / "m1.ome.tif").write_bytes(content + bytes(end - len(content)) + content[start:])
    with tifffile.TiffFile(tmp_path / "m1.ome.tif", mode="r+") as tif:
        tif.pages[0].tags["StripOffsets"].overwrite(end)
    with tifffile.TiffFile(tmp_path / "m0.ome.tif") as tif:
        assert tif.series[0].dataoffset is not None  # for tifffile it is one run
        np.testing.assert_array_equal(series_array(tif.series[0], "m"), images[0][:, 0, 0])
    for t in range(2):
        plane = read_mask_file(tmp_path / "m0.ome.tif", t=t)
        np.testing.assert_array_equal(plane, images[0][t, 0, 0])


@pytest.mark.parametrize("axes", ["YX", "CYX"])
def test_0_rows_per_strip_is_read_in_windows_and_blocks_as_whole(tmp_path, axes):
    """Some headers give 0 rows for a page in one strip; one strip for each separate channel."""
    path, mapping = tmp_path / "a.tif", prefill_mapping(axes)
    pixels = position_images(c=3, side=SIDE)[0][0, 0]
    kind = {"photometric": "minisblack", "metadata": {"axes": axes}}
    if axes == "CYX":
        tifffile.imwrite(path, pixels, planarconfig="separate", **kind)
    else:
        pixels = pixels[:1]
        tifffile.imwrite(path, pixels[0], **kind)
    with tifffile.TiffFile(path, mode="r+") as tif:
        for page in tif.pages:
            page.aspage().tags["RowsPerStrip"].overwrite(0)
    channels = tuple(range(len(pixels)))
    window = read_window(path, mapping, bounds=(3, 20, 4, 9), channels=channels)
    np.testing.assert_array_equal(window, pixels[:, 3:20, 4:9])
    planes = iter_planes(path, mapping, memory_limit=2 * LIMIT)
    for plane, wanted in zip(planes, pixels, strict=True):
        blocks = [block.pixels for block in plane.blocks()]
        assert plane.pixels is None and len(blocks) > 1
        np.testing.assert_array_equal(np.concatenate(blocks), wanted)


def test_0_rows_per_strip_of_a_compressed_page_is_refused(tmp_path):
    path, yx = tmp_path / "a.tif", prefill_mapping("YX")
    tifffile.imwrite(path, IMAGE[0, 0], compression="zlib", photometric="minisblack")
    with tifffile.TiffFile(path, mode="r+") as tif:
        tif.pages[0].tags["RowsPerStrip"].overwrite(0)
    with pytest.raises(PlaneReadError, match="compressed and its header gives 0 rows per strip"):
        read_window(path, yx, bounds=(0, 8, 0, 8), channels=(0,))
    with pytest.raises(PlaneReadError, match="compressed and its header gives 0 rows per strip"):
        read_plane(path, yx)


@pytest.mark.parametrize("how", STORED.values(), ids=STORED)
def test_a_file_of_a_set_with_pages_of_0_rows_is_refused(tmp_path, how):
    path, other = _set(tmp_path, SIDE, **how)
    with tifffile.TiffFile(other, mode="r+") as tif:
        for page in tif.pages:
            page.aspage().tags["ImageLength"].overwrite(0)
    said = "stored in another file of the image, whose header gives it 0 x 1200 pixels"
    with pytest.raises(PlaneReadError, match=said):
        read_window(path, TCYX, bounds=(0, 8, 0, 8), channels=(0,), t=2)
    with pytest.raises(PlaneReadError, match=said):
        read_plane(path, TCYX, t=2, c=0)
    with pytest.raises(PlaneReadError, match=said):
        for plane in iter_planes(path, TCYX, memory_limit=LIMIT):
            list(plane.blocks())
    window = read_window(path, TCYX, bounds=(0, 8, 0, 8), channels=(0,), t=0)  # its own file
    np.testing.assert_array_equal(window, position_images(t=3, c=2, side=SIDE)[0][0, 0, :1, :8, :8])


def test_a_file_of_a_set_tiled_otherwise_is_read_whole_but_not_in_windows(tmp_path):
    path, other = _set(tmp_path / "a", tile=(16, 16))
    _, tiled = _set(tmp_path / "b", tile=(32, 32))
    other.write_bytes(tiled.read_bytes())
    with pytest.raises(PlaneReadError, match="unlike the image's first page"):
        read_window(path, TCYX, bounds=(0, 8, 0, 8), channels=(0,), t=2)
    np.testing.assert_array_equal(read_plane(path, TCYX, t=2, c=1).pixels, IMAGE[2, 1])


def test_a_mask_of_a_set_with_pages_of_0_rows_is_refused(tmp_path):
    write_ome(tmp_path, position_images(t=3), lambda p, t, z, c: f"m{t // 2}.ome.tif")
    with tifffile.TiffFile(tmp_path / "m1.ome.tif", mode="r+") as tif:
        tif.pages[0].tags["ImageLength"].overwrite(0)
    with pytest.raises(ValueError, match="m0.ome.tif.*whose header gives it 0 x 32 pixels"):
        read_mask_file(tmp_path / "m0.ome.tif", t=2)


@pytest.mark.filterwarnings("ignore::UserWarning")
def test_an_ome_tiff_whose_pages_have_0_rows_is_refused_with_a_reason(tmp_path):
    # tifffile divides by the page size to find the image: a bare ZeroDivisionError before.
    path, zyx = tmp_path / "a.ome.tif", prefill_mapping("ZYX")
    tifffile.imwrite(path, IMAGE[:2, 0], metadata={"axes": "ZYX"}, ome=True)
    with tifffile.TiffFile(path, mode="r+") as tif:
        for page in tif.pages:
            page.tags["ImageLength"].overwrite(0)
    said = "a.ome.tif cannot be read: its header does not describe one image"
    with pytest.raises(PlaneReadError, match=said):
        read_window(path, zyx, bounds=(0, 1, 0, 1), channels=(0,), z=0)
    with pytest.raises(PlaneReadError, match=said):
        read_plane(path, zyx, z=0)
