"""Spec ADR 0010: Z-stacks are described, run and recorded as volumes (P59-P61, P67-P74, P86-P99).

The description step no longer refuses a Z-stack (``z_stack_not_supported`` is removed, VZ1): it
is described and run without projection. The run records each image's acquisition sizes from its
shape and confirmed roles (VC2), ``image_kind``, ``plane_statistics`` (histograms, normalization
and QC are not computed for a volume, VZ2), the version 7 ``pixel_sizes`` (VC4), the derived
``checks`` (VC5) and ``statistics_artifacts`` (VC1); a run of volumes only writes no table.
"""

from __future__ import annotations

import numpy as np
import pytest

from morphobricks_preprocessing import AxisMapping, preflight, read_manifest, review_axes
from morphobricks_preprocessing.manifest import ManifestFormatError
from morphobricks_preprocessing.run_inputs import RunInputs, RunInputsError
from tiff_tree import write_data, write_plain
from volume_tree import (
    CALIBRATED,
    TZYX,
    entry,
    manifest_data,
    published,
    size,
    stack,
    state,
    volumes,
    write_manifest_data,
    write_ome,
)

NOT_COMPUTED = {"state": "not_computed", "reason": "all_volumes"}


def test_p59_a_calibrated_volume_run_is_published_without_projection(tmp_path):
    root, out = tmp_path / "exp", tmp_path / "out"
    paths = volumes(root, **CALIBRATED)
    assert "z_stack_not_supported" not in {i.code for i in preflight(root).issues}
    published(root, out)
    data = manifest_data(out)
    assert data["manifest_version"] == "7"
    assert data["statistics_artifacts"] == NOT_COMPUTED
    assert data["histogram_table_sha256"] is None and data["histogram_table_content_sha256"] is None
    assert data["image_qc"] is None and data["checks"] == []
    assert not (out / "plane_histograms.parquet").exists() and not (out / "image_qc.csv").exists()
    for path in paths:
        found = entry(data, path)
        assert found["shape"] == [5, 6, 8]
        assert (found["z_count"], found["t_count"], found["c_count"]) == (5, 1, 1)
        assert (
            found["image_kind"] == "volume" and found["plane_statistics"] == "not_computed_volume"
        )
        assert (found["plane_count"], found["statistics_rows"]) == (5, 0)
        assert size(found, "Z") == {
            "role": "Z",
            "value": 0.7,
            "unit": "micrometer",
            "source": "header",
            "reason": None,
        }
    inputs = RunInputs.open(out)
    assert [(f.z_count, f.t_count, f.plane_ids) for f in inputs.fovs()] == [(5, 1, ())] * 2


@pytest.mark.parametrize(
    ("statement", "source", "reason"),
    [
        (None, "unknown", "W_AXIS_UNCALIBRATED"),  # (a) no Z step anywhere
        ("ctrl,Z,,pixels\n", "pixels", "W_AXIS_UNCALIBRATED"),  # (b) stated as pixels
        ("ctrl,Z,0.5,um\n", "stated", None),  # (c) stated in calibration.csv
    ],
    ids=["unknown", "pixels", "stated"],
)
def test_p60_an_unknown_z_step_is_recorded_never_guessed(tmp_path, statement, source, reason):
    root, out = tmp_path / "exp", tmp_path / "out"
    xy = {k: v for k, v in CALIBRATED.items() if "Z" not in k}
    volumes(root, **xy)
    if statement is not None:
        state(out, statement)
    published(root, out)
    data = manifest_data(out)
    z = size(entry(data, "ctrl/rep1/s0.ome.tif"), "Z")
    assert (z["source"], z["reason"]) == (source, reason)
    assert z["value"] == (0.5 if source == "stated" else None)
    z_checks = [c for c in data["checks"] if c["axis"] == "z"]
    if reason is None:
        assert z_checks == []
        return
    (check,) = z_checks
    assert check["code"] == "W_AXIS_UNCALIBRATED" and check["places"] == []
    assert [(i["path"], i["z_count"], i["source"]) for i in check["images"]] == [
        ("ctrl/rep1/s0.ome.tif", 5, source),
        ("ctrl/rep1/s1.ome.tif", 5, source),
    ]
    report = (out / "discovery_report.txt").read_text(encoding="utf-8")
    assert "W_AXIS_UNCALIBRATED" in report and "calibration.csv" in report
    assert RunInputs.open(out).pixel_sizes("ctrl/rep1/s0.ome.tif")["Z"].reason == reason


def test_p60e_no_x_or_y_step_is_the_same_code_on_planes_and_volumes(tmp_path):
    root, out = tmp_path / "exp", tmp_path / "out"
    write_ome(root / "ctrl/rep1/a.ome.tif", stack(z=1)[0], "YX")
    published(root, out, missing_as_singleton=True)
    data = manifest_data(out)
    found = entry(data, "ctrl/rep1/a.ome.tif")
    assert found["image_kind"] == "plane"
    assert [size(found, r)["reason"] for r in "XYZT"] == ["W_AXIS_UNCALIBRATED"] * 2 + [None] * 2
    assert [c["axis"] for c in data["checks"]] == ["x", "y"]  # never z on a plane image (I3)


def _mixed(root, same_unit=False):
    volumes(root, count=1)
    folder = "ctrl/rep1" if same_unit else "drug/rep1"
    write_ome(root / f"{folder}/p0.ome.tif", stack(z=1, start=7)[0], "YX")


@pytest.mark.parametrize("same_unit", [False, True], ids=["by_condition", "in_one_unit"])
def test_p61_a_mixed_run_is_warned_recorded_and_published(tmp_path, same_unit):
    root, out = tmp_path / "exp", tmp_path / "out"
    _mixed(root, same_unit)
    result = published(root, out, missing_as_singleton=True)
    data = manifest_data(out)
    (mixed,) = [c for c in data["checks"] if c["code"] == "W_MIXED_PLANES_AND_VOLUMES"]
    assert mixed["counts"] == {"planes": 1, "volumes": 1} and mixed["axis"] is None
    assert [(i["path"], i["z_count"], i["source"]) for i in mixed["images"]] == sorted(
        [("ctrl/rep1/s0.ome.tif", 5, None), (_plane_path(same_unit), 1, None)],
        key=lambda i: i[0],
    )
    levels = [p["level"] for p in mixed["places"]]
    assert levels == (
        ["condition", "biological_repeat", "imaging_unit", "run"]
        if same_unit
        else ["biological_repeat", "run"]
    )
    assert data["statistics_artifacts"] == {"state": "computed"}
    assert "W_MIXED_PLANES_AND_VOLUMES" in {i.code for i in result.issues if not i.is_error}
    assert "R_UNIT_NOT_HOMOGENEOUS" not in {i.code for i in result.issues}
    rows = read_manifest(out / "run_manifest.json")
    assert {f.relative_path: f.statistics_rows for f in rows.files} == {
        "ctrl/rep1/s0.ome.tif": 0,
        _plane_path(same_unit): 1,
    }
    report = (out / "discovery_report.txt").read_text(encoding="utf-8")
    assert "MorphoFeature refuses this run as it stands" in report


def _plane_path(same_unit):
    return "ctrl/rep1/p0.ome.tif" if same_unit else "drug/rep1/p0.ome.tif"


def test_p67_a_time_lapse_and_a_one_slice_z_are_planes_without_z_reason(tmp_path):
    root, out = tmp_path / "exp", tmp_path / "out"
    write_ome(root / "ctrl/rep1/a.ome.tif", stack(z=1, t=10)[:, 0], "TYX")
    published(root, out, TZYX, missing_as_singleton=True)
    found = entry(manifest_data(out), "ctrl/rep1/a.ome.tif")
    assert (found["z_count"], found["t_count"], found["statistics_rows"]) == (1, 10, 10)
    assert size(found, "Z") == {
        "role": "Z",
        "value": None,
        "unit": None,
        "source": "unknown",
        "reason": None,
    }
    assert len(RunInputs.open(out).histograms()) == 10


def test_p74_an_unnamed_three_channel_volume_reads_its_channels(tmp_path):
    root, out = tmp_path / "exp", tmp_path / "out"
    write_data(root / "ctrl/rep1/a.tif", stack(z=5, c=3), "ZCYX")
    published(root, out, AxisMapping("ZCYX", "ZCYX"))
    (fov,) = RunInputs.open(out).fovs()
    assert (fov.c_count, fov.z_count, fov.t_count) == (3, 5, 1) and len(fov.channel_ids) == 3
    plane = RunInputs.open(out).read_plane(fov, z=4)
    np.testing.assert_array_equal(plane, stack(z=5, c=3)[4])


def test_a_plain_stack_confirmed_with_a_z_role_is_a_volume(tmp_path):
    root, out = tmp_path / "exp", tmp_path / "out"
    write_plain(root / "ctrl/rep1/a.tif", stack(z=3))
    review = review_axes(preflight(root).metadata, AxisMapping("IYX", "ZYX"))
    assert review.ok, review.issues
    published(root, out, AxisMapping("IYX", "ZYX"))
    (fov,) = RunInputs.open(out).fovs()
    assert fov.z_count == 3 and fov.volume


def test_p99_a_rerun_whose_images_became_volumes_removes_the_tables(tmp_path):
    root, out = tmp_path / "exp", tmp_path / "out"
    write_plain(root / "ctrl/rep1/a.tif", stack(z=3))
    published(root, out, AxisMapping("IYX", "TYX"))  # first read as a time-lapse: planes
    assert (out / "plane_histograms.parquet").exists() and (out / "image_qc.csv").exists()
    result = published(root, out, AxisMapping("IYX", "ZYX"))
    assert not (out / "plane_histograms.parquet").exists() and not (out / "image_qc.csv").exists()
    assert manifest_data(out)["statistics_artifacts"] == NOT_COMPUTED
    assert {"plane_histograms.parquet", "image_qc.csv"} <= set(result.replaced)
    RunInputs.open(out)  # no stale table beside the run


def test_p73_a_stale_table_beside_a_run_of_volumes_is_refused(tmp_path):
    root, out = tmp_path / "exp", tmp_path / "out"
    volumes(root)
    published(root, out)
    (out / "plane_histograms.parquet").write_bytes(b"left by another run")
    with pytest.raises(RunInputsError, match="plane_histograms.parquet"):
        RunInputs.open(out)


# P68, P86-P91: the reader refuses a manifest that breaks a version 7 rule ---------------------


@pytest.fixture
def volume_run(tmp_path):
    root, out = tmp_path / "exp", tmp_path / "out"
    volumes(root)
    published(root, out)
    return out


@pytest.fixture
def mixed_run(tmp_path):
    root, out = tmp_path / "exp", tmp_path / "out"
    _mixed(root)
    published(root, out, missing_as_singleton=True)
    return out


def _refused(out, edit, match=None):
    data = manifest_data(out)
    edit(data)
    write_manifest_data(out, data)
    with pytest.raises((ManifestFormatError, RunInputsError), match=match):
        RunInputs.open(out)


@pytest.mark.parametrize(
    "edit",
    [
        lambda d: d.pop("checks"),
        lambda d: d.update(checks={}),
        lambda d: d["checks"].append({"code": "W_AXIS_UNCALIBRATED", "axis": "x"}),
        lambda d: d["checks"][0].update(extra=1),
        lambda d: d.pop("statistics_artifacts"),
        lambda d: d.update(statistics_artifacts={"state": "computed"}),
        lambda d: d["files"][0]["pixel_sizes"][0].pop("reason"),
        lambda d: d["files"][0]["pixel_sizes"][0].update(source=None),
        lambda d: d["files"][0]["pixel_sizes"][2].update(unit="second"),  # P86
        lambda d: d["files"][0]["pixel_sizes"][2].update(reason=None),
        lambda d: d["files"][0].update(z_count=4),  # P88
        lambda d: d["files"][0].update(t_count=0),
        lambda d: d["files"][0].update(z_count=True),
        lambda d: d["files"][0].update(image_kind="plane"),
        lambda d: d["files"][0].update(plane_statistics="computed"),
        lambda d: d["files"][0].update(statistics_rows=1),
        lambda d: d["files"][0].update(shape=[5, 6]),
        lambda d: d.update(histogram_table_sha256="0" * 64),
    ],
)
def test_p68_p86_p88_a_manifest_breaking_a_rule_is_refused(volume_run, edit):
    _refused(volume_run, edit)


def test_p68_a_z_reason_on_a_plane_image_is_refused(mixed_run):
    def edit(data):
        size(entry(data, "drug/rep1/p0.ome.tif"), "Z").update(reason="W_AXIS_UNCALIBRATED")

    _refused(mixed_run, edit, "reason")


@pytest.mark.parametrize(
    "edit",
    [
        lambda d: d.update(checks=[c for c in d["checks"] if c["axis"] is not None]),
        lambda d: d["checks"].append(d["checks"][-1]),
        lambda d: d["checks"][-1]["counts"].update(planes=2),
        lambda d: d["checks"][-1]["places"].pop(0),
    ],
)
def test_p91_checks_that_differ_from_the_entries_are_refused(mixed_run, edit):
    _refused(mixed_run, edit, "checks")


def test_p68_a_version_6_manifest_is_refused_with_the_fix(volume_run):
    _refused(volume_run, lambda d: d.update(manifest_version="6"))


def test_p89_rows_that_do_not_cover_the_plane_images_are_refused(mixed_run, monkeypatch):
    from morphobricks_preprocessing import run_inputs_checks

    real = run_inputs_checks.read_records

    def doubled(table, manifest):
        rows = real(table, manifest)
        return (*rows, rows[0])

    monkeypatch.setattr("morphobricks_preprocessing.run_inputs.read_records", doubled)
    with pytest.raises(RunInputsError, match="one per time point"):
        RunInputs.open(mixed_run)


def test_p87_a_measured_step_of_exactly_one_micrometre_is_kept(tmp_path):
    root, out = tmp_path / "exp", tmp_path / "out"
    one = {**CALIBRATED, "PhysicalSizeZ": 1.0}
    write_ome(root / "ctrl/rep1/a.ome.tif", stack(), "ZYX", **one)
    write_ome(root / "ctrl/rep1/b.ome.tif", stack(), "ZYX")
    published(root, out)
    data = manifest_data(out)
    assert size(entry(data, "ctrl/rep1/a.ome.tif"), "Z")["value"] == 1.0
    other = size(entry(data, "ctrl/rep1/b.ome.tif"), "Z")
    assert (other["value"], other["source"], other["reason"]) == (
        None,
        "unknown",
        "W_AXIS_UNCALIBRATED",
    )


def test_a_czyx_volume_has_its_channels_and_planes(tmp_path):
    root, out = tmp_path / "exp", tmp_path / "out"
    write_ome(root / "ctrl/rep1/a.ome.tif", stack(z=4, c=2), "ZCYX")
    published(root, out, AxisMapping("ZCYX", "ZCYX"))
    found = entry(manifest_data(out), "ctrl/rep1/a.ome.tif")
    assert (found["c_count"], found["z_count"], found["plane_count"]) == (2, 4, 4)
