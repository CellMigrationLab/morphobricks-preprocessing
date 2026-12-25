"""New folders on the command line: planned before their images exist, and added after."""

import json

import numpy as np
import pytest
import tifffile

from morphobricks_preprocessing import read_manifest
from morphobricks_preprocessing.cli import main
from morphobricks_preprocessing.dataset_field import FieldRefused, register_field
from morphobricks_preprocessing.run.description_run import load_description

DAY = "2026-12-21"


def save(root, folder, *numbers):
    """Images with two named channels in an acquisition folder."""
    for number in numbers:
        path = root / folder / f"f{number}.ome.tif"
        path.parent.mkdir(parents=True, exist_ok=True)
        pixels = np.random.default_rng(number).integers(1, 900, (2, 16, 16), dtype=np.uint16)
        metadata = {"axes": "CYX", "Channel": {"Name": ["DNA", "ACTIN"]}}
        tifffile.imwrite(path, pixels, ome=True, photometric="minisblack", metadata=metadata)


@pytest.fixture
def given(tmp_path):
    """One well of the first day, and the command that describes the experiment."""
    root, out = tmp_path / "images", tmp_path / "pre"
    save(root, "control/day1/A01", 1)
    said = ["describe", str(root), "--output", str(out), "--channels", "DNA,ACTIN"]
    said += ["--image-type", "channels", "--accept-ids", "--comparable", "--id", "control=ctrl"]
    return root, out, [*said, "--publish", "--confirmed-on"]


def test_folders_that_joined_are_added_by_the_same_command(given, capsys):
    """A well on the same day, a new day and a new condition; the old day's date stays."""
    root, out, command = given
    assert main([*command, DAY]) == 0
    save(root, "control/day1/A01", 2)  # more images of the first folder too
    save(root, "control/day1/A02", 1)
    assert main([*command, DAY]) == 0  # the day of the first confirmation
    save(root, "drug/day2/A03", 1)
    assert main([*command, "2026-12-22"]) == 0
    found = load_description(out)[0].description
    assert sorted(found.conditions) == ["ctrl", "drug"]
    assert {k: r.confirmed_on for k, r in found.repeats.items()} == {
        "day1": DAY,
        "day2": "2026-12-22",
    }
    assert found.repeats["day1"].members["ctrl"].image_count == 3
    capsys.readouterr()
    assert main(["run", str(root), "--output", str(out)]) == 0
    assert len(read_manifest(out / "run_manifest.json").files) == 4


def test_a_new_folder_with_other_statements_is_not_added(given, capsys):
    root, out, command = given
    assert main([*command, DAY]) == 0
    before = (out / "morphobricks.toml").read_bytes()
    save(root, "drug/day1/A03", 1)
    other = [c.replace("DNA,ACTIN", "ACTIN,DNA") for c in command]
    assert main([*other, DAY]) == 1
    assert "give the same --channels" in capsys.readouterr().out
    other = [c.replace("control=ctrl", "control=untreated") for c in command]
    assert main([*other, DAY]) == 1
    assert "control is published as ctrl" in capsys.readouterr().out
    assert (out / "morphobricks.toml").read_bytes() == before


def test_a_planned_folder_takes_its_first_image_at_once(given, tmp_path, capsys):
    root, out, command = given
    planned = ["--planned", "control/day2/A01", "--planned", "nan1/day2/A09", "--id", "nan1=drug"]
    assert main([*command, DAY, *planned]) == 0
    assert "2 planned folders saved" in capsys.readouterr().out
    assert "nan1" not in (out / "morphobricks.toml").read_text()
    assert main(["run", str(root), "--output", str(out)]) == 0
    for folder in ("control/day2/A01", "nan1/day2/A09", "control/day2/A05"):
        save(root, folder, 1)
    for index, folder in enumerate(("control/day2/A01", "nan1/day2/A09")):
        made = register_field(
            f"{folder}/f1.ome.tif", out, tmp_path / f"field{index}", settle_seconds=0
        )
        alone = load_description(made.output_folder)[0].description
        assert sorted(alone.conditions) == (["ctrl"] if index == 0 else ["drug"])
        assert alone.repeats["day2"].confirmed_on == DAY
        assert json.loads(made.record.read_text())["provisional"] is True
    with pytest.raises(FieldRefused, match="not planned") as refused:
        register_field("control/day2/A05/f1.ome.tif", out, tmp_path / "no", settle_seconds=0)
    assert refused.value.code == "field_not_described"


def test_a_plan_that_does_not_fit_the_folders_is_refused(given, capsys):
    _, out, command = given
    assert main([*command, DAY, "--planned", "control/day2"]) == 1
    assert "write it like the folders there, control/day1/A01" in capsys.readouterr().out
    assert main([*command, DAY, "--planned", "none/day2/A01"]) == 1
    assert "--id none=" in capsys.readouterr().out
    assert not (out / "planned_folders.json").exists()


def test_a_day_is_planned_after_another_day_was_added(given, tmp_path, capsys):
    """The normal case: day 1 described, day 2 added with its own date, then day 3 planned."""
    root, out, command = given
    assert main([*command, DAY]) == 0
    save(root, "control/day2/A01", 1)
    assert main([*command, "2026-12-22"]) == 0
    before = (out / "morphobricks.toml").read_bytes()
    save(root, "control/day1/A01", 5)  # more images of a described folder
    assert main(["run", str(root), "--output", str(out)]) == 0
    for day in (DAY, "2026-12-22", "2026-12-23"):  # any date: it is the plan's
        assert main([*command, day, "--planned", "control/day3/A01"]) == 0
        assert "1 planned folder saved" in capsys.readouterr().out
    assert (out / "morphobricks.toml").read_bytes() == before
    save(root, "control/day3/A01", 1)
    made = register_field("control/day3/A01/f1.ome.tif", out, tmp_path / "one", settle_seconds=0)
    alone = load_description(made.output_folder)[0].description
    assert alone.repeats["day3"].confirmed_on == "2026-12-23"
    assert main([*command, "2026-12-24"]) == 0  # its images are there: added
    found = load_description(out)[0].description.repeats
    assert [found[f"day{n}"].confirmed_on for n in (1, 2, 3)] == [
        DAY,
        "2026-12-22",
        "2026-12-24",
    ]


def test_a_day_is_planned_together_with_the_day_that_is_added(given, tmp_path):
    root, out, command = given
    assert main([*command, DAY]) == 0
    save(root, "control/day2/A01", 1)
    assert main([*command, "2026-12-22", "--planned", "control/day3/A01"]) == 0
    assert main(["run", str(root), "--output", str(out)]) == 0
    save(root, "control/day3/A01", 1)
    register_field("control/day3/A01/f1.ome.tif", out, tmp_path / "one", settle_seconds=0)


def test_a_plan_with_other_statements_is_not_saved(given, capsys):
    root, out, command = given
    assert main([*command, DAY]) == 0
    plan = ["2026-12-22", "--planned", "control/day2/A01"]
    for old, new, why in (
        ("DNA,ACTIN", "ACTIN,DNA", "give the same --channels"),
        ("control=ctrl", "control=untreated", "control is published as ctrl"),
    ):
        capsys.readouterr()
        assert main([*[c.replace(old, new) for c in command], *plan]) == 1
        said = capsys.readouterr().out
        assert "The planned folders were not saved" in said and why in said
    assert not (out / "planned_folders.json").exists()


def test_a_plan_without_publish_or_the_whole_command_says_that_nothing_was_saved(given, capsys):
    root, out, command = given
    plan = ["--planned", "control/day2/A01"]
    for described in (False, True):
        preview = [c for c in command if c != "--publish"]
        for argv in ([*preview, DAY], ["describe", str(root), "--output", str(out), "--publish"]):
            capsys.readouterr()
            assert main([*argv, *plan]) == 1
            assert "The planned folders were not saved" in capsys.readouterr().out
        assert not (out / "planned_folders.json").exists()
        assert described or main([*command, DAY]) == 0
