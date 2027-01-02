"""Audit I4: the notebook's inputs start from those the earlier run recorded.

A run given no value for an input keeps the recorded one (design v0.4 §1, PP-7). The
notebook gives every input explicitly, so its widgets are filled from the run in the output
folder with the run's own rule (:func:`.run.planned.recorded_inputs`): an untouched widget
keeps the recorded value, and an edit is a change named in "What will happen" and in the
run's ``input_changes``. Changing the output folder fills them again.
"""

from dataclasses import replace

import numpy as np
import pytest
from morphobricks_normalization.checks import IntensityCheckSettings
from morphobricks_normalization.ranges import HistogramSettings

from described_tree import describe_tree, main_described, run_described

pytest.importorskip("ipywidgets")
pytest.importorskip("matplotlib")

from morphobricks_preprocessing import prefill_mapping, read_manifest  # noqa: E402
from morphobricks_preprocessing.notebook_ui import PreprocessingNotebook  # noqa: E402
from morphobricks_preprocessing.report_limits import ReportLimits
from morphobricks_preprocessing.run.execution import recorded_limits
from tiff_tree import write_data, write_plain  # noqa: E402

IMAGES = ["ctrl/rep1/a.tif", "ctrl/rep2/a.tif", "drug/rep1/a.tif", "drug/rep2/a.tif"]


@pytest.fixture
def experiment(tmp_path):
    root = tmp_path / "exp"
    rng = np.random.default_rng(0)
    for rel in IMAGES:
        write_data(root / rel, rng.integers(0, 200, (2, 16, 16), dtype=np.uint8), axes="TYX")
    return root


def output_of(root):
    return root.parent / f"{root.name}_MorphoBricks_Preprocessing"


def ready(root, **kwargs):
    """Open the notebook on a described experiment, check it and confirm the axis roles."""
    describe_tree(root, kwargs.get("output_folder") or None)
    nb = PreprocessingNotebook(str(root), **kwargs)
    for step in (nb.welcome, nb.folder_step, nb.axis_step, nb.run_step, nb.results_step):
        step()
    nb.check_button.click()
    nb.preview_button.click()
    nb.preview_checked.button.click()
    nb.confirm_button.click()
    assert not nb.run_button.disabled
    return nb


def test_a_notebook_run_with_no_edits_keeps_what_the_cli_recorded(experiment):
    """The audit case: CLI ``--bins 64 --exclude``, then the notebook untouched."""
    args = ["run", str(experiment), "--axes", "TYX", "--image-type", "fluorescence"]
    args += ["--bins", "64", "--exclude", "drug/rep1/a.tif"]
    assert main_described(args) == 0
    nb = ready(experiment)
    assert nb.exclude.value == "drug/rep1/a.tif"
    assert nb.exclude_box.selected_index == 0  # shown, not hidden in a closed panel
    assert nb.bins.value == 64 and not nb.recommended.value
    assert "drug/rep1/a.tif" not in [f.relative_path for f in nb.preflight.metadata.files]
    assert "Inputs that differ" not in nb.plan.value
    result = nb.run()
    assert result.written and result.input_changes == () and result.read == ()
    settings = read_manifest(result.manifest_path).settings
    assert settings.bin_count == 64 and settings.exclude == ("drug/rep1/a.tif",)


def test_every_recorded_input_is_prefilled(experiment, tmp_path):
    masks = tmp_path / "masks"
    for rel in IMAGES:
        write_plain(masks / "cells" / rel, np.ones((2, 16, 16), np.uint16))  # IYX
    histogram = HistogramSettings("robust", (0.5, 99.5), min_central_bins=50)
    intensity = IntensityCheckSettings(
        outlier_limit=2.5, saturation_limit=0.07, min_images=3, repeat_fold_limit=2.0
    )
    first = run_described(
        experiment,
        prefill_mapping("TYX"),
        bin_count=128,
        exclude=["ctrl/rep2/a.tif"],
        masks_folder=masks,
        mask_axes={"cells": "TYX"},
        image_type="fluorescence",
        histogram_settings=histogram,
        intensity_settings=intensity,
    )
    assert first.written
    nb = ready(experiment)
    assert nb.exclude.value == "ctrl/rep2/a.tif" and nb.bins.value == 128
    assert (nb.histogram_range.value, nb.robust_low.value, nb.robust_high.value) == (
        "robust",
        0.5,
        99.5,
    )
    assert nb.run_checks.settings() == intensity and nb.run_checks.repeat_fold_limit.value == 2
    assert nb._histogram_settings() == histogram  # min_central_bins too, with no widget
    assert nb._planned_changes(output_of(experiment).resolve()) == ()
    result = nb.run()
    assert result.written and result.input_changes == () and result.read == ()
    manifest = read_manifest(result.manifest_path)
    assert manifest.masks["folder"] == read_manifest(first.manifest_path).masks["folder"]
    assert manifest.intensity_checks == intensity and manifest.settings.histogram == histogram


def test_an_edit_is_a_change_in_the_plan_and_the_run(experiment):
    # (Without an exclusion: excluding or including a whole unit changes the description,
    # which is saved again on Check and save before a run.)
    run_described(experiment, prefill_mapping("TYX"), bin_count=64)
    nb = ready(experiment)
    nb.check_button.click()  # a new check keeps the recorded bin count
    nb.preview_button.click()
    nb.preview_checked.button.click()
    nb.confirm_button.click()
    assert nb.bins.value == 64
    nb.bins.value = 32
    nb.run_checks.outlier_limit.value = 4.0
    planned = nb._planned_changes(output_of(experiment).resolve())
    assert {change.name for change in planned} == {"bin_count", "intensity_settings", "image_type"}
    assert "<b>bin_count</b>: 64 → 32" in nb.plan.value
    assert nb.run().input_changes == planned


def test_ticking_the_recommended_settings_is_a_change(experiment):
    run_described(experiment, prefill_mapping("TYX"), bin_count=64)
    nb = ready(experiment)
    assert not nb.recommended.value
    nb.recommended.value = True
    planned = nb._planned_changes(output_of(experiment).resolve())
    assert [(c.name, c.recorded, c.given) for c in planned if c.name == "bin_count"] == [
        ("bin_count", "64", "256")
    ]
    assert nb.run().input_changes == planned


def test_changing_the_output_folder_prefills_again(experiment, tmp_path):
    other = tmp_path / "other_output"
    run_described(experiment, prefill_mapping("TYX"), bin_count=64, exclude=["drug/rep1/a.tif"])
    run_described(
        experiment, prefill_mapping("TYX"), exclude=["ctrl/rep1/a.tif"], output_folder=other
    )
    nb = PreprocessingNotebook(str(experiment))
    nb.folder_step()
    nb.run_step()
    assert nb.exclude.value == "drug/rep1/a.tif"
    nb.output.value = str(other)
    assert nb.exclude.value == "ctrl/rep1/a.tif"
    nb.output.value = str(tmp_path / "new_output")  # no earlier run: back to the defaults
    assert nb.exclude.value == ""
    nb.exclude.value = "ctrl/rep2/a.tif"  # typed by the user: kept for a folder without a run
    nb.output.value = str(tmp_path / "another_new_output")
    assert nb.exclude.value == "ctrl/rep2/a.tif"


def test_the_recorded_missing_axes_answer_is_kept(tmp_path):
    root = tmp_path / "exp"
    write_data(root / "a/a.tif", np.zeros((2, 1, 8, 8), np.uint8), axes="TCYX")  # was ZTYX
    write_data(root / "b/b.tif", np.zeros((2, 8, 8), np.uint8), axes="TYX")  # own unit
    first = run_described(root, prefill_mapping("TCYX"), missing_as_singleton=True)
    assert first.written
    nb = ready(root)  # the confirmation is the recorded one: Confirm needs no new answer
    assert nb.missing_as_singleton.value
    assert [c.name for c in nb.run().input_changes] == ["image_type"]  # none recorded


def test_recorded_inputs_is_the_run_rule(experiment):
    from morphobricks_preprocessing.run.planned import recorded_inputs

    assert recorded_inputs(output_of(experiment)) is None  # no earlier run
    run_described(experiment, prefill_mapping("TYX"), bin_count=64, exclude=["drug/rep1/a.tif"])
    recorded = recorded_inputs(output_of(experiment))
    assert recorded.exclude == ("drug/rep1/a.tif",) and recorded.bin_count == 64
    assert recorded.bins_recorded_for == "uint8" and recorded.changes == ()


def test_a_new_check_fills_only_the_unedited_bins(experiment):
    """Review of #137: a check never overwrites a bin choice the user made."""
    run_described(experiment, prefill_mapping("TYX"), bin_count=64)
    nb = ready(experiment)
    nb.check_button.click()
    assert nb.bins.value == 64 and not nb.recommended.value  # unedited: filled again
    nb.recommended.value = True  # the user's choice
    nb.check_button.click()
    nb.check_button.click()
    assert nb.recommended.value and nb.bins.value == 256


def test_a_withdrawn_missing_axes_answer_is_not_given_again(tmp_path):
    """Review of #137: a check asks again rather than re-applying the recorded answer."""
    root = tmp_path / "exp"
    write_data(root / "a/a.tif", np.zeros((2, 1, 8, 8), np.uint8), axes="TCYX")  # was ZTYX
    write_data(root / "b/b.tif", np.zeros((2, 8, 8), np.uint8), axes="TYX")  # own unit
    assert run_described(root, prefill_mapping("TCYX"), missing_as_singleton=True).written
    nb = ready(root)
    nb.missing_as_singleton.set(False)
    nb.check_button.click()
    assert not nb.missing_as_singleton.value


def test_a_newer_run_from_the_cli_is_a_change_before_the_notebook_runs(experiment):
    """Review of #137: the widgets keep their values and the plan names the change.

    The press is bound to the earlier run the widgets were filled from (review of
    7 December 2026, finding 1): it is refused with ``earlier_run_changed``, nothing written,
    and the widgets then show the run now recorded; the next press runs it.
    """
    args = ["run", str(experiment), "--axes", "TYX", "--image-type", "fluorescence"]
    assert main_described([*args, "--bins", "64"]) == 0
    nb = ready(experiment)
    assert main_described([*args, "--bins", "32"]) == 0  # written meanwhile
    nb._refresh_run_step()
    assert nb.bins.value == 64 and "<b>bin_count</b>: 32 → 64" in nb.plan.value
    manifest = (output_of(experiment) / "run_manifest.json").read_bytes()
    refused = nb.run()
    assert [i.code for i in refused.issues if i.is_error] == ["earlier_run_changed"]
    assert (output_of(experiment) / "run_manifest.json").read_bytes() == manifest
    assert nb.bins.value == 32
    assert not nb._planned_changes(output_of(experiment).resolve())
    assert nb.run().written


def test_values_edited_before_a_refused_press_are_kept_and_run(experiment):
    """Round 3, finding A: the refusal shows the run now recorded but keeps the user's edits."""
    args = ["run", str(experiment), "--axes", "TYX", "--image-type", "fluorescence"]
    assert main_described([*args, "--bins", "64"]) == 0
    nb = ready(experiment)
    nb.run_checks.outlier_limit.value = 7.5
    nb.run_checks.repeat_fold_limit.value = 2.5
    nb.run_checks.report_limits.boxes["background_fold_limit"].value = 3
    nb.histogram_range.value = "robust"
    assert main_described([*args, "--bins", "32"]) == 0  # written meanwhile
    refused = nb.run()
    assert [i.code for i in refused.issues if i.is_error] == ["earlier_run_changed"]
    assert nb.run_checks.outlier_limit.value == 7.5 and nb.histogram_range.value == "robust"
    assert nb.run_checks.repeat_fold_limit.value == 2.5
    assert nb.bins.value == 32  # not edited: the run now recorded
    assert nb.run().written
    manifest = read_manifest(output_of(experiment) / "run_manifest.json")
    assert manifest.intensity_checks.outlier_limit == 7.5
    assert manifest.intensity_checks.repeat_fold_limit == 2.5
    assert recorded_limits(output_of(experiment)) == ReportLimits(background_fold_limit=3)
    assert ready(experiment).run_checks.report_limits.values()["background_fold_limit"] == 3
    assert manifest.settings.histogram.histogram_range == "robust"
    assert manifest.settings.bin_count == 32


RUN_ARGS = ("--axes", "TYX", "--image-type", "fluorescence")


def _cli(experiment, *options):
    assert main_described(["run", str(experiment), *RUN_ARGS, *options]) == 0


def test_a_default_bin_count_recorded_since_replaces_the_one_shown(experiment):
    """Round 4, finding 1: 64 shown, the run now recorded has the default (256)."""
    _cli(experiment, "--bins", "64", "--histogram-range", "robust")
    nb = ready(experiment)
    assert nb.bins.value == 64 and not nb.recommended.value
    _cli(experiment, "--bins", "256", "--histogram-range", "robust")  # written meanwhile
    refused = nb.run()
    assert [i.code for i in refused.issues if i.is_error] == ["earlier_run_changed"]
    assert nb.bins.value == 256  # before: 64 stayed, and the next press wrote it back
    again = nb.run()
    assert again.written and "bin_count" not in {c.name for c in again.input_changes}
    assert read_manifest(output_of(experiment) / "run_manifest.json").settings.bin_count == 256


def test_another_output_folder_with_the_default_bin_count_shows_it(experiment, tmp_path):
    """Round 4, finding 1: from a 64-bin output folder to a default-bin one."""
    other = tmp_path / "other_out"
    _cli(experiment, "--output", other, "--histogram-range", "robust")
    _cli(experiment, "--bins", "64")
    nb = ready(experiment)
    assert nb.bins.value == 64
    nb.output.value = str(other)
    assert nb.bins.value == 256 and nb.histogram_range.value == "robust"


@pytest.mark.parametrize("edit", ["memory", "bins"])
def test_an_empty_output_folder_sets_back_what_was_filled_but_keeps_an_edit(
    experiment, tmp_path, edit
):
    """Round 5, finding 1: the robust range filled from the other folder is set back."""
    _cli(experiment, "--histogram-range", "robust")
    nb = ready(experiment)
    assert nb.histogram_range.value == "robust" and not nb.recommended.value
    if edit == "memory":
        nb.memory_gib.value = 3
    else:
        nb.bins.value = 64
    nb.output.value = str(tmp_path / "empty_out")  # no earlier run there
    assert nb.histogram_range.value == "minmax"  # before: robust stayed, unmarked
    assert not nb.recommended.value
    assert nb.memory_gib.value == (3 if edit == "memory" else 1)
    assert nb.bins.value == (64 if edit == "bins" else 256)


def test_a_memory_limit_edited_before_a_refused_press_is_kept(experiment):
    """Round 4, finding 2: ticking "recommended" again set the memory limit back."""
    _cli(experiment, "--bins", "64")
    nb = ready(experiment)
    nb.memory_gib.value = 3
    _cli(experiment, "--bins", "256")  # the defaults: "recommended" is ticked by the refill
    refused = nb.run()
    assert [i.code for i in refused.issues if i.is_error] == ["earlier_run_changed"]
    assert nb.memory_gib.value == 3 and not nb.recommended.value
    assert nb.run().written
    manifest = read_manifest(output_of(experiment) / "run_manifest.json")
    assert manifest.settings.memory_limit == 3 * 2**30


def test_a_missing_axes_answer_changed_at_a_check_stays_edited_after_a_refusal(experiment):
    """Round 4, finding 3: an answer noted as changed at a check (``_edited``) stays edited.

    A check notes the change in ``_edited`` and takes the new answer as the one filled, so
    only ``_edited`` tells it apart after the refill.
    """
    _cli(experiment, "--bins", "64")
    nb = ready(experiment)
    nb._edited.add("singleton")  # as _note_edits does at a check after the user changed it
    _cli(experiment, "--bins", "32")
    refused = nb.run()
    assert refused is not None, nb.run_status.value
    assert [i.code for i in refused.issues if i.is_error] == ["earlier_run_changed"]
    assert "singleton" in nb._edited  # before: dropped, so the next check filled it again


@pytest.mark.parametrize("saturation", [0.07, 0.123456789, 1 / 3, 0.29, 0.57])
def test_recorded_intensity_limits_come_back_exactly(experiment, saturation):
    limits = IntensityCheckSettings(outlier_limit=7 / 3, saturation_limit=saturation)
    run_described(experiment, prefill_mapping("TYX"), intensity_settings=limits)
    nb = ready(experiment)
    assert nb.run_checks.settings() == limits
    assert "intensity_settings" not in {
        c.name for c in nb._planned_changes(output_of(experiment).resolve())
    }


def test_another_experiment_with_the_same_output_does_not_inherit_its_confirmations(tmp_path):
    # #519: the cache of the earlier run's inputs was keyed by the output folder alone, so a
    # copy of the experiment (same sizes and dates, shutil.copytree keeps them) checked with the
    # same output folder kept the first root's confirmations for a one-click offer.
    import shutil

    from morphobricks_preprocessing.axes import AxisMapping
    from morphobricks_preprocessing.run.planned import recorded_inputs

    first = tmp_path / "A"
    write_plain(first / "ctrl/rep1/a.tif", np.zeros((2, 8, 8), np.uint8))
    out = tmp_path / "out"
    assert run_described(first, AxisMapping("IYX", ("T", "Y", "X")), output_folder=out).written
    second = tmp_path / "B"
    shutil.copytree(first, second)
    nb = PreprocessingNotebook(str(first), output_folder=str(out))
    nb.folder_step()
    nb.run_step()
    assert nb._recorded == recorded_inputs(out, first.resolve())
    nb.folder.value = str(second)
    assert nb._recorded == recorded_inputs(out, second.resolve())
    assert nb._recorded != recorded_inputs(out, first.resolve())
    nb.folder.value = str(first)  # A -> B -> A: the first root's again
    assert nb._recorded == recorded_inputs(out, first.resolve())


def test_recorded_limits_below_the_usual_least_are_shown_and_kept(experiment):
    recorded = IntensityCheckSettings(outlier_limit=0.2, repeat_fold_limit=1.05)
    run_described(experiment, prefill_mapping("TYX"), bin_count=64, intensity_settings=recorded)
    panel = ready(experiment).run_checks
    assert (panel.outlier_limit.value, panel.repeat_fold_limit.value) == (0.2, 1.05)
    panel.min_images.value = 4  # another limit edited: these two stay as recorded
    assert panel.settings() == replace(recorded, min_images=4)
    panel.restore_defaults()
    assert panel.settings() == IntensityCheckSettings()


@pytest.mark.parametrize(
    ("box", "value"),
    [
        ("outlier_limit", 0.0),
        ("repeat_fold_limit", 1.0),
        ("min_images", 1),
        ("saturation_percent", 100.0),
    ],
)
def test_an_out_of_range_limit_is_said_never_raised_by_the_notebook(experiment, box, value):
    """Review of #767: typing a limit the settings refuse stops nothing but the run."""
    run_described(experiment, prefill_mapping("TYX"))
    nb = ready(experiment)
    getattr(nb.run_checks, box).value = value
    assert "A check limit cannot be used" in nb.run_checks.problem.value
    nb.bins.value = 32  # another edit: its observers read the limits
    nb.verify_content.value = not nb.verify_content.value
    nb._refresh_run_step()
    assert nb._planned_changes(output_of(experiment).resolve()) == ()
    assert nb.run() is None
    assert "The settings cannot be used." in nb.run_status.value
    nb.run_checks.restore_defaults()
    assert nb.run_checks.problem.value == ""
    assert nb.run().written
