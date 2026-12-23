"""Z1: the plane read check of a volume and its pictures from the same pass (Z-stack plan §5, A2,
A3, A6, A8). Behind the closed gate: the module is called here directly."""

from __future__ import annotations

import numpy as np
import pytest
import tifffile

from damaged_zarr import damage, pieces, write_store
from morphobricks_preprocessing import volume_check as vc
from morphobricks_preprocessing.axes import AxisMapping
from morphobricks_preprocessing.planes import Plane
from morphobricks_preprocessing.volume_pictures import VolumeMask
from tiff_tree import write_data
from zarr_tree import write_ngff

STORAGE = {
    "pages": {"compression": "zlib"},
    "strips": {"compression": "zlib", "rowsperstrip": 8},
    "tiles": {"compression": "zlib", "tile": (16, 16)},
}


def _volume(shape=(2, 5, 2, 32, 48), dtype="uint16", seed=0):
    rng = np.random.default_rng(seed)
    if np.dtype(dtype).kind == "f":
        return rng.normal(-50, 30, shape).astype(dtype)
    info = np.iinfo(dtype)
    return rng.integers(info.min, info.max, shape, dtype=dtype, endpoint=True)


def _tiff(tmp_path, data, axes="TZCYX", **kwargs):
    path = write_data(tmp_path / "v.tif", data, axes=axes, **kwargs)
    with tifffile.TiffFile(path) as tif:
        found = tif.series[0].axes
    assert found == axes
    return path, AxisMapping(axes, axes)


@pytest.fixture
def captured(monkeypatch):
    """Keep what the check hands to the renderer: the shown planes and the maxima."""
    seen = {}
    original = vc.render_pictures

    def spy(choice, planes, maxima, names, masks=()):
        seen.update(choice=choice, planes=[p.copy() for p in planes], maxima=list(maxima))
        return original(choice, planes, maxima, names, masks)

    monkeypatch.setattr(vc, "render_pictures", spy)
    return seen


@pytest.mark.parametrize("storage", sorted(STORAGE))
def test_every_tiff_plane_is_read_once_and_the_pictures_are_exact(tmp_path, captured, storage):
    data = _volume()
    path, mapping = _tiff(tmp_path, data, **STORAGE[storage])
    result = vc.check_volume(path, mapping)
    assert result.sizes == (2, 5, 2)
    assert result.planes_read == 2 * 5 * 2
    assert result.chunks is None
    assert result.algorithm == vc.CHECK_VERSION
    assert captured["choice"].z == 2  # (5 - 1) // 2
    for c in range(2):
        expected = data[0].max(axis=0)[c]  # over Z, t = 0
        assert captured["maxima"][c].dtype == expected.dtype
        assert captured["maxima"][c].tobytes() == expected.tobytes()
        assert captured["planes"][c].tobytes() == data[0, 2, c].tobytes()
    kinds = [(p.kind, p.channel) for p in result.pictures]
    assert kinds == [("plane", 0), ("maximum", 0), ("plane", 1), ("maximum", 1)]
    assert "Slice 3 of 5, first time point" in result.pictures[0].label
    assert "For orientation only" in result.pictures[1].label
    again = vc.check_volume(path, mapping)
    assert [p.thumbnail.png for p in again.pictures] == [p.thumbnail.png for p in result.pictures]


def _last_page_garbled(path):
    with tifffile.TiffFile(path) as tif:
        page = tif.pages[len(tif.pages) - 1]
        offset, count = page.dataoffsets[-1], page.databytecounts[-1]
    with open(path, "r+b") as handle:
        handle.seek(offset)
        handle.write(b"\xff" * count)


@pytest.mark.parametrize("storage", sorted(STORAGE))
def test_a_damaged_last_plane_names_the_file_t_z_and_channel(tmp_path, storage):
    path, mapping = _tiff(tmp_path, _volume(), **STORAGE[storage])
    _last_page_garbled(path)
    with pytest.raises(vc.VolumeCheckError) as caught:
        vc.check_volume(path, mapping)
    error = caught.value
    assert error.code == vc.PLANE_UNREADABLE
    assert (error.t, error.z, error.c) == (1, 4, 1)
    assert "v.tif" in str(error) and "t = 1, z = 4, c = 1" in str(error)


@pytest.mark.parametrize("depth", [1, 16])
def test_ome_zarr_z_chunks_of_depth_1_and_16(tmp_path, captured, depth):
    data = _volume((2, 20, 32, 32))
    path = write_ngff(tmp_path / "v.ome.zarr", data, "czyx", chunks=(1, depth, 32, 32))
    result = vc.check_volume(path, AxisMapping("CZYX", "CZYX"))
    assert result.sizes == (1, 20, 2)
    assert result.planes_read == 40
    chunks = 2 * -(-20 // depth)
    inventory = result.chunks
    assert (inventory.expected, inventory.present, inventory.absent) == (chunks, chunks, 0)
    assert captured["choice"].z == 9
    for c in range(2):
        assert captured["maxima"][c].tobytes() == data[c].max(axis=0).tobytes()


def test_a_missing_zarr_chunk_is_counted_not_taken_for_complete(tmp_path):
    data = _volume((1, 4, 16, 16))
    path = write_ngff(tmp_path / "v.ome.zarr", data, "czyx", chunks=(1, 1, 16, 16))
    pieces(path)[-1].unlink()
    result = vc.check_volume(path, AxisMapping("CZYX", "CZYX"))
    assert result.planes_read == 4  # the fill value decodes
    assert (result.chunks.expected, result.chunks.present, result.chunks.absent) == (4, 3, 1)


def test_a_damaged_zarr_chunk_names_its_plane(tmp_path):
    data = _volume((2, 4, 16, 16))
    path = write_store(tmp_path / "v.ome.zarr", data, "czyx", "v2 gzip", (1, 1, 16, 16))
    damage(pieces(path)[-1], "overwritten")
    with pytest.raises(vc.VolumeCheckError) as caught:
        vc.check_volume(path, AxisMapping("CZYX", "CZYX"))
    assert caught.value.code == vc.PLANE_UNREADABLE
    assert (caught.value.t, caught.value.z, caught.value.c) == (None, 3, 1)


def _replay(monkeypatch, change):
    original = vc.iter_planes

    def replayed(*args, **kwargs):
        yield from change(list(original(*args, **kwargs)))

    monkeypatch.setattr(vc, "iter_planes", replayed)


@pytest.mark.parametrize(
    ("change", "message"),
    [
        pytest.param(
            lambda planes: [*planes[:-1], planes[0]],
            "v.tif (t = 0, z = 0, c = 0; channel is c, 0-based) was read twice.",
            id="first-read-twice",
        ),
        pytest.param(
            lambda planes: planes[:-1],
            "v.tif: 2 of 3 planes were read; the check needs every plane once.",
            id="last-never-read",
        ),
        pytest.param(
            lambda planes: [*planes, planes[-1]],
            "v.tif: more planes were read than the image has; the check needs every plane once.",
            id="one-more",
        ),
        pytest.param(
            lambda planes: [*planes[:-1], Plane(9, 0, 0, planes[-1].pixels)],
            "v.tif (t = 0, z = 9, c = 0; channel is c, 0-based) is not a plane of the image.",
            id="not-in-image",
        ),
    ],
)
def test_every_plane_must_be_read_exactly_once(tmp_path, monkeypatch, change, message):
    path, mapping = _tiff(tmp_path, _volume((1, 3, 1, 8, 8)), axes="TZCYX")
    _replay(monkeypatch, change)
    with pytest.raises(vc.VolumeCheckError) as caught:
        vc.check_volume(path, mapping)
    assert caught.value.code == vc.PLANES_INCOMPLETE
    assert str(caught.value) == message


def test_a_failed_check_closes_its_planes(tmp_path, monkeypatch):
    path, mapping = _tiff(tmp_path, _volume((1, 3, 1, 8, 8)), axes="TZCYX")
    original, closed = vc.iter_planes, []

    def watched(*args, **kwargs):
        planes = original(*args, **kwargs)
        try:
            yield next(planes)
            yield next(planes)  # the first again below: refused
        finally:
            closed.append(True)
            planes.close()

    def twice(*args, **kwargs):
        inner = watched(*args, **kwargs)
        first = next(inner)
        yield first
        yield first
        yield from inner

    monkeypatch.setattr(vc, "iter_planes", twice)
    try:
        vc.check_volume(path, mapping)
    except vc.VolumeCheckError as error:
        assert closed == [True], "still open while the error is handled"  # noqa: PT017
        assert error.code == vc.PLANES_INCOMPLETE
    else:
        pytest.fail("the check passed")


@pytest.mark.parametrize("dtype", ["int16", "float32"])
def test_the_maximum_of_negative_values_starts_from_the_first_plane(tmp_path, captured, dtype):
    data = -np.abs(_volume((1, 4, 1, 8, 8), dtype)) - 1
    path, mapping = _tiff(tmp_path, data.astype(dtype))
    vc.check_volume(path, mapping)
    expected = data[0, :, 0].max(axis=0).astype(dtype)
    assert captured["maxima"][0].tobytes() == expected.tobytes()
    assert (captured["maxima"][0] < 0).all()


def _mask(name, occupied_z, shape=(32, 48)):
    def read(z):
        plane = np.zeros(shape, np.uint16)
        if z in occupied_z:
            plane[4:9, 5:12] = 3
        return plane

    return VolumeMask(name, read, shape[0] * shape[1] * 2)


def test_the_shown_plane_has_the_masks_outline_and_the_maximum_none(tmp_path, captured):
    data = _volume()
    path, mapping = _tiff(tmp_path, data)
    result = vc.check_volume(path, mapping, masks=[_mask("a", {0}), _mask("b", {4})])
    assert captured["choice"].z == 0  # 0 and 4 are both 2 from the middle: the lower wins
    assert captured["planes"][0].tobytes() == data[0, 0, 0].tobytes()
    plane, maximum = result.pictures[0], result.pictures[1]
    assert plane.thumbnail.regions == 2 and maximum.thumbnail.regions == 0
    assert "nearest the middle (slice 3) with a mask. Masks: a, b." in plane.label


def test_pictures_too_large_for_the_limit_are_left_out_but_every_plane_is_read(tmp_path):
    data = _volume((1, 3, 2, 256, 256))
    path, mapping = _tiff(tmp_path, data, **STORAGE["tiles"])
    roomy = vc.check_volume(path, mapping)
    limit = roomy.memory.reading + roomy.memory.pictures - 1
    result = vc.check_volume(path, mapping, memory_limit=limit)
    assert result.planes_read == 6
    assert result.pictures == ()
    assert result.pictures_left_out.startswith("The pictures were left out")


def test_a_plane_that_cannot_be_read_within_the_limit_is_refused_never_skipped(tmp_path):
    data = _volume((1, 2, 1, 64, 64))
    path, mapping = _tiff(tmp_path, data, compression="zlib", rowsperstrip=64)
    with pytest.raises(vc.VolumeCheckError) as caught:
        vc.check_volume(path, mapping, memory_limit=4096)
    assert caught.value.code == vc.CHECK_MEMORY
    assert "never skipped" in str(caught.value)


def test_planes_over_the_limit_are_read_in_blocks_and_all_counted(tmp_path, monkeypatch):
    data = _volume((1, 3, 1, 128, 128))
    path, mapping = _tiff(tmp_path, data, tile=(16, 16))
    blocks = []
    original = Plane.blocks

    def counting(self):
        for block in original(self):
            blocks.append(self.in_blocks)
            yield block

    monkeypatch.setattr(Plane, "blocks", counting)
    result = vc.check_volume(path, mapping, memory_limit=320 * 1024)
    assert result.planes_read == 3
    assert blocks and all(blocks)  # every plane read in blocks
    assert result.pictures == ()


def test_a_plane_only_read_has_no_histogram_memory_in_its_estimate(tmp_path):
    path, mapping = _tiff(tmp_path, _volume((1, 2, 1, 64, 64)))
    measured = vc.plane_layout(path, mapping)
    read = vc.plane_layout(path, mapping, measure=False)
    assert read.memory_estimate < measured.memory_estimate
