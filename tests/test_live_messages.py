"""What a session says at once about each image, on the package's example images.

The five first DMSO images of the example stand for the first run; copies of one of them, as they
are or with a fault added, are then registered one after another. The whole run of the same images
must say the same of each, and so must a session opened again after a stop.
"""

from __future__ import annotations

import json
import shutil
from dataclasses import replace
from pathlib import Path

import numpy as np
import pytest
import tifffile

import morphobricks_preprocessing as mp
from described_tree import run_described
from he_tissue_tree import UNIT, rgb_run, write_rgb
from morphobricks_preprocessing import live_images, settings
from morphobricks_preprocessing import workflow as wf
from morphobricks_preprocessing.cli import main
from morphobricks_preprocessing.field_files import FieldRefused
from morphobricks_preprocessing.field_session import FieldSession
from morphobricks_preprocessing.live_checks import LiveChecks, LiveLimits, SeenImage
from morphobricks_preprocessing.live_limits import NOT_FOR_STACKS, LeftOut, LiveQualityLimits
from morphobricks_preprocessing.report_page_source import recorded_page_inputs
from test_added_folders import DAY, save
from test_added_folders import given as given

FOLDER = "DMSO/repeat_01"
MASKS = {"Cells": "folder", "Nuclei": "folder"}
CODES = {
    "saturated": "saturated_image",
    "blank": "no_intensity_spread",
    "bright": "image_unlike_others",
    "swapped": "possible_channel_swap",
    "few": "few_whole_outlines",
    "no_nuclei": "outlines_without_partner",
}
"""The message each fault must give."""
AT_THE_END = {"image_unlike_others", "saturated_image", "saturated_signal"}
AT_THE_END |= {"no_intensity_spread"}


def _faulty(fault, pixels):
    """Return the pixels (CYX) with a fault; channel 1 (AGP) unless it needs others."""
    if fault == "saturated":
        pixels[1][pixels[1] > np.percentile(pixels[1], 97)] = np.iinfo(pixels.dtype).max
    if fault == "blank":
        pixels[2] = 100
    if fault == "bright":
        pixels[1] *= 12
    if fault == "dim":
        pixels[1] //= 12
    return pixels[[1, 0, 2]] if fault == "swapped" else pixels


def _add(work, image, fault=""):
    """Save a copy of the example's first image, and of its masks, with a fault."""
    first = f"{FOLDER}/A1/image.tif"
    for folder in ("experiment", "masks/Cells", "masks/Nuclei"):
        (work / folder / image).parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(work / folder / first, work / folder / image)
    with tifffile.TiffFile(work / "experiment" / first) as file:
        text, pixels = file.pages[0].description.encode(), file.asarray()
    if fault in ("saturated", "blank", "bright", "dim", "swapped"):
        pixels, path = _faulty(fault, pixels), work / "experiment" / image
        tifffile.imwrite(path, pixels, photometric="minisblack", description=text, metadata=None)
    if fault == "few":
        for mask in MASKS:
            _keep(work / "masks" / mask / image, lambda labels: labels <= 6)
    if fault == "no_nuclei":
        _keep(work / "masks/Nuclei" / image, lambda labels: labels % 2 == 1)


def _keep(path, wanted):
    labels = tifffile.imread(path)
    tifffile.imwrite(path, np.where(wanted(labels), labels, 0).astype(labels.dtype))


def _run(work):
    """Run the experiment and count its masks."""
    folders = work / "experiment", work / "run"
    made = mp.preprocess_dataset(mp.plan_preprocessing(*folders, masks_folder=work / "masks"))
    assert made.written, made.issues
    assert wf.validate_masks(output_folder=work / "run").ok


@pytest.fixture(scope="module")
def example(tmp_path_factory):
    """Five DMSO images of the example, as five wells of one repeat, described and run."""
    source, work = tmp_path_factory.mktemp("source"), tmp_path_factory.mktemp("work")
    mp.write_example(source)
    images = sorted((source / "my_experiment/DMSO").rglob("*.tif"))[:5]
    for number, path in enumerate(images, 1):
        relative = path.relative_to(source / "my_experiment")
        for old, new in (
            (path, work / "experiment"),
            *((source / "my_masks" / mask / relative, work / "masks" / mask) for mask in MASKS),
        ):
            (new / FOLDER / f"A{number}").mkdir(parents=True, exist_ok=True)
            shutil.copyfile(old, new / FOLDER / f"A{number}" / "image.tif")
    statements = mp.FastStatements(
        channels=["DNA", "AGP", "Mito"],
        image_type="channels",
        accept_ids=True,
        comparable=True,
        confirmed_on="2026-12-27",
    )
    scan = mp.scan_dataset(work / "experiment", work / "run")
    made = mp.register_dataset(scan, statements)
    assert made.published, made.issues
    kinds = dict.fromkeys(MASKS, "instances")
    wf.register_masks(work / "run", kinds, masks_folder=work / "masks")
    _run(work)
    return work


@pytest.fixture
def work(example):
    """The example's run at its own place (it records its paths), without what a test adds."""
    yield example
    for folder in ("experiment", "masks/Cells", "masks/Nuclei"):
        for path in (example / folder / FOLDER / "A1").glob("new_*"):
            path.unlink()
    shutil.rmtree(example / "fields", ignore_errors=True)


def _name(fault):
    return f"{FOLDER}/A1/new_{fault}.tif"


def _open(work, **options):
    return FieldSession(work / "run", MASKS, fields_folder=work / "fields", **options)


def _register(session, work, fault, folder=""):
    image = _name(fault)
    return session.register(image, work / "fields" / (folder or fault), settle_seconds=0)


def _codes(messages):
    return {message.code for message in messages}


def _whole_run(work):
    """Return the codes that the report page lists for each image of the whole run."""
    _run(work)
    masks = ((), (None, ""))
    inputs = recorded_page_inputs(work / "run", work / "experiment", masks)
    found = {entry.relative_path: set() for entry in inputs.manifest.files}
    for issue in inputs.findings.intensity.issues:
        for path in set(issue.items) & set(found):
            if issue.code in AT_THE_END:
                found[path].add(issue.code)
    return found


def test_a_fault_is_said_at_once_and_again_after_a_stop(work, tmp_path):
    """Each fault gives its message, an unchanged image none; the whole run says the same."""
    session = _open(work)
    assert session.at_start == () and session.messages() == {}
    kept = tmp_path / "run"
    shutil.copytree(work / "run", kept, copy_function=shutil.copy2)
    said = {}
    for number, fault in enumerate(["same", *CODES, "again"]):
        _add(work, _name(fault), fault)
        if number == 4:  # a stop in between: the next session goes on with what is on disk
            session = _open(work)
        made = _register(session, work, fault)
        said[fault] = made.messages
        assert made.left_out == ()
        record = json.loads((work / "fields" / fault / "live_messages.json").read_text("utf-8"))
        assert [m["text"] for m in record["messages"]] == [m.text for m in made.messages]
    assert said["same"] == said["again"] == ()
    for fault, code in CODES.items():
        assert code in _codes(said[fault]), fault
        assert all(m.warning and m.text.isascii() and m.about for m in said[fault])
    assert "times as far from the other" in said["bright"][0].text and len(said["bright"]) == 1
    assert _codes(said["blank"]) == {CODES["blank"]} and said["blank"][0].about == ("Mito",)
    assert said["no_nuclei"][0].about == ("Cells", "Nuclei") and len(said["no_nuclei"]) == 1
    assert _codes(said["few"]) == {CODES["few"]}

    every = session.messages()
    assert _open(work).messages() == every and len(every) == len(said)
    whole = _whole_run(work)
    for image, messages in every.items():
        found = _codes(messages) & AT_THE_END
        wanted = whole[image]
        if "no_intensity_spread" in wanted:  # a blank channel is not also called unlike
            wanted -= {"image_unlike_others"}
        if "saturated_image" in wanted:  # said once
            wanted -= {"saturated_signal"}
        assert found == wanted, image
    shutil.rmtree(work / "run")
    shutil.copytree(kept, work / "run", copy_function=shutil.copy2)


def test_an_image_removed_or_saved_again_is_no_longer_compared_with(work):
    session = _open(work)
    for fault in ("bright", "same"):
        _add(work, _name(fault), fault)
        _register(session, work, fault)
    assert set(_open(work).messages()) == {_name("bright"), _name("same")}
    (work / "experiment" / _name("bright")).unlink()
    assert set(session.messages()) == set(_open(work).messages()) == {_name("same")}
    _add(work, _name("same"), "dim")
    assert session.messages() == _open(work).messages() == {}
    _register(session, work, "same", "same_again")
    assert set(_open(work).messages()) == {_name("same")}


def test_images_are_left_out_only_with_limits_of_your_own(work):
    """The value and the limit are recorded, nothing is removed, a restart decides the same."""
    _add(work, _name("saturated"), "saturated")
    _add(work, _name("same"))
    mine = settings.load_settings({"live": {"max_saturated_fraction": 0.02}})
    session = _open(work, leave_out=settings.live_limits(mine))
    made = _register(session, work, "saturated")
    (left,) = made.left_out
    assert (left.channel, left.setting, left.limit) == ("AGP", "max_saturated_fraction", 0.02)
    assert left.value == pytest.approx(0.03, abs=0.002)
    assert made.messages[0].code == "left_out" and "your limit is 0.02" in made.messages[0].text
    assert "saturated_image" in _codes(made.messages)
    record = json.loads((made.record.parent / "live_messages.json").read_text("utf-8"))
    assert [LeftOut(**entry) for entry in record["left_out"]] == [left]
    assert (work / "experiment" / _name("saturated")).is_file() and made.run.written
    assert _register(session, work, "same").left_out == ()
    assert _open(work).messages() == session.messages()  # also without the limits
    (made.record.parent / "live_messages.json").unlink()  # a stop just before it was written
    again = _open(work, leave_out=LiveQualityLimits(max_saturated_fraction=0.02))
    assert again.messages() == session.messages()


def test_limits_are_for_the_channels_named(work):
    _add(work, _name("saturated"), "saturated")
    other = LiveQualityLimits(("DNA",), max_saturated_fraction=0.02)
    assert _register(_open(work, leave_out=other), work, "saturated").left_out == ()
    with pytest.raises(FieldRefused, match="no channel of the experiment") as refused:
        _open(work, leave_out=replace(other, channels=("GFP",)))
    assert refused.value.code == "live_channel_unknown"


def test_channels_without_a_limit_are_said_at_the_start(work):
    """A warning, not a refusal: the session goes on and leaves out nothing."""
    _add(work, _name("saturated"), "saturated")
    only = settings.live_limits(settings.load_settings({"live": {"channels": ["AGP"]}}))
    session = _open(work, leave_out=only)
    (said,) = session.at_start
    assert (said.code, said.about, said.warning) == ("no_limit_set", ("AGP",), True)
    assert "no image will be left out" in said.text
    assert _register(session, work, "saturated").left_out == ()
    assert _open(work, leave_out=replace(only, max_saturated_fraction=0.02)).at_start == ()


def test_the_start_says_that_limits_are_not_for_z_stacks(tmp_path):
    """Only with a limit and with stacks; in the words of the settings page."""
    root, out, fields = tmp_path / "experiment", tmp_path / "out", tmp_path / "fields"
    (root / FOLDER).mkdir(parents=True)
    pixels = np.random.default_rng(0).integers(1, 900, (3, 2, 32, 32)).astype(np.uint16)
    metadata = {"axes": "ZCYX"}
    tifffile.imwrite(root / FOLDER / "a.ome.tif", pixels, ome=True, metadata=metadata)
    run_described(root, mp.prefill_mapping("ZCYX"), output_folder=out)  # nothing chosen yet
    plan = mp.plan_preprocessing(root, out, axes="ZCYX", keep_z_stacks=True)
    assert mp.preprocess_dataset(plan).written
    mine = LiveQualityLimits(max_saturated_fraction=0.01)
    session = FieldSession(out, fields_folder=fields, leave_out=mine)
    (note,) = [m for m in session.at_start if m.code == "limits_not_for_z_stacks"]
    assert not note.warning and note.text.startswith(NOT_FOR_STACKS)
    page = Path(__file__).resolve().parents[1] / "docs/advanced/settings.md"
    assert f"{NOT_FOR_STACKS}." in page.read_text("utf-8")
    plain = FieldSession(out, fields_folder=fields)
    assert "limits_not_for_z_stacks" not in _codes(plain.at_start)


def test_the_folders_of_a_session_with_messages(work, tmp_path):
    with pytest.raises(ValueError, match="fields_folder"):
        FieldSession(work / "run", leave_out=LiveQualityLimits(min_correlation_1=0.1))
    _add(work, _name("same"))
    with pytest.raises(ValueError, match="inside"):
        _open(work).register(_name("same"), tmp_path / "elsewhere", settle_seconds=0)
    silent = FieldSession(work / "run", MASKS)
    made = silent.register(_name("same"), tmp_path / "silent", settle_seconds=0)
    assert (made.messages, made.left_out, silent.at_start) == ((), (), ())
    assert silent.messages() == {} and not (tmp_path / "silent/live_messages.json").exists()


def test_the_start_says_what_cannot_be_compared(work, monkeypatch):
    monkeypatch.setattr(live_images, "recorded_sums", lambda *_: None)
    assert _codes(_open(work).at_start) == {"first_masks_not_counted"}
    monkeypatch.setattr(live_images, "recompute_reason", lambda _: "another version")
    assert _codes(_open(work).at_start) == {"first_images_not_compared"}


def test_measures_of_an_earlier_version_are_said_and_not_read(work, monkeypatch):
    _add(work, _name("plain"))
    _register(_open(work), work, "plain")
    monkeypatch.setattr(live_images, "same_metrics", lambda _: False)
    with pytest.raises(FieldRefused, match="another version of preprocessing"):
        _open(work)
    shutil.rmtree(work / "fields")
    (said,) = _open(work).at_start
    assert "Preprocess the first images again" in said.text


def test_a_new_condition_has_nothing_to_compare_with(given, tmp_path):
    """The first image of a planned folder; the start says that no pixel size is known."""
    root, out, command = given
    planned = ["--planned", "nan1/day2/A09", "--id", "nan1=drug"]
    assert main([*command, DAY, *planned]) == 0
    assert main(["run", str(root), "--output", str(out)]) == 0
    session = FieldSession(out, fields_folder=tmp_path / "fields")
    assert _codes(session.at_start) <= {"W_AXIS_UNCALIBRATED"}
    for number in (1, 2):
        save(root, "nan1/day2/A09", number)
        image = f"nan1/day2/A09/f{number}.ome.tif"
        made = session.register(image, tmp_path / "fields" / str(number), settle_seconds=0)
        notes = [m for m in made.messages if not m.warning]
        assert [m.code for m in notes] == ["not_compared_yet"]
        start = "This is the first image of nan1 / day2: there is nothing to compare it with yet."
        assert notes[0].text.startswith(start if number == 1 else "Only 2 images of nan1 / day2")


@pytest.mark.parametrize("dtype", [np.uint8, np.uint16])
def test_the_glass_of_a_colour_image_is_not_saturated(tmp_path, dtype):
    """White glass is at the highest value of every image, and is not what is compared."""
    top = np.iinfo(dtype).max

    def section(shade, seed):
        pixels = np.full((60, 60, 3), top, dtype)
        noise = np.random.default_rng(seed).integers(0, top // 50, (30, 60, 3))
        pixels[:30] = (np.array([0.6, 0.4, 0.6]) * top * shade + noise).astype(dtype)
        return pixels

    images = {f"a{n}.tif": section(1 + n / 50, n) for n in range(5)}
    run = rgb_run(tmp_path, images, masks=False)
    session = FieldSession(run.output_folder, fields_folder=tmp_path / "fields")
    said = {}
    for name, shade in (("same", 1.05), ("dark", 0.3)):
        write_rgb(tmp_path / "experiment" / UNIT / f"{name}.tif", section(shade, 9))
        image = f"{UNIT}/{name}.tif"
        said[name] = session.register(image, tmp_path / "fields" / name, settle_seconds=0).messages
    assert said["same"] == ()
    assert _codes(said["dark"]) == {"image_unlike_others"}


def test_a_z_stack_is_compared_by_its_masks_only():
    """No intensity is checked for a stack, so none is promised."""
    (note,) = LiveChecks({"a": SeenImage("ctrl", "r1")}, LiveLimits()).about("a")
    assert note.code == "not_compared_yet" and "brightness" not in note.text
    assert LiveQualityLimits(max_saturated_fraction=0).beyond(None, []) == ()


@pytest.mark.parametrize(
    ("wrong", "why"),
    [
        ({"max_saturated_fraction": 1.5}, "at least 0 and at most 1"),
        ({"min_laplacian_variance": -1}, "at least 0"),
        ({"min_correlation_1": "low"}, "must be a number"),
        ({"min_otsu_separation": True}, "must be a number"),
        ({"channels": "DNA"}, "list of channel IDs"),
        ({"max_blur": 1}, "not a setting"),
    ],
)
def test_a_wrong_limit_is_refused(wrong, why):
    with pytest.raises(ValueError, match=why):
        settings.load_settings({"live": wrong})


def test_without_limits_nothing_is_set_or_written(tmp_path):
    assert settings.live_limits(settings.load_settings()) is None
    path = settings.save_settings(settings.default_settings(), tmp_path / "s.toml")
    assert "[live]" not in path.read_text("utf-8")
    only = settings.load_settings({"live": {"channels": ["DNA"]}})
    assert not settings.live_limits(only) and settings.live_limits(only).channels == ("DNA",)
    path = settings.save_settings({"live": {"min_correlation_1": 0.2}}, tmp_path / "t.toml")
    assert settings.live_limits(settings.load_settings(path)).limits == {"min_correlation_1": 0.2}
