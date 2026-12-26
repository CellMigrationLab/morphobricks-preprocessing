"""The report page's limits are settings: on every route, recorded, and never a measured value."""

import json
from dataclasses import replace

import numpy as np
import pytest
import tifffile

import morphobricks_preprocessing as mp
from described_tree import main_described
from morphobricks_preprocessing.dataset_run import plan_preprocessing, preprocess_dataset
from morphobricks_preprocessing.report_limits import KEY, LIMIT_KEYS, ReportLimits
from morphobricks_preprocessing.report_page_film_checks import odd_places, steady_fold
from morphobricks_preprocessing.report_page_listed import listed
from morphobricks_preprocessing.report_page_source import recorded_page_inputs
from morphobricks_preprocessing.run import RunMode
from morphobricks_preprocessing.run.execution import EXECUTION_FILENAME, recorded_limits
from morphobricks_preprocessing.settings import default_settings, load_settings, save_settings
from morphobricks_preprocessing.testing import make_clean_run
from report_page_fixtures import intensity, render_page

PIXELS = {"PhysicalSizeX": 0.1, "PhysicalSizeY": 0.1}


@pytest.fixture
def run(tmp_path):
    return make_clean_run(tmp_path, axes="YX", shape=(64, 64), mask_types=("Cells",))


def again(run, limits):
    plan = plan_preprocessing(run.experiment, run.output)
    result = preprocess_dataset(plan, settings={"common": limits})
    assert result.written, result.issues
    return result


@pytest.mark.parametrize(
    ("name", "value", "words"),
    [
        ("image_fold_limit", 1, "must be a number above 1"),
        ("cut_objects_limit", 1.0, "must be a number above 0 and below 1"),
        ("saturated_signal_limit", 0, "must be a number above 0 and below 1"),
        ("near_zero_limit", -1, "must be a number of at least 0"),
        ("film_change_fold_limit", float("nan"), "must be a number above 1"),
        ("film_trend_limit", True, "must be a number above 0 and below 1"),
        ("image_area_fold_limit", "2", "must be a number above 1"),
    ],
)
def test_a_wrong_value_is_refused_in_one_sentence(name, value, words):
    with pytest.raises(ValueError, match=f"^{name} {words}; got ") as refused:
        ReportLimits(**{name: value})
    assert "\n" not in str(refused.value)
    with pytest.raises(ValueError, match=name):
        load_settings({"common": {name: value}})


def test_the_settings_file_holds_every_limit(tmp_path):
    common = default_settings()["common"]
    assert {key: common[key] for key in LIMIT_KEYS} == ReportLimits().to_dict()
    path = save_settings(load_settings({"common": {"image_fold_limit": 3}}), tmp_path / "a.toml")
    assert load_settings(path)["common"]["image_fold_limit"] == 3
    for wrong in ({}, {"image_fold_limit": 2}, None):
        with pytest.raises(ValueError, match="Expected the report limits"):
            ReportLimits.from_dict(wrong)


def test_a_changed_limit_is_recorded_kept_and_makes_nothing_out_of_date(run):
    again(run, {})  # the checks of the masks, made since the first run, are now recorded
    manifest = (run.output / "run_manifest.json").read_bytes()
    assert recorded_limits(run.output) == ReportLimits()
    result = again(run, {"image_fold_limit": 3})
    assert result.read == ()  # no image was read again
    assert (run.output / "run_manifest.json").read_bytes() == manifest
    assert [(c.name, c.recorded, c.given) for c in result.input_changes] == [
        ("report_limits", "image_fold_limit=2", "image_fold_limit=3")
    ]
    assert recorded_limits(run.output) == ReportLimits(image_fold_limit=3)
    # A run given another limit, or none, keeps it, also after a check replaced the run's report.
    assert main_described(["check", str(run.experiment), "--output", str(run.output)]) == 0
    assert again(run, {"near_zero_limit": 5}).written
    kept = ReportLimits(image_fold_limit=3, near_zero_limit=5)
    assert recorded_limits(run.output) == kept
    assert again(run, {}).input_changes == ()
    assert recorded_limits(run.output) == kept


def test_a_page_made_again_uses_the_recorded_limits(tmp_path):
    run = make_clean_run(tmp_path, axes="TYX", shape=(12, 32, 32))
    path = run.experiment / "drug" / "rep1" / "a.ome.tif"
    with tifffile.TiffFile(path) as file:
        metadata = {"axes": "TYX", **PIXELS}
        fading = (file.asarray() * 0.95 ** np.arange(12)[:, None, None]).astype(np.uint16)
    tifffile.imwrite(path, fading, ome=True, photometric="minisblack", metadata=metadata)
    page = run.output / "report.html"
    again(run, {})
    assert "steadily dimmer" not in page.read_text(encoding="utf-8")  # 1.6-fold
    again(run, {"film_change_fold_limit": 1.35})
    made = page.read_text(encoding="utf-8")
    inputs = recorded_page_inputs(run.output, run.experiment, ((), (None, "")))
    assert inputs.limits == inputs.findings.intensity.limits
    for text in (made, render_page(inputs, ())):
        assert "steadily dimmer, 1.35-fold or more" in text and "Named from 1.35-fold" in text


def test_a_record_without_usable_limits_gives_the_defaults(run):
    path = run.output / EXECUTION_FILENAME
    record = json.loads(path.read_text(encoding="utf-8"))
    for limits in ({**record[KEY], "image_fold_limit": 0.5}, {}, None):
        path.write_text(json.dumps({**record, KEY: limits}), encoding="utf-8")
        assert recorded_limits(run.output) is None
    inputs = recorded_page_inputs(run.output, run.experiment, ((), (None, "")))
    assert inputs.limits == ReportLimits()


def test_the_command_line_gives_each_limit(run, capsys):
    args = ["run", str(run.experiment), "--output", str(run.output)]
    assert main_described([*args, "--lost-tissue-limit", "0.4", "--film-trend-limit", "0.9"]) == 0
    given = ReportLimits(lost_tissue_limit=0.4, film_trend_limit=0.9)
    assert recorded_limits(run.output) == given
    capsys.readouterr()
    assert main_described([*args, "--image-fold-limit", "1"]) == 1
    assert "image_fold_limit must be a number above 1; got 1.0." in capsys.readouterr().out
    assert recorded_limits(run.output) == given


def test_python_takes_the_limits_themselves(run):
    limits = ReportLimits(saturated_signal_limit=0.2)
    mode = RunMode(report_limits=limits)
    result = mp.run_experiment(run.experiment, output_folder=run.output, mode=mode)
    assert result.written and result.intensity.limits == limits
    report = json.loads((run.output / "discovery_report.json").read_text(encoding="utf-8"))
    assert report["signal_checks"]["saturation"]["limit"] == 0.2


def test_a_limit_changes_what_is_named():
    found = intensity({"A": {"day1": [(1000 + i, 5000 + i) for i in range(12)] + [(1700, 5005)]}})
    assert listed(found)[1] == ("A/day1/12.tif",)
    lower = replace(found, limits=ReportLimits(image_fold_limit=1.6))
    assert listed(lower)[1] == ()
    film = [100, 101, 99, 100, 90, 100, 101, 99, 100, 101]
    assert odd_places(film, ReportLimits()) == []
    assert odd_places(film, ReportLimits(dark_time_point_limit=0.95)) == [4]
    fading = [100 * 0.93**i for i in range(10)]
    assert steady_fold(fading, ReportLimits()) is None
    assert steady_fold(fading, ReportLimits(film_change_fold_limit=1.5)) is not None


def test_the_notebook_shows_them_folded_and_restores_the_defaults():
    pytest.importorskip("ipywidgets")
    from morphobricks_preprocessing.notebook_plots import IntensityPanel
    from morphobricks_preprocessing.notebook_report_limits import LABELS, TITLE

    panel = IntensityPanel("checks", "")
    limits = panel.report_limits
    assert tuple(LABELS) == tuple(limits.boxes) == LIMIT_KEYS
    assert limits.fold.selected_index is None and limits.fold.get_title(0) == TITLE
    assert limits.settings() == ReportLimits()
    limits.boxes["image_fold_limit"].value = 3
    assert limits.settings() == ReportLimits(image_fold_limit=3)
    limits.boxes["cut_objects_limit"].value = 2
    assert "cut_objects_limit must be a number above 0 and below 1" in panel.problem.value
    assert panel.checked() is None
    panel.defaults_button.click()
    assert limits.settings() == ReportLimits() and panel.problem.value == ""
