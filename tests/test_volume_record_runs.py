"""Spec ADR 0010 on real runs of plane images: the version 7 record, and what refuses it.

Every run writes the acquisition sizes of every image, plane images included, its version 7
pixel sizes, and the derived ``checks``, ``statistics_artifacts`` and ``z_handling``;
``RunInputs`` takes the sizes from the manifest, never from histogram rows, and refuses a record
that was changed. A Z-stack is refused by the run exactly as before.
"""

from __future__ import annotations

from dataclasses import replace

import pytest

from described_tree import run_described
from morphobricks_preprocessing import (
    AxisMapping,
    RunInputs,
    RunInputsError,
    fov_identity,
    preflight,
    run_inputs,
)
from morphobricks_preprocessing.manifest import ManifestFormatError, read_manifest
from morphobricks_preprocessing.run import outputs
from morphobricks_preprocessing.run_inputs_checks import check_row_planes, recorded_extent
from older_manifests import as_version_6
from volume_tree import (
    CALIBRATED,
    entry,
    manifest_data,
    size,
    stack,
    write_manifest_data,
    write_ome,
)

A, B = "ctrl/rep1/a.ome.tif", "drug/rep1/b.ome.tif"
TYX = AxisMapping("TYX", "TYX")
WARNING = "W_AXIS_UNCALIBRATED"


@pytest.fixture
def plane_run(tmp_path):
    """A calibrated time-lapse of three frames, and one of two without a size."""
    root, out = tmp_path / "exp", tmp_path / "out"
    write_ome(root / A, stack(t=3), "TYX", **CALIBRATED)
    write_ome(root / B, stack(t=2, start=7), "TYX")
    result = run_described(root, TYX, output_folder=out)
    assert result.written, [i.message for i in result.issues if i.is_error]
    return out


def edited(out, edit):
    data = manifest_data(out)
    edit(data)
    write_manifest_data(out, data)


def refused(out, edit, match):
    edited(out, edit)
    with pytest.raises(RunInputsError, match=match):
        RunInputs.open(out)


def test_p67_every_plane_image_records_its_sizes(plane_run):
    data = manifest_data(plane_run)
    found = entry(data, A)
    assert found["shape"] == [3, 6, 8]
    assert (found["z_count"], found["t_count"], found["c_count"]) == (1, 3, 1)
    assert (found["plane_count"], found["statistics_rows"]) == (3, 3)
    assert (found["image_kind"], found["plane_statistics"]) == ("plane", "computed")
    # The z-step its header holds is of an axis it does not have: unknown, and no warning.
    nothing = {"value": None, "unit": None, "source": "unknown", "reason": None}
    assert size(found, "Z") == {"role": "Z", **nothing}
    assert data["statistics_artifacts"] == {"state": "computed"} and data["z_handling"] is None


def test_p60e_the_run_records_one_warning_for_the_images_without_a_size(plane_run):
    (warning,) = manifest_data(plane_run)["checks"]
    assert (warning["code"], warning["counts"]) == (WARNING, {"x": 1, "y": 1})
    assert [i["path"] for i in warning["images"]] == [B]
    sizes = RunInputs.open(plane_run).pixel_sizes(B)
    assert [(sizes[r].source, sizes[r].reason) for r in "XYZ"] == [
        ("unknown", WARNING),
        ("unknown", WARNING),
        ("unknown", None),
    ]
    assert RunInputs.open(plane_run).pixel_sizes(A)["X"].reason is None


@pytest.mark.parametrize(
    "edit",
    [
        lambda d: d.pop("checks"),
        lambda d: d.update(checks={}),
        lambda d: d["checks"].append({"code": WARNING, "axis": "x"}),
        lambda d: d["checks"][0].update(extra=1),
        lambda d: d["checks"][0].update(code="W_OTHER"),
        lambda d: d["checks"][0]["images"][0].pop("source"),
        lambda d: d.pop("statistics_artifacts"),
        lambda d: d.update(statistics_artifacts={"state": "not_computed"}),
        lambda d: d.pop("z_handling"),
        lambda d: d.update(z_handling="kept"),
        lambda d: d.pop("image_qc"),
        lambda d: d.update(image_qc=None),
        lambda d: d.update(histogram_table_sha256=None, histogram_table_content_sha256=None),
        lambda d: size(d["files"][0], "Z").update(reason=WARNING),
        lambda d: size(d["files"][0], "X").pop("reason"),
        lambda d: d["files"][0].pop("shape"),
        lambda d: d["files"][0].update(z_count=2),
    ],
)
def test_p68_p88_a_manifest_breaking_a_version_7_rule_is_refused(plane_run, edit):
    edited(plane_run, edit)
    with pytest.raises(ManifestFormatError):
        read_manifest(plane_run / "run_manifest.json")
    with pytest.raises(ManifestFormatError, match="Run preprocessing again"):
        RunInputs.open(plane_run)


@pytest.mark.parametrize(
    "edit",
    [
        lambda d: d.update(checks=[]),
        lambda d: d["checks"].append(d["checks"][0]),
        lambda d: d["checks"][0]["counts"].update(x=2),
        lambda d: d["checks"][0]["images"].pop(),
        lambda d: d["checks"][0].update(axis="x"),
        lambda d: d["checks"][0]["places"].append({"level": "run", "key": []}),
        # Equal in Python, another value in the file.
        lambda d: d["checks"][0]["counts"].update(x=1.0),
        lambda d: d["checks"][0]["images"][0].update(z_count=True),
        lambda d: d["checks"][0]["images"][0].update(z_count=1.0),
    ],
)
def test_p91_checks_that_the_images_do_not_give_are_refused(plane_run, edit):
    edited(plane_run, edit)
    with pytest.raises(ManifestFormatError, match="checks are not the ones its images give"):
        RunInputs.open(plane_run)


def test_vc3_a_run_record_that_contradicts_its_images_is_never_written(plane_run):
    manifest = read_manifest(plane_run / "run_manifest.json")
    assert manifest.to_dict()["z_handling"] is None
    with pytest.raises(ValueError, match="z_handling is 'kept'"):
        replace(manifest, z_handling="kept").to_dict()


def test_vc5_the_unit_of_a_folder_is_looked_up_once(plane_run, monkeypatch):
    inputs = RunInputs.open(plane_run)
    asked = []
    real = fov_identity.fov_identity
    monkeypatch.setattr(
        fov_identity, "fov_identity", lambda d, labels: asked.append(labels) or real(d, labels)
    )
    found = fov_identity.checked_images(inputs.description(), inputs.files * 50)
    assert len(found) == 100 and len(asked) == 2
    assert found[:2] == fov_identity.checked_images(inputs.description(), inputs.files)


def test_vc2_run_inputs_never_takes_a_size_from_the_rows(plane_run):
    found = {f.key[0]: f for f in RunInputs.open(plane_run).fovs()}
    assert [(f.z_count, f.t_count, f.c_count) for f in found.values()] == [(1, 3, 1), (1, 2, 1)]
    manifest = read_manifest(plane_run / "run_manifest.json")
    without_rows = run_inputs._fov(manifest.file(A), [], manifest)
    assert (without_rows.t_count, without_rows.plane_ids) == (3, ())


def five_frames(data):
    found = entry(data, B)
    found.update(shape=[5, 6, 8], t_count=5, plane_count=5, statistics_rows=5)


def test_p89_an_image_without_a_row_for_each_time_point_is_refused(plane_run):
    refused(plane_run, five_frames, "exactly one per time point")


ROWS = [(A, 0, 0), (A, 1, 0), (A, 2, 0), (B, 0, 0), (B, 1, 0)]


@pytest.mark.parametrize(
    ("rows", "match"),
    [
        ([*ROWS, (A, 1, 0)], "rows of ctrl.* exactly one per time point"),  # a duplicate
        ([*ROWS[:4], (B, 2, 0)], "rows of drug.* exactly one per time point"),  # no t = 1
        ([*ROWS[:4], (B, 1, 1)], "rows of drug.* exactly one per time point"),  # another slice
        ([*ROWS, ("drug/rep1/c.ome.tif", 0, 0)], "rows of drug/rep1/c.* is not an image"),
        (ROWS[:3], "rows of drug.* exactly one per time point"),  # no row at all
    ],
)
def test_p89_any_row_but_one_per_time_point_is_refused(plane_run, rows, match):
    manifest = read_manifest(plane_run / "run_manifest.json")
    check_row_planes(reversed(ROWS), manifest)
    with pytest.raises(RunInputsError, match=match):
        check_row_planes(rows, manifest)


def test_p89_the_report_reader_refuses_the_same_rows(plane_run):
    from morphobricks_preprocessing.report_page_table import scan_table

    edited(plane_run, five_frames)
    manifest = read_manifest(plane_run / "run_manifest.json")
    with pytest.raises(RunInputsError, match="exactly one per time point"):
        scan_table(plane_run / "plane_histograms.parquet", manifest, None)


def test_p89_a_run_never_publishes_rows_its_entries_do_not_expect(tmp_path, monkeypatch):
    root, out = tmp_path / "exp", tmp_path / "out"
    write_ome(root / A, stack(t=3), "TYX", **CALIBRATED)
    real = outputs._counted
    monkeypatch.setattr(outputs, "_counted", lambda entries, records: real(entries, records[1:]))
    with pytest.raises(ValueError, match="2 histogram rows; its shape and roles give 3"):
        run_described(root, TYX, output_folder=out)
    assert not (out / "run_manifest.json").exists()


def test_a_version_6_run_is_opened_with_the_sizes_its_version_gives(plane_run):
    # Version 6 stays readable (Spec #125); it refused Z-stacks, so every image is one slice.
    edited(plane_run, as_version_6)
    inputs = RunInputs.open(plane_run)
    found = {f.key[0]: (f.z_count, f.t_count, f.c_count) for f in inputs.fovs()}
    assert found == {"ctrl": (1, 3, 1), "drug": (1, 2, 1)}
    assert inputs.manifest.files[0].shape is None and inputs.manifest.checks is None
    sizes = inputs.pixel_sizes(B)  # as written: nothing is added to it
    assert (sizes["X"].source, sizes["X"].reason) == (None, None)


@pytest.mark.parametrize("key", ["checks", "statistics_artifacts", "z_handling"])
def test_a_version_6_manifest_never_holds_a_version_7_key(plane_run, key):
    value = manifest_data(plane_run)[key]
    edited(plane_run, lambda d: as_version_6(d).update({key: value}))
    with pytest.raises(ManifestFormatError, match=f"version 6 but holds {key}"):
        read_manifest(plane_run / "run_manifest.json")


def test_a_version_6_run_counts_its_channels_by_their_ids(plane_run):
    edited(plane_run, as_version_6)
    edited(plane_run, lambda d: entry(d, B).update(channel_names=[]))  # none in the header
    assert [f.c_count for f in RunInputs.open(plane_run).fovs()] == [1, 1]
    two = replace(read_manifest(plane_run / "run_manifest.json").files[1], channel_ids=("a", "b"))
    assert two.channel_names == () and recorded_extent(two)["c_count"] == 2


def test_a_masks_line_keeps_a_null_source_for_an_unknown_size(tmp_path):
    # VC4: only the run manifest writes "unknown"; a tissue mask's line is as before.
    from morphobricks_preprocessing.he_tissue_run_facts import pixel_size_record

    root, out = tmp_path / "exp", tmp_path / "out"
    write_ome(root / A, stack(), "YX", PhysicalSizeX=0.5, PhysicalSizeXUnit="µm")
    assert run_described(root, AxisMapping("YX", "YX"), output_folder=out).written
    run = RunInputs.open(out)
    assert run.pixel_sizes(A)["Y"].source == "unknown"
    assert pixel_size_record(run, A) == {
        "X": {"value": 0.5, "unit": "micrometer", "source": "header"},
        "Y": {"value": None, "unit": None, "source": None},
    }


def test_a_z_stack_is_still_refused_by_the_run(tmp_path):
    root, out = tmp_path / "exp", tmp_path / "out"
    write_ome(root / A, stack(z=5), "ZYX", **CALIBRATED)
    assert "z_stack_not_supported" in {i.code for i in preflight(root).issues if i.is_error}
    result = run_described(root, AxisMapping("ZYX", "ZYX"), output_folder=out)
    assert not result.written and not (out / "run_manifest.json").exists()


def test_a_recorded_volume_is_refused_before_anything_is_served(plane_run):
    # A run of a later version, or an edited one: consistent, but not handed to a brick yet.
    def volumes(data):
        for found in data["files"]:
            count = found["shape"][0]
            found.update(roles=["Z", "Y", "X"], axes="ZYX", z_count=count, t_count=1)
            found.update(image_kind="volume", plane_statistics="not_computed_volume")
            found.update(statistics_rows=0)
            size(found, "Z").update(reason=WARNING)
        data.update(statistics_artifacts={"state": "not_computed", "reason": "all_volumes"})
        data.update(histogram_table_sha256=None, histogram_table_content_sha256=None)
        data.update(image_qc=None, z_handling="kept")

    edited(plane_run, volumes)
    assert read_manifest(plane_run / "run_manifest.json").files[0].image_kind == "volume"
    with pytest.raises(RunInputsError, match="records Z-stacks"):
        RunInputs.open(plane_run)
    # Without tables ``image_qc`` is null, so only this rule tells a key left out from that.
    edited(plane_run, lambda data: data.pop("image_qc"))
    with pytest.raises(ManifestFormatError, match="incomplete: it has no 'image_qc'"):
        read_manifest(plane_run / "run_manifest.json")
