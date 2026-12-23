"""The page of the mask step takes what the run's page read, with the bytes of a page read anew."""

import json
import os
import shutil

import pytest

from morphobricks_preprocessing import report_page_pictures as pictures
from morphobricks_preprocessing.axes import AxisMapping
from morphobricks_preprocessing.report_page_kept import KEPT_FILENAME
from morphobricks_preprocessing.run.mask_step import describe_masks, prepare_mask_step
from morphobricks_preprocessing.run.modes import RunMode
from morphobricks_preprocessing.run.pipeline import run_experiment
from test_report_page_masks import PATHS, run  # noqa: F401 (the fixture: one described run)


@pytest.fixture
def made(run, tmp_path):  # noqa: F811
    """A copy of the run and its files, with the times that prove them unchanged."""
    for name in ("exp", "masks", "out"):
        shutil.copytree(run[0] / name, tmp_path / name, copy_function=shutil.copy2)
    preprocess(tmp_path)
    return tmp_path


@pytest.fixture
def reads(monkeypatch):
    """The images the page read."""
    found, reading = [], pictures._Reader.read
    monkeypatch.setattr(
        pictures._Reader,
        "read",
        lambda r, s, *a, **k: found.append(s.path) or reading(r, s, *a, **k),
    )
    return found


def preprocess(folder):
    result = run_experiment(
        folder / "exp",
        AxisMapping("CYX", "CYX"),
        output_folder=folder / "out",
        masks_folder=folder / "masks",
        mode=RunMode("restart", workers=1),
    )
    assert result.written, result.issues


def page(folder, kept=True, checking=None):
    """Return the mask step's page, with or without what an earlier page kept."""
    if not kept:
        (folder / "out" / KEPT_FILENAME).unlink()
    describe_masks(prepare_mask_step(folder / "exp", folder / "out"), checking=checking)
    return (folder / "out" / "report.html").read_bytes()


def rewrite(path, change):
    """Change a file, and set its time back: only its content tells."""
    stat, data = path.stat(), bytearray(path.read_bytes())
    change(data)
    path.write_bytes(data)
    os.utime(path, ns=(stat.st_mtime_ns, stat.st_mtime_ns))


def test_the_second_page_reads_no_image_and_has_the_same_bytes(made, reads):
    told, again = [], []
    first = page(made, checking=lambda *call: told.append(call))
    assert reads == []
    assert page(made) == first and reads == []
    assert page(made, False, lambda *call: again.append(call)) == first
    assert set(reads) == set(PATHS) and told == again  # the same progress is told


def test_a_run_again_reads_no_image_for_its_page_either(made, reads):
    preprocess(made)
    assert reads == []


@pytest.mark.parametrize("folder", ["exp", "masks/Nuclei"])
def test_nothing_kept_of_a_changed_file_is_shown(made, reads, folder):
    whole = page(made)
    os.utime(made / folder / PATHS[1], ns=(1, 1))
    changed = page(made)
    assert changed != whole and reads  # the images its pictures are now of
    assert page(made, kept=False) == changed


def test_a_file_changed_with_its_time_set_back_is_read_again(made, reads):
    last = len((made / "masks" / "Nuclei" / PATHS[1]).read_bytes()) // 2

    def change(data):
        data[last] ^= 1

    rewrite(made / "exp" / PATHS[0], change)
    changed = page(made)
    assert PATHS[0] in reads and page(made, kept=False) == changed


@pytest.mark.parametrize("damage", ["cut", "edited", "another version", "page gone"])
def test_what_cannot_be_trusted_is_read_again(made, reads, damage):
    whole = page(made)
    path = made / "out" / KEPT_FILENAME
    text = path.read_text(encoding="utf-8")
    if damage == "cut":
        path.write_text(text[: len(text) // 2], encoding="utf-8")
    elif damage == "another version":
        path.write_text(json.dumps({"kept": {}}), encoding="utf-8")
    elif damage == "edited":
        data = json.loads(text)
        next(iter(data["kept"]["follows"].values()))[0][1] = 0.5
        path.write_text(json.dumps(data), encoding="utf-8")
    else:
        (made / "out" / "report.html").unlink()
    assert page(made) == whole
    assert reads


def test_a_file_that_cannot_be_written_leaves_the_page_whole(made, reads):
    whole = page(made)
    (made / "out" / KEPT_FILENAME).unlink()
    (made / "out" / KEPT_FILENAME).mkdir()
    assert page(made) == whole and reads
