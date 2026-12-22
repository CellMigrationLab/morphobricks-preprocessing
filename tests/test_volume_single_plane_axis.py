"""A kept Z-stack with an axis that has one plane and no role is read as if it had no such axis.

A plane run reads such an axis at index 0 (:func:`.planes._position`); the read check of a
volume asks the same function.
"""

from __future__ import annotations

import json
import math

import numpy as np
import pytest

from described_tree import run_described
from morphobricks_preprocessing import AxisMapping, volume_check
from morphobricks_preprocessing.axes import prefill_mapping
from morphobricks_preprocessing.planes import plane_layout, read_plane
from morphobricks_preprocessing.run.modes import RunMode
from morphobricks_preprocessing.run_inputs import RunInputs
from morphobricks_preprocessing.volume_estimate import estimate_volumes
from tiff_tree import write_data
from zarr_tree import write_ngff

DEPTH, SIDE = 4, 64
PIXELS = np.random.default_rng(3).integers(0, 60000, (DEPTH, SIDE, SIDE), dtype=np.uint16)
EXTRA = [("ZCYX", "Z-YX", 1), ("CZYX", "-ZYX", 0), ("TZYX", "-ZYX", 0)]
"""The axes with a single-plane axis, their roles without it, and where that axis is."""


def write(folder, kind, axes, at=None, planes=1, pixels=PIXELS):
    """Write the pixels, with an axis of ``planes`` equal planes at ``at``."""
    data = pixels if at is None else np.repeat(np.expand_dims(pixels, at), planes, axis=at)
    folder.mkdir(parents=True, exist_ok=True)
    if kind == "zarr":
        chunks = (1,) * (len(axes) - 2) + (64, 64)
        return write_ngff(folder / "i.ome.zarr", data, axes=axes.lower(), chunks=chunks)
    return write_data(folder / "i.tif", data, axes=axes, compression="zlib", tile=(64, 64))


def checked(path, axes, roles, **options):
    return volume_check.check_volume(path, AxisMapping(axes, roles), **options)


@pytest.mark.parametrize("kind", ["tiff", "zarr"])
@pytest.mark.parametrize(("axes", "roles", "at"), EXTRA, ids=[e[0] for e in EXTRA])
@pytest.mark.parametrize("side", [SIDE, 512], ids=["whole", "blocks"])
def test_the_check_equals_that_of_the_stack_without_the_axis(tmp_path, kind, axes, roles, at, side):
    pixels = np.random.default_rng(3).integers(0, 60000, (DEPTH, side, side), dtype=np.uint16)
    plain = write(tmp_path / "plain", kind, "ZYX", pixels=pixels)
    extra = write(tmp_path / "extra", kind, axes, at, pixels=pixels)
    options = {"channel_names": ["DNA"]}
    if side != SIDE:  # one byte less than a whole plane needs
        whole = plane_layout(plain, prefill_mapping("ZYX"), measure=False).memory_estimate
        options["memory_limit"] = whole - 1
        layout = plane_layout(
            extra, AxisMapping(axes, roles), measure=False, memory_limit=whole - 1
        )
        assert layout.in_blocks and layout.fits
    wanted, found = checked(plain, "ZYX", "ZYX", **options), checked(extra, axes, roles, **options)
    assert found.sizes == wanted.sizes == (1, DEPTH, 1)
    assert found.planes_read == wanted.planes_read == DEPTH
    assert found.memory == wanted.memory and found.chunks == wanted.chunks
    assert found.choice == wanted.choice
    assert [p.label for p in found.pictures] == [p.label for p in wanted.pictures]
    shown = [[p.thumbnail.png for p in one.pictures] for one in (found, wanted)]
    assert shown[0] == shown[1]
    for z in range(DEPTH):
        assert np.array_equal(read_plane(extra, AxisMapping(axes, roles), z=z).pixels, pixels[z])


@pytest.mark.parametrize("kind", ["tiff", "zarr"])
def test_the_estimate_before_the_run_is_that_of_the_stack_without_the_axis(tmp_path, kind):
    found = []
    for name, axes, roles, at in (("plain", "ZYX", "ZYX", None), ("extra", "ZCYX", "Z-YX", 1)):
        mapping = AxisMapping(axes, roles)
        path = write(tmp_path / name, kind, axes, at)
        found.append(
            estimate_volumes([(plane_layout(path, mapping, measure=False), mapping, 1000)])
        )
    assert found[0] == found[1]


def run(tmp_path, name, mapping, **options):
    mode = RunMode("restart", workers=1, keep_z_stacks=True)
    return run_described(
        tmp_path / name, mapping, output_folder=tmp_path / f"out-{name}", mode=mode, **options
    )


@pytest.mark.parametrize("kind", ["tiff", "zarr"])
def test_a_run_reads_and_records_the_stack_and_gives_its_pixels(tmp_path, kind):
    write(tmp_path / "plain/c/r0", kind, "ZYX")
    write(tmp_path / "plain/c/r1", kind, "ZYX")
    write(tmp_path / "extra/c/r0", kind, "ZCYX", 1)
    write(tmp_path / "extra/c/r1", kind, "ZCYX", 1)
    fields = ("z_count", "t_count", "c_count", "image_kind", "plane_count", "statistics_rows")
    records, stacks = [], []
    for name, mapping in (
        ("plain", prefill_mapping("ZYX")),
        ("extra", AxisMapping("ZCYX", "Z-YX")),
    ):
        result = run(tmp_path, name, mapping)
        assert result.written, [issue.message for issue in result.issues if issue.is_error]
        data = json.loads((tmp_path / f"out-{name}/run_manifest.json").read_text("utf-8"))
        first = data["files"][0]
        records.append([first[field] for field in fields])
        # the shape is recorded as stored, one length per axis of the file
        assert (len(first["shape"]), math.prod(first["shape"])) == (len(mapping.axes), PIXELS.size)
        inputs = RunInputs.open(tmp_path / f"out-{name}")
        fov = inputs.fovs()[0]
        assert tuple(inputs.plane_shape(fov)) == (SIDE, SIDE)
        lazy = np.asarray(inputs.read_image(fov, volume=True))
        assert np.array_equal(lazy[0, :, 0], PIXELS)
        stacks.append(np.stack([inputs.read_plane(fov, z=z)[0] for z in range(fov.z_count)]))
    assert records[0] == records[1] == [DEPTH, 1, 1, "volume", DEPTH, 0]
    assert np.array_equal(stacks[0], stacks[1]) and np.array_equal(stacks[0], PIXELS)


@pytest.mark.parametrize("kind", ["tiff", "zarr"])
def test_a_longer_axis_without_a_role_is_refused_and_not_called_damaged(tmp_path, kind):
    path = write(tmp_path / "exp/c/r0", kind, "ZCYX", 1, planes=2)
    with pytest.raises(volume_check.VolumeCheckError, match="has 2 planes but no role"):
        checked(path, "ZCYX", "Z-YX")
    result = run(tmp_path, "exp", AxisMapping("ZCYX", "Z-YX"))
    said = " ".join(issue.message for issue in result.issues if issue.is_error)
    assert not result.written and "damaged" not in said
    assert ("more than one plane" if kind == "tiff" else "no role for") in said
