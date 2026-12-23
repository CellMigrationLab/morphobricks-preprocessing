"""Reads that held or decoded more than they needed (#383, #385, #432, #358).

A class conversion holds one output at a time, a lazy image is made from the header alone, the
colour crop of the notebook counts the channels it already holds, and a label image inside an
OME-Zarr is read with threads that end with the read.
"""

import weakref
from types import SimpleNamespace

import numpy as np
import pytest
import tifffile

import morphobricks_preprocessing.mask_conversion as conversion
import morphobricks_preprocessing.run_inputs_planes as run_inputs_planes
from conversion_tree import run_with
from described_tree import run_described
from morphobricks_preprocessing import (
    AxisMapping,
    AxisReview,
    RunInputs,
    plane_layout,
    prefill_mapping,
)
from morphobricks_preprocessing.channel_labels import UnitLayout
from morphobricks_preprocessing.fingerprint import Fingerprint
from morphobricks_preprocessing.planes import PlaneMemoryError
from morphobricks_preprocessing.preview_crop import downscale_factor
from tiff_tree import write_data


def test_a_class_conversion_holds_one_output_whatever_the_number_of_classes(tmp_path, monkeypatch):
    pixels = np.arange(64, dtype=np.uint8).reshape(8, 8) % 7
    run, name, masks = run_with(tmp_path, extra={"Classes": pixels})
    written, still_held, real = [], [], conversion.publish_output

    def spy(root, relative, output, record):
        still_held.extend(ref for ref in written if ref() is not None)
        written.append(weakref.ref(output))
        return real(root, relative, output, record)

    monkeypatch.setattr(conversion, "publish_output", spy)
    result = run.classes_to_binary(name, "Classes", output_prefix="Tissue")
    assert [o.class_value for o in result.outputs] == [1, 2, 3, 4, 5, 6]
    assert len(written) == 6 and not still_held
    assert all(ref() is None for ref in written)
    for output in result.outputs:
        plane = tifffile.imread(masks / output.path)
        np.testing.assert_array_equal(plane, (pixels == output.class_value).astype(np.uint8))


@pytest.mark.parametrize("axes", ["TCYX", "TCXY"])
def test_a_lazy_image_is_made_without_reading_a_pixel(tmp_path, monkeypatch, axes):
    stored = np.arange(2 * 2 * 5 * 7, dtype=np.uint16).reshape(2, 2, 5, 7)
    write_data(tmp_path / "exp/ctrl/a.tif", stored, axes)
    result = run_described(tmp_path / "exp", prefill_mapping(axes))
    inputs = RunInputs.open(result.output_folder)
    (fov,) = inputs.fovs()
    real = run_inputs_planes.read_xyc_plane
    read = []
    monkeypatch.setattr(
        run_inputs_planes, "read_xyc_plane", lambda *a, **k: read.append(1) or real(*a, **k)
    )
    image = inputs.read_image(fov)
    assert not read
    expected = stored if axes == "TCYX" else stored.transpose(0, 1, 3, 2)
    assert image.shape == (2, 1, *expected.shape[1:]) and image.dtype == np.uint16
    np.testing.assert_array_equal(image[1, 0], expected[1])
    assert len(read) == 1


def test_a_lazy_image_over_the_memory_limit_is_made_and_its_read_refused(tmp_path, monkeypatch):
    write_data(tmp_path / "exp/ctrl/a.tif", np.zeros((64, 64), np.uint16), "YX")
    inputs = RunInputs.open(run_described(tmp_path / "exp", prefill_mapping("YX")).output_folder)
    (fov,) = inputs.fovs()
    real = run_inputs_planes.read_xyc_plane
    monkeypatch.setattr(
        run_inputs_planes, "read_xyc_plane", lambda *a, **k: real(*a, **{**k, "memory_limit": 1000})
    )
    image = inputs.read_image(fov)
    assert image.shape == (1, 1, 1, 64, 64)
    with pytest.raises(PlaneMemoryError):
        image[0, 0]


def test_the_colour_crop_counts_the_channels_it_already_holds(tmp_path, monkeypatch):
    pytest.importorskip("matplotlib")
    from morphobricks_preprocessing import notebook_channel_thumbs as nct

    path = tmp_path / "rgb.tif"
    pixels = np.random.default_rng(0).integers(0, 255, (3, 1024, 1024), np.uint8)
    tifffile.imwrite(path, pixels, metadata={"axes": "CYX"}, photometric="minisblack")
    mapping = AxisMapping("CYX", "CYX")
    review = AxisReview(mapping, {"rgb.tif": mapping}, ())
    layout = UnitLayout(("ctrl", "rep1", "single"), "rgb.tif", 3, images=1)
    limits, real = [], nct.read_plane

    def spy(*args, **kwargs):
        limits.append(kwargs["memory_limit"])
        return real(*args, **kwargs)

    monkeypatch.setattr(nct, "read_plane", spy)

    def tile(limit):
        limits.clear()
        thumbs = nct.Thumbnails(tmp_path, review, limit, {"rgb.tif": Fingerprint.of(path)})
        return thumbs.tile(layout, True)

    plenty = 2**30
    assert tile(plenty).crop_png is not None
    assert limits == [plenty, plenty - 2**20, plenty - 2 * 2**20]
    # one channel fits, the three together do not: the thumbnail stays, with its own factor
    alone = plane_layout(path, mapping, measure=False).memory_estimate
    tight = tile(alone + 2**20)
    assert tight.png is not None and tight.crop_png is None
    assert tight.factor == downscale_factor((1024, 1024), nct.THUMBNAIL_SIDE)
    assert "no 1:1 detail" in tight.crop_text


@pytest.mark.parametrize("dtype", ["<u2", ">u2"])
def test_a_label_image_is_read_with_threads_that_end_with_the_read(tmp_path, monkeypatch, dtype):
    pytest.importorskip("zarr")
    from morphobricks_preprocessing import zarr_input
    from morphobricks_preprocessing.masks import read as masks_read
    from zarr_tree import write_labels, write_ngff

    if zarr_input._zarr_major() < 3:
        pytest.skip("zarr 2 reads in the calling thread")
    store = tmp_path / "a.ome.zarr"
    labels = np.arange(64 * 64).reshape(64, 64).astype(dtype)
    write_ngff(store, np.zeros((64, 64), np.uint16), "yx")
    write_labels(store, {"nuclei": labels}, "yx", chunks=(16, 16))
    calls, real = [], zarr_input._read_with_own_threads
    monkeypatch.setattr(zarr_input, "_read_with_own_threads", lambda c: calls.append(1) or real(c))
    opened = zarr_input.open_ngff_labels(store, "nuclei")
    mask = SimpleNamespace(path="a.ome.zarr")
    found = masks_read._read_zarr_plane(opened, mask, (slice(None), slice(None)), {}, 2**30)
    np.testing.assert_array_equal(found, labels)
    assert calls == [1]
    assert found.dtype == opened.array[...].dtype  # the stored byte order, as zarr gives it
