"""The notebook's question for Z-stacks: keep them, or make flat copies (Z-stack plan Z5)."""

from __future__ import annotations

import json
import sys

import numpy as np
import pytest
import tifffile

pytest.importorskip("ipywidgets")
pytest.importorskip("matplotlib")

from consumer_tree import install_package, manifest_text  # noqa: E402
from morphobricks_preprocessing import RunInputs, volume_check, z_stack_service  # noqa: E402
from morphobricks_preprocessing import notebook_style as ui  # noqa: E402
from morphobricks_preprocessing.axes import AxisMapping  # noqa: E402
from morphobricks_preprocessing.channel_identity_text import channel_identity_summary  # noqa: E402
from morphobricks_preprocessing.cli import main  # noqa: E402
from morphobricks_preprocessing.manifest import read_manifest  # noqa: E402
from morphobricks_preprocessing.notebook_ui import PreprocessingNotebook  # noqa: E402
from morphobricks_preprocessing.planes import plane_layout  # noqa: E402
from morphobricks_preprocessing.report import REPORT_FILENAME  # noqa: E402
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


@pytest.fixture(autouse=True)
def installed(monkeypatch):
    """List only the tools a test installs, whatever this computer has: the roots searched."""
    roots, real = [], z_stack_service.discover
    monkeypatch.setattr(
        z_stack_service, "discover", lambda b: real(b, path_entries=list(roots), meta_path=[])
    )
    return roots


@pytest.fixture
def tools(tmp_path, monkeypatch, installed):
    """Three tools (stubs, no pip): for volumes, for planes only, and one that needs a Z step."""
    site = tmp_path / "site"
    rules = {
        "volumer": {"volume_support": '"volumes"'},
        "flatter": {},
        "measurer": {"volume_support": '"volumes"', "requires_calibration": '["z"]'},
    }
    for name, rule in rules.items():
        names = {"distribution": name, "package": name, "consumer": name}
        install_package(site, manifest_text(name, f"The {name}", **rule), **names)
    installed.append(str(site))
    monkeypatch.setattr(sys, "path", [str(site), *sys.path])  # the run's own discovery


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


def test_the_cost_follows_the_content_check_box_at_once(nb):
    nb.z_choice.value = "keep"
    nb.verify_content.value = False
    once = nb.z_estimate.value
    nb.verify_content.value = True
    assert nb.z_estimate.value != once
    nb.verify_content.value = False
    assert nb.z_estimate.value == once


def test_kept_stacks_go_through_every_step_and_the_choice_is_taken_over(nb, tmp_path):
    out = tmp_path / "out"
    nb.z_choice.value = "keep"
    confirm(nb)
    plan = _text(nb.plan.value)
    assert f"{len(FOLDERS)} Z-stacks kept as 3-D" in plan and "plane_histograms" not in plan
    assert nb.run_button.description == " Read the images"
    assert "no histogram is computed" in nb.run_button.tooltip
    result = nb.run()
    assert nb.run_button.description == " Read the images"  # also once it has run
    checked = nb.report_link.widget.outputs[0]["data"]["text/html"]
    assert "Intensity is not checked for Z-stacks" in checked and "0 warnings" not in checked
    assert channel_identity_summary(result.channel_identity) in checked
    assert "0 findings" not in checked
    assert result.written and result.plane_count == 0, result.issues
    assert read_manifest(out / "run_manifest.json").z_handling == "kept"
    assert {f.z_count for f in RunInputs.open(out).fovs()} == {5}
    assert not (out / "plane_histograms.parquet").exists()
    said = _text(nb.run_status.value)
    assert f"{len(FOLDERS)} Z-stacks read and kept as 3-D" in said and "Table:" not in said
    assert "Every plane was read because" in said and "rows" not in said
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
    assert [label for label, _ in nb.next_tool.options][1:] == [
        "The flatter",
        "The measurer",
        "The volumer",
    ]
    assert nb.next_tool.value == ""  # none is chosen for the user
    nb.preview_checked.button.click()
    assert not nb.confirm_button.disabled
    nb.next_tool.value = "flatter"
    assert "The flatter does not take these images" in _text(nb.next_tool_status.value)
    plain = nb.next_tool_status.value.partition("<details>")[0]
    assert "A_VOLUME" not in plain and "volume_support" not in plain  # codes are folded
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
    assert nb.run_button.description == " Compute histograms"  # some are computed
    result = nb.run()
    assert result.written and result.plane_count == 4, result.issues
    assert "4 planes in the table, 4 Z-stacks read and kept as 3-D" in _text(nb.run_status.value)
    assert nb.csv_file.value == str(result.csv_path)


def state_z(nb, size):
    nb.calibration_target.value, nb.calibration_axes.value = ".", "Z"
    nb.calibration_size.value = size
    nb._state_size() if size else nb._remove_size()


def test_a_z_step_stated_or_removed_changes_what_the_tool_says(nb, tools):
    nb.z_choice.value, nb.next_tool.value = "keep", "measurer"
    nb.preview_checked.button.click()
    assert "does not take these images" in _text(nb.next_tool_status.value)
    assert nb.confirm_button.disabled
    state_z(nb, "0.5")
    assert "This tool takes these images" in _text(nb.next_tool_status.value)
    assert not nb.confirm_button.disabled and nb.confirm_blocker.value == ""
    state_z(nb, "")
    assert "does not take these images" in _text(nb.next_tool_status.value)
    assert nb.confirm_button.disabled and "next tool" in _text(nb.confirm_blocker.value)


def test_the_choice_is_locked_with_the_roles(nb, tools):
    nb.z_choice.value, nb.next_tool.value = "keep", "volumer"
    nb.preview_checked.button.click()
    assert not nb.z_choice.disabled and not nb.next_tool.disabled
    nb.confirm_button.click()
    assert nb.z_choice.disabled and nb.next_tool.disabled
    nb.confirm_button.click()  # Change axis roles
    assert not nb.z_choice.disabled and not nb.next_tool.disabled


def test_a_new_folder_check_asks_for_the_tool_again(nb, tools):
    nb.z_choice.value, nb.next_tool.value = "keep", "volumer"
    nb.scan_button.click()
    nb.check_button.click()
    assert nb.z_choice.value is None and nb.next_tool.value == ""


def test_the_card_is_above_the_button_it_blocks(nb):
    shown = list(nb.axis_box.children)
    assert nb.z_stacks_slot.children == (nb.projection_card,)
    assert shown.index(nb.z_stacks_slot) < shown.index(nb.confirm_button)


def test_step_two_says_that_kept_stacks_stay_whole(nb):
    said = lambda: _text("".join(n.value for n in nb.role_notes) + nb.plane_summary.value)  # noqa: E731
    assert "each becomes its own plane" in said() and "will be split into" in said()
    nb.z_choice.value = "keep"
    assert "kept together in 3-D" in said() and "The Z-stacks are kept in 3-D" in said()
    assert "its own plane" not in said() and "split" not in said()


def test_the_tool_is_checked_again_with_the_answer_on_missing_axes(tmp_path, tools):
    root = tmp_path / "exp"
    write_stacks(root, "ZCYX", SHAPE)
    plane = np.ones((3, 16, 16), np.uint16)
    write_ome(root / FOLDERS[0] / "plane.ome.tif", plane, "CYX")
    nb = opened(root, tmp_path / "out")
    nb.z_choice.value, nb.next_tool.value = "keep", "volumer"
    nb.missing_as_singleton.set(True)
    assert "does not take these images" in _text(nb.next_tool_status.value)  # planes and stacks
    nb.missing_as_singleton.set(False)
    assert nb._next_tool_issues() == ()  # the roles do not fit yet: nothing to check
    assert nb._axis_review(nb.preflight.metadata, nb.mapping).ok is False
    nb.missing_as_singleton.set(True)
    review = nb._axis_review(nb.preflight.metadata, nb.mapping, missing_as_singleton=False)
    assert "missing_axes" in {i.code for i in review.issues}  # the one-click offer's own answer


def test_no_one_click_confirmation_while_the_tool_refuses(nb, tools, tmp_path):
    nb.z_choice.value = "keep"
    assert nb._quick_mapping() is not None
    nb.next_tool.value = "flatter"
    assert nb._quick_mapping() is None and not ui.is_visible(nb.quick_card)


def test_stacks_left_among_projected_copies_are_refused_not_offered(tmp_path):
    source, root = tmp_path / "src", tmp_path / "exp"
    write_stacks(source, "ZCYX", SHAPE)
    left = f"{FOLDERS[0]}/a.tif"
    made = ["convert", str(source), "--to", str(root), "--axes", "ZCYX", "--project", "max"]
    assert main([*made, "--exclude", left]) == 0
    nb = opened(root, tmp_path / "out")
    nb.missing_as_singleton.set(True)
    said = _text(nb.axis_status.value)
    assert "made with convert --project" in said and "has not been chosen" not in said
    assert not ui.is_visible(nb.projection_card)
    assert nb.confirm_button.disabled
    assert "projected copies and Z-stacks" in _text(nb.confirm_blocker.value)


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
    checked = estimate_volumes(stacks, hash_passes=3)  # the run also hashes each file
    assert (found.read_bytes, checked.read_bytes) == (found.stored_bytes, 4 * found.stored_bytes)
    assert checked.seconds == pytest.approx([4 * read / s[0] + work / s[1] for s in (FAST, SLOW)])
    assert found.staging_bytes == (3 + 1) * 2 * 3 * 20 * 30  # a plane and a maximum, in colour
    assert estimate_volumes([]) is None


def test_a_chunk_that_holds_several_planes_is_counted_once_per_plane(tmp_path):
    data = np.zeros((8, 32, 32), np.uint16)
    path = write_ngff(tmp_path / "a.ome.zarr", data, "zyx", chunks=(4, 16, 32))
    mapping = AxisMapping("ZYX", "ZYX")
    layout = plane_layout(path, mapping, measure=False)
    found = estimate_volumes([(layout, mapping, 1000)])
    assert found.parts == 2 * 2 * 1 and found.decodes == 8 * 2 * 1
    read, work = 4 * 1000 / 1e6, 4 * data.nbytes / 1e6  # each chunk is read for its 4 planes
    assert found.seconds == pytest.approx([read / s[0] + work / s[1] for s in (FAST, SLOW)])


def test_durations_are_rounded_up_in_words():
    said = [duration_words(s) for s in (3, 61, 89 * 60, 5 * 3600 + 1)]
    assert said == ["under a minute", "2 minutes", "89 minutes", "6 hours"]


# Masks of stacks that do not name their axes ---------------------------------------------------


@pytest.mark.parametrize("role", ["T", "Z"])
def test_a_correct_mask_of_an_unnamed_stack_is_no_error(tmp_path, role):
    """The folder check cannot know the axis yet; the user's roles then settle it."""
    root, masks, out = tmp_path / "exp", tmp_path / "masks", tmp_path / "out"
    for folder in FOLDERS:
        path = root / folder / "a.tif"
        path.parent.mkdir(parents=True)
        tifffile.imwrite(path, np.full((5, 16, 16), 7, np.uint16))
        labels = np.ones((5, 16, 16), np.uint8)
        write_ome(masks / "Nuclei" / folder / "a.ome.tif", labels, f"{role}YX")
    nb = PreprocessingNotebook(str(root), output_folder=str(out))
    nb.steps()
    nb.masks_folder.value = str(masks)
    nb.scan_button.click()
    nb.check_button.click()

    def errors():
        assert nb.preflight is not None
        shown = nb.folder_status.value + nb.masks_status.value + nb.masks_issues.value
        report = json.loads((out / REPORT_FILENAME).read_text(encoding="utf-8"))
        masks_refused = [i for i in report["issues"] if "mask" in i["code"]]
        return "mb-error" in shown or masks_refused

    assert not errors(), _text(nb.masks_issues.value)
    nb.role_dropdowns[0].value = role
    if role == "Z":
        nb.z_choice.value = "keep"
    nb.preview_checked.button.click()
    assert not nb.confirm_button.disabled, nb.confirm_blocker.value
    nb.confirm_button.click()
    assert not errors(), _text(nb.masks_issues.value)
