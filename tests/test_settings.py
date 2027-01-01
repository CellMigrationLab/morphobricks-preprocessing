"""The brick's settings (MorphoBricks-Spec ADR 0011): one source, load, modify, save, run.

``defaults.toml`` is the one source of the defaults; the classes the run and the Cellpose
segmentation use, the command line's defaults and the notebook's widgets are copies held equal
here.
"""

from __future__ import annotations

import inspect
import json
import tomllib
from dataclasses import MISSING, fields
from importlib import resources
from types import SimpleNamespace

import pytest
from morphobricks_normalization.checks import IntensityCheckSettings
from morphobricks_normalization.ranges import HistogramSettings

from morphobricks_preprocessing import _brick_settings, settings
from morphobricks_preprocessing.cli import build_parser
from morphobricks_preprocessing.cli_run_options import SETTING_OPTIONS
from morphobricks_preprocessing.planes import DEFAULT_MEMORY_LIMIT
from morphobricks_preprocessing.report_limits import ReportLimits
from morphobricks_preprocessing.run import RunMode, run_experiment
from morphobricks_preprocessing.run.modes import settings_workers
from morphobricks_preprocessing.run_request import resolve_run_request
from morphobricks_preprocessing.segmentation_cellpose_model import DEFAULT_MODEL
from morphobricks_preprocessing.segmentation_cellpose_settings import Settings
from morphobricks_preprocessing.segmentation_record import DEVICES, SegmentationError

PUBLIC = {
    "default_settings",
    "load_settings",
    "update_settings",
    "save_settings",
    "request_parameters",
}


def declared():
    """Return the package's declared settings, read from the shipped file."""
    with resources.as_file(resources.files(settings.__package__) / settings.DEFAULTS_FILE) as p:
        return _brick_settings.read_defaults(p)


def field_defaults(cls):
    """Return ``{field: default}`` of a dataclass (``MISSING`` when it has none)."""
    return {f.name: f.default for f in fields(cls)}


def entry_value(entry):
    """Return the default a declared entry stands for: None when it is off by default."""
    if not entry.has_default:
        return None
    return tuple(entry.default) if isinstance(entry.default, list) else entry.default


# One source ----------------------------------------------------------------------------------


def test_the_five_names_exist_with_no_brick_name_and_the_shipped_file_is_valid():
    for name in PUBLIC:
        assert callable(getattr(settings, name))
        assert "preprocessing" not in name
    found = declared()
    assert set(found) == {"common", "cellpose", "live"}
    text = (resources.files(settings.__package__) / settings.DEFAULTS_FILE).read_text("utf-8")
    assert tomllib.loads(text)["settings_version"] == 1


def test_cellpose_section_equals_the_settings_dataclass_and_the_model_and_device():
    cellpose = declared()["cellpose"]
    expected = {name: default for name, default in field_defaults(Settings).items()}
    assert set(expected) | set(settings.CELLPOSE_CHOICES) == set(cellpose)
    for name, default in expected.items():
        assert default is not MISSING
        assert entry_value(cellpose[name]) == default, name
        assert cellpose[name].has_default == (default is not None), name
    assert cellpose["model"].default == DEFAULT_MODEL
    assert cellpose["device"].default in DEVICES
    assert settings.cellpose_settings(settings.load_settings()) == Settings()


def test_common_section_equals_the_run_and_its_settings_classes():
    common = declared()["common"]
    run_defaults = inspect.signature(run_experiment).parameters
    assert entry_value(common["memory_limit"]) == run_defaults["memory_limit"].default
    assert entry_value(common["memory_limit"]) == DEFAULT_MEMORY_LIMIT
    assert entry_value(common["bin_count"]) == run_defaults["bin_count"].default is None
    assert entry_value(common["mode"]) == run_defaults["mode"].default == RunMode().name
    mode = RunMode()
    assert entry_value(common["verify_content"]) == mode.verify_content
    # "auto" without max_ram is the default of every route (owner decision of 7 December 2026):
    # RunMode's unset workers, Auto under half the available memory (run.workers.default_workers)
    assert settings_workers(entry_value(common["workers"]), entry_value(common["max_ram"])) == (
        mode.workers,
        mode.max_ram,
    )
    for cls in (HistogramSettings, IntensityCheckSettings, ReportLimits):
        for name, default in field_defaults(cls).items():
            assert entry_value(common[name]) == default, name
    covered = {"memory_limit", "bin_count", "mode", "verify_content", "workers", "max_ram"}
    covered |= {"image_bank"}  # the run's own choice, off by default
    assert entry_value(common["image_bank"]) is mode.image_bank is False
    covered |= {
        f.name
        for cls in (HistogramSettings, IntensityCheckSettings, ReportLimits)
        for f in fields(cls)
    }
    assert covered == set(common)


def test_the_command_line_defaults_are_the_declared_ones():
    # Every settings option left out is None: the run request takes the declared default (or the
    # earlier run's value), as for Python and the notebook (owner decision of 7 December 2026).
    args = build_parser().parse_args(["run", "folder"])
    assert all(getattr(args, dest) is None for dest, _ in SETTING_OPTIONS)
    assert args.settings is None
    common = settings.default_settings()["common"]
    request = resolve_run_request(
        SimpleNamespace(recorded=None, recorded_sha256=None, preflight=None)
    )
    mode = request.mode
    assert mode.name == common["mode"] and request.memory_limit == common["memory_limit"]
    assert (mode.workers, mode.max_ram) == settings_workers(common["workers"], None)
    assert mode.verify_content is None and request.bin_count is None


def test_the_notebook_widgets_start_at_the_declared_values():
    pytest.importorskip("ipywidgets")
    from morphobricks_preprocessing.notebook_cellpose_fields import model_fields
    from morphobricks_preprocessing.notebook_options import (
        HISTOGRAM_DEFAULTS,
        INTENSITY_DEFAULTS,
        RUN_DEFAULTS,
    )

    form = model_fields()
    cellpose = settings.default_settings("cellpose")["cellpose"]
    for prefix in ("", "nuclei_"):
        for name in ("model", "flow_threshold", "cellprob_threshold", "batch_size"):
            assert form[f"{prefix}{name}"].value == cellpose[name], name
        assert form[f"{prefix}diameter"].value == ""  # unset: the native scale
    assert form["device"].value == cellpose["device"]
    assert dict(RUN_DEFAULTS) == settings.default_settings()["common"]
    assert HISTOGRAM_DEFAULTS == HistogramSettings()
    assert INTENSITY_DEFAULTS == IntensityCheckSettings()


# Load, modify, save, run -----------------------------------------------------------------------


@pytest.mark.parametrize("suffix", [".toml", ".json"])
def test_load_modify_save_load_gives_the_same_parameters(tmp_path, suffix):
    loaded = settings.load_settings()
    changed = settings.update_settings(
        loaded,
        {
            "common": {"workers": "auto", "max_ram": 2**33, "histogram_range": "robust"},
            "cellpose": {"diameter": 25.0, "flow_threshold": 0.6, "device": "cpu"},
        },
    )
    assert loaded == settings.load_settings()  # the input is left as it was
    path = settings.save_settings(changed, tmp_path / f"preprocessing{suffix}")
    again = settings.load_settings(path)
    assert again == changed
    for section in (None, "cellpose"):
        assert settings.request_parameters(again, section) == settings.request_parameters(
            changed, section
        )
    arguments = settings.run_arguments(again)
    assert arguments["mode"] == RunMode(
        "restart", None, workers="auto", max_ram=2**33, report_limits=ReportLimits()
    )
    assert arguments["histogram_settings"].histogram_range == "robust"
    assert set(arguments) <= set(inspect.signature(run_experiment).parameters)
    assert settings.cellpose_settings(again) == Settings(diameter=25.0, flow_threshold=0.6)


def test_a_partial_file_keeps_every_other_default(tmp_path):
    path = tmp_path / "mine.toml"
    path.write_text("settings_version = 1\n\n[cellpose]\nbatch_size = 4\n", encoding="utf-8")
    loaded = settings.load_settings(path)
    assert loaded["cellpose"]["batch_size"] == 4
    assert loaded["common"] == settings.default_settings()["common"]
    assert settings.load_settings({"cellpose": {"batch_size": 4}}) == loaded


def test_saving_writes_every_default_and_leaves_unset_settings_out(tmp_path):
    path = settings.save_settings({"cellpose": {"batch_size": 2}}, tmp_path / "s.toml")
    written = tomllib.loads(path.read_text(encoding="utf-8"))
    assert written["common"] == settings.default_settings()["common"]
    assert written["cellpose"]["batch_size"] == 2
    assert "diameter" not in written["cellpose"] and "bin_count" not in written["common"]
    path = settings.save_settings({"common": {"verify_content": False}}, tmp_path / "s.json")
    assert json.loads(path.read_text(encoding="utf-8"))["common"]["verify_content"] is False


def test_default_settings_of_one_section_holds_common_too():
    assert set(settings.default_settings("cellpose")) == {"settings_version", "common", "cellpose"}
    assert settings.request_parameters(settings.default_settings(), "cellpose")["batch_size"] == 8


# Refusals ------------------------------------------------------------------------------------


@pytest.mark.parametrize(
    ("changes", "error", "words"),
    [
        ({"segmentation": {"x": 1}}, _brick_settings.SettingsError, "unknown section"),
        ({"cellpose": {"flow": 0.4}}, _brick_settings.SettingsError, "is not a setting"),
        ({"cellpose": {"flow_threshold": -1}}, SegmentationError, "flow threshold"),
        ({"cellpose": {"normalize": False}}, SegmentationError, "normalis"),
        ({"cellpose": {"diameter": 0}}, SegmentationError, "diameter"),
        ({"cellpose": {"batch_size": 0}}, SegmentationError, "batch size"),
        ({"cellpose": {"model": "cyto3"}}, SegmentationError, "model must be one of"),
        ({"cellpose": {"device": "tpu"}}, SegmentationError, "device must be one of"),
        ({"common": {"mode": "partial"}}, ValueError, "mode must be one of"),
        ({"common": {"workers": 0}}, ValueError, "workers must be"),
        ({"common": {"workers": 2, "max_ram": 2**30}}, ValueError, "auto"),
        ({"common": {"max_ram": -1}}, ValueError, "max_ram"),
        ({"common": {"memory_limit": 0}}, ValueError, "memory_limit"),
        ({"common": {"bin_count": True}}, ValueError, "bin_count"),
        ({"common": {"histogram_range": "wide"}}, ValueError, "Histogram range"),
        ({"common": {"robust_quantiles": [50, 10]}}, ValueError, "robust_quantiles"),
        ({"common": {"saturation_limit": 1.5}}, ValueError, "saturation_limit"),
        ({"common": {"verify_content": "yes"}}, ValueError, "verify_content"),
    ],
)
def test_a_value_the_brick_refuses_is_refused_by_load_update_and_save(
    tmp_path, changes, error, words
):
    with pytest.raises(error, match=words):
        settings.update_settings(settings.load_settings(), changes)
    with pytest.raises(error, match=words):
        settings.load_settings(changes)
    with pytest.raises(error, match=words):
        settings.save_settings(changes, tmp_path / "refused.toml")
    assert not (tmp_path / "refused.toml").exists()


def test_another_settings_version_is_refused():
    with pytest.raises(_brick_settings.SettingsError, match="settings_version"):
        settings.load_settings({"settings_version": 2})
