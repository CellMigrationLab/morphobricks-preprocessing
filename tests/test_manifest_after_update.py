"""A version 7 run stays readable when the installed software changes (Spec ADR 0010 VC15).

The manifest is compared with what the writer would write for it; what the writer takes from
the installed packages instead of the run must not count, or every run made before an update
would be refused, and running again would lose its exclusions, bins and masks.
"""

from __future__ import annotations

import dataclasses
import re

import numpy as np
import pytest
import tifffile
from morphobricks_normalization import intensity_settings, ranges

from described_tree import run_described
from morphobricks_preprocessing import (
    AxisMapping,
    RunInputs,
    RunInputsError,
    image_qc,
    manifest_closed,
    plan_preprocessing,
    run_experiment,
)
from morphobricks_preprocessing import run_inputs_checks as checks
from morphobricks_preprocessing._io import file_sha256
from morphobricks_preprocessing.cli import main
from morphobricks_preprocessing.manifest import ManifestFormatError, RunManifest, write_manifest
from morphobricks_preprocessing.manifest_versions import RERUN
from morphobricks_preprocessing.mask_representation import CHECKED, NOT_CHECKED
from morphobricks_preprocessing.masks.model import FOLDER, OME_ZARR
from morphobricks_preprocessing.narrow_ranges import NarrowRange
from morphobricks_preprocessing.run_folder_errors import RunFolderError
from volume_tree import manifest_data, stack, write_manifest_data, write_ome

A, B, C = "ctrl/rep1/a.ome.tif", "drug/rep1/b.ome.tif", "drug/rep1/c.ome.tif"
CYX = AxisMapping("CYX", "CYX")


@pytest.fixture
def run(tmp_path):
    """Three images, one left out, with masks and 64 bins: what a lost manifest would undo."""
    root, masks, out = tmp_path / "exp", tmp_path / "masks", tmp_path / "out"
    for start, path in enumerate((A, B, C)):
        write_ome(root / path, stack(c=2, start=start), "CYX")
        write_ome(masks / "Nuclei" / path, np.eye(6, 8, dtype=np.uint8), "YX")
    given = {"masks_folder": masks, "exclude": [C], "bin_count": 64}
    result = run_described(root, CYX, output_folder=out, **given)
    assert result.written, [i.message for i in result.issues if i.is_error]
    return root, out


def kept(data):
    """What a person stated for the run: the images, exclusions, bins and masks."""
    images = [entry["relative_path"] for entry in data["files"]]
    settings = data["settings"]
    return images, settings["exclude"], settings["bin_count"], data["masks"]["types"]


def updated(monkeypatch, version):
    """Make the installed morphobricks-normalization another version."""
    for module in (ranges, intensity_settings):
        assert module.__version__ != version
        monkeypatch.setattr(module, "__version__", version)


@pytest.mark.parametrize("version", ["99.0.0", "0.0.1"])
def test_a_run_opens_and_is_run_again_after_an_update(run, monkeypatch, version):
    root, out = run
    before = manifest_data(out)
    updated(monkeypatch, version)
    assert len(RunInputs.open(out).fovs()) == 2
    again = run_described(root, output_folder=out)  # nothing stated again
    assert again.written, [i.message for i in again.issues if i.is_error]
    after = manifest_data(out)
    assert kept(after) == kept(before) == ([A, B], [C], 64, ["Nuclei"])
    assert after["settings"]["histogram"]["library_version"] == version
    assert len(RunInputs.open(out).fovs()) == 2


@pytest.mark.parametrize("value", [None, 11, ""])
@pytest.mark.parametrize("where", ["histogram", "intensity_checks"])
def test_the_version_that_wrote_the_settings_is_text(run, where, value):
    data = manifest_data(run[1])
    (data["settings"] if where == "histogram" else data)[where]["library_version"] = value
    with pytest.raises(ManifestFormatError, match=f"{where}.library_version"):
        RunManifest.from_dict(data)


def test_a_setting_the_installed_normalization_adds_is_not_asked_of_an_older_run(run, monkeypatch):
    data = manifest_data(run[1])
    data["narrow_histogram_ranges"] = [narrow()]
    RunManifest.from_dict(data)
    for owner in (ranges.HistogramSettings, intensity_settings.IntensityCheckSettings, NarrowRange):
        real = owner.to_dict
        monkeypatch.setattr(owner, "to_dict", lambda self, real=real: {**real(self), "added": 1})
    read = RunManifest.from_dict(data)
    assert read.to_dict()["settings"]["histogram"]["added"] == 1  # a writer would need version 8


@pytest.mark.parametrize("entry", ["histogram", "intensity_checks", "narrow_histogram_ranges"])
@pytest.mark.parametrize("change", ["new", "gone"])
def test_a_normalization_that_does_not_fit_stops_the_run_first(run, monkeypatch, entry, change):
    root, out = run
    before = {path: path.read_bytes() for path in out.rglob("*") if path.is_file()}
    manifest = RunInputs.open(out).manifest
    known = manifest_closed.LIBRARY_KEYS
    # The same difference as another package makes: a key it has and version 7 lacks, or not.
    other = known[entry][:-1] if change == "new" else (*known[entry], "other")
    key = known[entry][-1] if change == "new" else "other"
    monkeypatch.setitem(known, entry, other)
    installed = f"morphobricks-normalization {ranges.__version__}"
    text = rf"{installed} does not fit .*\({entry}.{key} is {change}\)"
    with pytest.raises(ManifestFormatError, match=text):
        write_manifest(manifest, out / "another.json")
    monkeypatch.setattr(tifffile, "TiffFile", lambda *a, **k: pytest.fail("an image was opened"))
    for refused in (
        run_experiment(root, CYX, output_folder=out).issues,
        (plan_preprocessing(root, out, axes=CYX).refusal,),
    ):
        (issue,) = refused
        assert issue.code == "normalization_does_not_fit" and issue.is_error
        assert re.search(text, issue.message) and "No image was read" in issue.message
    assert {path: path.read_bytes() for path in out.rglob("*") if path.is_file()} == before


def test_the_run_command_stops_first_too(run, tmp_path, monkeypatch, capsys):
    (root, out), log = run, tmp_path / "run.log"
    before = {path: path.read_bytes() for path in out.rglob("*") if path.is_file()}
    monkeypatch.setitem(manifest_closed.LIBRARY_KEYS, "histogram", ("library_version",))
    monkeypatch.setattr(tifffile, "TiffFile", lambda *a, **k: pytest.fail("an image was opened"))
    given = ["--output", str(out), "--axes", "CYX", "--log", str(log)]
    assert main(["run", str(root), *given]) == 1
    assert not log.exists()  # stopped before the log is opened
    said = " ".join(capsys.readouterr().out.split())
    assert f"morphobricks-normalization {ranges.__version__} does not fit" in said
    assert "No image was read" in said and "Traceback" not in said
    assert {path: path.read_bytes() for path in out.rglob("*") if path.is_file()} == before


def narrow():
    """One entry of ``narrow_histogram_ranges``."""
    check = ranges.RangeCheck(
        histogram_range="minmax",
        central_percentiles=(1.0, 99.0),
        central_bins=3,
        robust_quantiles=(0.001, 0.999),
        robust_limits=(0, 9),
        outside_robust_count=1,
        robust_central_bins=40,
        min_central_bins=16,
    )
    return NarrowRange(A, f"{A}::z=0,t=0", "ch1", check).to_dict()


def test_version_7_has_the_keys_the_installed_normalization_writes():
    # A key that normalization adds cannot be written in version 7: it needs a new version.
    keys = manifest_closed.LIBRARY_KEYS
    assert tuple(ranges.HistogramSettings().to_dict()) == keys["histogram"]
    limits = intensity_settings.IntensityCheckSettings()
    assert tuple(limits.to_dict()) == keys["intensity_checks"]
    fields = [field.name for field in dataclasses.fields(ranges.RangeCheck)]
    assert tuple(narrow()) == keys["narrow_histogram_ranges"]
    assert set(fields) < set(keys["narrow_histogram_ranges"])


def test_the_values_a_mask_entry_can_have_are_the_ones_written():
    assert manifest_closed.MASK_FILE["source"] == {FOLDER, OME_ZARR}
    assert manifest_closed.STATUS == {CHECKED, NOT_CHECKED}


REPLACES = "Update morphobricks-preprocessing first. Do not run this version again"


@pytest.mark.parametrize("version, fix", [("2", REPLACES), ("0", "rebuilt by running")])
def test_a_run_of_another_qc_version_opens_without_its_rows_being_read(
    run, monkeypatch, version, fix
):
    _, out = run
    data = manifest_data(out)
    data["image_qc"].update(qc_version=version, settings={"qc_version": version, "other": True})
    table = out / "image_qc.csv"
    table.write_text("columns,of,another,version\n", encoding="utf-8")
    data["image_qc"]["sha256"] = file_sha256(table)
    write_manifest_data(out, data)
    monkeypatch.setattr(checks, "read_image_qc", lambda path: pytest.fail("rows were read"))
    opened = RunInputs.open(out)
    assert len(opened.fovs()) == 2
    with pytest.raises(
        RunInputsError, match=f"is of QC version {version}; .* reads QC version 1.*{fix}"
    ):
        opened.image_qc()
    table.write_text("changed\n", encoding="utf-8")
    with pytest.raises(RunFolderError, match=f"not the one this run wrote.*{fix}"):
        RunInputs.open(out)


def test_a_later_qc_version_opens_a_run_of_today(run, monkeypatch):
    for module in (image_qc, manifest_closed, checks):
        monkeypatch.setattr(module, "QC_VERSION", "2")
    assert len(RunInputs.open(run[1]).fovs()) == 2


def test_the_advice_of_a_refused_run_is_what_happens(run):
    root, out = run
    data = manifest_data(out)
    write_manifest_data(out, {**data, "later": 1})
    with pytest.raises(ManifestFormatError) as refused:
        RunInputs.open(out)
    assert str(refused.value).endswith(RERUN) and "describ" not in RERUN
    for word in ("axes", "Exclude", "masks folder", "setting", "morphobricks.toml) is kept"):
        assert word in RERUN
    described = (out / "morphobricks.toml").read_bytes()
    assert run_experiment(root, CYX, output_folder=out).written  # only the axes given again
    assert (out / "morphobricks.toml").read_bytes() == described
    lost = manifest_data(out)
    assert lost["settings"]["exclude"] == [] and lost["settings"]["bin_count"] != 64
    assert "masks" not in lost


@pytest.mark.parametrize("version", ["8", "10"])
def test_a_manifest_of_a_later_version_is_never_to_be_replaced(run, version):
    data = manifest_data(run[1])
    with pytest.raises(ManifestFormatError) as refused:
        RunManifest.from_dict({**data, "manifest_version": version})
    message = str(refused.value)
    assert "Update morphobricks-preprocessing first" in message
    assert "would replace the newer run" in message and "Run preprocessing again" not in message
    for other in ("4", "x", "²", 8):  # older, or not a version at all
        with pytest.raises(ManifestFormatError, match="Run preprocessing again"):
            RunManifest.from_dict({**data, "manifest_version": other})


def test_a_refused_image_qc_table_loses_nothing_stated(run):
    root, out = run
    before = manifest_data(out)
    (out / "image_qc.csv").unlink()
    with pytest.raises(RunFolderError, match="running preprocessing again"):
        RunInputs.open(out)
    assert run_described(root, output_folder=out).written
    assert kept(manifest_data(out)) == kept(before)
