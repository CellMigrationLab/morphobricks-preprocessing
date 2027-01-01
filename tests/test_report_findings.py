"""The findings to solve first, as data: ``report_findings.json`` and ``RunInputs.report_findings``.

What these tests hold: the page's list is the record's; a run and the mask step write both; every
card that asks to be solved says what it is about; a record that is missing, unreadable or of
another run is said so and never read as "nothing was found".
"""

from __future__ import annotations

import ast
import json
import re
import shutil
import warnings
from html import unescape
from pathlib import Path
from types import SimpleNamespace

import numpy as np
import pytest
import tifffile

import morphobricks_preprocessing as mp
from described_tree import run_described
from morphobricks_preprocessing import AxisMapping
from morphobricks_preprocessing import report_findings as record
from morphobricks_preprocessing.cli import main
from morphobricks_preprocessing.manifest_volume import VOLUME
from morphobricks_preprocessing.report_findings import (
    FINDINGS_FILENAME,
    ReportFinding,
    ReportFindings,
)
from morphobricks_preprocessing.report_page_illumination import _about
from morphobricks_preprocessing.report_page_model import About, Action, PageInputs
from morphobricks_preprocessing.run import mask_step, report_step
from morphobricks_preprocessing.run.generation import PUBLISH_FOLDER
from morphobricks_preprocessing.run.modes import RunMode
from morphobricks_preprocessing.run_inputs_error import RunInputsError
from morphobricks_preprocessing.testing import make_clean_run
from volume_tree import CALIBRATED, write_ome

SOURCE = Path(mp.__file__).parent
CONTRACT = Path(__file__).parents[1] / "docs/advanced/contract.md"


@pytest.fixture(scope="module")
def made(tmp_path_factory):
    """A run in which one image of ``ctrl`` is saved twice, with a mask the step checked."""
    run = make_clean_run(
        tmp_path_factory.mktemp("findings"), axes="CYX", shape=(2, 64, 64), mask_types=("Cells",)
    )
    folder = run.experiment / "ctrl/rep1"
    shutil.copyfile(folder / "a.ome.tif", folder / "b.ome.tif")
    plan = mp.plan_preprocessing(run.experiment, run.output, masks_folder=run.masks)
    assert mp.preprocess_dataset(plan).written
    return run


@pytest.fixture
def run(made, tmp_path):
    """A copy of the output folder, to change; the images stay where they are."""
    output = tmp_path / made.output.name
    shutil.copytree(made.output, output)
    return SimpleNamespace(output=output, experiment=made.experiment)


def _listed(output):
    """The warnings that the page says can look like a difference between conditions."""
    page = (output / "report.html").read_text(encoding="utf-8")
    first = page[page.index('id="first"') : page.index('id="read"')]
    rows = re.findall(r"<tr>(.*?)</tr>", first.partition("<tbody>")[2] or first)
    cells = [re.findall(r"<td[^>]*>(.*?)</td>", row) for row in rows]
    return [unescape(c[1]) for c in cells if c and c[-1] == "yes" and not c[1].endswith("(note)")]


def _change(run, change):
    path = run.output / FINDINGS_FILENAME
    data = json.loads(path.read_text(encoding="utf-8"))
    change(data)
    path.write_text(json.dumps(data), encoding="utf-8")


def test_the_page_lists_what_the_record_holds(run):
    found = mp.RunInputs.open(run.output).report_findings().findings
    twice = next(f for f in found if f.code == "same_image_twice")
    assert twice.conditions == ("ctrl",)  # of two: not the whole run
    assert twice.images == ("ctrl/rep1/a.ome.tif", "ctrl/rep1/b.ome.tif")
    assert (twice.masks, twice.channels) == ((), ())
    assert [f.title for f in found] == _listed(run.output)
    written = (run.output / FINDINGS_FILENAME).read_bytes()  # a brick passing it on writes this
    sha256, read = record.parse_findings(written)
    assert record.findings_json(read, sha256).encode() == written


def test_the_mask_step_writes_the_record_again(run):
    (run.output / FINDINGS_FILENAME).write_text("{}", encoding="utf-8")
    step = mask_step.prepare_mask_step(run.experiment, run.output)
    assert mask_step.describe_masks(step).report is not None
    found = mp.RunInputs.open(run.output).report_findings().findings
    assert [f.title for f in found] == _listed(run.output)


def test_a_mask_step_that_does_not_finish_leaves_no_record(run):
    report_step.mark_page_pending(run.output)
    with pytest.raises(RunInputsError, match=r"report_findings\.json is missing"):
        mp.RunInputs.open(run.output).report_findings()


def test_a_page_that_cannot_be_built_leaves_no_record_of_it(made, tmp_path, monkeypatch):
    def broken(*_):
        raise RuntimeError("no page")

    monkeypatch.setattr(report_step, "render_report", broken)
    output = tmp_path / "out"
    output.mkdir()
    shutil.copyfile(made.output / "morphobricks.toml", output / "morphobricks.toml")
    plan = mp.plan_preprocessing(made.experiment, output, masks_folder=made.masks)
    assert mp.preprocess_dataset(plan).written
    assert "could not be written" in (output / "report.html").read_text(encoding="utf-8")
    with pytest.raises(RunInputsError, match="is missing"):
        mp.RunInputs.open(output).report_findings()


def test_a_record_of_another_run_is_refused(run):
    _change(run, lambda data: data.update(manifest_sha256="0" * 64))
    with pytest.raises(RunInputsError, match="belongs to another run than the one opened"):
        mp.RunInputs.open(run.output).report_findings()


def test_the_record_of_an_unfinished_publication_is_read_where_it_is(run):
    inputs = mp.RunInputs.open(run.output)
    expected = inputs.report_findings()
    (run.output / PUBLISH_FOLDER).mkdir()
    shutil.copy(run.output / FINDINGS_FILENAME, run.output / PUBLISH_FOLDER)
    _change(run, lambda data: data.update(manifest_sha256="0" * 64, findings=[]))
    assert inputs.report_findings() == expected


@pytest.mark.parametrize(
    ("change", "why"),
    [
        (lambda d: d.update(findings_version="1"), "it is of version '1'"),
        (lambda d: d.pop("findings_version"), "no findings version"),
        (lambda d: d.pop("findings"), "its keys are not those"),
        (lambda d: d.pop("not_checked"), "its keys are not those"),
        (lambda d: d.pop("others"), "its keys are not those"),
        (lambda d: d.update(not_checked="nothing"), "not of the type"),
        (lambda d: d.update(not_checked=[1]), "not text"),
        (lambda d: d["findings"][0].pop("images"), "exactly the keys"),
        (lambda d: d["findings"][0].update(conditions="ctrl"), "no list"),
        (lambda d: d["findings"][0].update(title=None), "not text"),
    ],
)
def test_a_record_of_another_shape_is_refused(run, change, why):
    _change(run, change)
    with pytest.raises(RunInputsError, match=why):
        mp.RunInputs.open(run.output).report_findings()


def test_the_findings_are_passed_on_with_the_same_bytes(run, tmp_path):
    inputs, target = mp.RunInputs.open(run.output, run.experiment), tmp_path / "staging"
    target.mkdir()
    with warnings.catch_warnings():
        warnings.simplefilter("error")
        assert mp.pass_findings_on(inputs, target, "a brick") is True
        assert mp.pass_findings_on(inputs, str(target), "a brick") is True  # replaced
    written = (target / FINDINGS_FILENAME).read_bytes()
    assert written == (run.output / FINDINGS_FILENAME).read_bytes()
    assert [path.name for path in target.iterdir()] == [FINDINGS_FILENAME]
    assert record.parse_findings(written) == (inputs.manifest_sha256, inputs.report_findings())


@pytest.mark.parametrize("damage", ["missing", "unreadable", "of another run"])
def test_a_run_without_readable_findings_is_no_reason_to_stop(run, tmp_path, damage):
    inputs, path = mp.RunInputs.open(run.output, run.experiment), run.output / FINDINGS_FILENAME
    if damage == "missing":
        path.unlink()
    elif damage == "unreadable":
        path.write_text("{", encoding="utf-8")
    else:
        text = path.read_text(encoding="utf-8")
        path.write_text(text.replace(inputs.manifest_sha256, "0" * 64), encoding="utf-8")
    with pytest.raises(RunInputsError) as why:
        inputs.report_findings()
    target = tmp_path / "staging"
    target.mkdir()
    for _ in range(2):  # said every time, once
        with pytest.warns(UserWarning) as said:
            assert mp.pass_findings_on(inputs, target, "a brick") is False
        assert [str(w.message) for w in said] == [str(why.value)]
        assert said[0].filename == "a brick"
    assert list(target.iterdir()) == []


def test_an_empty_record_is_read_as_empty():
    empty = ReportFindings((), ())
    text = record.findings_json(empty, "a" * 64)
    assert record.parse_findings(text.encode()) == ("a" * 64, empty)


def test_kept_stacks_are_judged_on_their_sums_and_what_cannot_be_is_recorded(tmp_path):
    """One condition is all saturated, the other noise; two small images allow few checks."""
    root, out = tmp_path / "exp", tmp_path / "out"
    square = {**CALIBRATED, "PhysicalSizeY": CALIBRATED["PhysicalSizeX"]}
    rng = np.random.default_rng(0)
    for i in range(2):
        write_ome(
            root / f"a/r1/{i}.ome.tif", rng.integers(0, 200, (4, 32, 32), "u1"), "ZYX", **square
        )
        write_ome(root / f"b/r1/{i}.ome.tif", np.full((4, 32, 32), 255, "u1"), "ZYX", **square)
    mode = RunMode("restart", workers=1, keep_z_stacks=True)
    assert run_described(root, AxisMapping("ZYX", "ZYX"), output_folder=out, mode=mode).written
    found = mp.RunInputs.open(out).report_findings()
    named = {f.code: f.conditions for f in found.findings}
    assert named == {
        "slice_cut_off": ("b",), "no_intensity_spread": ("b",), "stack_cut_at_end": ("a",)
    }  # fmt: skip
    asked = {
        "Is the light even": "under 128 pixels",
        "Is every image in focus": "hide a blur in their sum",
        "Which images are unlike the others?": "too few images",
    }
    for question, why in asked.items():
        (said,) = [text for text in found.not_checked if text.startswith(question)]
        assert why in said
    page = unescape((out / "report.html").read_text(encoding="utf-8"))
    assert "Not checked, or only in part:" in page
    for key in ("light", "focus"):
        section = page[page.index(f'id="{key}"') :]
        assert section[: section.index("</h2>")].endswith("Not checked</span>")


@pytest.mark.parametrize("stated", [None, "a/r1/0.tif"], ids=["no size", "one in pixels"])
def test_few_images_without_a_pixel_size_are_recorded_as_not_checked(tmp_path, stated):
    """Nothing to solve first, but the page says that two things are not known: so does the file."""
    root, out = tmp_path / "exp", tmp_path / "out"
    rng = np.random.default_rng(0)
    for condition in "ab":
        (root / condition / "r1").mkdir(parents=True)
        for i in range(2):
            image = rng.integers(100, 4000, (128, 128), "u2")
            tifffile.imwrite(root / condition / "r1" / f"{i}.tif", image)
    assert run_described(root, AxisMapping("YX", "YX"), output_folder=out).written
    if stated is not None:
        command = ["calibrate", str(root), "--output", str(out), "--pixels", stated, "XY"]
        assert main(command) == main(["run", str(root), "--output", str(out)]) == 0
    found = mp.RunInputs.open(out, root).report_findings()
    assert found.findings == ()
    said = {text.split("?")[0]: text for text in found.not_checked}
    assert "too few images in each biological repeat" in said["Which images are unlike the others"]
    light = said["Is the light even across the image"]
    (size,) = [text for text in found.not_checked if text.startswith("Give the pixel size")]
    title, *_, magnification = size.split(". ")
    assert title == f"Give the pixel size: {4 if stated is None else 3} of 4 images have none"
    assert magnification == "The magnification could still differ between the images."
    assert "fewer than 10 images" in light
    page = unescape((out / "report.html").read_text(encoding="utf-8"))
    assert title in page and magnification in page and light.split("? ")[1] in page


def test_uneven_light_names_the_conditions_of_its_channel_and_size():
    """The check groups by repeat, image size and channel; the repeat is shared by all here."""

    def image(condition, channels, side=64, kind="planes"):
        return SimpleNamespace(
            labels=(condition, "r1", "t"), channel_ids=channels, image_kind=kind,
            shape=(len(channels), side, side), roles="CYX", relative_path=condition,
        )  # fmt: skip

    files = [
        image("a", ("DNA",)),
        image("b", ("DNA", "Actin")),
        image("c", ("DNA", "Actin"), 32),
        image("d", ("Actin",), kind=VOLUME),
    ]
    inputs = SimpleNamespace(manifest=SimpleNamespace(files=files), repeat_names={}, run_report={})

    def conditions(channel, side=64, repeat="r1"):
        entry = {"repeat_group": repeat, "size": [side, side], "channel": channel}
        return _about(inputs, [entry]).conditions

    assert conditions("Actin") == ("b",)
    assert conditions("Actin", 32) == ("c",)
    assert conditions("DNA") == ("a", "b")
    assert conditions("DNA", repeat="r2") == ()


FILES = {"ctrl/r/1.tif": "ctrl", "drug/r/1.tif": "drug", "other/r/1.tif": "other"}
IDS = {"control": "ctrl", "treated": "drug", "other": "other"}


@pytest.mark.parametrize(
    ("about", "expected"),
    [
        ({"images": ("drug/r/1.tif",)}, ("treated",)),  # the ID, not the folder
        ({"paths": ("drug/r/notes.czi", "ctrl")}, ("control", "treated")),
        ({"conditions": ("drug", "drug")}, ("treated",)),
        ({"images": ("drug/r/1.tif",), "conditions": ("ctrl",)}, ("control",)),
        ({"images": tuple(FILES)}, None),  # every condition
        ({"paths": ("drugs/r/1.czi",)}, None),  # in no condition's folder
        ({}, None),
    ],
)
def test_the_conditions_a_finding_concerns(about, expected):
    files = [SimpleNamespace(relative_path=p, labels=(c, "r", "t")) for p, c in FILES.items()]
    conditions = {k: SimpleNamespace(source_folder=folder) for k, folder in IDS.items()}
    described = SimpleNamespace(conditions=conditions)
    inputs = PageInputs(SimpleNamespace(files=files), "", described, None, None)
    cards = [
        Action("One", "", (), About("one", **about)),
    ]
    images = tuple(about.get("images", ()))
    assert record.findings_of(inputs, cards) == (
        ReportFinding("one", "One", expected, images=tuple(sorted(images))),
    )


def _calls(name):
    """Every call of ``name`` in the page's modules, as ``(module, call)``."""
    for path in sorted(SOURCE.glob("report_page*.py")):
        for node in ast.walk(ast.parse(path.read_text(encoding="utf-8"))):
            if isinstance(node, ast.Call) and getattr(node.func, "id", None) == name:
                yield path.name, node


def test_every_code_of_the_page_itself_is_in_the_contract():
    codes = {
        node.value
        for _, call in _calls("About")
        for node in ast.walk(call.args[0])
        if isinstance(node, ast.Constant)
    }
    text = CONTRACT.read_text(encoding="utf-8")
    assert len(codes) > 15
    assert not [code for code in codes if f"`{code}" not in text]
