"""The choice to keep the 3-D stacks, end to end (Spec ADR 0010 VZ1, VZ32; Z-stack plan step Z3).

A Z-stack is described without a choice; ``check`` and ``run`` stop until the user keeps the
stacks (or projects them), before any pixel is read; the choice is recorded and taken over.
"""

from __future__ import annotations

import json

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
from morphobricks_preprocessing.consumer_request import ConsumerRequest
from morphobricks_preprocessing.run import resume
from morphobricks_preprocessing.run.modes import RunMode, run_mode
from test_python_api import _strict_answers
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


def test_stacks_and_plane_images_together_are_kept_with_a_warning(tree):
    root, out = tree
    write_ome(root / "drug/rep2/c.ome.tif", np.ones((1, 16, 16), np.uint16), "ZYX")
    given = {"mode": RunMode(keep_z_stacks=True), "missing_as_singleton": True}
    result = run_described(root, ZYX, output_folder=out, **given)
    assert result.written, errors(result.issues)
    recorded = json.loads((out / "run_manifest.json").read_text(encoding="utf-8"))["checks"]
    assert "W_MIXED_PLANES_AND_VOLUMES" in {check["code"] for check in recorded}
    assert [f.z_count for f in RunInputs.open(out).fovs()] == [5, 4, 1]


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
