"""``RunInputs.open`` on a run of volumes only, which has no histogram table (#801, ADR 0010 VC1).

The runs are real ones, made behind the closed gate (``z_gate.open_gate``); the refusal of
volumes is lifted by ``volume_run.open_volumes``, as step Z3 will drop it.
"""

from __future__ import annotations

import pickle

import numpy as np
import pytest

from described_tree import check_masks, run_described
from morphobricks_preprocessing import AxisMapping, RunInputs, run_inputs
from morphobricks_preprocessing.report_page_source import ReportSourceError, recorded_page_inputs
from morphobricks_preprocessing.run_folder_errors import RunFolderError
from morphobricks_preprocessing.run_inputs_error import RunInputsError
from tiff_tree import write_data
from volume_run import open_volumes
from volume_tree import write_ome
from z_gate import open_gate

A, B = "ctrl/rep1/a.ome.tif", "drug/rep1/b.ome.tif"
TABLE = "plane_histograms.parquet"
ZYX = AxisMapping("ZYX", "ZYX")


def _stack(seed, z=5):
    return np.random.default_rng(seed).integers(0, 1000, (z, 16, 16), dtype=np.uint16)


def _run(tmp_path, monkeypatch, sizes=(5, 5), **kwargs):
    """Run two stacks of ``sizes`` slices; return the output folder and the pixels written."""
    open_gate(monkeypatch)
    pixels = {path: _stack(i, z) for i, (path, z) in enumerate(zip((A, B), sizes, strict=True))}
    for path, data in pixels.items():
        write_ome(tmp_path / "exp" / path, data, "ZYX")
    out = tmp_path / "out"
    result = run_described(tmp_path / "exp", ZYX, output_folder=out, **kwargs)
    assert result.written, result.issues
    return out, pixels


def test_a_run_of_volumes_only_opens_and_gives_its_planes_and_volumes(tmp_path, monkeypatch):
    out, pixels = _run(tmp_path, monkeypatch)
    assert not (out / TABLE).exists()
    run = pickle.loads(pickle.dumps(open_volumes(monkeypatch, out)))
    assert [(f.relative_path, f.z_count, f.t_count, f.plane_ids) for f in run.fovs()] == [
        (A, 5, 1, ()),
        (B, 5, 1, ()),
    ]
    for reader in (run, run.for_image(B)):  # as a brick's worker reads it
        for z in range(5):
            np.testing.assert_array_equal(reader.read_plane(B, z=z)[0], pixels[B][z])
        whole = np.asarray(reader.read_image(B, volume=True))[0, :, 0]
        np.testing.assert_array_equal(whole, pixels[B])
    with pytest.raises(RunInputsError, match="no plane is chosen"):
        run.read_plane(A)


def test_a_mask_of_a_run_of_volumes_only_is_read_whole(tmp_path, monkeypatch):
    labels = np.zeros((5, 16, 16), np.uint16)
    labels[1:3, 2:6, 2:6] = 7
    masks = tmp_path / "masks"
    for path in (A, B):
        name = path.replace(".ome", "")
        write_data(masks / "Nuclei" / name, labels, axes="ZYX")
    out, _ = _run(tmp_path, monkeypatch, masks_folder=masks, mask_axes={"Nuclei": "ZYX"})
    monkeypatch.setattr(run_inputs, "refuse_volumes", lambda manifest: None)
    run = RunInputs.open(check_masks(out))
    np.testing.assert_array_equal(run.read_mask_volume(A, "Nuclei"), labels)


@pytest.mark.parametrize(
    "ask",
    [
        lambda run: run.histograms(),
        lambda run: run.histograms([A]),
        lambda run: run.image_qc(),
        lambda run: run.require_plane_statistics([A]),
        lambda run: run.for_image(A).histograms([A]),
    ],
)
def test_asking_for_a_table_the_run_does_not_have_is_a_coded_refusal(tmp_path, monkeypatch, ask):
    out, _ = _run(tmp_path, monkeypatch)
    run = open_volumes(monkeypatch, out)
    with pytest.raises(RunInputsError, match="not computed for volumes") as caught:
        ask(run)
    assert caught.value.code == "VOLUME_STATISTICS_NOT_COMPUTED"


def test_the_public_gate_stays_closed(tmp_path, monkeypatch):
    out, _ = _run(tmp_path, monkeypatch)
    with pytest.raises(RunInputsError, match="records Z-stacks"):
        RunInputs.open(out)


@pytest.mark.parametrize("sizes", [(1, 1), (5, 1)], ids=["planes", "mixed"])
def test_a_table_the_run_recorded_and_that_is_gone_is_still_stale(tmp_path, monkeypatch, sizes):
    out, pixels = _run(tmp_path, monkeypatch, sizes, missing_as_singleton=True)
    run = open_volumes(monkeypatch, out)
    assert {r.source_relative_path for r in run.histograms([B])} == {B}
    np.testing.assert_array_equal(run.read_plane(B)[0], pixels[B][0])
    (out / TABLE).unlink()
    with pytest.raises(RunFolderError) as caught:
        open_volumes(monkeypatch, out)
    assert (caught.value.code, caught.value.paths) == ("RUN_FOLDER_STALE", (TABLE,))


def test_an_earlier_runs_table_not_removed_yet_is_not_read(tmp_path, monkeypatch):
    # A publication is committed by its manifest; the tables it removes go after it.
    out, _ = _run(tmp_path, monkeypatch)
    (out / TABLE).write_bytes(b"the table of an earlier run")
    assert len(open_volumes(monkeypatch, out).fovs()) == 2


def test_the_report_page_of_such_a_run_is_refused_by_name_until_it_has_its_section(
    tmp_path, monkeypatch
):
    out, _ = _run(tmp_path, monkeypatch)
    monkeypatch.setattr("morphobricks_preprocessing.run_inputs.refuse_volumes", lambda _: None)
    with pytest.raises(ReportSourceError, match="records no image QC table"):
        recorded_page_inputs(out, tmp_path / "exp", ((), (None, "no mask")))
