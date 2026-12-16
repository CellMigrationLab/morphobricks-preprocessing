"""The decoder spy counts every pixel-decoding route of RunInputs (Spec ADR 0007, J2-0)."""

from __future__ import annotations

import numpy as np
import pytest
import tifffile

from morphobricks_preprocessing import RunInputs, prefill_mapping
from morphobricks_preprocessing.run_inputs_request import MaskRequest, Request
from morphobricks_preprocessing.testing import make_described_run
from morphobricks_preprocessing.testing_spy import ROUTES, decoder_spy
from morphobricks_preprocessing.tiff_pieces import page_array
from morphobricks_preprocessing.windows import read_window
from spec_pin import fixtures

VALID = {item.name.split("_")[0]: item for item in fixtures("valid")}


@pytest.fixture(scope="module")
def run(tmp_path_factory):
    folder = tmp_path_factory.mktemp("spy")
    return make_described_run(folder, VALID["v07"].data, masks=("Nuclei",))


def _counted(read):
    with decoder_spy() as calls:
        read()
    return calls


def test_opening_a_run_decodes_nothing(run):
    assert _counted(lambda: RunInputs.open(run.output)).total == 0


def test_every_read_of_run_inputs_is_counted(run):
    inputs = RunInputs.open(run.output)
    fov = inputs.fovs()[0]
    channel = fov.channel_ids[0]
    selection = inputs.resolve_request(
        Request((channel,), (MaskRequest("Nuclei", role="objects"),))
    ).require()[0]
    reads = {
        "read_plane": lambda: inputs.read_plane(fov),
        "read_image": lambda: inputs.read_image(fov)[0, 0],
        "read_window": lambda: inputs.read_window(
            fov, t=0, z=0, bounds=(0, 4, 0, 4), channels=[channel]
        ),
        "read_mask": lambda: inputs.read_mask(fov, "nuclei"),
        "read_mask_window": lambda: inputs.read_mask_window(
            fov, "nuclei", t=0, z=0, bounds=(0, 4, 0, 4)
        ),
        "read_objects": lambda: inputs.read_objects(selection, "Nuclei", 0, 0),
    }
    for name, read in reads.items():
        assert _counted(read).total > 0, name


def test_each_tiff_decoder_is_counted(tmp_path):
    pixels = np.arange(64 * 64, dtype=np.uint16).reshape(64, 64)
    plain, tiled = tmp_path / "plain.tif", tmp_path / "tiled.tif"
    tifffile.imwrite(plain, pixels)
    tifffile.imwrite(tiled, pixels, tile=(32, 32), compression="zlib")
    with decoder_spy() as calls:
        tifffile.imread(plain)
        with tifffile.TiffFile(tiled) as tif:
            page = tif.pages[0]
            data = page.parent.filehandle
            data.seek(page.dataoffsets[0])
            page.decode(data.read(page.databytecounts[0]), 0)
            page.decode(None, 0)  # only the piece's place: not counted
            tif.series[0].asarray()
            data.seek(0)
            data.read_array(np.uint8, 4)
    assert calls.counts["tifffile.imread"] == 1
    assert calls.counts["TiffPage.decode"] >= 1
    assert calls.counts["TiffPageSeries.asarray"] == 1
    assert calls.counts["FileHandle.read_array"] >= 1
    assert set(calls.counts) <= set(ROUTES)


@pytest.mark.parametrize("compression", [None, "lzw", "zlib", "packbits", "zstd", "lzma"])
def test_every_piece_of_an_image_read_by_the_package_is_counted(tmp_path, compression):
    pixels = np.arange(64 * 64, dtype=np.uint16).reshape(64, 64)
    path = tmp_path / "a.tif"
    tifffile.imwrite(path, pixels, tile=(32, 32), compression=compression)
    with tifffile.TiffFile(path) as tif, decoder_spy() as calls:
        np.testing.assert_array_equal(page_array(tif.pages[0], path), pixels)
    assert calls.counts == {"tiff_pieces.decode_bytes": 4}
    if compression in ("packbits", "zstd"):
        return  # windows refuse these codecs before any read (issue #356)
    window = {"bounds": (0, 8, 0, 40), "channels": [0]}
    with decoder_spy() as calls:
        read_window(path, prefill_mapping("YX"), **window)
    assert calls.total == 2  # the two tiles the window crosses


def test_zarr_indexing_is_counted(tmp_path):
    zarr = pytest.importorskip("zarr")
    # open_array exists in zarr 2 and 3 (create_array is zarr 3's; CI pins zarr 2 on 3.11).
    path = str(tmp_path / "a.zarr")
    array = zarr.open_array(path, mode="w", shape=(4, 4), dtype="uint8", chunks=(2, 2))
    with decoder_spy() as calls:
        array[0:2, 0:2]
    assert calls.counts["zarr.Array.__getitem__"] == 1


def test_the_spy_restores_every_route_after_an_error():
    before = (tifffile.TiffPage.__dict__["decode"], tifffile.imread, tifffile.TiffFile.asarray)
    with pytest.raises(RuntimeError), decoder_spy():
        raise RuntimeError("stop")
    after = (tifffile.TiffPage.__dict__["decode"], tifffile.imread, tifffile.TiffFile.asarray)
    assert before == after
