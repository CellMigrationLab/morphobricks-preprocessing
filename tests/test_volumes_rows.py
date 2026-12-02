"""Spec ADR 0010: conformance rows testable in preprocessing alone (P65 b, P76, P84, P90, P95, P98).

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
