"""Review bw, blocker B2: the UI state and the public request are bound to the generation used.

- A notebook press that published generation A stays bound to A, also when another route
  publishes B after the run released its lock and before the notebook reads the folder again:
  the next press is refused (``earlier_run_changed``), never run with A's values over B.
- :class:`.run_request.RunRequest` runs only with the plan it was resolved against; a mode in
  ``run_options`` bound to another earlier run is refused rather than replacing the binding.
- :attr:`.RunResult.manifest_sha256` is the generation the run published under its lock.
"""

from __future__ import annotations

from pathlib import Path

import pytest

import morphobricks_preprocessing as mp
from described_tree import describe_tree
from morphobricks_preprocessing._io import file_sha256
from morphobricks_preprocessing.run.modes import RunMode
from morphobricks_preprocessing.run_request import resolve_run_request

pytest.importorskip("ipywidgets")
pytest.importorskip("matplotlib")

import morphobricks_preprocessing.notebook_run as notebook_run  # noqa: E402
from test_notebook_prefill import _cli, experiment, output_of, ready  # noqa: E402

__all__ = ["experiment"]  # the fixture, imported to apply to this module


def _manifest(experiment) -> Path:
    return output_of(experiment) / "run_manifest.json"


def test_a_run_result_names_the_generation_it_published(experiment):
    _cli(experiment, "--bins", "64")
    nb = ready(experiment)
    result = nb.run()
    assert result.written and result.manifest_sha256 == file_sha256(_manifest(experiment))
    assert nb._recorded_generation == result.manifest_sha256


def test_a_run_published_after_the_press_released_its_lock_is_never_overwritten(
    experiment, monkeypatch
):
    """The counterexample: B published between the run's return and the notebook's read."""
    _cli(experiment, "--bins", "64", "--histogram-range", "robust")
    nb = ready(experiment)
    nb.run_checks.outlier_limit.value = 4.0
    real = notebook_run.preprocess_dataset
    calls = []

    def publish_b_after_a(*args, **kwargs):
        result = real(*args, **kwargs)
        if not calls:  # once: another route publishes B with other settings
            calls.append(file_sha256(_manifest(experiment)))  # A, as the run left it
            _cli(experiment, "--bins", "32", "--histogram-range", "minmax")
        return result

    monkeypatch.setattr(notebook_run, "preprocess_dataset", publish_b_after_a)
    assert nb.run().written
    b = _manifest(experiment).read_bytes()
    refused = nb.run()  # before: written, B's bins 32 and minmax replaced by A's 64 and robust
    assert [i.code for i in refused.issues if i.is_error] == ["earlier_run_changed"]
    assert _manifest(experiment).read_bytes() == b
    # Then the widgets show B, with the user's own value; the next press runs that.
    assert nb.bins.value == 32 and nb.histogram_range.value == "minmax"
    assert nb.run_checks.outlier_limit.value == 4.0
    again = nb.run()
    assert again.written
    manifest = mp.read_manifest(_manifest(experiment))
    assert manifest.settings.bin_count == 32
    assert manifest.settings.histogram.histogram_range == "minmax"
    assert manifest.intensity_checks.outlier_limit == 4.0


@pytest.fixture
def described(experiment, tmp_path):
    out = tmp_path / "out"
    describe_tree(experiment, out, mp.prefill_mapping("TYX"))
    return experiment, out


def test_a_request_resolved_against_another_plan_is_refused(described, tmp_path):
    root, out = described
    other = tmp_path / "other"
    describe_tree(root, other, mp.prefill_mapping("TYX"))
    assert mp.preprocess_dataset(mp.plan_preprocessing(root, out, image_type="fluorescence"))
    assert mp.preprocess_dataset(mp.plan_preprocessing(root, other, image_type="fluorescence"))
    plan = mp.plan_preprocessing(root, out)
    elsewhere = resolve_run_request(mp.plan_preprocessing(root, other))
    manifest = (out / "run_manifest.json").read_bytes()
    with pytest.raises(ValueError, match="another plan"):
        mp.preprocess_dataset(plan, settings=elsewhere)  # before: run with the other's values
    assert (out / "run_manifest.json").read_bytes() == manifest


def test_a_request_of_a_later_plan_is_not_run_with_a_stale_plan(described, tmp_path):
    root, out = described
    assert mp.preprocess_dataset(mp.plan_preprocessing(root, out, image_type="fluorescence"))
    stale = mp.plan_preprocessing(root, out)
    settings = tmp_path / "robust.toml"
    settings.write_text('settings_version = 1\n\n[common]\nhistogram_range = "robust"\n')
    assert mp.preprocess_dataset(mp.plan_preprocessing(root, out), settings=settings).written
    newer = resolve_run_request(mp.plan_preprocessing(root, out))  # bound to the newer run
    with pytest.raises(ValueError, match="another plan"):
        mp.preprocess_dataset(stale, settings=newer)  # before: the stale plan's inputs ran


def test_a_mode_bound_to_another_earlier_run_does_not_replace_the_plans(described, tmp_path):
    root, out = described
    assert mp.preprocess_dataset(mp.plan_preprocessing(root, out, image_type="fluorescence"))
    plan = mp.plan_preprocessing(root, out)  # bound to the first run
    settings = tmp_path / "robust.toml"
    settings.write_text('settings_version = 1\n\n[common]\nhistogram_range = "robust"\n')
    assert mp.preprocess_dataset(mp.plan_preprocessing(root, out), settings=settings).written
    now = file_sha256(out / "run_manifest.json")
    manifest = (out / "run_manifest.json").read_bytes()
    mode = RunMode("restart", recorded_manifest=now)  # the newer run's generation
    with pytest.raises(ValueError, match="another earlier run"):
        mp.preprocess_dataset(plan, run_options={"mode": mode})  # before: written over it
    assert (out / "run_manifest.json").read_bytes() == manifest
    # The plan's own binding, or none, is still accepted (and refused under the lock).
    same = RunMode("restart", recorded_manifest=plan.recorded_sha256)
    refused = mp.preprocess_dataset(plan, run_options={"mode": same})
    assert [i.code for i in refused.issues] == ["earlier_run_changed"]
