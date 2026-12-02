"""Spec ADR 0010: rows tested in preprocessing alone (P65, P76, P77, P83-P85, P90, P95, P98).

The rows that need a consumer's own code (P92-P94, P96) or ADR 0009's early checks (P69, P70)
are not here; P95 uses a minimal test consumer whose guard is :meth:`RunInputs.check_consumer`.
"""

from __future__ import annotations

import numpy as np
import pytest

from described_tree import check_masks, describe_tree, run_described
from morphobricks_preprocessing import AxisMapping
from morphobricks_preprocessing.run.mask_step import describe_masks, prepare_mask_step
from morphobricks_preprocessing.run_inputs import RunInputs, RunInputsError
from morphobricks_preprocessing.run_inputs_consumer import ConsumerDimensionsNotAllowedError
from morphobricks_preprocessing.run_inputs_request import MaskRequest, Request
from morphobricks_preprocessing.testing_spy import decoder_spy
from tiff_tree import write_plain
from volume_tree import (
    KEEP,
    ZYX,
    entry,
    manifest_data,
    published,
    size,
    stack,
    state,
    volumes,
    write_ome,
)

NONE_RULES = {"volume_support": "none", "mixed_volume_support": False, "requires_calibration": []}


def _errors(result):
    return {i.code for i in result.issues if i.is_error}


# P65 (b): a 2-D mask of a volume is refused by the mask check ---------------------------------


def test_p65b_a_2d_mask_of_a_volume_is_refused(tmp_path):
    root, out, masks = tmp_path / "exp", tmp_path / "out", tmp_path / "masks"
    volumes(root, count=1)
    write_ome(masks / "Nuclei/ctrl/rep1/s0.ome.tif", (stack(z=1)[0] % 5).astype(np.uint16), "YX")
    result = run_described(root, ZYX, output_folder=out, masks_folder=masks, mode=KEEP)
    assert not result.written
    assert "mask_planes_mismatch" in _errors(result)


# P76: a stack whose pages could be Z or T is refused until its roles are confirmed ------------


def test_p76_a_plain_stack_is_never_read_with_a_guessed_role(tmp_path):
    root, out = tmp_path / "exp", tmp_path / "out"
    write_plain(root / "ctrl/rep1/a.tif", stack(z=4))
    unconfirmed = run_described(root, AxisMapping("IYX", "-YX"), output_folder=out, mode=KEEP)
    assert not unconfirmed.written
    assert "unassigned_axis" in _errors(unconfirmed)
    assert not (out / "run_manifest.json").exists()
    as_z = run_described(root, AxisMapping("IYX", "ZYX"), output_folder=out, mode=KEEP)
    assert as_z.written and entry(manifest_data(out), "ctrl/rep1/a.tif")["image_kind"] == "volume"


# P84: a binary volume mask holding two values is refused file-wide ----------------------------


def test_p84_a_binary_volume_mask_with_two_values_is_refused_file_wide(tmp_path):
    root, out, masks = tmp_path / "exp", tmp_path / "out", tmp_path / "masks"
    volumes(root, count=1, z=2)
    mask = np.zeros((2, 6, 8), np.uint8)
    mask[0, 1:3, 1:3] = 3  # one value on each plane: each plane alone is a valid binary
    mask[1, 2:4, 2:4] = 7
    write_ome(masks / "Region/ctrl/rep1/s0.ome.tif", mask, "ZYX")
    describe_tree(root, out, ZYX, masks_folder=masks, representation="binary")
    from morphobricks_preprocessing import run_experiment

    result = run_experiment(root, ZYX, output_folder=out, masks_folder=masks, mode=KEEP)
    assert result.written, [(i.code, i.message) for i in result.issues if i.is_error]
    step = describe_masks(prepare_mask_step(None, out))
    codes = {i.code for i in step.issues}
    assert "R_MASK_CONTRADICTS_REPRESENTATION" in codes, [(i.code, i.message) for i in step.issues]


# P90: QC rows that do not cover the plane images are refused, never read as "no failure" ------


@pytest.fixture
def mixed_run(tmp_path):
    root, out = tmp_path / "exp", tmp_path / "out"
    volumes(root, count=1)
    write_ome(root / "drug/rep1/p0.ome.tif", stack(z=1, start=7)[0], "YX")
    published(root, out, missing_as_singleton=True)
    return out


def _qc_reader(monkeypatch, change):
    from morphobricks_preprocessing import run_inputs_statistics

    real = run_inputs_statistics.read_image_qc
    monkeypatch.setattr(run_inputs_statistics, "read_image_qc", lambda path: change(real(path)))


def test_p90_a_missing_qc_row_for_a_plane_image_is_refused(mixed_run, monkeypatch):
    inputs = RunInputs.open(mixed_run)
    plane = "drug/rep1/p0.ome.tif"
    assert inputs.image_qc([f for f in inputs.fovs() if f.relative_path == plane])
    _qc_reader(monkeypatch, lambda rows: rows[1:])
    with pytest.raises(RunInputsError, match="one row per channel of each plane"):
        inputs.image_qc([f for f in inputs.fovs() if f.relative_path == plane])


def test_p90_a_qc_row_for_a_volume_is_refused(mixed_run, monkeypatch):
    from dataclasses import replace

    from morphobricks_preprocessing.image_qc_table import IDENTITY

    inputs = RunInputs.open(mixed_run)
    plane, volume = "drug/rep1/p0.ome.tif", "ctrl/rep1/s0.ome.tif"
    values = {
        "position_id": "s0",
        "image_file": "s0.ome.tif",
        "condition": "ctrl",
        "source_relative_path": volume,
        "plane_id": f"{volume}::z=0,t=0",
    }

    def with_volume(rows):
        identity = tuple(
            values.get(name, old) for name, old in zip(IDENTITY, rows[0].identity, strict=True)
        )
        return (*rows, replace(rows[0], identity=identity))

    _qc_reader(monkeypatch, with_volume)
    with pytest.raises(RunInputsError, match="one row per channel of each plane"):
        inputs.image_qc([f for f in inputs.fovs() if f.relative_path == plane])


# P95: a volume_support = "none" consumer's guard refuses every route before any pixel ---------


class _NoVolumeConsumer:
    """A minimal consumer whose every route calls its own guard first (ADR 0009 B2, VC10)."""

    def __init__(self, inputs):
        self.inputs = inputs

    def _guard(self):
        self.inputs.check_consumer("test-consumer", **NONE_RULES)

    def request(self, z_indices):
        self._guard()
        return self.inputs.resolve_request(Request(z_indices=z_indices))

    def plane(self, fov):
        self._guard()
        return self.inputs.read_plane(fov, z=0, t=0)

    def window(self, fov):
        self._guard()
        return self.inputs.read_window(fov, t=0, z=0, bounds=(0, 2, 0, 2), channels=fov.channel_ids)

    def mask(self, fov):
        self._guard()
        return self.inputs.read_mask(fov, "Nuclei", z=0, t=0)


@pytest.fixture
def masked_volume_run(tmp_path):
    root, out, masks = tmp_path / "exp", tmp_path / "out", tmp_path / "masks"
    write_ome(root / "ctrl/rep1/a.ome.tif", stack(z=5), "ZYX")
    write_ome(masks / "Nuclei/ctrl/rep1/a.ome.tif", (stack(z=5) % 7).astype(np.uint16), "ZYX")
    published(root, out, masks_folder=masks)
    return RunInputs.open(check_masks(out))


@pytest.mark.parametrize("route", ["request", "plane", "window", "mask"])
def test_p95_a_none_consumer_refuses_every_route_before_any_read(masked_volume_run, route):
    consumer = _NoVolumeConsumer(masked_volume_run)
    fov = masked_volume_run.fovs()[0]
    argument = (1,) if route == "request" else fov
    with decoder_spy() as calls, pytest.raises(ConsumerDimensionsNotAllowedError, match="volume"):
        getattr(consumer, route)(argument)
    assert calls.total == 0, calls.counts


def test_p95_without_the_guard_the_routes_serve_explicit_planes(masked_volume_run):
    # The guard is what refuses: the same routes serve a plane of the volume when asked for one.
    fov = masked_volume_run.fovs()[0]
    resolved = masked_volume_run.resolve_request(
        Request(masks=(MaskRequest("Nuclei"),), z_indices=(0,))
    )
    assert resolved.selections and not resolved.refusals
    np.testing.assert_array_equal(masked_volume_run.read_plane(fov, z=0, t=0)[0], stack(z=5)[0])
    window = masked_volume_run.read_window(
        fov, t=0, z=0, bounds=(0, 2, 0, 2), channels=fov.channel_ids
    )
    np.testing.assert_array_equal(np.asarray(window)[0], stack(z=5)[0, 0:2, 0:2])
    mask = masked_volume_run.read_mask(fov, "Nuclei", z=0, t=0)
    np.testing.assert_array_equal(mask, stack(z=5)[0] % 7)


# P98: calibration changed after publication -------------------------------------------------


def test_p98_a_calibration_added_after_publication_refuses_the_old_run_and_is_rerecorded(
    tmp_path,
):
    root, out = tmp_path / "exp", tmp_path / "out"
    volumes(root, count=1)
    published(root, out)
    before = manifest_data(out)
    assert size(entry(before, "ctrl/rep1/s0.ome.tif"), "Z")["source"] == "unknown"
    assert before["checks"][0]["counts"] == {"x": 1, "y": 1, "z": 1}
    state(out, ".,X,0.2,micrometer\n.,Y,0.2,micrometer\n.,Z,1.5,micrometer\n")
    with pytest.raises(RunInputsError, match="RUN_FOLDER_STALE.*calibration.csv"):
        RunInputs.open(out)
    published(root, out)
    after = manifest_data(out)
    z = size(entry(after, "ctrl/rep1/s0.ome.tif"), "Z")
    assert (z["source"], z["value"], z["reason"]) == ("stated", 1.5, None)
    assert after["checks"] == []
    RunInputs.open(out)  # the re-run is current


# P77: an OME-Zarr multiscale volume is described and read at level 0 only (VC14) -------------


def _two_level_store(path, level0, level1, scale0, scale1):
    from zarr_tree import _array, write_ngff, zarr_major

    write_ngff(path, level0, "zyx", scale=scale0, units=dict.fromkeys("zyx", "micrometer"))
    import zarr

    group = (
        zarr.open_group(str(path), mode="a", zarr_format=2)
        if zarr_major() >= 3
        else zarr.open_group(str(path), mode="a")
    )
    _array(group, "1", level1, (1, *level1.shape[1:]))
    attrs = dict(group.attrs)
    multiscale = attrs["multiscales"][0]
    multiscale["datasets"].append(
        {"path": "1", "coordinateTransformations": [{"type": "scale", "scale": scale1}]}
    )
    group.attrs.update(attrs)


def test_p77_a_multiscale_volume_is_described_and_read_at_level_0_only(tmp_path):
    pytest.importorskip("zarr")
    root, out = tmp_path / "exp", tmp_path / "out"
    level0 = stack(z=20, y=8, x=8)
    level1 = (level0[::4, ::2, ::2] + 1000).astype(np.uint16)  # other values: never seen
    _two_level_store(root / "ctrl/rep1/a.zarr", level0, level1, [0.7, 0.15, 0.1], [2.8, 0.3, 0.2])
    published(root, out)
    data = manifest_data(out)
    image = entry(data, "ctrl/rep1/a.zarr")
    assert (image["z_count"], image["image_kind"]) == (20, "volume")
    steps = {r: (size(image, r)["value"], size(image, r)["source"]) for r in "XYZ"}
    assert steps == {"X": (0.1, "header"), "Y": (0.15, "header"), "Z": (0.7, "header")}
    inputs = RunInputs.open(out)
    fov = inputs.fovs()[0]
    assert fov.z_count == 20
    resolved = inputs.resolve_request(Request(z_indices=(0, 19)))
    assert [p.z for p in resolved.selections[0].planes] == [(0,), (19,)]
    for z in (0, 19):
        np.testing.assert_array_equal(inputs.read_plane(fov, z=z, t=0)[0], level0[z])


# P83: one label value across Z planes, masks, FOVs and time points ---------------------------


@pytest.fixture
def labelled_run(tmp_path):
    """Two FOVs, T = 2, Z = 4, two mask types; value 7 on z = 1-3 everywhere."""
    root, out, masks = tmp_path / "exp", tmp_path / "out", tmp_path / "masks"
    label = np.zeros((2, 4, 6, 8), np.uint16)
    label[:, 1:4, 2:4, 2:5] = 7
    for name in ("a", "b"):
        write_ome(root / f"ctrl/rep1/{name}.ome.tif", stack(z=4, t=2), "TZYX")
        for mask in ("Cells", "Nuclei"):
            write_ome(masks / f"{mask}/ctrl/rep1/{name}.ome.tif", label, "TZYX")
    from volume_tree import TZYX

    published(root, out, TZYX, masks_folder=masks)
    return RunInputs.open(check_masks(out)), label


def test_p83_a_3d_object_is_keyed_by_fov_mask_and_time_point(labelled_run):
    inputs, label = labelled_run
    fovs = inputs.fovs()
    assert len(fovs) == 2
    keys = set()
    for fov in fovs:
        for mask in ("Cells", "Nuclei"):
            for t in (0, 1):
                volume = inputs.read_mask_volume(fov, mask, t=t)
                assert volume.shape == (4, 6, 8)  # one 3-D array per (FOV, mask, t)
                np.testing.assert_array_equal(volume, label[t])
                assert [z for z in range(4) if (volume[z] == 7).any()] == [1, 2, 3]
                keys.add((fov.key, mask, t, 7))
    assert len(keys) == 8  # value 7 is eight distinct objects: never merged across the keys


def test_p83_per_plane_reads_are_keyed_with_z(labelled_run):
    inputs, label = labelled_run
    request = Request(masks=(MaskRequest("Nuclei"),), z_indices=(1, 2))
    for selection in inputs.resolve_request(request).require():
        keys = [(p.t, p.z) for p in selection.planes]
        assert keys == [(0, (1,)), (0, (2,)), (1, (1,)), (1, (2,))]
        for t, (z,) in keys:
            plane = inputs.read_objects(selection, "Nuclei", t=t, z=z)
            np.testing.assert_array_equal(plane, label[t, z])


# P85 (RGB half): an anisotropic RGB volume keeps its steps and channels as declared ----------


def test_p85_an_anisotropic_rgb_volume_keeps_its_steps_and_channels(tmp_path):
    from volume_tree import CALIBRATED

    root, out = tmp_path / "exp", tmp_path / "out"
    rgb = (np.arange(4 * 6 * 8 * 3).reshape(4, 6, 8, 3) % 251).astype(np.uint8)
    path = root / "ctrl/rep1/a.ome.tif"
    path.parent.mkdir(parents=True)
    import tifffile

    tifffile.imwrite(
        path, rgb, ome=True, photometric="rgb", metadata={"axes": "ZYXS", **CALIBRATED}
    )
    result = published(root, out, AxisMapping("ZYXS", "ZYXC"), image_type="rgb")
    assert result.written
    image = entry(manifest_data(out), "ctrl/rep1/a.ome.tif")
    assert (image["image_kind"], image["z_count"], image["c_count"]) == ("volume", 4, 3)
    steps = {r: size(image, r)["value"] for r in "XYZ"}
    assert steps == {"X": 0.1, "Y": 0.15, "Z": 0.7}  # as recorded: no single scalar size
    inputs = RunInputs.open(out)
    fov = inputs.fovs()[0]
    assert fov.channel_ids == ("R", "G", "B")
    plane = inputs.read_plane(fov, z=2, t=0)
    np.testing.assert_array_equal(np.moveaxis(np.asarray(plane), 0, -1), rgb[2])


# P65 (d), (e): one value in two FOVs; a per-plane read of one object on two planes -----------


@pytest.fixture
def nuclei_run(tmp_path):
    """P59's stacks (ZYX, Z = 5) with Nuclei masks: value 7 in both FOVs, 9 on one plane."""
    root, out, masks = tmp_path / "exp", tmp_path / "out", tmp_path / "masks"
    labels = {"a": np.zeros((5, 6, 8), np.uint16), "b": np.zeros((5, 6, 8), np.uint16)}
    labels["a"][1:3, 1:3, 1:3] = 7  # one object on z = 1 and 2
    labels["a"][1, 4:6, 5:7] = 9  # an object on z = 1 only
    labels["b"][3, 2:4, 2:4] = 7  # the same value, another FOV
    for name, label in labels.items():
        write_ome(root / f"ctrl/rep1/{name}.ome.tif", stack(z=5), "ZYX")
        write_ome(masks / f"Nuclei/ctrl/rep1/{name}.ome.tif", label, "ZYX")
    published(root, out, masks_folder=masks)
    return RunInputs.open(check_masks(out)), labels


def test_p65d_one_value_in_two_fovs_is_two_objects(nuclei_run):
    inputs, labels = nuclei_run
    found = {}
    for fov in inputs.fovs():
        volume = inputs.read_mask_volume(fov, "Nuclei", t=0)
        np.testing.assert_array_equal(volume, labels[fov.key[-1]])
        found[(fov.key, "Nuclei", 0, 7)] = tuple(np.flatnonzero((volume == 7).any(axis=(1, 2))))
    # Each read is one FOV's volume: value 7 is two objects, keyed apart, never joined.
    assert sorted(found.values()) == [(1, 2), (3,)] and len(found) == 2


def test_p65e_per_plane_reads_of_one_object_are_keyed_by_plane(nuclei_run):
    inputs, labels = nuclei_run
    request = Request(masks=(MaskRequest("Nuclei"),), z_indices=(1, 2))
    rows = {}
    for selection in inputs.resolve_request(request).require():
        key = selection.key
        for plane in selection.planes:
            (z,) = plane.z
            read = inputs.read_objects(selection, "Nuclei", t=plane.t, z=z)
            np.testing.assert_array_equal(read, labels[key[-1]][z])
            for value in np.unique(read[read > 0]).tolist():
                row = (key, "Nuclei", plane.t, z, value)
                assert row not in rows  # no duplicate key
                rows[row] = int((read == value).sum())
    a = next(k for k, *_ in rows if k[-1] == "a")
    b = next((k for k, *_ in rows if k[-1] == "b"), None)
    # Object 7 of FOV a: one row per plane; object 9: a row on z = 1 only, none on z = 2.
    assert (a, "Nuclei", 0, 1, 7) in rows and (a, "Nuclei", 0, 2, 7) in rows
    assert (a, "Nuclei", 0, 1, 9) in rows and (a, "Nuclei", 0, 2, 9) not in rows
    assert b is None  # FOV b's 7 is on z = 3, outside the selection: no row, never a zero
