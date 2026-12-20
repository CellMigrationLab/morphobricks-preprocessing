"""Review bw, blocker B1: the notebook keeps the user's intent per key, not per widget group.

Every setting the user chose (edited or loaded, also equal to the value shown) is kept, key by
key, whenever the values shown are worked out again: another output folder with an earlier run,
one without, and a press refused because another route published a run in between (once or
twice). Every other key shows the run now recorded, else the default: the rule of every route
(owner decision 10). Each test is one of the review's counterexamples at e7e8650.
"""

from __future__ import annotations

import pytest
from morphobricks_normalization.checks import IntensityCheckSettings
from morphobricks_normalization.ranges import HistogramSettings

import morphobricks_preprocessing as mp
from described_tree import main_described

pytest.importorskip("ipywidgets")
pytest.importorskip("matplotlib")

from test_notebook_prefill import experiment, output_of, ready  # noqa: E402
from test_route_equivalence import _load  # noqa: E402
from test_run_settings_intent import _settings_file  # noqa: E402

__all__ = ["experiment"]  # the fixture, imported to apply to this module

RUN_ARGS = ("--axes", "TYX", "--image-type", "fluorescence")


def _cli(experiment, tmp_path, text, *options, name="cli.toml"):
    """Run the command line with a settings file holding ``text``."""
    settings = _settings_file(tmp_path / name, text)
    args = ["run", str(experiment), *RUN_ARGS, "--settings", str(settings), *options]
    assert main_described(args) == 0


def _refused(nb):
    result = nb.run()
    assert [i.code for i in result.issues if i.is_error] == ["earlier_run_changed"]


A_SETTINGS = (
    "verify_content = true\noutlier_limit = 2.5\nsaturation_limit = 0.05\n"
    'histogram_range = "robust"\nrobust_quantiles = [0.5, 99.5]\nmin_central_bins = 20'
)
B_SETTINGS = (
    "verify_content = false\noutlier_limit = 6.0\nsaturation_limit = 0.2\nmin_images = 7\n"
    "min_central_bins = 30"
)


def test_edits_are_kept_when_another_existing_output_folder_is_chosen(experiment, tmp_path):
    """Counterexample 1: verify_content, an intensity limit and an exclusion edited on A."""
    other = tmp_path / "other_out"
    _cli(experiment, tmp_path, A_SETTINGS)
    _cli(experiment, tmp_path, B_SETTINGS, "--output", other, name="b.toml")
    nb = ready(experiment)
    assert nb.verify_content.value and nb.run_checks.outlier_limit.value == 2.5
    nb.verify_content.value = False  # deliberately off on A ...
    nb.verify_content.value = True  # ... and on again: the user's choice is True
    nb.run_checks.outlier_limit.value = 4.0
    nb.exclude.value = "drug/rep1/a.tif"
    nb.output.value = str(other)
    assert nb.verify_content.value  # before: B's False silently undid the request
    assert nb.run_checks.outlier_limit.value == 4.0
    assert nb.exclude.value == "drug/rep1/a.tif"
    # Every key the user did not choose is B's, key by key (not the whole intensity group).
    checks = nb.run_checks.settings()
    assert (checks.saturation_limit, checks.min_images) == (0.2, 7)
    assert nb._histogram_settings().min_central_bins == 30
    assert nb.histogram_range.value == "minmax"


def test_an_invalid_limit_edited_never_raises_when_the_output_folder_changes(experiment, tmp_path):
    """jh-B1 / jk-S1: the saved intent rebinds through use_given, never a checked replace."""
    other = tmp_path / "other_out"
    _cli(experiment, tmp_path, A_SETTINGS)
    _cli(experiment, tmp_path, B_SETTINGS, "--output", other, name="b.toml")
    nb = ready(experiment)
    nb.run_checks.repeat_fold_limit.value = 0.5  # out of range (a fold limit is above 1)
    assert nb.run_checks.checked() is None
    nb.output.value = str(other)  # before: ValueError, the notebook half rebound
    assert nb.run_checks.repeat_fold_limit.value == 0.5  # the user's, still shown
    assert nb.run_checks.checked() is None and nb.run_checks.problem.value
    assert nb.run_checks.values()["min_images"] == 7  # B's, rebound with the rest
    nb.run_checks.repeat_fold_limit.value = 2.0
    assert nb.run_checks.settings().min_images == 7


def test_an_empty_output_folder_sets_back_every_key_not_chosen(experiment, tmp_path):
    """Counterexample 2: one histogram control edited, then an output folder without a run."""
    _cli(experiment, tmp_path, A_SETTINGS)
    nb = ready(experiment)
    nb.robust_low.value = 1.0  # robust_quantiles: the user's
    nb.output.value = str(tmp_path / "empty_out")
    assert (nb.robust_low.value, nb.robust_high.value) == (1.0, 99.5)
    assert nb.histogram_range.value == "minmax"  # before: A's robust stayed, unmarked
    assert nb._histogram_base.min_central_bins == HistogramSettings().min_central_bins
    assert nb.run_checks.settings() == IntensityCheckSettings()  # not edited: the defaults
    assert not nb.recommended.value


def test_a_refused_press_keeps_one_edited_intensity_limit_and_takes_the_others(
    experiment, tmp_path
):
    """Counterexample 2: a refill restored the whole intensity object for one edited key."""
    _cli(experiment, tmp_path, A_SETTINGS)
    nb = ready(experiment)
    nb.run_checks.min_images.value = 9
    _cli(experiment, tmp_path, B_SETTINGS, name="b.toml")  # published in between
    _refused(nb)
    checks = nb.run_checks.settings()
    assert checks.min_images == 9  # the user's
    assert (checks.outlier_limit, checks.saturation_limit) == (6.0, 0.2)  # before: A's 2.5, 0.05
    assert not nb.verify_content.value  # B's
    written = nb.run()
    assert written.written
    manifest = mp.read_manifest(written.manifest_path)
    assert manifest.intensity_checks.outlier_limit == 6.0
    assert manifest.intensity_checks.min_images == 9


def test_a_loaded_min_central_bins_survives_refusals_and_a_folder_change(experiment, tmp_path):
    """Counterexample 3: min_central_bins loaded (50) over a recorded 20 was lost."""
    _cli(experiment, tmp_path, A_SETTINGS)
    nb = ready(experiment)
    _load(nb, _settings_file(tmp_path / "load.toml", "min_central_bins = 50"))
    assert nb._histogram_settings().min_central_bins == 50
    _cli(experiment, tmp_path, B_SETTINGS, name="b.toml")
    _refused(nb)
    assert nb._histogram_settings().min_central_bins == 50  # before: B's 30
    _cli(experiment, tmp_path, A_SETTINGS, name="a2.toml")  # and again: two refusals in a row
    _refused(nb)
    assert nb._histogram_settings().min_central_bins == 50
    nb.output.value = str(tmp_path / "empty_out")
    assert nb._histogram_settings().min_central_bins == 50  # before: set back to the default
    nb.output.value = str(output_of(experiment))
    written = nb.run()
    assert written.written
    assert mp.read_manifest(written.manifest_path).settings.histogram.min_central_bins == 50


def test_a_loaded_value_equal_to_the_one_shown_is_still_the_users(experiment, tmp_path):
    """Counterexample 4: a loaded value equal to the recorded one was taken for untouched."""
    _cli(experiment, tmp_path, A_SETTINGS)
    nb = ready(experiment)
    _load(nb, _settings_file(tmp_path / "load.toml", "outlier_limit = 2.5\nverify_content = true"))
    _cli(experiment, tmp_path, B_SETTINGS, name="b.toml")
    _refused(nb)
    assert nb.run_checks.settings().outlier_limit == 2.5  # before: B's 6.0
    assert nb.verify_content.value  # before: B's False
    assert nb.run_checks.settings().saturation_limit == 0.2  # not named: B's


def test_ticking_recommended_resets_its_keys_and_keeps_them_reset(experiment, tmp_path):
    """ "Recommended" is the user's reset of exactly its keys, the hidden one too."""
    _cli(experiment, tmp_path, A_SETTINGS + "\nbin_count = 64")
    nb = ready(experiment)
    assert not nb.recommended.value and nb.bins.value == 64
    nb.recommended.value = True
    assert nb._histogram_settings() == HistogramSettings()
    _cli(experiment, tmp_path, A_SETTINGS + "\nbin_count = 32", name="b.toml")
    _refused(nb)
    assert nb.recommended.value and nb.bins.value == 256
    assert nb._histogram_settings() == HistogramSettings()
    assert nb.run_checks.settings().outlier_limit == 2.5  # not a key of "recommended"


def test_the_notebook_runs_what_python_runs_with_the_same_sparse_request(experiment, tmp_path):
    """The effective manifest and table of the notebook are Python's for the same given keys."""
    one, two = tmp_path / "one_out", tmp_path / "two_out"
    for output in (one, two):
        _cli(experiment, tmp_path, B_SETTINGS, "--output", output, name="b.toml")
    _cli(experiment, tmp_path, A_SETTINGS)
    nb = ready(experiment)
    nb.run_checks.outlier_limit.value = 4.0
    nb.robust_low.value = 1.0
    _load(nb, _settings_file(tmp_path / "load.toml", "min_central_bins = 50"))
    nb.output.value = str(one)
    shown = nb.run()
    assert shown.written
    given = {"outlier_limit": 4.0, "robust_quantiles": [1.0, 99.5], "min_central_bins": 50}
    plan = mp.plan_preprocessing(experiment, two)
    python = mp.preprocess_dataset(plan, settings={"common": given})
    assert python.written
    a, b = (mp.read_manifest(r.manifest_path) for r in (shown, python))
    assert a.settings.histogram == b.settings.histogram
    assert a.settings.bin_count == b.settings.bin_count
    assert a.settings.verify_content == b.settings.verify_content
    assert a.intensity_checks == b.intensity_checks
    assert a.histogram_table_content_sha256 == b.histogram_table_content_sha256


def test_another_experiment_into_the_same_output_folder_shows_the_generation_it_binds(
    experiment, tmp_path
):
    """Review cb, blocker B2: the same output folder, another experiment folder chosen.

    The notebook shows A's settings for an explicit output folder; another route publishes B
    there; the user then picks another experiment folder and keeps the output folder. The
    press was bound to B while every setting the user did not choose still showed A's, and
    the run wrote A's values as if chosen (no ``earlier_run_changed``). Now the values shown
    are B's for every key the user did not choose, and the run records them.
    """
    import shutil

    out = tmp_path / "shared_out"
    _cli(experiment, tmp_path, A_SETTINGS, "--output", out)
    nb = ready(experiment)
    nb.output.value = str(out)
    assert nb.run_checks.settings().outlier_limit == 2.5  # A's
    nb.run_checks.min_images.value = 9  # the user's own
    other = tmp_path / "exp2"
    shutil.copytree(experiment, other)
    _cli(other, tmp_path, B_SETTINGS, "--output", out, name="b.toml")  # published in between
    nb.folder.value = str(other)
    checks = nb.run_checks.settings()
    assert checks.min_images == 9  # the user's, kept
    assert (checks.outlier_limit, checks.saturation_limit) == (6.0, 0.2)  # before: A's
    assert not nb.verify_content.value  # B's
    assert nb._histogram_settings().min_central_bins == 30  # B's, the hidden key too
    for step in (nb.check_button, nb.preview_button, nb.preview_checked.button, nb.confirm_button):
        step.click()
    written = nb.run()
    assert written.written, [i.code for i in written.issues]
    manifest = mp.read_manifest(written.manifest_path)
    assert manifest.intensity_checks.outlier_limit == 6.0  # before: A's 2.5, run as chosen
    assert manifest.intensity_checks.min_images == 9
    assert manifest.settings.histogram.min_central_bins == 30


def test_loading_only_the_hidden_min_central_bins_unticks_recommended(experiment):
    """Review cb (FILE, owner decision 79): "recommended" covers the hidden key too.

    A file naming only ``min_central_bins = 50`` left "Use the recommended settings" ticked
    while the run used 50; ticking it again sets the default back.
    """
    nb = ready(experiment)
    assert nb.recommended.value
    _load(nb, _settings_file(experiment.parent / "load.toml", "min_central_bins = 50"))
    assert nb._histogram_settings().min_central_bins == 50
    assert not nb.recommended.value  # before: ticked over a value it does not recommend
    nb.recommended.value = True
    assert nb._histogram_settings() == HistogramSettings()


def test_loading_given_settings_never_raises_over_an_invalid_box(experiment, tmp_path):
    """Review of #767: the given limits are shown whatever a box holds; the card follows."""
    nb = ready(experiment)
    nb.run_checks.outlier_limit.value = -3.0  # out of range: the card is shown
    assert nb.run_checks.checked() is None and nb.run_checks.problem.value
    path = _settings_file(tmp_path / "given.toml", "outlier_limit = 2.5\nmin_images = 7")
    _load(nb, path)
    assert nb.run_checks.outlier_limit.value == 2.5
    assert nb.run_checks.min_images.value == 7
    assert not nb.run_checks.problem.value  # valid now: the error is cleared
    assert nb.run_checks.settings().outlier_limit == 2.5
    # Another box invalid, a different one given: no exception, the invalid one stays shown
    nb.run_checks.saturation_percent.value = 500.0
    path = _settings_file(tmp_path / "given2.toml", "min_images = 9")
    _load(nb, path)
    assert nb.run_checks.min_images.value == 9
    assert nb.run_checks.saturation_percent.value == 500.0
    assert nb.run_checks.problem.value


def test_given_limits_stay_exact_when_another_box_is_invalid(experiment, tmp_path):
    """Review of #771: a given 0.007 is not recomputed from the percentage shown."""
    nb = ready(experiment)
    nb.run_checks.min_images.value = -5  # out of range at load time
    _load(nb, _settings_file(tmp_path / "exact.toml", "saturation_limit = 0.007"))
    assert nb.run_checks.problem.value
    nb.run_checks.min_images.value = 4  # corrected
    assert nb.run_checks.settings().saturation_limit == 0.007
    assert nb.run_checks.values()["saturation_limit"] == 0.007
