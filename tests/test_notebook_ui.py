import html
import os
from pathlib import Path

import numpy as np
import pytest
import tifffile

pytest.importorskip("ipywidgets")
pytest.importorskip("matplotlib")

from morphobricks_normalization.histogram import compute_plane_histogram
from morphobricks_normalization.parquet_io import read_plane_histograms
from morphobricks_normalization.records import PlaneRecord

from described_tree import describe_tree  # noqa: E402
from memory_limits import block_limit  # noqa: E402
from morphobricks_preprocessing import Plane, notebook_ui, read_manifest
from morphobricks_preprocessing import notebook_style as ui  # noqa: E402
from morphobricks_preprocessing.axes import AxisMapping  # noqa: E402
from morphobricks_preprocessing.intensity import check_intensities  # noqa: E402
from morphobricks_preprocessing.notebook_ui import (  # noqa: E402
    PreprocessingNotebook,
    display_range,
    distribution_png,
    intensity_notes_html,
    issues_html,
    plane_png,
    plane_summary_html,
    preview_caption,
    role_effect,
)
from morphobricks_preprocessing.planes import DEFAULT_MEMORY_LIMIT, plane_layout  # noqa: E402
from morphobricks_preprocessing.validation import error, warning  # noqa: E402
from tiff_tree import design_tree, write_data, write_file  # noqa: E402


@pytest.fixture
def experiment(tmp_path):
    root = tmp_path / "exp"
    rng = np.random.default_rng(0)
    for rel in ["ctrl/rep1/a.tif", "ctrl/rep1/b.tif", "drug/rep1/a.tif"]:
        write_data(root / rel, rng.integers(0, 200, (3, 2, 16, 16), dtype=np.uint8), axes="TCYX")
    return root


def checked(experiment, **kwargs):
    """Check the folder of an experiment described and saved first (every run is described)."""
    describe_tree(experiment, kwargs.get("output_folder") or None)
    nb = PreprocessingNotebook(str(experiment), **kwargs)
    for step in (nb.welcome, nb.folder_step, nb.axis_step, nb.run_step, nb.results_step):
        step()
    nb.check_button.click()
    return nb


def confirmed(experiment, **kwargs):
    """Check the described folder and confirm what step 3 still needs: the axis roles."""
    return roles_confirmed(experiment, **kwargs)


# Step 1 -----------------------------------------------------------------------------------


def test_pages_build_without_a_folder():
    nb = PreprocessingNotebook()
    for step in (nb.welcome, nb.folder_step, nb.axis_step, nb.run_step, nb.results_step):
        assert step().children
    assert nb.run_button.disabled
    assert "Still to do: check the experiment folder" in nb.readiness.value
    assert "Waiting for step 1" in nb.axis_box.children[0].value
    assert nb.check_folder() is None
    assert "Enter the experiment folder first" in nb.folder_status.value


def test_welcome_is_one_line_with_the_version():
    from morphobricks_preprocessing import __version__

    (line,) = PreprocessingNotebook().welcome().children
    assert f"<b>MorphoBricks preprocessing</b> {__version__}" in line.value
    assert "the notebook is ready" in line.value
    assert "What next?" not in line.value  # the steps say where to go


def test_check_shows_status_tiles_labels_and_roles(experiment):
    nb = checked(experiment)
    assert nb.preflight.ok
    assert "The folder looks good" in nb.folder_status.value
    assert "images to analyse" in nb.folder_tiles.value and "uint8" in nb.folder_tiles.value
    assert ui.is_visible(nb.labels_card)
    assert "<b>ctrl</b>" in nb.labels_table.value and "mb-pill-single" in nb.labels_table.value
    assert nb.labels_confirmed.value  # taken as shown: the description states them
    assert not ui.is_visible(nb.issues_card)
    assert [d.value for d in nb.role_dropdowns] == ["T", "C", "Y", "X"]
    assert nb.bins.value == 256 and nb.bins.max == 256


def test_output_hint_follows_the_folders(experiment, tmp_path):
    nb = PreprocessingNotebook(str(experiment))
    assert "exp_MorphoBricks_Preprocessing" in nb.output_hint.value
    assert "(default)" in nb.output_hint.value
    nb.output.value = str(experiment / "inside")
    assert "inside the experiment folder" in nb.output_hint.value
    nb.output.value = f'"{tmp_path / "elsewhere"}"'  # quotes from a pasted path are removed
    assert str(tmp_path / "elsewhere") in nb.output_hint.value
    assert "(default)" not in nb.output_hint.value


def test_warnings_are_shown_with_paths_and_actions(experiment):
    write_file(experiment / "ctrl/notes.txt")
    nb = checked(experiment)
    assert "Ready, with 1 warning" in nb.folder_status.value
    assert ui.is_visible(nb.issues_card)
    assert "ctrl/notes.txt" in nb.folder_issues.value
    assert "What to do:" in nb.folder_issues.value
    assert nb.issue_details.selected_index is None
    assert "mb-warn" in nb.issue_counts.value and "1 warning" in nb.issue_counts.value
    nb.issue_details.selected_index = 0
    assert nb.exclude_button in nb.issue_details.children[0].children
    nb.check_folder()
    assert nb.issue_details.selected_index is None


def test_errors_and_warnings_remain_counted_when_messages_are_collapsed(experiment):
    write_file(experiment / "ctrl/notes.txt")
    write_file(experiment / "ctrl/rep1/bad.tif", b"garbage")
    nb = checked(experiment)
    assert nb.issue_details.selected_index is None
    assert "mb-error'>1 error" in nb.issue_counts.value
    assert "mb-warn'>1 warning" in nb.issue_counts.value
    assert nb.folder_next.value == ""
    nb.issue_details.selected_index = 0
    nb.exclude_button.click()
    assert nb.preflight.ok
    assert "mb-error" not in nb.issue_counts.value
    assert nb.issue_details.selected_index is None


def test_dataset_consistency_panel_shows_the_balance(experiment):
    nb = checked(experiment)
    assert ui.is_visible(nb.consistency_card)
    table = nb.balance_table.value
    assert "<th>ctrl</th>" in table and "<th>drug</th>" in table
    assert "<b>2 images</b>" in table and "<b>1 image</b>" in table
    assert "no technical-repeat folders" in table
    assert "Median: 1.5 images" in table and "mb-cell-warn" not in table
    assert "consistent with each other" in nb.consistency_counts.value
    assert not ui.is_visible(nb.consistency_details)


def test_consistency_warnings_are_in_their_own_panel(experiment):
    rng = np.random.default_rng(1)
    for name in ("b", "c", "d", "e"):
        write_data(
            experiment / f"drug/rep1/{name}.tif",
            rng.integers(0, 9, (3, 2, 16, 16), dtype=np.uint8),
            "TCYX",
        )
    write_data(
        experiment / "drug/rep2/a.tif", rng.integers(0, 9, (3, 2, 20, 16), dtype=np.uint8), "TCYX"
    )
    write_file(experiment / "ctrl/notes.txt")
    nb = checked(experiment)
    # drug/rep1 has 5 images against a median of 2, and rep2 is missing from ctrl.
    assert "mb-cell-warn'><b>5 images" in nb.balance_table.value
    assert "mb-cell-warn'>not found" in nb.balance_table.value
    assert "mb-warn'>3 warnings" in nb.consistency_counts.value
    assert ui.is_visible(nb.consistency_details)
    assert nb.consistency_details.selected_index is None
    for code in ("unbalanced images", "repeat missing conditions", "different sizes"):
        assert code in nb.consistency_issues.value
        assert code not in nb.folder_issues.value
    # The messages card keeps the other problems, and the tiles count everything.
    assert "non tiff file" in nb.folder_issues.value
    assert "mb-warn'>1 warning" in nb.issue_counts.value
    assert "0 / 4" in nb.folder_tiles.value
    nb.folder.value = str(experiment / "ctrl")
    assert not ui.is_visible(nb.consistency_card)


def test_different_channel_counts_are_an_error_in_the_consistency_panel(experiment):
    rng = np.random.default_rng(1)
    three = rng.integers(0, 9, (3, 3, 16, 16), dtype=np.uint8)
    write_data(experiment / "drug/rep1/b.tif", three, "TCYX")
    nb = checked(experiment)
    assert "mb-error'>1 error" in nb.consistency_counts.value
    assert "different channel counts" in nb.consistency_issues.value
    assert "drug/rep1/b.tif" in nb.consistency_issues.value  # checked inside its unit
    assert "different channel counts" not in nb.folder_issues.value
    assert "Action required" in nb.folder_status.value
    # Confirming the axis roles does not lift it: the run stays locked.
    nb.preview_button.click()
    nb.preview_checked.button.click()
    nb.confirm_button.click()
    assert nb.run_button.disabled and nb.run() is None
    assert "fix any errors" in nb.readiness.value


def test_unreadable_image_can_be_excluded(experiment):
    write_file(experiment / "ctrl/rep1/bad.tif", b"garbage")
    nb = checked(experiment)
    assert "Action required" in nb.folder_status.value
    assert "Processing is blocked" in nb.folder_issues.value
    assert ui.is_visible(nb.exclude_button)
    nb.exclude_button.click()
    assert nb.exclude.value == "ctrl/rep1/bad.tif"
    assert nb.preflight.ok and not ui.is_visible(nb.exclude_button)
    nb.preview_button.click()
    nb.preview_checked.button.click()
    nb.confirm_button.click()
    assert nb.save_experiment()  # the description is saved again without the excluded image
    assert nb.run().excluded == ("ctrl/rep1/bad.tif",)


# Experiment design (follow-up P3) ------------------------------------------------------


def labelled(root, tmp_path):
    nb = checked(root, output_folder=str(tmp_path / "out"))
    return nb


def test_without_repeat_folders_nothing_is_paired(tmp_path):
    root = design_tree(tmp_path / "exp", ["ctrl", "drug"])
    nb = labelled(root, tmp_path)
    assert not ui.is_visible(nb.pairing_box)
    assert nb.pairing == {("ctrl", "single"): "single", ("drug", "single"): "single"}


def test_changing_the_folder_resets_later_steps(experiment):
    nb = confirmed(experiment)
    assert not nb.run_button.disabled
    nb.folder.value = str(experiment) + "_other"
    assert nb.preflight is None is nb.confirmed_mapping and nb.run_button.disabled
    assert "The folder changed" in nb.folder_status.value and not ui.is_visible(nb.labels_card)
    nb.folder.value = str(experiment)  # back: nothing is read until Check folder (#579)
    nb.check_button.click()  # its recorded check is restored, nothing confirmed
    assert nb.preflight is not None and nb.preflight.headers_reused and nb.run_button.disabled
    assert nb.confirmed_mapping is None and "Found earlier work" in nb.restore_status.value


def test_browse_fills_the_path_or_explains(experiment, monkeypatch):
    nb = PreprocessingNotebook()
    monkeypatch.setattr(ui, "ask_directory", lambda initial: str(experiment))
    nb.folder_browse.click()
    assert nb.folder.value == str(experiment)
    monkeypatch.setattr(ui, "ask_directory", lambda initial: "")  # cancelled
    nb.output_browse.click()
    assert nb.output.value == ""
    monkeypatch.setattr(ui, "ask_directory", lambda initial: None)  # no dialog possible
    nb.folder_browse.click()
    assert "could not be opened" in nb.folder_status.value
    assert "<b>Copy path</b>" in nb.folder_status.value  # how to paste on Google Colab
    assert nb.folder.value == str(experiment)


def test_check_button_is_restored_after_checking(experiment):
    nb = checked(experiment)
    assert not nb.check_button.disabled
    assert nb.check_button.description == " Check folder"


# Step 2 -----------------------------------------------------------------------------------


def test_role_notes_and_plane_summary(experiment):
    nb = checked(experiment)
    notes = [n.value for n in nb.role_notes]
    assert "3 time points, numbered t = 0 to 2" in notes[0]
    assert "2 channels, numbered c = 0 to 1" in notes[1]
    assert "16 pixels in height" in notes[2]
    assert "split into 6 plane(s) of 16 × 16 pixels" in nb.plane_summary.value
    assert "These roles are valid for every image" in nb.axis_status.value


def test_confirm_needs_valid_roles_and_a_checked_preview(experiment):
    nb = checked(experiment)
    assert nb.confirm_button.disabled
    assert not nb.preview_checked.disabled  # the example is drawn by the check itself
    assert nb.preview_image.value[:4] == b"\x89PNG" and not nb.preview_checked.value
    nb.preview_checked.button.click()
    assert not nb.confirm_button.disabled
    nb.role_dropdowns[1].value = "-"
    assert "needs a role" in nb.role_notes[1].value
    assert "No role is chosen for the axis C (channel)" in nb.axis_status.value
    assert nb.confirm_button.disabled
    nb.role_dropdowns[1].value = "C"
    assert nb.confirm_button.disabled  # new roles: the preview must be checked again
    nb.preview_checked.button.click()
    assert not nb.confirm_button.disabled
    assert nb.mapping.roles == ("T", "C", "Y", "X")


def test_changing_a_role_asks_for_the_preview_again(experiment):
    nb = checked(experiment)
    nb.preview_button.click()
    nb.preview_checked.button.click()
    assert not nb.confirm_button.disabled
    nb.role_dropdowns[0].value = "Z"
    assert not nb.preview_checked.value
    assert nb.confirm_button.disabled


def test_confirmation_locks_and_unlocks(experiment):
    nb = confirmed(experiment)
    assert nb.confirmed_mapping == nb.mapping
    assert all(d.disabled for d in nb.role_dropdowns)
    assert nb.confirm_button.description == " Change axis roles"
    assert "Axes checked: they are correct for every image" in nb.confirmed_status.value
    assert "T (time) → T" in nb.confirmed_status.value
    nb.confirm_button.click()
    assert nb.confirmed_mapping is None
    assert not any(d.disabled for d in nb.role_dropdowns)
    assert nb.confirmed_status.value == ""


def test_preview_sliders_browse_planes(experiment):
    nb = checked(experiment)
    assert not ui.is_visible(nb.preview_button)  # the example needs no click
    assert bytes(nb.preview_image.value).startswith(b"\x89PNG")
    assert "ctrl/rep1/a.tif" in nb.preview_caption.value
    assert "c = 0, t = 0" in nb.preview_caption.value  # the first time point first
    z, c, t = (nb.preview_sliders[r] for r in "ZCT")
    assert (t.max, c.max) == (2, 1) and ui.is_visible(t) and ui.is_visible(c)
    assert not ui.is_visible(z)
    t.value = 2
    c.value = 1
    assert "c = 1, t = 2" in nb.preview_caption.value
    nb.preview_file.value = "drug/rep1/a.tif"
    assert "drug/rep1/a.tif" in nb.preview_caption.value


def test_preview_follows_role_changes(experiment):
    nb = checked(experiment)
    nb.preview_button.click()
    nb.role_dropdowns[0].value = "Z"  # still previewed; the check refuses Z-stacks
    assert "z = 0, c = 0" in nb.preview_caption.value
    assert ui.is_visible(nb.preview_sliders["Z"]) and not ui.is_visible(nb.preview_sliders["T"])


def test_preview_reports_planes_it_cannot_read(experiment):
    nb = checked(experiment)
    # Height on the first axis: every plane would span several TIFF pages.
    nb.role_dropdowns[2].value = "Z"
    nb.role_dropdowns[0].value = "Y"
    nb.preview_button.click()
    assert "cannot be shown" in nb.preview_caption.value


def test_preview_and_roles_with_an_ome_zarr_image(tmp_path):
    pytest.importorskip("zarr")
    from zarr_tree import write_ngff

    root = tmp_path / "exp"
    write_data(root / "a.tif", np.zeros((3, 2, 8, 8), np.uint8), axes="TCYX", imagej=True)
    data = np.arange(2 * 3 * 8 * 8, dtype=np.uint8).reshape(2, 3, 8, 8)
    write_ngff(root / "b.ome.zarr", data, "ctyx")
    nb = checked(root)
    assert "OME-Zarr images" in nb.folder_tiles.value
    # Same roles in another order: nothing is missing.
    assert not ui.is_visible(nb.missing_card)
    labels = [label for label, _ in nb.preview_file.options]
    assert any("b.ome.zarr" in label and "OME-Zarr, CTYX" in label for label in labels)
    nb.preview_file.value = "b.ome.zarr"
    nb.preview_button.click()
    assert "b.ome.zarr" in nb.preview_caption.value and "c = 0, t = 0" in nb.preview_caption.value


def test_missing_axes_card(tmp_path):
    root = tmp_path / "exp"
    write_data(root / "a/a.tif", np.zeros((2, 1, 8, 8), np.uint8), axes="TCYX")  # was ZTYX
    write_data(root / "b/b.tif", np.zeros((2, 8, 8), np.uint8), axes="TYX")  # own unit
    nb = checked(root)
    assert ui.is_visible(nb.missing_card)
    assert "1 image with axes <b>TYX</b> lack C (channel)" in nb.missing_note.value
    nb.preview_button.click()
    nb.preview_checked.button.click()
    assert nb.confirm_button.disabled
    nb.missing_as_singleton.button.click()
    assert not nb.confirm_button.disabled


@pytest.mark.parametrize("blocking_file", [False, True])
def test_confirmed_missing_axes_allow_running_unless_other_errors_remain(tmp_path, blocking_file):
    root = tmp_path / "exp"
    write_data(root / "a/a.tif", np.zeros((2, 1, 8, 8), np.uint8), axes="TCYX")  # was ZTYX
    write_data(root / "b/b.tif", np.zeros((2, 8, 8), np.uint8), axes="TYX")  # own unit
    if blocking_file:
        write_file(root / "a/bad.tif", b"garbage")
    nb = checked(root)
    nb.preview_button.click()
    nb.preview_checked.button.click()
    assert nb.run_button.disabled
    nb.missing_as_singleton.button.click()
    nb.confirm_button.click()
    assert nb.confirmed_mapping is not None
    assert nb.run_button.disabled == blocking_file
    if blocking_file:
        assert nb.run() is None
        assert "could not be opened" in nb.folder_issues.value
    else:
        result = nb.run()
        assert result.written
        rows = read_plane_histograms(result.csv_path)
        assert [(r.z, r.t) for r in rows if r.source_relative_path == "b/b.tif"] == [
            (0, 0),
            (0, 1),
        ]


def test_undoing_missing_axes_confirmation_blocks_running_again(tmp_path):
    root = tmp_path / "exp"
    write_data(root / "a/a.tif", np.zeros((2, 1, 8, 8), np.uint8), axes="TCYX")  # was ZTYX
    write_data(root / "b/b.tif", np.zeros((2, 8, 8), np.uint8), axes="TYX")  # own unit
    nb = checked(root)
    nb.missing_as_singleton.button.click()
    nb.preview_button.click()
    nb.preview_checked.button.click()
    nb.confirm_button.click()
    assert not nb.run_button.disabled
    nb.confirm_button.click()  # unlock the roles before undoing singleton confirmation
    nb.missing_as_singleton.button.click()
    assert nb.run_button.disabled and nb.confirm_button.disabled
    assert nb.run() is None


# Image type (follow-up P4) ----------------------------------------------------------------


def roles_confirmed(root, **kwargs):
    """Check the described folder and confirm the axis roles."""
    nb = checked(root, **kwargs)
    nb.preview_button.click()
    nb.preview_checked.button.click()
    nb.confirm_button.click()
    return nb


def rgb_tree(root, dtype=np.uint8):
    rng = np.random.default_rng(0)
    for rel in ["ctrl/rep1/a.tif", "drug/rep1/a.tif"]:
        data = rng.integers(0, 200, (2, 8, 8, 3)).astype(dtype)
        write_data(root / rel, data, axes="TYXS", photometric="rgb")
    return root


# Intensity checks (follow-up P5) ----------------------------------------------------------


def bright_tree(root):
    """Six 2-channel images in ctrl/rep1, one far brighter in C0, and drug/rep1 brighter."""
    rng = np.random.default_rng(3)
    second = np.clip(rng.normal(60, 10, (16, 16)), 0, 254).astype(np.uint8)
    levels = {"ctrl/rep1": [100, 102, 98, 101, 99, 180], "drug/rep1": [200, 202, 198]}
    for folder, values in levels.items():
        for i, level in enumerate(values):
            first = np.clip(rng.normal(level, 10, (16, 16)), 0, 254).astype(np.uint8)
            write_data(root / folder / f"img_{i}.tif", np.stack([first, second]), axes="CYX")
    return root


def test_intensity_checks_follow_a_successful_run(tmp_path):
    out = tmp_path / "out"
    nb = confirmed(bright_tree(tmp_path / "exp"), output_folder=str(out))
    assert not ui.is_visible(nb.run_checks.card)
    nb.run()
    assert sorted(p.name for p in out.iterdir() if "report" not in p.name) == [
        *("check_headers.json", "experiment_design.csv", "image_qc.csv", "morphobricks.toml"),
        *("plane_histograms.parquet", "run_execution.json", "run_manifest.json"),
    ]
    panel = nb.run_checks
    assert ui.is_visible(panel.card) and "intensity warning" in panel.status.value
    assert "9 images checked" in panel.status.value
    assert "ctrl/rep1/img_5.tif" in panel.findings.value and "ch1" in panel.findings.value
    assert "What to do" in panel.findings.value
    assert "drug/rep1" not in panel.findings.value  # conditions are never compared
    # Each condition has 1 biological repeat: normalization 0.11.0 judges shifted repeats only
    # from 4 (#134) and notes it. Notes are their own section, in plain text: not warnings.
    notes = html.unescape(panel.notes.value)
    assert "<b>Notes</b>" in notes and "mb-warn" not in notes and "mb-info" not in notes
    assert (
        "Shifted repeats were not checked: this needs at least 4 biological repeats. "
        "Condition 'ctrl' has 1 biological repeat"
    ) in notes
    assert "Shift not assessable" in notes and "Shift not assessable" not in panel.findings.value
    assert bytes(panel.boxes.value).startswith(b"\x89PNG")
    assert bytes(panel.curves.value).startswith(b"\x89PNG")
    assert ui.is_visible(panel.channel_row) and panel.channel.value == "ch1"
    assert "Read the intensity checks above" in nb.run_next.value
    assert panel.report.issues == nb.result.intensity.issues
    # Channel ch2 has no warning; its plots are drawn too.
    first = bytes(panel.boxes.value)
    panel.channel.value = "ch2"
    assert bytes(panel.boxes.value) != first
    # Changing a limit updates the warnings at once, without writing anything.
    stamp = (out / "run_manifest.json").stat().st_mtime_ns
    panel.outlier_limit.value = 100
    assert "No intensity warnings" in panel.status.value and panel.findings.value == ""
    assert "mb-ok" in panel.status.value and "Shift not assessable" in panel.notes.value
    assert (out / "run_manifest.json").stat().st_mtime_ns == stamp
    panel.defaults_button.click()
    assert panel.outlier_limit.value == 3 and "intensity warning" in panel.status.value
    # The next run records the limits shown.
    panel.min_images.value = 3
    nb.run()
    assert read_manifest(out / "run_manifest.json").intensity_checks.min_images == 3


def _repeats(count):
    """Intensity records of condition 'ctrl' with ``count`` biological repeats of 5 images."""
    rng = np.random.default_rng(7)
    records = []
    for r in range(count):
        for i in range(5):
            plane = np.clip(rng.normal(100 + i, 10, (16, 16)), 0, 254).astype(np.uint8)
            records.append(
                PlaneRecord(
                    source_relative_path=f"ctrl/rep{r + 1}/img_{i}.tif",
                    condition="ctrl",
                    biological_repeat=f"rep{r + 1}",
                    technical_repeat="single",
                    histograms=[compute_plane_histogram(plane)],
                    z=0,
                    position_id=f"img_{i}",
                    channels=("C0",),
                )
            )
    return records


def test_fewer_than_4_repeats_get_a_plain_note_not_a_warning():
    # Owner decision 138: a condition with fewer than 4 biological repeats is not judged for
    # shifted repeats (normalization 0.11.0, MIN_REPEATS_JUDGED, #134); a plain note says so.
    three = check_intensities(_repeats(3))
    assert [i.code for i in three.notes] == ["repeat_shift_not_assessable"]
    notes = html.unescape(intensity_notes_html(three))
    assert "mb-warn" not in notes and "mb-info" not in notes
    assert (
        "Shifted repeats were not checked: this needs at least 4 biological repeats. "
        "Condition 'ctrl' has 3 biological repeats; its images (fields of view) do not count "
        "as repeats."
    ) in notes
    four = check_intensities(_repeats(4))
    assert not four.notes and intensity_notes_html(four) == ""


def test_step_4_checks_any_table_without_its_images(tmp_path):
    root = bright_tree(tmp_path / "exp")
    table = confirmed(root, output_folder=str(tmp_path / "out")).run().csv_path
    for image in root.rglob("*.tif"):  # the checks and plots need only the table
        image.unlink()
    nb = PreprocessingNotebook()
    nb.results_step()
    nb.csv_file.value = str(table)
    nb.show_statistics()
    panel = nb.table_checks
    assert ui.is_visible(panel.card) and "ctrl/rep1/img_5.tif" in panel.findings.value
    assert bytes(panel.curves.value).startswith(b"\x89PNG")
    assert "intensity checks" in nb.stats_next.value
    nb.csv_file.value = ""  # another table: the checks of this one go
    assert not ui.is_visible(panel.card) and panel.report is None


def test_intensity_plots_mark_flagged_images_and_skip_empty_input():
    from morphobricks_preprocessing.intensity import RepeatBox
    from morphobricks_preprocessing.notebook_ui import intensity_boxes_png, repeat_curves_png

    box = RepeatBox("a", "r", ("x", "y"), (1.0, 5.0), (2.0, 9.0), ((), ("saturated_image",)), True)
    assert intensity_boxes_png([box], 99.8, "DNA").startswith(b"\x89PNG")
    assert intensity_boxes_png([], 99.8, "DNA") is None
    assert repeat_curves_png({}, set(), "DNA") is None


def test_conflicting_axes_explain_why_no_roles_are_offered(tmp_path):
    write_data(tmp_path / "exp/a.tif", np.zeros((2, 8, 8), np.uint8), axes="TYX")
    write_data(tmp_path / "exp/b.tif", np.zeros((2, 8, 8), np.uint8), axes="CYX")
    nb = checked(tmp_path / "exp")
    (message,) = nb.axis_box.children
    assert "No axis roles can be suggested" in message.value
    assert "check the experiment folder and fix any errors" in nb.readiness.value


# Steps 1 and 2 embedded in another brick ---------------------------------------------------


def page_parts(page):
    """Return the title, the purpose and every widget below them in a step's page."""
    root = page.children[1]
    found = []

    def walk(widget):
        found.append(widget)
        for child in getattr(widget, "children", ()):
            walk(child)

    for child in root.children[2:]:
        walk(child)
    return root.children[0].value, root.children[1].value, found


def intros(widgets_found):
    return [w.value for w in widgets_found if "mb-intro" in str(getattr(w, "value", ""))]


def test_steps_keep_their_words_by_default():
    nb = PreprocessingNotebook()
    title, purpose, found = page_parts(nb.folder_step())
    assert "Step 1 · Check the experiment folder" in title
    assert "Choose the folder with your images." in purpose
    assert len(intros(found)) == 1 and "What happens here" in intros(found)[0]
    assert nb.output_card in found and nb.folder_next in found
    assert ui.is_visible(nb.folder_next)
    title, purpose, found = page_parts(nb.axis_step())
    assert "Step 2 · Review the axis roles" in title
    assert "Tell the brick which image dimension" in purpose
    assert len(intros(found)) == 1 and "flat 2D planes" in intros(found)[0]
    assert nb.axis_box in found and ui.is_visible(nb.axis_next)


def test_folder_step_with_its_own_words_and_no_output_card(experiment):
    nb = PreprocessingNotebook(str(experiment))
    title, purpose, found = page_parts(
        nb.folder_step(
            "Step 1 · Your data",
            "Choose the folder with your <b>images</b>.",
            intro="<b>Here</b> your folders are read.",
            show_output=False,
            show_next=False,
        )
    )
    assert "Step 1 · Your data" in title and "Step 1 · Check" not in title
    assert purpose == "<div class='mb-subtitle'>Choose the folder with your <b>images</b>.</div>"
    assert intros(found) == ["<div class='mb-intro'><b>Here</b> your folders are read.</div>"]
    assert not ui.is_visible(nb.output_card)
    assert nb.folder_card in found and nb.check_button in found and nb.labels_card in found
    # The check works without the card, with the default output folder.
    nb.check_button.click()
    assert nb.preflight is not None and nb.preflight.ok
    assert "Go to Step 2" in nb.folder_next.value and not ui.is_visible(nb.folder_next)


def test_hidden_output_card_comes_back_when_its_folder_is_inside_the_experiment(experiment):
    nb = PreprocessingNotebook(str(experiment), output_folder=str(experiment / "out"))
    page = nb.folder_step(show_output=False)
    assert nb.output_card in page_parts(page)[2] and not ui.is_visible(nb.output_card)
    pre = nb.check_folder()
    assert "output_inside_experiment" in [i.code for i in pre.issues]
    assert ui.is_visible(nb.output_card)  # the box to fix it is shown
    nb.output.value = ""
    assert nb.check_folder().ok
    assert not ui.is_visible(nb.output_card)
    nb.folder_step()  # the default page shows it again
    assert ui.is_visible(nb.output_card)


def files_under(folder):
    return sorted(str(path.relative_to(folder)) for path in folder.rglob("*"))


def page_text(found, *paths):
    """Return the text of every HTML widget of a page, with the given paths left out."""
    text = " ".join(w.value for w in found if isinstance(w, notebook_ui.widgets.HTML))
    for path in paths:
        text = text.replace(str(path), "")
    return text


def test_folder_step_without_the_design_writes_nothing(tmp_path):
    root = design_tree(tmp_path / "exp", ["ctrl/rep1", "drug/rep1"])
    before = files_under(tmp_path)
    nb = PreprocessingNotebook(str(root))
    nb.folder_step(show_output=False, show_next=False, show_design=False)
    nb.axis_step(show_next=False)
    nb.check_button.click()
    nb.preview_button.click()
    nb.preview_checked.button.click()
    nb.confirm_button.click()
    assert nb.confirmed_mapping is not None
    assert files_under(tmp_path) == before
    assert not (tmp_path / "exp_MorphoBricks_Preprocessing").exists()


def test_steps_without_an_intro_box():
    nb = PreprocessingNotebook()
    assert intros(page_parts(nb.folder_step(intro=""))[2]) == []
    assert intros(page_parts(nb.axis_step(intro=""))[2]) == []


def test_axis_step_with_its_own_words(experiment):
    describe_tree(experiment)  # described and saved: the run waits only for the roles
    nb = PreprocessingNotebook(str(experiment))
    nb.folder_step()
    title, purpose, found = page_parts(
        nb.axis_step("Step 2 · Image dimensions", "Say which dimension is which.", show_next=False)
    )
    assert "Step 2 · Image dimensions" in title and purpose.endswith(
        "Say which dimension is which.</div>"
    )
    assert len(intros(found)) == 1  # the default intro is kept
    nb.check_button.click()
    nb.preview_button.click()
    nb.preview_checked.button.click()
    nb.confirm_button.click()
    assert nb.confirmed_mapping is not None
    # The image type comes from the saved description: no card asks it (v0.5.1).
    assert not ui.is_visible(nb.image_type_card) and not nb.run_button.disabled
    assert nb.confirmed_image_type == "fluorescence"
    assert not ui.is_visible(nb.axis_next)
    # Building the default page again shows the box again.
    nb.axis_step()
    assert ui.is_visible(nb.axis_next)


# Step 3 -----------------------------------------------------------------------------------


def test_readiness_checklist(experiment):
    nb = checked(experiment)
    assert "Almost ready" in nb.readiness.value
    assert "Still to do: confirm the axis roles" in nb.readiness.value
    assert "✅ Check the experiment folder" in nb.readiness.value
    assert "Save the experiment description" in nb.readiness.value
    nb.preview_button.click()
    nb.preview_checked.button.click()
    nb.confirm_button.click()
    assert "Ready to run" in nb.readiness.value and not nb.run_button.disabled


def test_recommended_settings_hide_and_reset_the_advanced_ones(experiment):
    nb = checked(experiment)
    assert not ui.is_visible(nb.advanced)
    assert "256 bins per plane" in nb.recommended_hint.value
    nb.recommended.value = False
    assert ui.is_visible(nb.advanced)
    assert "1 to 256 bins" in nb.bins_hint.value and "exact histogram" in nb.bins_hint.value
    nb.bins.value = 16
    nb.recommended.value = True
    assert nb.bins.value == 256


def test_the_histogram_range_is_chosen_in_step_3_and_recorded(experiment):
    from morphobricks_normalization.ranges import HistogramSettings

    nb = confirmed(experiment)
    nb.recommended.value = False
    assert nb.histogram_range.value == "minmax" and not ui.is_visible(nb.robust_box)
    nb.histogram_range.value = "robust"
    assert ui.is_visible(nb.robust_box)
    nb.robust_low.value, nb.robust_high.value = 0.5, 99.5
    manifest = read_manifest(nb.run().manifest_path)
    assert manifest.settings.histogram == HistogramSettings("robust", (0.5, 99.5))
    # Quantiles that cannot be used stop before anything is read.
    nb.robust_low.value = 99.9
    assert nb.run() is None and "0 &lt;= low &lt; high" in nb.run_status.value
    nb.recommended.value = True
    assert nb.histogram_range.value == "minmax" and not ui.is_visible(nb.robust_box)


def test_plan_describes_the_run(experiment):
    nb = confirmed(experiment)
    assert "<b>3 images</b> will be analysed" in nb.plan.value
    assert "exp_MorphoBricks_Preprocessing" in nb.plan.value
    assert "No earlier run was found" in nb.plan.value
    nb.run()
    nb._refresh_run_step()
    assert "An earlier run was found (3 images" in nb.plan.value


def large_planes_experiment(tmp_path, **big_kwargs):
    root = tmp_path / "exp"
    rng = np.random.default_rng(0)
    big = rng.integers(0, 4000, (2, 64, 64), dtype=np.uint16)
    write_data(root / "ctrl/rep1/big.tif", big, axes="TYX", **big_kwargs)
    small = rng.integers(0, 4000, (2, 8, 8), dtype=np.uint16)
    write_data(root / "ctrl/rep1/small.tif", small, axes="TYX")
    return root


def set_memory_limit(nb, limit):
    nb.recommended.value = False
    nb.memory_gib.min = 0  # the widget stops at 0.01 GiB; the test images are tiny
    nb.memory_gib.value = limit / 2**30
    assert nb._memory_limit() == limit


def small_estimate(root):
    mapping = AxisMapping("TYX", ("T", "Y", "X"))
    return plane_layout(root / "ctrl/rep1/small.tif", mapping, bin_count=65_536).memory_estimate


def test_plan_names_images_read_in_blocks(tmp_path, monkeypatch):
    root = large_planes_experiment(tmp_path)
    nb = checked(root)
    set_memory_limit(nb, block_limit(small_estimate(root), (8, 8), 64))
    assert "read in blocks" not in nb.plan.value  # planes not known before the axis roles

    def fail(*args, **kwargs):
        raise AssertionError("pixel data was read")

    nb.preview_button.click()
    nb.preview_checked.button.click()
    for cls in (tifffile.TiffFile, tifffile.TiffPage, tifffile.TiffFrame, tifffile.TiffPageSeries):
        monkeypatch.setattr(cls, "asarray", fail)
    nb.confirm_button.click()
    nb.image_type_checked.button.click()
    plan = nb.plan.value
    assert "<b>1 image</b> has planes too large to measure whole" in plan
    assert "will be read in blocks" in plan and "exactly the same" in plan
    assert "<b>ctrl/rep1/big.tif</b>" in plan and "small.tif" not in plan
    assert "cannot be read within the memory limit" not in plan
    assert plan.index("read in blocks") < plan.index("No earlier run was found")
    assert not nb.run_button.disabled
    # Raising the limit reads the planes whole again.
    set_memory_limit(nb, DEFAULT_MEMORY_LIMIT)
    assert "read in blocks" not in nb.plan.value


def test_plan_warns_about_images_that_cannot_be_read_within_the_limit(tmp_path):
    # Compressed in one strip per plane: cannot be decoded in parts.
    root = large_planes_experiment(tmp_path, compression="zlib", rowsperstrip=64)
    nb = confirmed(root)
    assert "cannot be read" not in nb.plan.value
    set_memory_limit(nb, small_estimate(root))
    plan = nb.plan.value
    assert "mb-error" in plan
    assert "1 image cannot be read within the memory limit; the run will stop." in plan
    assert "<b>ctrl/rep1/big.tif</b>" in plan and "exclude these images in step 1" in plan
    assert "read in blocks" not in plan
    # The run itself reports the error, so Run stays enabled.
    assert not nb.run_button.disabled
    nb.run()
    assert "plane over memory limit" in nb.run_issues.value


def test_plan_layouts_are_cached_until_their_inputs_change(tmp_path, monkeypatch):
    import morphobricks_preprocessing.run.planned as planned

    root = large_planes_experiment(tmp_path)
    calls = []
    real = planned.plane_layout

    def spy(path, *args, **kwargs):
        calls.append(Path(path).name)
        return real(path, *args, **kwargs)

    monkeypatch.setattr(planned, "plane_layout", spy)
    nb = checked(root)
    nb.recommended.value = False
    assert calls == []  # nothing is opened before the axis roles are confirmed
    nb.preview_button.click()
    nb.preview_checked.button.click()
    nb.confirm_button.click()
    assert sorted(calls) == ["big.tif", "small.tif"]

    def recomputed():
        count = len(calls)
        calls.clear()
        return count

    calls.clear()
    nb.mode.value = "full"  # refreshes the plan
    assert recomputed() == 0
    nb.memory_gib.value = 2.0
    assert recomputed() == 2
    nb.bins.value = 1_000
    assert recomputed() == 2
    nb.confirm_button.click()  # undo: the roles may change
    assert recomputed() == 0
    nb.preview_checked.button.click()
    nb.confirm_button.click()
    assert recomputed() == 0  # the same roles and settings as before
    nb.check_button.click()
    nb.preview_button.click()
    nb.preview_checked.button.click()
    nb.confirm_button.click()
    assert recomputed() == 2  # a new check of the folder


def test_output_folder_edits_refresh_the_plan(experiment, tmp_path):
    nb = confirmed(experiment)
    nb.output.value = str(tmp_path / "elsewhere")
    assert "elsewhere" in nb.plan.value


def test_full_run_and_statistics(experiment, tmp_path):
    nb = confirmed(experiment, output_folder=str(tmp_path / "out"))
    nb.recommended.value = False
    nb.bins.value = 64
    nb.run_button.click()
    assert nb.result.written
    assert "Done: 9 planes in the table" in nb.run_status.value
    assert "Step 4 (optional)" in nb.run_next.value
    assert "What next?" in nb.run_next.value
    assert "Calculate statistics" in nb.run_next.value
    assert "planes in the table" in nb.run_tiles.value
    assert nb.progress.value == nb.progress.max == 3
    assert nb.progress.bar_style == "success"
    assert nb.run_button.description == " Compute histograms" and not nb.run_button.disabled
    assert "Wrote 9 planes" in nb.details.value  # the log reaches "Technical details"
    assert read_manifest(tmp_path / "out" / "run_manifest.json").settings.bin_count == 64
    # Step 4 is optional: the new table is selected but nothing is calculated yet.
    assert nb.csv_file.value == str(tmp_path / "out" / "plane_histograms.parquet")
    assert "The table the run just wrote is selected" in nb.stats_status.value
    assert not ui.is_visible(nb.statistics_card)
    nb.statistics_button.click()
    assert ui.is_visible(nb.statistics_card) and nb.statistics.value.count("<td>ctrl</td>") == 2
    assert "Statistics of 2 conditions calculated" in nb.stats_status.value  # 2 channels: #104
    assert "plane_histograms.parquet" in nb.stats_status.value
    assert ui.is_visible(nb.distribution_card)
    assert bytes(nb.distribution.value).startswith(b"\x89PNG")
    assert "What next?" in nb.stats_next.value
    assert "Review the group statistics" in nb.stats_next.value
    nb.percentiles.value = "invalid"
    nb.statistics_button.click()
    assert nb.stats_next.value == ""


def test_run_with_errors_shows_what_to_do(experiment, monkeypatch):
    nb = confirmed(experiment)
    nb.run()  # a failed rerun must remove the earlier success guidance
    assert nb.run_next.value
    write_file(experiment / "ctrl/rep1/bad.tif", b"garbage")  # appears after the check
    nb.run()
    assert not nb.result.written
    assert "no table or manifest was written" in nb.run_status.value
    assert "could not be opened" in nb.run_issues.value
    assert nb.progress.bar_style == "danger"
    assert nb.run_next.value == ""


def test_unexpected_failures_are_reported(experiment, monkeypatch):
    import morphobricks_preprocessing.dataset_run as module  # the notebook runs the plan

    nb = confirmed(experiment)

    def broken(*args, **kwargs):
        raise RuntimeError("disk on fire")

    monkeypatch.setattr(module, "run_experiment", broken)
    assert nb.run() is None
    assert "unexpected problem" in nb.run_status.value
    assert "RuntimeError: disk on fire" in nb.run_status.value
    assert "no table or manifest was written" not in nb.run_status.value
    assert "Traceback" in nb.details.value
    assert not nb.run_button.disabled


# Step 4 -----------------------------------------------------------------------------------


@pytest.mark.parametrize("failure", [None, "read", "pool", "plot"])
def test_statistics_stay_busy_until_finished_and_recover_on_failure(
    experiment, monkeypatch, failure
):
    import morphobricks_preprocessing.notebook_results as module

    nb = confirmed(experiment)
    nb.run()
    stages = []
    for stage, name in (
        ("read", "read_plane_histograms"),
        ("pool", "group_summaries"),
        ("plot", "distribution_png"),
    ):
        original = getattr(module, name)

        def while_busy(*args, stage=stage, original=original, **kwargs):
            assert nb.statistics_button.disabled
            assert nb.statistics_button.description.strip() == "Calculating…"
            assert nb.statistics_button.icon == "spinner"
            assert "mb-wait" in nb.stats_status.value  # the wait line with its bar
            assert nb.stats_next.value == ""
            assert "calculated." not in nb.stats_status.value
            stages.append(stage)
            nb.show_statistics()  # a second request must not start another calculation
            if failure == stage:
                if stage == "read":
                    raise OSError("simulated unreadable table")
                raise RuntimeError("simulated calculation failure")
            return original(*args, **kwargs)

        monkeypatch.setattr(module, name, while_busy)
    nb.statistics_button.click()
    assert stages == ["read", "pool", "plot"][: {"read": 1, "pool": 2}.get(failure, 3)]
    assert not nb.statistics_button.disabled
    assert nb.statistics_button.description.strip() == "Calculate statistics"
    assert nb.statistics_button.icon == "calculator"
    assert "mb-spinner" not in nb.stats_status.value
    if failure:
        assert "mb-error" in nb.stats_status.value
        assert not ui.is_visible(nb.statistics_card)
        assert not ui.is_visible(nb.distribution_card)
        assert nb.stats_next.value == ""
        if failure == "read":
            assert "The table cannot be read" in nb.stats_status.value
        else:
            assert "simulated calculation failure" in nb.stats_status.value
            assert "Traceback" in nb.details.value
    else:
        assert "Statistics of 2 conditions calculated" in nb.stats_status.value
        assert ui.is_visible(nb.statistics_card)
        assert ui.is_visible(nb.distribution_card)
        assert "What next?" in nb.stats_next.value


def test_statistics_by_level_and_percentiles(experiment):
    nb = confirmed(experiment)
    nb.run()
    nb.statistics_button.click()
    nb.level.value = "image"  # recalculated at once once statistics are shown
    assert "<th>image</th>" in nb.statistics.value
    assert "image groups" in nb.stats_tiles.value
    nb.percentiles.value = "50"
    nb.statistics_button.click()
    assert "<th>p50</th>" in nb.statistics.value


def test_statistics_explain_a_table_of_an_earlier_version(experiment, tmp_path):
    nb = checked(experiment)
    nb.csv_file.value = str(Path(__file__).parent / "data" / "golden_float32.csv")
    nb.statistics_button.click()
    assert "The table cannot be read" in nb.stats_status.value
    assert "schema version 2" in nb.stats_status.value
    assert "Run the preprocessing brick again" in nb.stats_status.value
    assert not ui.is_visible(nb.statistics_card)


def test_statistics_need_a_table_and_valid_percentiles(experiment):
    nb = checked(experiment)
    nb.show_statistics()
    assert "Choose a histogram table first" in nb.stats_status.value
    assert not ui.is_visible(nb.statistics_card)
    nb.csv_file.value = str(experiment / "missing.csv")
    nb.show_statistics()
    assert "does not exist" in nb.stats_status.value
    nb.preview_button.click()
    nb.preview_checked.button.click()
    nb.confirm_button.click()
    nb.image_type_checked.button.click()
    nb.run()
    nb.percentiles.value = "1, 120"
    nb.show_statistics()
    assert "percentiles cannot be read" in nb.stats_status.value


def test_statistics_of_another_table(experiment, monkeypatch):
    table = confirmed(experiment).run().csv_path
    later = PreprocessingNotebook()
    assert later.csv_file.value == ""  # no table calculated in this session
    monkeypatch.setattr(ui, "ask_open_file", lambda initial, filetypes: str(table))
    later.csv_browse.click()
    assert later.csv_file.value == str(table)
    later.statistics_button.click()
    assert "<td>drug</td>" in later.statistics.value
    # Choosing another table clears the results of the previous one.
    later.csv_file.value = str(table) + "x"
    assert later.statistics.value == "" and not ui.is_visible(later.statistics_card)
    assert later.stats_next.value == ""
    monkeypatch.setattr(ui, "ask_open_file", lambda initial, filetypes: None)
    later.csv_browse.click()
    assert "file dialog could not be opened" in later.stats_status.value
    assert "right-click the file" in later.stats_status.value


def test_step_4_is_optional_and_keeps_its_controls_in_the_group_card():
    nb = PreprocessingNotebook()
    page = nb.results_step()
    root = page.children[1]
    assert "Calculate the statistics (optional)" in root.children[0].value
    assert "This step is optional" in root.children[2].value
    assert nb.statistics_button in nb.results_card.children
    assert nb.stats_status in nb.results_card.children
    assert nb.statistics_button.description.strip() == "Calculate statistics"


# Rendering helpers -------------------------------------------------------------------------


def test_issues_html_escapes_and_folds_long_path_lists():
    paths = [f"<f{i}>.tif" for i in range(25)]
    text = issues_html(
        [warning("w_code", "Odd & strange.", paths), error("e", "Bad.", action="Fix.")]
    )
    assert text.index("Error · e") < text.index("Warning · w code")
    assert "Odd &amp; strange." in text and "&lt;f0&gt;.tif" in text
    assert "Show 5 more" in text and "Processing is blocked" in text
    assert "No problems found" in issues_html([])


@pytest.mark.parametrize(
    ("role", "low", "high", "text"),
    [
        ("Z", 1, 1, "A single depth slice: z = 0."),
        ("C", 2, 4, "2 to 4 channels, numbered c = 0 to 3"),
        ("T", 5, 5, "5 time points"),
        ("X", 512, 512, "Each plane is 512 pixels in width."),
        (None, 1, 1, "no role is needed"),
        (None, 1, 3, "needs a role"),
    ],
)
def test_role_effect(role, low, high, text):
    assert text in role_effect(role, low, high)


def test_plane_summary_with_ranges():
    mapping = AxisMapping("TYX", "TYX")
    text = plane_summary_html(mapping, [(2, 5), (8, 8), (9, 10)])
    assert "2 to 5 plane(s) of 8–8 × 9–10 pixels" in text
    assert plane_summary_html(AxisMapping("TYX", "T-X"), [(2, 2), (8, 8), (9, 9)]) == ""


def test_display_range_ignores_non_finite_values():
    pixels = np.array([[np.nan, 1.0], [2.0, np.inf]])
    assert display_range(pixels, 0, 100) == (1.0, 2.0)
    assert display_range(np.full((2, 2), np.nan)) == (0.0, 1.0)
    assert display_range(np.zeros((2, 2), np.uint8)) == (0.0, 1.0)


def test_plane_png():
    plane = Plane(None, None, None, np.arange(12, dtype=np.uint16).reshape(3, 4))
    assert plane_png(plane).startswith(b"\x89PNG")


def test_distribution_png_skips_empty_groups():
    assert distribution_png({}) is None


# Style helpers -------------------------------------------------------------------------------


def test_status_escapes_text_unless_raw():
    assert "&lt;b&gt;" in ui.status("ok", "Title", ["<b>"])
    assert "<li><b>x</b></li>" in ui.status("warn", "Title", ["<b>x</b>"], raw=True)
    assert "mb-error" in ui.status("error", "T")


def test_tiles_table_and_checklist():
    assert "mb-tile-value'>🧩 3<" in ui.tiles([("🧩", "3", "planes")])
    table = ui.table([["name", "n"], ["a<", "1"]], numeric_from=1)
    assert "<td>a&lt;</td><td class='mb-num'>1</td>" in table
    assert ui.table([]) == ""
    assert "✅ done" in ui.checklist([(True, "done"), (False, "todo")])


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        ('  "C:/data/exp"  ', "C:/data/exp"),
        ("‘/data’", "/data"),
        ("", ""),
        ("'/content/drive/MyDrive/exp 1' ", "/content/drive/MyDrive/exp 1"),  # Colab Copy path
    ],
)
def test_clean_path(text, expected):
    assert ui.clean_path(text) == expected


def test_clean_path_expands_home():
    assert ui.clean_path("~/data") == os.path.expanduser("~/data")


def test_widgets_use_99_percent_width_and_bold_paths(experiment):
    # The notebook's modules: notebook_style, notebook_ui and the step modules split from it.
    for path in sorted(Path(notebook_ui.__file__).parent.glob("notebook_*.py")):
        source = path.read_text(encoding="utf-8")
        assert "100%" not in source
        assert "<code>" not in source
    nb = checked(experiment)
    assert "<b>" in nb.output_hint.value and "<code>" not in nb.labels_table.value


def test_preview_caption_of_a_reduced_plane():
    from morphobricks_preprocessing import BlockReader

    reader = BlockReader((9000, 7000), np.dtype("uint16"), lambda: iter(()))
    pixels = np.arange(12, dtype=np.uint16).reshape(3, 4)
    plane = Plane(2, None, None, pixels, step=2250, reader=reader)
    caption = preview_caption("ctrl/big.tif", plane)
    assert "9000 × 7000 px" in caption and "1 pixel in 2250" in caption
    assert "3 × 4 px shown" in caption and "shown values 0 to 11" in caption
    whole = preview_caption("ctrl/a.tif", Plane(None, None, None, pixels))
    assert "3 × 4 px" in whole and "reduced" not in whole
