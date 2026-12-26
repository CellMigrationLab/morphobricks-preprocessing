"""The masks of one new image, registered with it (``register_field(masks=...)``).

The masks come from the masks folder of the experiment's run; the small run says about each mask
what the run of the whole experiment says, and an image whose mask is missing, unfinished or
unusable is refused, never registered without it.
"""

from __future__ import annotations

import json

import numpy as np
import pytest
import tifffile

import morphobricks_preprocessing as mp
from morphobricks_preprocessing import dataset_field, field_files
from morphobricks_preprocessing import workflow as wf
from morphobricks_preprocessing.run import report_step
from test_dataset_field import NEW, _experiment, _files, _image, _refused, _register

KINDS = {"Cells": "instances", "Tissue": "binary"}


def _mask(path, seed=0, *, size=64, **options):
    """Save nine square objects, or a region when the path names a Tissue mask."""
    path.parent.mkdir(parents=True, exist_ok=True)
    labels = np.zeros((size, size), np.uint16)
    for label in range(1, 10):
        y, x = 4 + 20 * ((label - 1) // 3), 4 + 20 * ((label - 1) % 3)
        labels[y : y + 10 + seed % 5, x : x + 10] = label
    data = (labels > 0).astype(np.uint8) if "Tissue" in path.as_posix() else labels
    tifffile.imwrite(path, data, photometric="minisblack", **options)


def _masked(tmp_path):
    """Return the experiment with both mask types declared, recorded and validated."""
    root, out = _experiment(tmp_path)
    masks = tmp_path / "masks"
    for image in sorted(root.rglob("*.tif")):
        for kind in KINDS:
            _mask(masks / kind / image.relative_to(root))
    wf.register_masks(out, KINDS, masks_folder=masks)
    _whole(root, out, masks)
    return root, out, masks


def _whole(root, out, masks=None):
    result = mp.preprocess_dataset(mp.plan_preprocessing(root, out, masks_folder=masks))
    assert result.written, result.issues
    checked = wf.validate_masks(root, out)
    assert checked.ok, checked.issues


def _objects(output, name):
    """Return the image's mask as a later brick reads it."""
    inputs = mp.RunInputs.open(output)
    asked = mp.Request(("DNA",), (mp.MaskRequest("Cells"), mp.MaskRequest("Tissue", "region")))
    resolved = inputs.resolve_request(asked)
    assert not resolved.refusals, resolved.refusals
    selection = next(s for s in resolved.selections if s.relative_path == NEW)
    if name == "Tissue":
        return inputs.read_mask(NEW, "Tissue", t=0, z=0)
    return inputs.read_objects(selection, "Cells", 0, 0)


@pytest.mark.parametrize("layout", ["folder", "name"])
def test_the_masks_are_those_the_whole_run_reads(tmp_path, layout):
    root, out, masks = _masked(tmp_path)
    _image(root / NEW, 99)
    for kind in KINDS:
        name = f"{kind}/{NEW}" if layout == "folder" else NEW.replace(".tif", f"_{kind}.tif")
        _mask(masks / name, 3)
    before = _files(root), _files(out), _files(masks)
    field = _register(out, tmp_path / "field", masks=["Cells", "Tissue"])
    assert (_files(root), _files(out), _files(masks)) == before  # only read

    record = json.loads(field.record.read_text("utf-8"))
    assert list(record["masks"]) == ["Cells", "Tissue"]
    for entry in record["masks"].values():
        assert (masks / entry["path"]).stat().st_size == entry["size"]
    _whole(root, out)  # the whole experiment, once acquisition has ended
    for name in KINDS:
        assert np.array_equal(_objects(field.output_folder, name), _objects(out, name))


def test_the_images_folders_are_found_in_another_case_as_the_whole_run_does(tmp_path):
    root, out, masks = _masked(tmp_path)
    _image(root / NEW, 99)
    new = "Cells/TREATED/Repeat_1/IMAGE_03.TIF"
    if (masks / "cells").is_dir():
        pytest.skip("this file system ignores case")
    _mask(masks / new, 3)
    field = _register(out, tmp_path / "field", masks=["Cells"])
    assert json.loads(field.record.read_text("utf-8"))["masks"]["Cells"]["path"] == new
    _whole(root, out)
    whole = mp.read_manifest(out / mp.MANIFEST_FILENAME).masks["files"]
    assert new in {entry["path"] for entry in whole}


def test_a_type_folder_in_another_case_is_refused_as_the_whole_run_does(tmp_path):
    root, out, masks = _masked(tmp_path)
    _image(root / NEW, 99)
    if (masks / "cells").is_dir():
        pytest.skip("this file system ignores case")
    _mask(masks / "cells" / NEW, 3)
    refused = _refused(out, tmp_path / "field", masks=["Cells"])
    assert refused.code == "field_not_accepted" and not (tmp_path / "field").exists()
    assert "cells" in " ".join(issue.message for issue in refused.issues if issue.is_error)
    assert not mp.preprocess_dataset(mp.plan_preprocessing(root, out)).written


def test_the_image_waits_for_every_mask_asked_for(tmp_path):
    root, out, masks = _masked(tmp_path)
    _image(root / NEW, 99)
    folder = tmp_path / "field"
    refused = _refused(out, folder, masks=["Cells", "Tissue"])
    assert refused.code == "field_mask_missing" and "Cells, Tissue" in refused.message
    _mask(masks / "Cells" / NEW)
    refused = _refused(out, folder, masks=["Cells", "Tissue"])
    assert refused.code == "field_mask_missing" and "Cells" not in refused.message
    assert not folder.exists()
    assert _register(out, folder, masks=["Cells"]).output_folder.is_dir()  # only those asked for


def test_a_caller_can_look_for_the_masks_of_any_image(tmp_path):
    root, out, masks = _masked(tmp_path)
    found = dataset_field.experiment_masks(out, ["Cells", "Tissue"])
    assert found.folder == masks and found.files(NEW) == {"Cells": (), "Tissue": ()}
    _mask(masks / "Cells" / NEW)
    assert found.files(NEW) == {"Cells": (f"Cells/{NEW}",), "Tissue": ()}
    with pytest.raises(dataset_field.FieldRefused, match="mask_not_described"):
        dataset_field.experiment_masks(out, ["Nuclei"])


def test_without_masks_the_image_alone_is_registered(tmp_path):
    root, out, masks = _masked(tmp_path)
    _image(root / NEW, 99)
    _mask(masks / "Cells" / NEW)
    field = _register(out, tmp_path / "field")
    assert json.loads(field.record.read_text("utf-8"))["masks"] == {}
    assert not (tmp_path / "field" / "masks").exists()
    assert mp.read_manifest(field.output_folder / mp.MANIFEST_FILENAME).masks is None


@pytest.mark.parametrize("lost", [1, 200, 4000, 8000])
def test_a_mask_cut_off_is_refused_until_it_is_whole(tmp_path, lost):
    root, out, masks = _masked(tmp_path)
    _image(root / NEW, 99)
    path = masks / "Cells" / NEW
    _mask(path)
    whole = path.read_bytes()
    path.write_bytes(whole[:-lost])
    refused = _refused(out, tmp_path / "field", masks=["Cells"])
    assert refused.code == "field_mask_not_accepted" and refused.issues
    assert not (tmp_path / "field").exists()
    path.write_bytes(whole)
    assert _register(out, tmp_path / "field", masks=["Cells"]).record.is_file()


def test_a_mask_that_changes_is_refused(tmp_path, monkeypatch):
    root, out, masks = _masked(tmp_path)
    _image(root / NEW, 99)
    path = masks / "Cells" / NEW
    _mask(path)
    monkeypatch.setattr(field_files.time, "sleep", lambda _: path.write_bytes(b"II*\0more"))
    refused = _refused(out, tmp_path / "field", masks=["Cells"], settle_seconds=1)
    assert refused.code == "field_still_written" and str(path) in refused.message


@pytest.mark.parametrize("wrong", ["size", "values"])
def test_a_mask_the_whole_run_would_refuse_is_refused(tmp_path, wrong):
    root, out, masks = _masked(tmp_path)
    _image(root / NEW, 99)
    if wrong == "size":
        _mask(masks / "Tissue" / NEW, size=80)
    else:  # labels where a binary mask was declared
        tifffile.imwrite(masks / "Tissue" / NEW, np.arange(4096, dtype=np.uint16).reshape(64, 64))
    refused = _refused(out, tmp_path / "field", masks=["Tissue"])
    assert refused.code == "field_mask_not_accepted" and refused.issues


def test_two_masks_of_one_type_are_refused(tmp_path):
    root, out, masks = _masked(tmp_path)
    _image(root / NEW, 99)
    _mask(masks / "Cells" / NEW)
    _mask(masks / NEW.replace(".tif", "_Cells.tif"))
    refused = _refused(out, tmp_path / "field", masks=["Cells"])
    assert refused.code == "field_mask_not_accepted"


def test_an_empty_mask_says_that_there_is_no_object(tmp_path):
    root, out, masks = _masked(tmp_path)
    _image(root / NEW, 99)
    tifffile.imwrite(masks / "Cells" / NEW, np.zeros((64, 64), np.uint16))
    _mask(masks / "Tissue" / NEW)
    field = _register(out, tmp_path / "field", masks=["Cells", "Tissue"])
    assert not _objects(field.output_folder, "Cells").any()


def test_masks_the_experiment_does_not_have_are_refused(tmp_path):
    root, out, masks = _masked(tmp_path)
    _image(root / NEW, 99)
    assert _refused(out, tmp_path / "field", masks=["Nuclei"]).code == "mask_not_described"
    with pytest.raises(TypeError, match="masks: give one ID per item"):
        _register(out, tmp_path / "field", masks="Cells")
    masks.rename(tmp_path / "elsewhere")
    assert _refused(out, tmp_path / "field", masks=["Cells"]).code == "masks_folder_not_found"


def test_an_experiment_run_without_its_masks_folder_is_refused(tmp_path):
    root, out = _experiment(tmp_path)
    _image(root / NEW, 99)
    wf.register_masks(out, KINDS)
    refused = _refused(out, tmp_path / "field", masks=["Cells"])
    assert refused.code == "masks_folder_not_found" and "recorded no" in refused.message


def test_a_mask_that_could_be_of_another_image_is_refused_as_the_whole_run_does(tmp_path):
    """``image_03_b_Cells.tif`` is Cells of ``image_03_b`` or ``b_Cells`` of ``image_03``."""
    root, out, masks = _masked(tmp_path)
    second = NEW.replace("_03", "_03_b")
    _image(root / NEW, 91)
    _image(root / second, 92)
    _mask(masks / second.replace(".tif", "_Cells.tif"))
    whole = mp.plan_preprocessing(root, out, masks_folder=masks).preflight.masks.issues
    assert "ambiguous_mask" in {issue.code for issue in whole}
    refused = _refused(out, tmp_path / "field", second, masks=["Cells"])
    assert refused.code == "field_does_not_fit"
    assert "ambiguous_mask" in {issue.code for issue in refused.issues}
    assert not (tmp_path / "field").exists()


def test_no_page_is_drawn_for_one_image_and_its_findings_are_the_pages(tmp_path, monkeypatch):
    root, out, masks = _masked(tmp_path)
    _image(root / NEW, 99)
    for kind in KINDS:
        _mask(masks / kind / NEW, 3)
    drawn, real = [], report_step.read_pictures
    monkeypatch.setattr(
        report_step, "read_pictures", lambda *a, **k: drawn.append(1) or real(*a, **k)
    )
    run = _register(out, tmp_path / "field", masks=list(KINDS)).output_folder
    page, findings = run / "report.html", run / "report_findings.json"
    assert not drawn and not page.exists()
    before = {p.name: p.read_bytes() for p in run.iterdir() if p.is_file()}
    assert wf.validate_masks(None, run).ok  # by hand: this makes the page, and changes nothing else
    assert len(drawn) == 1 and page.is_file() and findings.name in before
    after = {p.name: p.read_bytes() for p in run.iterdir() if p.is_file() and p != page}
    assert after == before


def test_an_image_without_masks_has_the_findings_of_its_page(tmp_path):
    root, out = _experiment(tmp_path)
    _image(root / NEW, 99)
    run = _register(out, tmp_path / "field").output_folder
    found = mp.RunInputs.open(run).report_findings()
    assert not (run / "report.html").exists()
    again = mp.preprocess_dataset(mp.plan_preprocessing(None, run))
    assert again.written and (run / "report.html").is_file()
    assert mp.RunInputs.open(run).report_findings() == found
