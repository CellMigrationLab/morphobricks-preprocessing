"""The report page compares a mask with its channels once, and has the bytes of a page read anew."""

import json
import os
import shutil

import pytest

from morphobricks_preprocessing import content_memo, source_content
from morphobricks_preprocessing import report_page_pictures as pictures
from morphobricks_preprocessing.axes import AxisMapping
from morphobricks_preprocessing.run.mask_records import RECORDS_FOLDER
from morphobricks_preprocessing.run.mask_step import describe_masks, prepare_mask_step
from morphobricks_preprocessing.run.modes import RunMode
from morphobricks_preprocessing.run.pipeline import run_experiment
from test_report_page_masks import PATHS, run  # noqa: F401 (the fixture: one described run)


@pytest.fixture
def made(run, tmp_path):  # noqa: F811
    """The files of the described run, not yet run again here."""
    for name in ("exp", "masks", "out"):
        shutil.copytree(run[0] / name, tmp_path / name, copy_function=shutil.copy2)
    return tmp_path


@pytest.fixture
def compared(monkeypatch):
    """The images read to compare their masks with their channels."""
    found, reading = [], pictures._Reader.read

    def read(reader, shot, least=1, sparse=None):
        if sparse is not None:
            found.append(shot.path)
        return reading(reader, shot, least, sparse)

    monkeypatch.setattr(pictures._Reader, "read", read)
    return found


def preprocess(folder, verify=True):
    result = run_experiment(
        folder / "exp",
        AxisMapping("CYX", "CYX"),
        output_folder=folder / "out",
        masks_folder=folder / "masks",
        mode=RunMode("restart", workers=1, verify_content=verify),
    )
    assert result.written, result.issues


def page(folder, verify=True, anew=False):
    """Return the mask step's page, ``anew`` without any number kept."""
    if anew:
        for path in kept(folder):
            path.unlink()
    describe_masks(prepare_mask_step(folder / "exp", folder / "out", verify_content=verify))
    return (folder / "out" / "report.html").read_bytes()


def kept(folder):
    return sorted((folder / "out" / RECORDS_FOLDER).glob("*.follows.json"))


def rewrite(path):
    """Change one byte of a file's pixels, and set its time back: only its content tells."""
    stat, data = path.stat(), bytearray(path.read_bytes())
    data[len(data) // 2] ^= 1
    path.write_bytes(data)
    os.utime(path, ns=(stat.st_mtime_ns, stat.st_mtime_ns))


def test_the_mask_step_and_a_run_again_compare_nothing_twice(made, compared):
    preprocess(made)
    assert set(compared) == set(PATHS) and len(kept(made)) == len(PATHS)
    compared.clear()
    first = page(made)
    preprocess(made)
    assert page(made)[-2000:] == first[-2000:] and not compared
    again = page(made)
    assert page(made, anew=True) == again and set(compared) == set(PATHS)


@pytest.mark.parametrize("folder", ["exp", "masks/Nuclei"])
def test_a_file_changed_with_its_time_set_back_has_the_page_of_a_fresh_read(made, folder):
    preprocess(made)
    page(made)
    rewrite(made / folder / PATHS[1])
    assert page(made) == page(made, anew=True)


def test_nothing_is_kept_or_used_when_content_is_not_checked(made, compared):
    preprocess(made)
    page(made)
    preprocess(made, verify=False)  # the numbers of the run before stay in the folder
    compared.clear()
    assert page(made, verify=False) == page(made, verify=False, anew=True)
    assert len(compared) == 2 * len(PATHS) and not kept(made)


def test_an_edited_record_is_read_again(made, compared):
    preprocess(made)
    whole = page(made)
    record = json.loads(kept(made)[0].read_text(encoding="utf-8"))
    record["follows"][0][1] = 0.5
    kept(made)[0].write_text(json.dumps(record), encoding="utf-8")
    compared.clear()
    assert page(made) == whole and len(compared) == 1


def test_less_content_is_hashed_also_where_no_hash_is_reused(made, monkeypatch):
    monkeypatch.setattr(content_memo, "REUSE", False)  # as on Windows
    preprocess(made)
    hashed, real = [], source_content.source_content_sha256

    def count(path):
        hashed.append(path)
        return real(path)

    page(made)  # the masks' counts are kept from here on
    monkeypatch.setattr(source_content, "source_content_sha256", count)
    page(made)
    with_kept = len(hashed)
    page(made, anew=True)
    assert with_kept == len(hashed) - with_kept - len(PATHS)  # one less for each image
