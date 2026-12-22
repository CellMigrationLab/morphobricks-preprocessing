"""The repeat check's settings, provenance, printed ratios and coverage (ChatGPT review fo of #699).

- F1: the notebook never clamps or rewrites a valid limit, and keeps each unedited one exactly;
- F2: a run older than the fold check is not presented as recording its limit;
- F3: a printed ratio never contradicts whether it was named, and the limit is shown exactly;
- F4: a condition counts as compared only with a ratio; measurements without one are listed.
"""

from __future__ import annotations

import math
from dataclasses import replace
from types import SimpleNamespace

import pytest
from morphobricks_normalization.repeat_comparison import RepeatComparison
from morphobricks_normalization.summaries import ImageSummary

from morphobricks_preprocessing.intensity import IntensityCheckSettings, summaries_report
from morphobricks_preprocessing.intensity_defaults import defaulted_limits as _defaulted
from morphobricks_preprocessing.manifest import read_manifest
from morphobricks_preprocessing.notebook_plots import IntensityPanel
from morphobricks_preprocessing.report_page_model import RECOMPUTED, Findings
from morphobricks_preprocessing.report_page_repeats import (
    comparisons_table,
    coverage,
    fold_text,
    found_everywhere,
    limit_text,
    shared_differences,
)
from morphobricks_preprocessing.report_page_sections import Figures, _source_note, repeats_section
from morphobricks_preprocessing.report_page_source import recorded_page_inputs
from morphobricks_preprocessing.run_request import _recorded_applied
from morphobricks_preprocessing.testing import make_clean_run

# F1 ---------------------------------------------------------------------------------------


@pytest.mark.parametrize("fold", [1.05, 2.7, 150.0])
def test_the_notebook_keeps_every_valid_fold_limit(fold):
    panel = IntensityPanel("checks", "")
    recorded = IntensityCheckSettings(saturation_limit=0.0123, repeat_fold_limit=fold)
    panel.use(recorded)
    assert panel.repeat_fold_limit.value == fold  # shown as it is, never clamped
    assert panel.settings() == recorded
    panel.min_images.value = 7  # another limit edited: the others stay exactly as set
    assert panel.settings() == replace(recorded, min_images=7)
    panel.restore_defaults()
    assert panel.settings() == IntensityCheckSettings()


@pytest.mark.parametrize("fold", [150.0, 2000.0, 1.0001])
def test_a_typed_fold_limit_is_used_as_typed(fold):
    panel = IntensityPanel("checks", "")
    panel.repeat_fold_limit.value = fold
    assert panel.settings().repeat_fold_limit == fold


@pytest.mark.parametrize(
    ("widget", "value"),
    [("repeat_fold_limit", 1.0), ("repeat_fold_limit", 0.5), ("outlier_limit", 0.0),
     ("saturation_percent", 100.0), ("min_images", 1)],
)  # fmt: skip
def test_a_limit_out_of_range_is_refused_not_clamped(widget, value):
    panel = IntensityPanel("checks", "")
    getattr(panel, widget).value = value
    with pytest.raises(ValueError):
        panel.settings()


# F2 ---------------------------------------------------------------------------------------


@pytest.fixture(scope="module")
def clean(tmp_path_factory):
    return make_clean_run(tmp_path_factory.mktemp("fo"), axes="CYX", shape=(2, 32, 32))


def test_a_run_without_the_fold_limit_says_it_was_defaulted(clean):
    manifest = read_manifest(clean.output / "run_manifest.json")
    assert manifest.intensity_defaulted == ()  # this run records every limit
    checks = manifest.to_dict()["intensity_checks"]
    assert _defaulted(checks) == ()
    del checks["repeat_fold_limit"]  # as a run older than the fold check wrote it
    assert _defaulted(checks) == ("repeat_fold_limit",) and _defaulted(None) == ()
    old = {**manifest.to_dict(), "intensity_checks": checks}  # as a version 6 reader sees it
    legacy = replace(manifest, manifest_version="6")._as_recorded(old)
    assert legacy.intensity_defaulted == ("repeat_fold_limit",)
    applied = _recorded_applied(SimpleNamespace(recorded=legacy, preflight=None))
    assert "repeat_fold_limit" not in applied and "outlier_limit" in applied  # not "recorded"
    assert "repeat_fold_limit" in _recorded_applied(
        SimpleNamespace(recorded=manifest, preflight=None)
    )
    page = SimpleNamespace(findings=Findings(RECOMPUTED, defaulted=legacy.intensity_defaulted))
    note = _source_note(page)
    assert "not the original run" in note and "earlier repeat-spread rule" in note
    assert "same package versions" in _source_note(SimpleNamespace(findings=Findings(RECOMPUTED)))


# F3 ---------------------------------------------------------------------------------------


def shown(fold, limit):
    found = RepeatComparison("A", "DNA", "median", {}, fold=fold)
    return fold_text(found, limit), found.reaches(limit)


@pytest.mark.parametrize(
    ("fold", "limit"),
    [(999.6, 1000), (1.23456, 1.23456), (1.234559, 1.23456), (1.000006, 1.000005),
     (1.000004, 1.000005), (999.5, 999.5), (999.49, 999.5), (12345.6, 1e6), (2.0, 1.5)],
)  # fmt: skip
def test_a_printed_ratio_never_contradicts_its_naming(fold, limit):
    text, named = shown(fold, limit)
    value = float(text.lstrip("≈"))
    assert (value >= limit) == named, (text, named)


def test_a_ratio_equal_to_the_limit_but_for_rounding_says_so():
    text, named = shown(1.4999999999999998, 1.5)
    assert named and text == "≈1.5"


def test_a_ratio_past_float64_says_so():
    text, named = shown(math.inf, 1.5)
    assert named and "past float64" in text


@pytest.mark.parametrize("limit", [1.000005, 1.23456, 1.5, 999.5, 1e300])
def test_the_limit_is_shown_exactly(limit):
    assert float(limit_text(limit)) == limit and "e" not in limit_text(limit)


# F4 ---------------------------------------------------------------------------------------


@pytest.fixture(scope="module")
def inputs(clean):
    found = recorded_page_inputs(clean.output, clean.experiment, ((), (None, "")))
    return replace(found, description=None)


def report(values, limit=1.5):
    """``{condition: {repeat: (median, high) or None (blank)}}``, one image each, channel DNA."""
    summaries = [
        ImageSummary(
            f"{c}/{r}/a.tif", c, r, "single", "uint16", (1.0, 99.8), ("DNA",),
            (None if v is None else float(v[0]),), (1.0,),
            (None if v is None else float(v[1]),), (0.0,), (True,),
        )
        for c, repeats in values.items()
        for r, v in repeats.items()
    ]  # fmt: skip
    return summaries_report(summaries, IntensityCheckSettings(repeat_fold_limit=limit))


def section(inputs, values):
    found = replace(inputs, findings=replace(inputs.findings, intensity=report(values)))
    return repeats_section(found, Figures([], 10_000, []))


@pytest.mark.parametrize(
    "repeats",
    [
        {"r1": None, "r2": None},  # blank in every image
        {"r1": (100, 500), "r2": None},  # one repeat measured
        {"r1": (0, 0), "r2": (100, 500)},  # not above 0
    ],
    ids=["all blank", "one measured", "not above 0"],
)
def test_a_condition_without_a_ratio_is_not_called_compared(inputs, repeats):
    found = report({"A": repeats})
    compared, missing = coverage(found)
    assert compared == set() and {(c, ch) for c, ch, _, _ in missing} == {("A", "DNA")}
    shown = section(inputs, {"A": repeats})
    assert shown.chips == ("none",), shown.chips  # never green
    assert "Not assessed" in shown.body
    assert shown.headline == "not assessed: no ratio could be computed"


def test_mixed_coverage_is_partial_and_scoped(inputs):
    values = {
        "A": {"r1": (100, 100), "r2": (200, 300)},
        "B": {"r1": (100, 100), "r2": (210, 300)},
        "C": {"r1": None, "r2": (100, 300)},
    }
    found = report(values)
    compared, missing = coverage(found)
    assert compared == {"A", "B"} and {c for c, *_ in missing} == {"C"}
    shown = section(inputs, values)
    assert "partial" in shown.chips
    (line,) = [
        x for x in shared_differences(inputs, found) if x.startswith("DNA, middle brightness")
    ]
    assert "in 2 of 2 conditions compared" in line and "not assessed in 1 condition" in line
    everywhere = found_everywhere(inputs, found)
    assert everywhere and all("not assessed in 1" in e for e in everywhere)
    assert "Not assessed" in shown.body and ">C<" in shown.body
    assert comparisons_table(inputs, found).count("<tr>") == 1 + 4  # ratios only


# Review of #767 ---------------------------------------------------------------------------


def test_a_saturation_limit_comes_back_exactly_when_another_box_is_edited():
    saturation = 0.013
    assert (100 * saturation) / 100 != saturation  # the percentage does not round-trip
    panel = IntensityPanel("checks", "")
    panel.use(IntensityCheckSettings(saturation_limit=saturation))
    panel.outlier_limit.value = 4.0
    assert panel.settings().saturation_limit == saturation
    panel.saturation_percent.value = 2.0  # edited: taken as typed
    assert panel.settings().saturation_limit == 0.02


def test_a_ratio_of_more_than_eighteen_whole_digits_is_written_out():
    text, named = shown(1e20, 1.5)
    assert named and "e" not in text and float(text) == 1e20


def test_a_recomputed_page_of_a_run_without_the_fold_limit_says_so(clean, monkeypatch):
    from morphobricks_preprocessing.run_inputs import RunInputs

    real = RunInputs._read.__func__

    def legacy(cls, *args, **kwargs):
        found = real(cls, *args, **kwargs)
        checks = found.manifest.to_dict()["intensity_checks"]
        del checks["repeat_fold_limit"]  # as a run older than the fold check wrote it
        old = {**found.manifest.to_dict(), "intensity_checks": checks}
        manifest = replace(found.manifest, manifest_version="6")._as_recorded(old)
        return replace(found, manifest=replace(manifest, manifest_version="7"))

    monkeypatch.setattr(RunInputs, "_read", classmethod(legacy))
    found = recorded_page_inputs(clean.output, clean.experiment, ((), (None, "")))
    assert found.findings.source == RECOMPUTED
    assert found.findings.defaulted == ("repeat_fold_limit",)
    assert "not the original run" in _source_note(found)


def test_the_fold_map_never_rounds_a_named_ratio_below_the_limit(inputs):
    from morphobricks_preprocessing.report_page_svg import fold_map

    found = report({"A": {"r1": (100, 100), "r2": (154.01, 100)}}, limit=1.54)
    (comparison,) = [c for c in found.comparisons if c.statistic == "median"]
    assert found.is_named(comparison)
    drawn = fold_map(inputs, found)
    assert "1.54×" in drawn and "1.5×" not in drawn
