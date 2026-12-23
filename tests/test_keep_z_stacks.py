"""The choice to keep the 3-D stacks, end to end (Spec ADR 0010 VZ1, VZ32; Z-stack plan step Z3).

A Z-stack is described without a choice; ``check`` and ``run`` stop until the user keeps the
stacks (or projects them), before any pixel is read; the choice is recorded and taken over.
"""

from __future__ import annotations

import json
from types import SimpleNamespace

import numpy as np
import pytest
import tifffile

import morphobricks_preprocessing as mp
from consumer_tree import manifest_text, write_bundle
from described_tree import main_described, run_described
from morphobricks_preprocessing import (
    AxisMapping,
    RunInputs,
    plan_preprocessing,
    preprocess_dataset,
    read_manifest,
    validate_dataset,
)
from morphobricks_preprocessing.cli import main
from morphobricks_preprocessing.consumer_request import ConsumerRequest
from morphobricks_preprocessing.physical_unit import layout_of
from morphobricks_preprocessing.report_page_source import ReportSourceError, _qc_rows
from morphobricks_preprocessing.run import resume
from morphobricks_preprocessing.run.modes import RunMode, run_mode
from morphobricks_preprocessing.run.preflight import preflight
from test_python_api import _strict_answers
from tiff_tree import write_plain
from volume_tree import write_ome

A, B = "ctrl/rep1/a.ome.tif", "drug/rep1/b.ome.tif"
CODE = "z_stacks_not_chosen"
ZYX = AxisMapping("ZYX", "ZYX")


@pytest.fixture
def tree(tmp_path):
    """Two stacks of five and four slices, and the output folder beside them."""
    for path, z in ((A, 5), (B, 4)):
        write_ome(tmp_path / "exp" / path, np.full((z, 16, 16), z, np.uint16), "ZYX")
    return tmp_path / "exp", tmp_path / "out"


def errors(issues):
    return [issue.code for issue in issues if issue.is_error]


def test_without_a_choice_the_run_stops_before_any_pixel_naming_every_stack(tree, monkeypatch):
    root, out = tree
    monkeypatch.setattr(resume, "_read_volume_between", lambda *a, **k: pytest.fail("a read"))
    result = run_described(root, ZYX, output_folder=out)
    assert not result.written and errors(result.issues) == [CODE]
    (issue,) = [i for i in result.issues if i.code == CODE]
    assert issue.paths == (A, B) and f"{A}: 5 slices" in issue.message
    assert "--keep-z-stacks" in issue.action and "--project" in issue.action
    assert (out / "morphobricks.toml").exists()  # described all the same
    assert not (out / "run_manifest.json").exists()


def test_the_command_line_keeps_the_stacks_and_the_next_run_takes_the_choice_over(tree, capsys):
    root, out = tree
    folders = [str(root), "--output", str(out)]
    assert main_described(["check", *folders]) == 1
    capsys.readouterr()
    assert main_described(["check", *folders, "--keep-z-stacks"]) == 0
    printed = capsys.readouterr().out
    assert "--keep-z-stacks" in printed.split("then run preprocessing:")[1]
    assert main_described(["run", *folders]) == 1
    assert not (out / "run_manifest.json").exists()
    assert main_described(["run", *folders, "--keep-z-stacks"]) == 0
    assert read_manifest(out / "run_manifest.json").z_handling == "kept"
    run = RunInputs.open(out)
    assert [(f.relative_path, f.z_count) for f in run.fovs()] == [(A, 5), (B, 4)]
    assert (run.read_plane(B, z=3) == 4).all()
    capsys.readouterr()
    assert main_described(["check", *folders]) == 0  # taken over, by the check too
    assert main_described(["run", *folders]) == 0
    assert main_described(["run", *folders, "--no-keep-z-stacks"]) == 1  # and withdrawn
    assert "What to do with Z-stacks has not been chosen" in capsys.readouterr().out


def test_check_and_the_first_run_print_what_reading_the_stacks_takes(tree, capsys):
    """The notebook's estimate, in the terminal (#824); not when the images are reused."""
    root, out = tree
    folders = [str(root), "--output", str(out)]
    head = "What reading the Z-stacks will take"
    assert main_described(["check", *folders, "--keep-z-stacks"]) == 0
    checked = capsys.readouterr().out
    assert main_described(["run", *folders, "--keep-z-stacks"]) == 0
    first = capsys.readouterr().out
    lines = checked[checked.index(head) :].splitlines()[:2]
    assert lines[1].startswith("  - ") and "\n".join(lines) in first
    cost = checked[checked.index(head) :].split("\n\n")[0]
    assert cost.isascii(), cost
    assert main_described(["run", *folders]) == 0
    assert head not in capsys.readouterr().out
    assert main_described(["run", *folders, "--mode", "full"]) == 0
    assert head in capsys.readouterr().out


def test_the_python_route_takes_the_choice_from_the_plan_or_the_mode(tree):
    root, out = tree
    assert not run_described(root, ZYX, output_folder=out).written  # described, not run
    assert CODE in errors(validate_dataset(root, out).issues)
    assert validate_dataset(root, out, keep_z_stacks=True).ok
    refused = preprocess_dataset(plan_preprocessing(root, out, axes="ZYX"))
    assert not refused.written and errors(refused.issues) == [CODE]
    plan = plan_preprocessing(root, out, axes="ZYX", keep_z_stacks=True)
    assert plan.axis_review.ok
    assert preprocess_dataset(plan, run_options={"mode": "full"}).written
    withdrawn = plan_preprocessing(root, out, axes="ZYX")
    asked = {"mode": RunMode(keep_z_stacks=False)}
    assert errors(preprocess_dataset(withdrawn, run_options=asked).issues) == [CODE]


def test_a_choice_that_is_not_yes_or_no_is_refused():
    with pytest.raises(ValueError, match="keep_z_stacks must be True, False or None"):
        run_mode(RunMode(keep_z_stacks="yes"))


def test_keeping_changes_nothing_for_plane_images(tmp_path):
    root = tmp_path / "exp"
    for path in (A, B):
        write_ome(root / path, np.ones((1, 16, 16), np.uint16), "ZYX")
    runs = []
    for name, keep in (("one", None), ("two", True)):
        out = tmp_path / name
        given = {"mode": RunMode(keep_z_stacks=keep), "missing_as_singleton": True}
        assert run_described(root, ZYX, output_folder=out, **given).written
        manifest = read_manifest(out / "run_manifest.json")
        runs.append((manifest.z_handling, manifest.histogram_table_sha256))
    assert runs[0] == runs[1] and runs[0][0] is None and runs[0][1]


def _mode(app, support, **more):
    """A run that keeps the stacks, for a consumer with that ``volume_support``."""
    text = manifest_text(volume_support=f'"{support}"', **more)
    asked = ConsumerRequest("toolx", False, (("toolx", write_bundle(app, text)),))
    return RunMode(consumer=asked, keep_z_stacks=True)


def test_keeping_does_not_get_past_an_app_that_takes_no_volumes(tree, monkeypatch):
    root, out = tree
    with monkeypatch.context() as closed:
        closed.setattr(resume, "_read_volume_between", lambda *a, **k: pytest.fail("a read"))
        app = root.parent / "none"
        refused = run_described(root, ZYX, output_folder=out, mode=_mode(app, "none"))
    assert not refused.written
    assert errors(refused.issues) == ["R_CONSUMER_DIMENSIONS_NOT_ALLOWED"]
    (issue,) = [i for i in refused.issues if i.is_error]
    assert issue.paths == (A, B) and "Tool X" in issue.message
    taken = _mode(root.parent / "volumes", "volumes")
    assert run_described(root, ZYX, output_folder=out, mode=taken).written


MIXED = "W_MIXED_PLANES_AND_VOLUMES"


def test_a_stack_and_a_plane_image_of_one_folder_run_with_a_warning(tree, capsys):
    """Never refused (VC11, VZ8, VZ34), and said at the check, at the run and in its record."""
    root, out = tree
    write_ome(root / "drug/rep1/c.ome.tif", np.ones((1, 16, 16), np.uint16), "ZYX")
    folders = [str(root), "--output", str(out), "--keep-z-stacks", "--missing-as-singleton"]
    for command in ("check", "run"):
        assert main_described([command, *folders]) == 0, capsys.readouterr().out
        said = " ".join(capsys.readouterr().out.split())
        assert "The run holds both 2 volumes (Z-stacks) and 1 plane image." in said
        assert "Both kinds are in the same condition drug" in said and "MorphoFeature" in said
        assert "Split it into two experiments, or project the stacks" in said
        assert "Every plane is still analysed" not in said
    assert "Wrote 1 plane to" in said
    recorded = json.loads((out / "run_manifest.json").read_text(encoding="utf-8"))["checks"]
    assert MIXED in {check["code"] for check in recorded}
    assert [f.z_count for f in RunInputs.open(out).fovs()] == [5, 4, 1]


def test_a_plain_stack_confirmed_as_depth_joins_a_unit_of_plane_images(tmp_path):
    """The confirmed roles decide, not the header's letters (VC11, VZ34)."""
    root, out = tmp_path / "exp", tmp_path / "out"
    write_ome(root / A, np.ones((16, 16), np.uint16), "YX")
    write_ome(root / "ctrl/rep1/b.ome.tif", np.ones((3, 16, 16), np.uint16), "ZYX")
    layouts = [
        layout_of(meta, roles).axes
        for meta, roles in zip(preflight(root, out).metadata.files, ("YX", "ZYX"), strict=True)
    ]
    assert layouts == ["YX", "YX"]
    meta = preflight(root, out).metadata.files[1]
    assert layout_of(meta, ("C", "Y", "X")).axes == "CYX"  # other roles still count


def test_a_run_of_stacks_only_says_that_no_statistics_were_computed(tree, capsys):
    root, out = tree
    assert main_described(["run", str(root), "--output", str(out), "--keep-z-stacks"]) == 0
    said = capsys.readouterr().out
    assert "No histograms or QC metrics were computed: every image is a volume" in said
    assert "plane_histograms.parquet" not in said and "0 planes" not in said
    assert "Every plane is still analysed" not in said and "different_plane_counts" not in said
    assert not (out / "plane_histograms.parquet").exists()


def test_checking_masks_afterwards_keeps_the_full_report_page(tree):
    root, out = tree
    masks = root.parent / "masks"
    for path, z in ((A, 5), (B, 4)):
        labels = np.zeros((z, 16, 16), np.uint16)
        labels[:, 2:8, 2:8] = 1
        write_ome(masks / "Nuclei" / path, labels, "ZYX")
    given = {"masks_folder": masks, "mask_axes": {"Nuclei": "ZYX"}}
    mode = RunMode(keep_z_stacks=True)
    result = run_described(root, ZYX, output_folder=out, mode=mode, **given)
    assert result.written, errors(result.issues)
    page = out / "report.html"
    before = page.read_text(encoding="utf-8")
    assert main_described(["masks", "--output", str(out)]) == 0
    after = page.read_text(encoding="utf-8")
    assert "The full report is not available" not in after
    assert after != before and len(after) > 0.8 * len(before)


def test_a_missing_qc_table_of_a_plane_run_is_still_an_error():
    state = {"state": "computed", "reason": None}
    manifest = SimpleNamespace(image_qc=None, statistics_artifacts=state)
    with pytest.raises(ReportSourceError, match="records no image QC table"):
        _qc_rows(None, manifest, [])


def test_the_mode_of_the_run_may_not_contradict_the_plan(tree):
    """A plan that keeps the stacks, run with a mode that does not: the mode, given last, wins."""
    root, out = tree
    run_described(root, ZYX, output_folder=out)  # described
    plan = plan_preprocessing(root, out, axes="ZYX", keep_z_stacks=True)
    result = preprocess_dataset(plan, run_options={"mode": RunMode(keep_z_stacks=False)})
    assert not result.written and errors(result.issues) == [CODE]


def test_convert_without_a_projection_keeps_stacks_as_named_axis_copies(tmp_path):
    """Spec ADR 0010 VZ35."""
    root, copies = tmp_path / "exp", tmp_path / "copies"
    pixels = np.arange(5 * 16 * 16, dtype=np.uint16).reshape(5, 16, 16)
    write_plain(root / "ctrl/rep1/a.tif", pixels)
    given = [str(root), "--to", str(copies), "--axes"]
    assert main(["convert", *given, "ZYX"]) == 0
    (copy,) = copies.rglob("a*.tif")
    with tifffile.TiffFile(copy) as tif:
        assert tif.series[0].axes == "ZYX"
        assert (tif.asarray() == pixels).all()


def test_a_strict_description_of_stacks_asks_for_no_choice(tmp_path):
    root, out = tmp_path / "exp", tmp_path / "out"
    names = {"Channel": {"Name": ["DAPI", "Actin"]}}
    for j in (1, 2):
        path = root / "ctrl" / "repeat_1" / f"i{j}.ome.tif"
        path.parent.mkdir(parents=True, exist_ok=True)
        data = np.full((3, 2, 16, 16), j, np.uint8)
        tifffile.imwrite(
            path, data, ome=True, photometric="minisblack", metadata={"axes": "ZCYX", **names}
        )
    scan = mp.scan_dataset(root, out)
    answers = _strict_answers(scan, {"ctrl": ("DNA", "ACTIN")})
    app = _mode(tmp_path / "app", "volumes").consumer
    asked = {"consumer": app.consumer, "consumer_manifests": list(app.manifests)}
    axes = AxisMapping("ZCYX", ("Z", "C", "Y", "X"))
    for more in ({}, asked):
        found = mp.describe_dataset(scan, answers, axes=axes, **more)
        assert found.ready, (found.blockers, found.issues)
