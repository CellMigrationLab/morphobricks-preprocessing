"""Masks from Python: register, run again, validate; H&E tissue masks (workflows C and D).

Only public names are used (``morphobricks_preprocessing`` and its ``workflow`` namespace); the
parity test compares the mask report the command line writes with the one Python writes for two
copies of one experiment.
"""

from __future__ import annotations

import json

import numpy as np
import pytest
import tifffile

import morphobricks_preprocessing as mp
from he_tissue_tree import IDENTITY_PATCH, identities, synthetic_he
from morphobricks_preprocessing import workflow as wf
from morphobricks_preprocessing.cli import main
from test_python_api import experiment, fast, listing

IMAGES = [f"{c}/repeat_1/image_0{j}.tif" for c in ("ctrl", "treated") for j in (1, 2)]


def masks_tree(root, kind="cells", values=None):
    """Write one int32 instance mask (or ``values``) per image under ``root/kind``."""
    for i, image in enumerate(IMAGES):
        data = np.zeros((16, 16), np.int32)
        if values is None:
            data[2:6, 2:6], data[8:12, 8:14] = 1 + 10 * i, 2 + 10 * i
        else:
            data[:] = np.resize(np.asarray(values, np.int32), (16, 16))
        path = root / kind / image
        path.parent.mkdir(parents=True, exist_ok=True)
        tifffile.imwrite(path, data, photometric="minisblack")
    return root


def described(tmp_path, name="experiment"):
    root, out = experiment(tmp_path / name), tmp_path / f"{name}_out"
    mp.register_dataset(mp.scan_dataset(root, out), fast())
    return root, out


# --- Workflow C: fluorescence with instance masks ------------------------------------------


def test_workflow_c_register_run_validate_and_open_the_objects(tmp_path):
    root, out = described(tmp_path)
    masks = masks_tree(tmp_path / "masks")
    undeclared = mp.preprocess_dataset(mp.plan_preprocessing(root, out, masks_folder=masks))
    assert not undeclared.written
    assert "R_MASK_TYPE_NOT_DECLARED" in {i.code for i in undeclared.issues}

    done = wf.register_masks(out, {"cells": "instances"}, masks_folder=masks)
    assert done.added == ("cells",)
    assert mp.validate_dataset(root, out, masks_folder=masks).ok
    result = mp.preprocess_dataset(mp.plan_preprocessing(root, out, masks_folder=masks))
    assert result.written, result.issues

    plan = mp.plan_preprocessing(root, out)  # the recorded masks folder, as the run takes it
    assert plan.preflight.masks is not None and "cells" in plan.preflight.masks.types
    checked = wf.validate_masks(output_folder=out)  # every input as the run recorded it
    assert checked.ok, checked.issues
    assert checked.path.name == mp.MASK_REPORT_FILENAME
    assert "cells" in checked.report.types
    inputs = mp.RunInputs.open(out)
    resolved = inputs.resolve_request(mp.Request(masks=(mp.MaskRequest("cells"),)))
    assert not resolved.refusals and len(resolved.selections) == len(IMAGES)


def test_unusable_masks_keep_the_command_line_words_and_python_gets_an_issue(tmp_path, capsys):
    root, out = described(tmp_path)
    masks = masks_tree(tmp_path / "masks")
    wf.register_masks(out, {"cells": "instances"}, masks_folder=masks)
    bad = np.full((16, 16), 2**31, np.uint32)  # labels the reader refuses
    tifffile.imwrite(masks / "cells" / IMAGES[0], bad, photometric="minisblack")
    assert mp.preprocess_dataset(mp.plan_preprocessing(root, out, masks_folder=masks)).written
    capsys.readouterr()
    assert main(["masks", "--output", str(out)]) == 1
    said = capsys.readouterr().out
    assert "The masks cannot be used: " in said
    assert "Suggested action" not in said and "Error:" not in said  # the command's own words
    checked = wf.validate_masks(output_folder=out)
    assert not checked.ok and checked.path is None
    assert wf.UNUSABLE in {i.code for i in checked.issues}
    assert not (out / mp.MASK_REPORT_FILENAME).exists()


def test_registration_is_idempotent_and_a_refusal_writes_nothing(tmp_path):
    root, out = described(tmp_path)
    masks = masks_tree(tmp_path / "masks")
    assert wf.register_masks(out, {"cells": "instances"}, masks_folder=masks).added
    before = listing(out)
    again = wf.register_masks(out, {"cells": "instances"}, masks_folder=masks)
    assert again.added == () and again.declared.publication is None
    with pytest.raises(wf.MasksNotRegistered) as refused:
        wf.register_masks(out, {"cells": "binary"}, masks_folder=masks)  # declared otherwise
    assert refused.value.stage == "declare" and refused.value.declared is None
    with pytest.raises(wf.MasksNotRegistered):
        wf.register_masks(out, {"nuclei": "objects"})  # not a representation
    with pytest.raises(wf.MasksNotRegistered):
        wf.register_masks(out, ignore=["cells"])  # a declared type is never skipped
    assert listing(out) == before


def test_register_needs_a_published_description(tmp_path):
    out = tmp_path / "out"
    out.mkdir()
    with pytest.raises(wf.MasksNotRegistered) as refused:
        wf.register_masks(out, {"cells": "instances"})
    assert "A_DESCRIPTION_REQUIRED" in refused.value.codes
    assert not any(out.iterdir())


def test_a_binary_mask_with_several_labels_fails_validation(tmp_path):
    root, out = described(tmp_path)
    masks = masks_tree(tmp_path / "masks", "region", values=[0, 1, 2])
    wf.register_masks(out, {"region": "binary"}, masks_folder=masks)
    assert mp.preprocess_dataset(mp.plan_preprocessing(root, out, masks_folder=masks)).written
    checked = wf.validate_masks(output_folder=out)
    assert not checked.ok
    assert "R_MASK_CONTRADICTS_REPRESENTATION" in {i.code for i in checked.issues}


def test_validate_masks_refuses_an_undescribed_folder_with_its_code(tmp_path):
    root = experiment(tmp_path / "experiment")
    checked = wf.validate_masks(root, tmp_path / "out")
    assert not checked.ok and checked.issues[0].code == "A_DESCRIPTION_REQUIRED"
    assert not (tmp_path / "out").exists()


def test_python_and_command_line_write_the_same_mask_report(tmp_path):
    reports = []
    for side in ("cli", "py"):
        root, out = described(tmp_path / side)
        masks = masks_tree(tmp_path / side / "masks")
        wf.register_masks(out, {"cells": "instances"}, masks_folder=masks)
        assert mp.preprocess_dataset(mp.plan_preprocessing(root, out, masks_folder=masks)).written
        if side == "cli":
            assert main(["masks", "--output", str(out)]) == 0
        else:
            assert wf.validate_masks(output_folder=out).ok
        report = json.loads((out / mp.MASK_REPORT_FILENAME).read_text(encoding="utf-8"))
        reports.append({k: v for k, v in report.items() if k not in {"written_at"}})
    cli, py = reports
    assert cli == py


def test_convert_masks_is_the_one_loop_of_the_command_line_and_the_notebook(tmp_path):
    root, out = described(tmp_path)
    masks = masks_tree(tmp_path / "masks", values=[0, 1])  # a binary mask per image
    wf.register_masks(out, {"cells": "binary"}, masks_folder=masks)
    assert mp.preprocess_dataset(mp.plan_preprocessing(root, out, masks_folder=masks)).written
    assert wf.validate_masks(output_folder=out).ok
    with pytest.raises(ValueError, match="exactly one"):
        wf.convert_masks(out, "cells")
    seen = []
    made = wf.convert_masks(out, "cells", to_instances="CellObjects", before_each=seen.append)
    assert made.complete and len(made.written) == len(IMAGES) == len(seen)
    assert all(o.published for r in made.written for o in r.outputs)
    again = wf.convert_masks(out, "cells", to_instances="CellObjects")
    assert not any(o.published for r in again.written for o in r.outputs)  # never overwritten
    with pytest.raises(ValueError, match="at least one image"):
        wf.convert_masks(out, "cells", to_instances="CellObjects", images=())


# --- Workflow D: H&E tissue masks ------------------------------------------------------------


def he_experiment(root):
    image = synthetic_he()[0]
    for condition in ("core_a", "core_b"):
        path = root / condition / "a.tif"
        path.parent.mkdir(parents=True, exist_ok=True)
        tifffile.imwrite(path, image, photometric="rgb")
    return root


def test_workflow_d_tissue_masks_registered_and_validated(tmp_path, monkeypatch):
    pytest.importorskip("skimage")
    monkeypatch.setattr(IDENTITY_PATCH, lambda: identities())
    root, out = he_experiment(tmp_path / "he"), tmp_path / "he_out"
    statements = fast(channels=("R", "G", "B"), image_type="rgb")
    assert mp.register_dataset(mp.scan_dataset(root, out), statements).published
    assert mp.preprocess_dataset(mp.plan_preprocessing(root, out), image_type="rgb").written

    with pytest.raises(wf.TissueMasksRefused) as refused:  # an unknown rule is refused
        wf.generate_tissue_masks(out, mask_id="HETissue", rule="he_tissue_v9")
    assert refused.value.code == "tissue_mask_prerequisite"
    assert not (tmp_path / "he_masks").exists()  # nothing created before the checks pass

    made = wf.generate_tissue_masks(out, mask_id="HETissue", rule="he_tissue_v2")
    assert made.complete and len(made.written) == 2
    assert made.created_masks_folder == tmp_path / "he_masks"
    assert all(0 < r.fractions["kept"] < 1 for r in made.written)
    again = wf.generate_tissue_masks(out, mask_id="HETissue", rule="he_tissue_v2")
    assert not any(r.published for r in again.written)  # reused, never overwritten

    wf.register_masks(out, {"HETissue": "binary"}, masks_folder=made.masks_folder)
    assert mp.preprocess_dataset(mp.plan_preprocessing(root, out), image_type="rgb").written
    checked = wf.validate_masks(output_folder=out)
    assert checked.ok, checked.issues
    resolved = mp.RunInputs.open(out).resolve_request(
        mp.Request(
            channel_ids=("R", "G", "B"),
            masks=(mp.MaskRequest("HETissue", "region"),),
            capabilities=mp.Capabilities(rgb_support=True),  # as FiberFeatures declares it
        )
    )
    assert not resolved.refusals


def test_the_command_line_prints_each_tissue_mask_as_it_is_written(tmp_path, monkeypatch, capsys):
    pytest.importorskip("skimage")
    from morphobricks_preprocessing import he_tissue_route

    monkeypatch.setattr(IDENTITY_PATCH, lambda: identities())
    root, out = he_experiment(tmp_path / "he"), tmp_path / "he_out"
    statements = fast(channels=("R", "G", "B"), image_type="rgb")
    assert mp.register_dataset(mp.scan_dataset(root, out), statements).published
    assert mp.preprocess_dataset(mp.plan_preprocessing(root, out)).written  # no image_type given
    assert mp.read_manifest(out / mp.MANIFEST_FILENAME).image_type == "rgb"  # the declared one
    capsys.readouterr()
    seen = []
    original = he_tissue_route.write_tissue_mask

    def watched(*args):
        seen.append(capsys.readouterr().out)  # what was printed before this image is read
        return original(*args)

    monkeypatch.setattr(he_tissue_route, "write_tissue_mask", watched)
    images = ["core_a/a.tif", "core_b/a.tif"]
    argv = ["tissue-mask", "--output", str(out), "--to", "HETissue", "--rule", "he_tissue_v2"]
    assert main([*argv, *(f"--image={i}" for i in images)]) == 0
    first, second = seen
    assert first.index("Masks folder created") < first.index("provisional")
    assert images[0] not in first  # nothing about an image before it is done
    assert second.startswith(f"{images[0]}: mask saved to ")  # printed as soon as it was written


def test_tissue_mask_on_an_unreadable_manifest_says_the_run_cannot_be_used(tmp_path, capsys):
    root, out = described(tmp_path)
    assert mp.preprocess_dataset(mp.plan_preprocessing(root, out)).written
    (out / mp.MANIFEST_FILENAME).write_text("{not json", encoding="utf-8")
    capsys.readouterr()
    assert main(["tissue-mask", "--output", str(out), "--to", "HETissue"]) == 1
    assert capsys.readouterr().out.startswith("The run cannot be used: ")
    with pytest.raises(ValueError):  # ManifestFormatError, for a Python caller
        wf.generate_tissue_masks(out, mask_id="HETissue", rule="he_tissue_v2")


def test_tissue_masks_refuse_a_fluorescence_run(tmp_path):
    root, out = described(tmp_path)
    assert mp.preprocess_dataset(mp.plan_preprocessing(root, out)).written
    before = listing(out)
    with pytest.raises(wf.TissueMasksRefused) as refused:
        wf.generate_tissue_masks(out, mask_id="HETissue", rule="he_tissue_v2")
    assert refused.value.code == "no_rgb_images"
    with pytest.raises(ValueError, match="at least one image"):  # () is never "every image"
        wf.generate_tissue_masks(out, mask_id="HETissue", rule="he_tissue_v2", images=())
    assert listing(out) == before
    assert not (tmp_path / "experiment_masks").exists()
