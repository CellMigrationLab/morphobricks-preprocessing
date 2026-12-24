"""The mask step resumes image by image, with the report of a clean scan (issue #164)."""

import json
import os

import numpy as np
import pytest
import tifffile

from described_tree import without_mask_step
from morphobricks_preprocessing import mask_scan
from morphobricks_preprocessing.cli import main
from morphobricks_preprocessing.mask_scan import MASK_REPORT_FILENAME
from morphobricks_preprocessing.notebook_mask_step import _described_status
from morphobricks_preprocessing.run import describe_masks, prepare_mask_step, run_experiment
from morphobricks_preprocessing.run.mask_records import RECORDS_FOLDER
from morphobricks_preprocessing.testing import make_clean_run


@pytest.fixture
def clean(tmp_path):
    made = make_clean_run(tmp_path, axes="YX", shape=(24, 24), mask_types=("Cells", "Nuclei"))
    random = np.random.default_rng(3)
    for path in sorted(made.masks.rglob("*.tif*")):  # objects in pieces, cut and touching
        _write(path, random.integers(0, 5, (24, 24), dtype=np.uint16))
    _run_again(made)
    return without_mask_step(made)


def _run_again(clean):
    """Let the run record the masks as they are now: the mask step refuses them before."""
    assert run_experiment(output_folder=clean.output).written


def _write(path, labels):
    axes = {"axes": "YX"} if path.name.endswith(".ome.tif") else None
    tifffile.imwrite(path, labels, metadata=axes)


@pytest.fixture
def read(monkeypatch):
    """The images whose mask planes were read by the scan, in order."""
    images, planes = [], mask_scan._image_planes

    def spied(inventory, root, image, *rest):
        images.append(image)
        yield from planes(inventory, root, image, *rest)

    monkeypatch.setattr(mask_scan, "_image_planes", spied)
    return images


def _describe(clean, **options):
    step = {k: options.pop(k) for k in ("verify_content",) if k in options}
    result = describe_masks(prepare_mask_step(None, clean.output, **step), **options)
    return result, (clean.output / MASK_REPORT_FILENAME).read_bytes()


def _stop_at(number):
    def progress(done, total, image):
        if done == number:
            raise KeyboardInterrupt

    return progress


def _drop_records(clean):
    for path in (clean.output / RECORDS_FOLDER).iterdir():
        path.unlink()


def test_an_interrupted_scan_resumes_with_the_report_of_a_clean_one(clean, read):
    with pytest.raises(KeyboardInterrupt):
        _describe(clean, progress=_stop_at(2))
    assert not (clean.output / MASK_REPORT_FILENAME).exists()  # kept counts are not a report
    first = list(read)
    assert len(first) == 2
    read.clear()
    resumed, written = _describe(clean)
    assert len(read) == 2 and not set(read) & set(first)
    _drop_records(clean)
    read.clear()
    again, whole = _describe(clean)
    assert len(read) == 4
    assert resumed.report == again.report  # with the page's objects and partners
    assert written == whole


def test_only_the_image_of_a_changed_mask_is_read_again(clean, read):
    _describe(clean)
    read.clear()
    _describe(clean)
    assert read == []
    mask = prepare_mask_step(None, clean.output).masks.for_image("ctrl/rep1/a.ome.tif")["Cells"]
    _write(clean.masks / mask.path, np.ones((24, 24), np.uint16))
    _run_again(clean)
    _, resumed = _describe(clean)
    assert read == ["ctrl/rep1/a.ome.tif"]
    _drop_records(clean)
    assert _describe(clean)[1] == resumed


def test_other_thresholds_or_content_not_recorded_read_every_image(clean, read):
    _describe(clean, verify_content=False)
    read.clear()
    _describe(clean, thresholds={"same_objects_iou": 0.7}, verify_content=False)
    assert len(read) == 4
    read.clear()
    _describe(clean, thresholds={"same_objects_iou": 0.7}, verify_content=True)
    assert len(read) == 4


def test_content_is_compared_when_asked(clean, read):
    _describe(clean, verify_content=True)
    mask = prepare_mask_step(None, clean.output).masks.for_image("ctrl/rep1/a.ome.tif")["Cells"]
    path = clean.masks / mask.path
    before, size = path.stat(), path.stat().st_size
    _write(path, np.ones((24, 24), np.uint16))
    os.utime(path, ns=(before.st_atime_ns, before.st_mtime_ns))
    assert path.stat().st_size == size  # only the content tells
    read.clear()
    with pytest.raises(ValueError, match="RUN_FOLDER_STALE"):
        _describe(clean, verify_content=True)  # only a run records the mask
    assert read == ["ctrl/rep1/a.ome.tif"]
    _run_again(clean)
    _describe(clean, verify_content=True)
    assert read == ["ctrl/rep1/a.ome.tif"]  # its counts were kept


def test_a_damaged_record_is_not_used_and_one_of_no_image_is_removed(clean, read, caplog):
    _, whole = _describe(clean)
    folder = clean.output / RECORDS_FOLDER
    records = sorted(p for p in folder.iterdir() if "follows" not in p.name)
    cut, altered = records[:2]
    cut.write_text(cut.read_text("utf-8")[:40], "utf-8")
    data = json.loads(altered.read_text("utf-8"))
    data["sums"]["pieces"]["Cells"] = [[1, 999]]
    altered.write_text(json.dumps(data), "utf-8")
    (folder / "0123.json").write_text("{}", "utf-8")
    read.clear()
    assert _describe(clean)[1] == whole
    assert len(read) == 2 and "Cannot use the mask record" in caplog.text
    assert sorted(p for p in folder.iterdir() if "follows" not in p.name) == records


def test_an_image_whose_mask_changes_while_it_is_read_is_not_kept(clean, monkeypatch):
    planes = mask_scan._image_planes

    def changed(inventory, root, image, *rest):
        yield from planes(inventory, root, image, *rest)
        path = clean.masks / inventory.for_image(image)["Cells"].path
        os.utime(path, ns=(1, 1))

    monkeypatch.setattr(mask_scan, "_image_planes", changed)
    with pytest.raises(ValueError, match="mask_changed_during_scan"):
        _describe(clean)
    assert not (clean.output / RECORDS_FOLDER).exists()


def test_a_scan_goes_on_when_its_records_cannot_be_written(clean, read, caplog):
    (clean.output / RECORDS_FOLDER).write_text("a file, not a folder", "utf-8")
    result, _ = _describe(clean)
    assert result.path is not None and len(read) == 4
    assert "Cannot keep the mask counts" in caplog.text


def test_one_line_says_how_many_images_were_unchanged(clean, capsys):
    first, _ = _describe(clean)
    assert first.reused == 0 and first.reused_text == ""
    assert "counts reused" not in _described_status(first)
    mask = prepare_mask_step(None, clean.output).masks.for_image("ctrl/rep1/a.ome.tif")["Cells"]
    _write(clean.masks / mask.path, np.ones((24, 24), np.uint16))
    _run_again(clean)
    capsys.readouterr()
    assert main(["masks", "--output", str(clean.output)]) == 0
    printed = capsys.readouterr().out.splitlines()
    assert printed.count("3 of 4 images unchanged, counts reused") == 1
    again, _ = _describe(clean)
    assert "4 of 4 images unchanged, counts reused." in _described_status(again)
