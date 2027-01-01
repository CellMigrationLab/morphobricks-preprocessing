"""``RunInputs.open`` on a run of volumes only, which has no histogram table (#801, ADR 0010 VC1).

The runs are real ones, of 3-D stacks the user chose to keep.
"""

from __future__ import annotations

import pickle

import numpy as np
import pytest

from described_tree import check_masks, run_described
from morphobricks_preprocessing import AxisMapping, RunInputs
from morphobricks_preprocessing.report_page_source import recorded_page_inputs
from morphobricks_preprocessing.run.modes import RunMode
from morphobricks_preprocessing.run_folder_errors import RunFolderError
from morphobricks_preprocessing.run_inputs_error import RunInputsError
from morphobricks_preprocessing.stack_sum import summed
from tiff_tree import write_data
from volume_tree import write_ome

A, B = "ctrl/rep1/a.ome.tif", "drug/rep1/b.ome.tif"
TABLE = "plane_histograms.parquet"
ZYX = AxisMapping("ZYX", "ZYX")
KEEP = RunMode(keep_z_stacks=True)


def _stack(seed, z=5):
    return np.random.default_rng(seed).integers(0, 1000, (z, 16, 16), dtype=np.uint16)


def _run(tmp_path, sizes=(5, 5), **kwargs):
    """Run two stacks of ``sizes`` slices; return the output folder and the pixels written."""
    pixels = {path: _stack(i, z) for i, (path, z) in enumerate(zip((A, B), sizes, strict=True))}
    for path, data in pixels.items():
        write_ome(tmp_path / "exp" / path, data, "ZYX")
    out = tmp_path / "out"
    result = run_described(tmp_path / "exp", ZYX, output_folder=out, mode=KEEP, **kwargs)
    assert result.written, result.issues
    return out, pixels


def test_a_run_of_volumes_only_opens_and_gives_its_planes_and_volumes(tmp_path):
    out, pixels = _run(tmp_path)
    assert not (out / TABLE).exists()
    run = pickle.loads(pickle.dumps(RunInputs.open(out)))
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


def test_a_mask_of_a_run_of_volumes_only_is_read_whole(tmp_path):
    labels = np.zeros((5, 16, 16), np.uint16)
    labels[1:3, 2:6, 2:6] = 7
    masks = tmp_path / "masks"
    for path in (A, B):
        name = path.replace(".ome", "")
        write_data(masks / "Nuclei" / name, labels, axes="ZYX")
    out, _ = _run(tmp_path, masks_folder=masks, mask_axes={"Nuclei": "ZYX"})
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
def test_asking_for_a_table_the_run_does_not_have_is_a_coded_refusal(tmp_path, ask):
    out, _ = _run(tmp_path)
    run = RunInputs.open(out)
    with pytest.raises(RunInputsError, match="not computed for volumes") as caught:
        ask(run)
    assert caught.value.code == "VOLUME_STATISTICS_NOT_COMPUTED"


@pytest.mark.parametrize("sizes", [(1, 1), (5, 1)], ids=["planes", "mixed"])
def test_a_table_the_run_recorded_and_that_is_gone_is_still_stale(tmp_path, sizes):
    out, pixels = _run(tmp_path, sizes, missing_as_singleton=True)
    run = RunInputs.open(out)
    assert {r.source_relative_path for r in run.histograms([B])} == {B}
    np.testing.assert_array_equal(run.read_plane(B)[0], pixels[B][0])
    (out / TABLE).unlink()
    with pytest.raises(RunFolderError) as caught:
        RunInputs.open(out)
    assert (caught.value.code, caught.value.paths) == ("RUN_FOLDER_STALE", (TABLE,))


def test_an_earlier_runs_table_not_removed_yet_is_not_read(tmp_path):
    # A publication is committed by its manifest; the tables it removes go after it.
    out, _ = _run(tmp_path)
    (out / TABLE).write_bytes(b"the table of an earlier run")
    assert len(RunInputs.open(out).fovs()) == 2


def test_the_report_page_of_such_a_run_has_the_measures_of_the_sums_only(tmp_path):
    out, _ = _run(tmp_path)
    page = recorded_page_inputs(out, tmp_path / "exp", ((), (None, "no mask")))
    assert len(page.manifest.files) == 2  # no table: one row for each sum of slices
    assert {row.relative_path for row in page.qc_rows} == summed(page.run_report)
