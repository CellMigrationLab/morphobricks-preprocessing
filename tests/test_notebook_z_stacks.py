"""The notebook's question for Z-stacks: keep them, or make flat copies (Z-stack plan Z5)."""

from __future__ import annotations

import sys

import numpy as np
import pytest

pytest.importorskip("ipywidgets")
pytest.importorskip("matplotlib")

from consumer_tree import install_package, manifest_text  # noqa: E402
from morphobricks_preprocessing import RunInputs, volume_check  # noqa: E402
from morphobricks_preprocessing import notebook_style as ui  # noqa: E402
from morphobricks_preprocessing.axes import AxisMapping  # noqa: E402
from morphobricks_preprocessing.manifest import read_manifest  # noqa: E402
from morphobricks_preprocessing.notebook_ui import PreprocessingNotebook  # noqa: E402
from morphobricks_preprocessing.planes import plane_layout  # noqa: E402
from morphobricks_preprocessing.volume_estimate import (  # noqa: E402
    FAST,
    SLOW,
    duration_words,
    estimate_volumes,
)
from test_notebook_check_save import FOLDERS, answer_all  # noqa: E402
from test_notebook_projection import _text, write_stacks  # noqa: E402
from volume_tree import write_ome  # noqa: E402
from zarr_tree import write_ngff  # noqa: E402

pytestmark = pytest.mark.usefixtures("legacy_grid")
SHAPE = (5, 3, 16, 16)
PLANES = 5 * 3 * len(FOLDERS)


@pytest.fixture
def tools(tmp_path, monkeypatch):
    """Two installed tools (stubs, no pip): one that takes volumes and one that does not."""
    site = tmp_path / "site"
    for name, support in (("volumer", "volumes"), ("flatter", "none")):
        text = manifest_text(name, f"The {name}", volume_support=f'"{support}"')
        names = {"distribution": name, "package": name, "consumer": name}
        install_package(site, text, **names)
    monkeypatch.setattr(sys, "path", [str(site), *sys.path])


def opened(root, out):
    nb = PreprocessingNotebook(str(root), output_folder=str(out))
    nb.steps()
    nb.scan_button.click()
    nb.check_button.click()
    return nb


@pytest.fixture
def nb(tmp_path):
    write_stacks(tmp_path / "exp", "ZCYX", SHAPE)
    return opened(tmp_path / "exp", tmp_path / "out")


def confirm(nb):
    if not nb.preview_checked.value:
        nb.preview_checked.button.click()
    assert not nb.confirm_button.disabled, nb.confirm_blocker.value
    nb.confirm_button.click()
    answer_all(nb)
    assert nb.save_experiment()


def test_nothing_is_chosen_and_the_card_says_what_was_found(nb):
    assert ui.is_visible(nb.projection_card)
    assert nb.z_choice.value is None and not nb._keeps_stacks()
    assert not ui.is_visible(nb.keep_box) and not ui.is_visible(nb.projection_box)
    assert f"Found: {len(FOLDERS)} Z-stacks of 5 Z planes" in _text(nb.z_found.value)
    nb.preview_checked.button.click()
    assert nb.confirm_button.disabled
    assert "keep them or to make flat copies" in _text(nb.confirm_blocker.value)
    assert "Now choose what to do with the Z-stacks below" in nb.preview_checked.message.value


def test_keeping_shows_the_cost_before_any_pixel_is_read(nb, monkeypatch):
    monkeypatch.setattr(volume_check, "iter_planes", lambda *a, **k: pytest.fail("a read"))
    nb.z_choice.value = "keep"
    assert ui.is_visible(nb.keep_box) and not ui.is_visible(nb.projection_box)
    said = _text(nb.z_estimate.value)
    assert f"{len(FOLDERS)} Z-stacks" in said and "5 Z planes" in said and "3 channel" in said
    assert f"{PLANES} planes to read" in said
    assert "not a measurement" in said and "Google Drive can be much slower" in said
    assert "Memory: about" in said and "Disk space" in said
    nb.z_choice.value = "flatten"  # the answer can be changed
    assert ui.is_visible(nb.projection_box) and not ui.is_visible(nb.keep_box)
    assert not nb._keeps_stacks() and "z stacks not chosen" in _text(nb.axis_status.value)


def test_kept_stacks_go_through_every_step_and_the_choice_is_taken_over(nb, tmp_path):
    out = tmp_path / "out"
    nb.z_choice.value = "keep"
    confirm(nb)
    plan = _text(nb.plan.value)
    assert f"{len(FOLDERS)} Z-stacks kept as 3-D" in plan and "plane_histograms" not in plan
    result = nb.run()
    assert result.written and result.plane_count == 0, result.issues
    assert read_manifest(out / "run_manifest.json").z_handling == "kept"
    assert {f.z_count for f in RunInputs.open(out).fovs()} == {5}
    assert not (out / "plane_histograms.parquet").exists()
    said = _text(nb.run_status.value)
    assert f"{len(FOLDERS)} Z-stacks read and kept as 3-D" in said and "Table:" not in said
    assert "There is no histogram table" in _text(nb.run_next.value)
    assert nb.csv_file.value == ""
    assert "are not computed for Z-stacks" in _text(nb.stats_status.value)
    again = opened(tmp_path / "exp", out)
    assert again.z_choice.value == "keep"  # the earlier run's choice, as on every route
    assert "The earlier run in this output folder kept" in _text(again.z_found.value)
    again.output.value = str(tmp_path / "out2")
    again.scan_button.click()
    again.check_button.click()
    assert again.z_choice.value is None  # another output folder: asked again


def test_a_tool_that_takes_no_volumes_is_refused_before_the_run(nb, tools, tmp_path):
    nb.z_choice.value = "keep"
    assert [label for label, _ in nb.next_tool.options][1:] == ["The flatter", "The volumer"]
    assert nb.next_tool.value == ""  # none is chosen for the user
    nb.preview_checked.button.click()
    assert not nb.confirm_button.disabled
    nb.next_tool.value = "flatter"
    assert "This tool does not take these images" in _text(nb.next_tool_status.value)
    assert nb.confirm_button.disabled
    assert "the next tool you chose does not take these images" in _text(nb.confirm_blocker.value)
    nb.next_tool.value = "volumer"
    assert "This tool takes these images" in _text(nb.next_tool_status.value)
    confirm(nb)
    assert nb.run().written
    record = read_manifest(tmp_path / "out" / "run_manifest.json").consumer_check
    assert record["consumer"] == "volumer"


def test_plane_images_beside_kept_stacks_keep_their_table(tmp_path):
    root, out = tmp_path / "exp", tmp_path / "out"
    write_stacks(root, "CYX", SHAPE[1:])
    for path in root.rglob("a.tif"):
        path.rename(path.with_name("plane.tif"))
    write_stacks(root, "ZCYX", SHAPE)
    nb = opened(root, out)
    nb.missing_as_singleton.set(True)  # the plane images have no Z
    assert "and 4 plane images" in _text(nb.z_found.value)
    nb.z_choice.value = "keep"
    confirm(nb)
    plan = _text(nb.plan.value)
    assert "plane_histograms.parquet" in plan and "4 Z-stacks kept as 3-D" in plan
    result = nb.run()
    assert result.written and result.plane_count == 4, result.issues
    assert "4 planes in the table, 4 Z-stacks read and kept as 3-D" in _text(nb.run_status.value)
    assert nb.csv_file.value == str(result.csv_path)


def test_without_a_tool_the_run_checks_none(nb, tmp_path):
    nb.z_choice.value = "keep"
    assert "No installed tool says which images it takes" in _text(nb.next_tool_status.value)
    confirm(nb)
    assert nb.run().written
    assert read_manifest(tmp_path / "out" / "run_manifest.json").consumer_check["consumer"] is None


# The arithmetic ------------------------------------------------------------------------------


def layout_of(path, axes):
    mapping = AxisMapping(axes, axes)
    return plane_layout(path, mapping, measure=False), mapping, path.stat().st_size


def test_the_estimate_is_counted_from_the_header(tmp_path):
    one = write_ome(tmp_path / "a.ome.tif", np.zeros((2, 4, 3, 20, 30), np.uint16), "TZCYX")
    two = write_ome(tmp_path / "b.ome.tif", np.zeros((6, 20, 30), np.uint16), "ZYX")
    stacks = [layout_of(one, "TZCYX"), layout_of(two, "ZYX")]
    found = estimate_volumes(stacks)
    assert found.images == 2 and found.planes == 24 + 6
    assert found.sizes == {"T": (1, 2), "Z": (4, 6), "C": (1, 3)}
    assert found.decoded_bytes == 30 * 20 * 30 * 2
    assert found.stored_bytes == one.stat().st_size + two.stat().st_size
    assert (found.parts, found.decodes) == (30, 30)  # one page per plane
    assert found.memory == max(volume_check.plan_memory(s[0]).pictures for s in stacks) + max(
        volume_check.plan_memory(s[0]).reading for s in stacks
    )
    read, work = found.stored_bytes / 1e6, found.decoded_bytes / 1e6
    assert found.seconds == pytest.approx([read / s[0] + work / s[1] for s in (FAST, SLOW)])
    assert estimate_volumes([]) is None


def test_a_chunk_that_holds_several_planes_is_counted_once_per_plane(tmp_path):
    data = np.zeros((8, 32, 32), np.uint16)
    path = write_ngff(tmp_path / "a.ome.zarr", data, "zyx", chunks=(4, 16, 32))
    mapping = AxisMapping("ZYX", "ZYX")
    layout = plane_layout(path, mapping, measure=False)
    found = estimate_volumes([(layout, mapping, 1000)])
    assert found.parts == 2 * 2 * 1 and found.decodes == 8 * 2 * 1


def test_durations_are_rounded_up_in_words():
    said = [duration_words(s) for s in (3, 61, 89 * 60, 5 * 3600 + 1)]
    assert said == ["under a minute", "2 minutes", "89 minutes", "6 hours"]
