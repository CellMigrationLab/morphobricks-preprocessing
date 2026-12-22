"""The command line's ``tissue-mask`` (Spec ADR 0005 BM15; design §7 F4): end to end.

Arguments, exit codes, the files and lines written, a no-op retry, an unverified identity's
note, a refusal's message and exit code, and the extra named when scikit-image is missing.
"""

from __future__ import annotations

import json
import sys

import numpy as np
import pytest
import tifffile

from he_tissue_tree import (
    IDENTITY_PATCH,
    UNIT,
    declared,
    description,
    identities,
    rgb_run,
    tree,
)
from morphobricks_preprocessing import RunInputs, prefill_mapping
from morphobricks_preprocessing.cli import build_parser, main
from morphobricks_preprocessing.mask_lineage import LINEAGE_FILENAME
from morphobricks_preprocessing.testing_described import publish_and_run

IMAGE = f"{UNIT}/a.tif"


def test_the_help_names_the_command_and_its_options(capsys):
    with pytest.raises(SystemExit) as stopped:
        main(["--help"])
    assert stopped.value.code == 0
    assert "tissue-mask" in capsys.readouterr().out
    with pytest.raises(SystemExit):
        main(["tissue-mask", "--help"])
    text = capsys.readouterr().out
    for part in ("--output FOLDER", "--to NEW_ID", "--image PATH", "--rule RULE", "he_tissue_v1"):
        assert part in text
    assert "tissue-mask" in build_parser().format_help()


def test_missing_arguments_exit_2(capsys):
    with pytest.raises(SystemExit) as stopped:
        main(["tissue-mask", "--output", "x"])
    assert stopped.value.code == 2


def test_it_writes_every_rgb_image_and_names_the_next_steps(tmp_path, capsys, monkeypatch):
    pytest.importorskip("skimage")
    monkeypatch.setattr(IDENTITY_PATCH, lambda: identities())
    run = rgb_run(tmp_path)
    args = ["tissue-mask", "--output", str(run.output_folder), "--to", "HETissue"]
    assert main(args) == 0
    printed = capsys.readouterr().out
    assert "Tissue-mask rule: he_tissue_v3 (provisional" in printed
    assert f"{IMAGE}: mask saved to HETissue/{IMAGE}; retained area: 73.1 % of the image" in printed
    output = run.output_folder
    assert (
        f"morphobricks-preprocessing declare-masks --output {output} --type HETissue=binary "
        f"--masks {run.masks_root}" in printed
    )
    assert f"morphobricks-preprocessing run --output {output}\n" in printed
    assert f"morphobricks-preprocessing masks --output {output}\n" in printed
    assert 'region_mask = "HETissue"' in printed and "never as cell-mode labels" in printed
    assert "source_channels" not in printed and "MaskRequest" not in printed
    assert "had no masks folder" not in printed
    line = json.loads((run.masks_root / "HETissue" / LINEAGE_FILENAME).read_text())
    assert line["operation"] == "he_tissue_mask" and line["reusable"] is True
    before = tree(run.masks_root)
    assert main([*args, "--image", IMAGE]) == 0  # the same call: a no-op
    assert "mask already saved to" in capsys.readouterr().out
    assert tree(run.masks_root) == before


def test_an_unverified_identity_is_said_and_its_retry_refused(tmp_path, capsys, monkeypatch):
    pytest.importorskip("skimage")
    code = identities(verified=False, reason="editable install")
    monkeypatch.setattr(IDENTITY_PATCH, lambda: code)
    run = rgb_run(tmp_path)
    args = ["tissue-mask", "--output", str(run.output_folder), "--to", "HETissue"]
    assert main(args) == 0
    assert "this mask will not be reused on retry" in capsys.readouterr().out
    assert main(args) == 1
    assert "never reused" in capsys.readouterr().out


def test_a_refusal_is_printed_and_exits_1_writing_nothing(tmp_path, capsys):
    # Without scikit-image the run is refused for the missing extra first (tested below).
    pytest.importorskip("skimage")
    run = rgb_run(tmp_path)
    before = tree(run.masks_root)
    args = ["tissue-mask", "--output", str(run.output_folder), "--to", "Nuclei"]
    assert main(args) == 1
    printed = capsys.readouterr().out
    assert printed.splitlines()[-1].startswith(f"{IMAGE}: no tissue mask written. The output")
    assert "is declared in the description already" in printed
    other = "CTRL/rep1/zz.tif"
    assert main([*args, "--image", other]) == 1
    last = capsys.readouterr().out.splitlines()[-1]
    assert last == f"No tissue mask written. {other} is not an image of this run."
    assert last.count(other) == 1  # the image is named once (owner, 4 December 2026)
    assert main(["tissue-mask", "--output", str(tmp_path / "none"), "--to", "X"]) == 1
    assert "The run cannot be used" in capsys.readouterr().out
    assert tree(run.masks_root) == before


def test_without_scikit_image_it_names_the_extra_and_writes_nothing(tmp_path, capsys, monkeypatch):
    from morphobricks_preprocessing import he_tissue_mask as helper

    run = rgb_run(tmp_path)
    before = tree(run.masks_root)
    monkeypatch.setitem(sys.modules, "skimage", None)
    monkeypatch.setattr(helper, "hed_matrix", helper.hed_matrix.__wrapped__)
    args = ["tissue-mask", "--output", str(run.output_folder), "--to", "HETissue"]
    assert main(args) == 1
    assert 'pip install "morphobricks-preprocessing[he-mask]"' in capsys.readouterr().out
    assert tree(run.masks_root) == before


def test_a_plane_that_cannot_be_read_exits_1_with_its_message(tmp_path, capsys, monkeypatch):
    """#469: a PlaneMemoryError is a refusal of that image, not a traceback."""
    from morphobricks_preprocessing.plane_errors import PlaneMemoryError
    from morphobricks_preprocessing.run_inputs import RunInputs

    def refuse(self, *args, **kwargs):
        raise PlaneMemoryError("the plane needs 9 GiB; the limit is 2 GiB")

    # What RunInputs.read_plane raises when the plane does not fit the memory limit.
    for name in ("he_tissue_mask", "preview_he_tissue_mask"):
        monkeypatch.setattr(RunInputs, name, refuse)
    run = rgb_run(tmp_path)
    before = tree(run.masks_root)
    assert main(["tissue-mask", "--output", str(run.output_folder), "--to", "HETissue"]) == 1
    printed = capsys.readouterr().out
    assert printed.splitlines()[-1] == (
        f"{IMAGE}: no tissue mask written. the plane needs 9 GiB; the limit is 2 GiB"
    )
    assert tree(run.masks_root) == before


# --- No masks folder: created and recorded (owner, 4 December 2026) --------------------------


def test_a_missing_extra_is_refused_before_a_masks_folder_is_created(tmp_path, capsys, monkeypatch):
    # Review of v0.10.1: the masks folder was created and recorded, then scikit-image refused.
    from morphobricks_preprocessing import he_tissue_mask as helper

    run = rgb_run(tmp_path, masks=False)
    manifest = (run.output_folder / "run_manifest.json").read_bytes()
    monkeypatch.setitem(sys.modules, "skimage", None)
    monkeypatch.setattr(helper, "hed_matrix", helper.hed_matrix.__wrapped__)
    args = ["tissue-mask", "--output", str(run.output_folder), "--to", "HETissue"]
    assert main(args) == 1
    printed = capsys.readouterr().out
    assert "he-mask" in printed and "nothing was created" in printed
    assert not (tmp_path / "experiment_masks").exists()
    assert (run.output_folder / "run_manifest.json").read_bytes() == manifest


def test_a_run_without_masks_folder_gets_one_recorded_as_run_masks_would(
    tmp_path, capsys, monkeypatch
):
    pytest.importorskip("skimage")
    monkeypatch.setattr(IDENTITY_PATCH, lambda: identities())
    run = rgb_run(tmp_path, masks=False)
    assert run.masks_root is None
    args = ["tissue-mask", "--output", str(run.output_folder), "--to", "HETissue"]
    assert main(args) == 0
    printed = capsys.readouterr().out
    folder = (tmp_path / "experiment_masks").resolve()
    created = [line for line in printed.splitlines() if "Masks folder created" in line]
    assert created == [
        f"Masks folder created and registered: {folder}. The preprocessing run now records "
        "this folder."
    ]
    assert (folder / "HETissue" / IMAGE).is_file()
    manifest = json.loads((run.output_folder / "run_manifest.json").read_text())
    # Recorded as a run with --masks does: with "/" on every system (Windows CI).
    assert manifest["masks"]["folder"] == folder.as_posix()
    from morphobricks_preprocessing.run_inputs import RunInputs

    assert RunInputs.open(run.output_folder).masks_root == folder
    assert main(args) == 0  # the same call again: the recorded folder, nothing created
    printed = capsys.readouterr().out
    assert "Masks folder created" not in printed and "mask already saved to" in printed


def test_masks_names_the_folder_to_create_and_a_busy_folder_is_refused(
    tmp_path, capsys, monkeypatch
):
    pytest.importorskip("skimage")
    monkeypatch.setattr(IDENTITY_PATCH, lambda: identities())
    run = rgb_run(tmp_path, masks=False)
    busy = tmp_path / "busy"
    (busy / "other").mkdir(parents=True)
    args = ["tissue-mask", "--output", str(run.output_folder), "--to", "HETissue"]
    assert main([*args, "--masks", str(busy)]) == 1
    assert "exists and is not an empty folder" in capsys.readouterr().out
    manifest = json.loads((run.output_folder / "run_manifest.json").read_text())
    assert not (manifest.get("masks") or {}).get("folder")
    chosen = tmp_path / "chosen"
    assert main([*args, "--masks", str(chosen)]) == 0
    assert f"Masks folder created and registered: {chosen.resolve()}." in capsys.readouterr().out
    assert (chosen / "HETissue" / IMAGE).is_file()
    assert main([*args, "--masks", str(tmp_path / "third")]) == 1  # the run has one now
    assert "this run records" in capsys.readouterr().out
    assert not (tmp_path / "third").exists()


# Optional, and never in place of the user's own mask (owner, 22 December 2026) ------------------


def test_without_tissue_mask_an_he_run_makes_and_declares_no_tissue_mask(tmp_path):
    run = rgb_run(tmp_path)
    files = {path for path in tree(run.masks_root) if not path.startswith("NucleusMasks/")}
    assert not any("tissue" in path.lower() or path.endswith(".tif") for path in files)
    assert not (run.masks_root / "NucleusMasks" / LINEAGE_FILENAME).exists()
    assert list(run.manifest.experiment_description["masks"]) == ["Nuclei"]
    bare = rgb_run(tmp_path / "bare", masks=False)
    assert bare.masks_root is None and not bare.manifest.experiment_description.get("masks")


def test_a_users_own_region_mask_is_used_and_never_overwritten(tmp_path, capsys):
    pytest.importorskip("skimage")
    run = rgb_run(tmp_path)
    own = np.zeros((96, 96), np.uint8)
    own[10:60, 20:70] = 1
    path = run.masks_root / "Tissue" / IMAGE
    path.parent.mkdir(parents=True)
    tifffile.imwrite(path, own, photometric="minisblack", metadata={"axes": "YX"})
    before = tree(run.masks_root)
    command = ["tissue-mask", "--output", str(run.output_folder), "--to", "Tissue"]
    assert main(command) == 1  # added since the run
    printed = capsys.readouterr().out
    assert f"added since the run: Tissue/{IMAGE}" in printed
    assert "Nothing was read or written." in printed
    assert tree(run.masks_root) == before

    publish_and_run(
        tmp_path, run.experiment_root, run.masks_root, prefill_mapping("YXS"),
        declared(description(1), "Tissue"),
    )  # fmt: skip
    run = RunInputs.open(run.output_folder)
    region = run.manifest.experiment_description["masks"]["Tissue"]
    assert region["representation"] == "binary"
    assert np.array_equal(run.read_mask(IMAGE, "Tissue"), own)
    before = tree(run.masks_root)
    assert main(command) == 1
    assert "is declared in the description already" in capsys.readouterr().out
    assert tree(run.masks_root) == before
