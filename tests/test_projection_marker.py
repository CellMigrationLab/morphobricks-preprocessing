"""Projected copies whose conversion record is gone are refused (owner decision, 2026-11-08).

The regression is ``test_projected_copies_without_their_record_are_refused``: before, a copy
tree whose record was deleted looked like plain 2-D images, and ``check`` and ``run`` accepted
it with no trace that it was a projection.
"""

import json

import numpy as np
import pytest
import tifffile

from described_tree import run_described
from morphobricks_preprocessing import AxisMapping, Projection, convert_experiment
from morphobricks_preprocessing.conversion_record import RECORD_FILENAME
from morphobricks_preprocessing.run.preflight import preflight
from test_projection_convert import NAMES, ZCYX, codes, stack_experiment

CYX = AxisMapping("CYX", tuple("CYX"))
CODE = "projection_record_missing"
pytestmark = pytest.mark.filterwarnings("ignore:No experiment description:UserWarning")


def projected_tree(tmp_path):
    exp, copies = tmp_path / "exp", tmp_path / "copies"
    stack_experiment(exp)
    done = convert_experiment(exp, ZCYX, copies, projection=Projection("max", None))
    assert done.written, done.issues
    return copies


def test_projected_copies_without_their_record_are_refused(tmp_path):
    copies = projected_tree(tmp_path)
    assert CODE not in codes(preflight(copies).issues)
    (copies / RECORD_FILENAME).unlink()
    pre = preflight(copies)
    assert not pre.ok and CODE in codes(pre.issues)
    issue = next(i for i in pre.issues if i.code == CODE)
    assert set(issue.paths) == set(NAMES) and "convert --project" in issue.action
    out = tmp_path / "out"
    run = run_described(copies, CYX, output_folder=out)
    assert (
        not run.written and CODE in codes(run.issues) and not (out / "run_manifest.json").exists()
    )


def test_a_record_that_lists_the_image_as_copied_does_not_vouch_for_it(tmp_path):
    copies = projected_tree(tmp_path)
    path = copies / RECORD_FILENAME
    record = json.loads(path.read_text(encoding="utf-8"))
    record["files"][0].update(action="copied", projection=None)
    path.write_text(json.dumps(record), encoding="utf-8")
    pre = preflight(copies)
    assert not pre.ok
    assert CODE in codes(pre.issues) or "conversion_record_unreadable" in codes(pre.issues)


def test_a_plain_ome_tiff_without_the_marker_is_unaffected(tmp_path):
    folder = tmp_path / "plain"
    for name in NAMES:
        data = np.zeros((3, 8, 9), np.uint16)
        (folder / name).parent.mkdir(parents=True, exist_ok=True)
        tifffile.imwrite(
            folder / name, data, ome=True, photometric="minisblack",
            metadata={"axes": "CYX", "Description": "an ordinary description"},
        )  # fmt: skip
    pre = preflight(folder)
    assert CODE not in codes(pre.issues) and pre.conversion is None


def test_the_check_reads_no_pixels(tmp_path, monkeypatch):
    copies = projected_tree(tmp_path)
    (copies / RECORD_FILENAME).unlink()

    def no_pixels(self, *args, **kwargs):
        raise AssertionError("a pixel read")

    monkeypatch.setattr(tifffile.TiffPage, "asarray", no_pixels)
    from morphobricks_preprocessing.projection_marker import marked_images

    assert marked_images(copies, NAMES) == sorted(NAMES)


def _record_marker_logs(caplog):
    caplog.set_level("DEBUG", logger="morphobricks_preprocessing")


def test_an_imagej_tiff_is_not_marked_and_logs_nothing(tmp_path, caplog):
    from morphobricks_preprocessing.projection_marker import is_projected_copy

    path = tmp_path / "a.tif"
    tifffile.imwrite(path, np.zeros((2, 4, 4), np.uint8), imagej=True)
    _record_marker_logs(caplog)
    assert is_projected_copy(path) is False
    assert caplog.records == []


def test_a_malformed_ome_description_is_not_marked_and_logs_no_traceback(tmp_path, caplog):
    from morphobricks_preprocessing.projection_marker import is_projected_copy

    path = tmp_path / "b.tif"
    tifffile.imwrite(path, np.zeros((4, 4), np.uint8), description="<OME><Image>")
    _record_marker_logs(caplog)
    assert is_projected_copy(path) is False
    assert len(caplog.records) == 1 and not caplog.records[0].exc_info


def test_a_marked_projection_is_still_marked(tmp_path):
    from morphobricks_preprocessing.projection_marker import marked_images

    copies = projected_tree(tmp_path)
    assert set(marked_images(copies, NAMES)) == set(NAMES)


@pytest.mark.parametrize("size", range(9))
def test_a_tiff_of_a_few_bytes_is_not_marked_and_the_run_refuses_it(tmp_path, size):
    """A file cut within its first header (3 to 7 bytes) stopped the plan with ``struct.error``."""
    from morphobricks_preprocessing.projection_marker import is_projected_copy

    path = tmp_path / "experiment" / "ctrl" / "r1" / "a.tif"
    path.parent.mkdir(parents=True)
    tifffile.imwrite(path, np.zeros((4, 4), np.uint8))
    path.write_bytes(path.read_bytes()[:size])
    assert is_projected_copy(path) is False
    pre = preflight(tmp_path / "experiment", tmp_path / "out")
    assert "unreadable_tiff" in {issue.code for issue in pre.issues}
