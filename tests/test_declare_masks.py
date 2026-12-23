"""Declaring masks added after preprocessing without the notebook (#587).

Before: ``run --masks`` refused masks of a type the description does not declare
(``R_MASK_TYPE_NOT_DECLARED``) and nothing but the notebook could declare one, so a headless
user had to edit ``morphobricks.toml`` by hand.
"""

from __future__ import annotations

import shutil
from dataclasses import replace

import pytest
import tifffile

from morphobricks_preprocessing import dataset_masks
from morphobricks_preprocessing.cli import main
from morphobricks_preprocessing.description import description_from_bytes
from morphobricks_preprocessing.description_file import DESCRIPTION_FILENAME
from morphobricks_preprocessing.mask_declare import (
    MaskDeclaration,
    MaskDeclarationRefused,
    declare_masks,
    with_declared_masks,
)
from morphobricks_preprocessing.run.mask_step import prepare_mask_step, recorded_masks
from morphobricks_preprocessing.testing import clean_description, make_clean_run


def _published(output):
    return description_from_bytes((output / DESCRIPTION_FILENAME).read_bytes())


@pytest.fixture
def described(tmp_path):
    """A run with no masks declared, and a masks folder of Cells for its images."""
    run = make_clean_run(tmp_path / "run", axes="YX", shape=(16, 20))
    reference = make_clean_run(tmp_path / "ref", axes="YX", shape=(16, 20), mask_types=("Cells",))
    masks = tmp_path / "masks"
    shutil.copytree(reference.masks, masks)
    return run, masks


def test_the_masks_of_a_run_are_declared_run_and_described_from_the_command_line(described, capsys):
    run, masks = described
    out = str(run.output)
    assert main(["run", str(run.experiment), "--output", out, "--masks", str(masks)]) == 1
    refused = capsys.readouterr().out
    assert "has not been declared" in refused and "declare-masks" in refused

    assert main(["declare-masks", "--output", out, "--type", "Cells=instances"]) == 0
    said = capsys.readouterr().out
    assert "Declared in" in said and "Cells" in said and "masks --output" in said
    (mask,) = _published(run.output).masks.values()
    assert (mask.source_type, mask.representation) == ("Cells", "instances")

    assert main(["run", str(run.experiment), "--output", out, "--masks", str(masks)]) == 0
    assert main(["masks", str(run.experiment), "--output", out, "--masks", str(masks)]) == 0


def test_a_retry_changes_nothing(described, capsys):
    run, _ = described
    assert declare_masks(run.output, {"Cells": "instances"}).added == ("Cells",)
    before = (run.output / DESCRIPTION_FILENAME).read_bytes()
    again = declare_masks(run.output, {"Cells": "instances"})
    assert again.added == () and again.publication is None
    assert (run.output / DESCRIPTION_FILENAME).read_bytes() == before
    assert main(["declare-masks", "--output", str(run.output), "--type", "Cells=instances"]) == 0
    assert "declared as asked already" in capsys.readouterr().out


def test_a_declared_mask_is_never_changed_here(described, capsys):
    run, _ = described
    declare_masks(run.output, {"Cells": "instances"})
    before = (run.output / DESCRIPTION_FILENAME).read_bytes()
    assert main(["declare-masks", "--output", str(run.output), "--type", "Cells=binary"]) == 1
    out = capsys.readouterr().out
    assert "mask_already_declared" in out and "Nothing was written" in out
    assert (run.output / DESCRIPTION_FILENAME).read_bytes() == before


@pytest.mark.parametrize(
    ("declaration", "code"),
    [
        (MaskDeclaration("Cells", "labels"), "E_ENUM"),
        (MaskDeclaration("Cells", ""), "E_ENUM"),
        (MaskDeclaration("nuclei-mask", "instances"), "mask_id_needed"),
        (MaskDeclaration("Cells", "instances", "in"), "E_ID_RESERVED"),
    ],
)
def test_what_a_mask_is_is_never_guessed_and_an_id_never_repaired(declaration, code):
    with pytest.raises(MaskDeclarationRefused) as refused:
        with_declared_masks(clean_description(1), [declaration])
    assert code in refused.value.codes


def test_an_invalid_folder_name_is_declared_under_the_id_given():
    declared, added = with_declared_masks(
        clean_description(1), [MaskDeclaration("nuclei-mask", "binary", "nuclei")]
    )
    assert added == ("nuclei",)
    assert declared.masks["nuclei"].source_type == "nuclei-mask"


def test_ids_that_collide_are_refused():
    base, _ = with_declared_masks(clean_description(1), [MaskDeclaration("Cells", "instances")])
    for declaration, code in [
        (MaskDeclaration("Other", "instances", "Cells"), "id_in_use"),
        (MaskDeclaration("Other", "instances", "cells"), "E_ID_CASE_COLLISION"),
    ]:
        with pytest.raises(MaskDeclarationRefused) as refused:
            with_declared_masks(base, [declaration])
        assert code in refused.value.codes
    with pytest.raises(MaskDeclarationRefused) as twice:
        with_declared_masks(
            clean_description(1),
            [MaskDeclaration("Cells", "instances"), MaskDeclaration("Cells", "binary")],
        )
    assert "mask_declared_twice" in twice.value.codes


def test_no_published_description_is_refused_and_nothing_is_written(tmp_path, capsys):
    output = tmp_path / "out"
    output.mkdir()
    assert main(["declare-masks", "--output", str(output), "--type", "Cells=instances"]) == 1
    assert "A_DESCRIPTION_REQUIRED" in capsys.readouterr().out
    assert list(output.iterdir()) == []


@pytest.mark.parametrize("text", ["Cells", "=instances", "Cells=", "Cells=instances:"])
def test_a_type_option_that_cannot_be_read_is_refused(described, capsys, text):
    run, _ = described
    before = (run.output / DESCRIPTION_FILENAME).read_bytes()
    assert main(["declare-masks", "--output", str(run.output), "--type", text]) == 1
    assert "TYPE=REPRESENTATION" in capsys.readouterr().out
    assert (run.output / DESCRIPTION_FILENAME).read_bytes() == before


def test_a_mask_type_differing_only_in_case_from_a_masks_folder_entry_is_refused(described):
    run, masks = described
    with pytest.raises(MaskDeclarationRefused) as refused:
        declare_masks(run.output, {"cells": "instances"}, masks_folder=masks)
    assert "mask_type_folder" in refused.value.codes


def test_masks_stored_as_floats_are_named_when_they_are_declared(described, capsys):
    """The run refuses them; declare-masks says so first, and declares all the same (#863)."""
    run, masks = described
    first = sorted((masks / "Cells").rglob("*.tif"))[0]
    asked = ["declare-masks", "--output", str(run.output), "--type", "Cells=instances"]
    asked += ["--masks", str(masks)]
    assert main(asked) == 0
    assert "Warning" not in capsys.readouterr().out
    tifffile.imwrite(first, tifffile.imread(first).astype("float32"), metadata={"axes": "YX"})
    assert main(asked) == 0
    said = " ".join(capsys.readouterr().out.split())
    name = first.relative_to(masks).as_posix()
    assert f"Warning: {name} is stored as float32, not as whole numbers" in said
    assert main(["run", str(run.experiment), "--output", str(run.output), *asked[-2:]]) == 1
    assert "do not hold whole numbers" in " ".join(capsys.readouterr().out.split())


def test_the_mask_check_says_the_run_comes_first(described, capsys):
    """Declared, but no complete run used them: no advice that ends in a file named None (#863)."""
    run, masks = described
    out = str(run.output)
    assert main(["masks", "--output", out]) == 1
    assert "run preprocessing with --masks FOLDER, then" in " ".join(
        capsys.readouterr().out.split()
    )
    assert main(["declare-masks", "--output", out, "--type", "Cells=instances"]) == 0
    capsys.readouterr()
    assert main(["masks", "--output", out]) == 1
    said = " ".join(capsys.readouterr().out.split())
    assert "the description declares Cells" in said
    assert "The last complete preprocessing run used no masks" in said
    assert "Run preprocessing with --masks FOLDER, let it finish" in said
    assert main(["masks", "--output", out, "--masks", str(masks)]) == 0
    said = " ".join(capsys.readouterr().out.split())
    assert "None" not in said and "can now be used" not in said
    assert "nothing was saved" in said and "Run preprocessing with this masks folder" in said


def test_after_a_run_with_masks_the_folder_searched_is_named_not_the_run(described, capsys):
    """An empty, a too deep or an emptied folder: the run did use masks, so it is not blamed."""
    run, masks = described
    out = str(run.output)
    declare_masks(run.output, {"Cells": "instances"})
    assert main(["run", str(run.experiment), "--output", out, "--masks", str(masks)]) == 0
    empty = run.output.parent / "empty"
    empty.mkdir()
    leaf = sorted((masks / "Cells").rglob("*.tif"))[0].parent

    def said(*given):
        capsys.readouterr()
        assert main(["masks", "--output", out, *given]) == 1
        return " ".join(capsys.readouterr().out.split())

    texts = {empty: said("--masks", str(empty)), leaf: said("--masks", str(leaf))}
    for path in masks.rglob("*.tif"):
        path.unlink()
    texts[masks] = said()  # the recorded folder, emptied since
    for folder, text in texts.items():
        assert f"The folder searched is {folder.resolve()}. Check that" in text
        assert "last complete preprocessing run" not in text and "Run preprocessing" not in text


def test_without_a_readable_run_or_with_masks_inside_images_the_run_is_not_misreported(
    described, monkeypatch
):
    """What the run recorded is said only when it is known (#863)."""
    run, _ = described
    declare_masks(run.output, {"Cells": "instances"})
    step = prepare_mask_step(run.experiment, run.output)
    assert "used no masks" in dataset_masks.no_masks_text(step)
    inside = replace(recorded_masks(run.output), mask_types=("Cells",))
    monkeypatch.setattr(dataset_masks, "recorded_masks", lambda output: inside)
    text = dataset_masks.no_masks_text(step)
    assert "recorded masks of Cells inside the images" in text and "used no" not in text
    monkeypatch.setattr(dataset_masks, "recorded_masks", lambda output: None)
    text = dataset_masks.no_masks_text(step)
    assert "No complete preprocessing run was found" in text and "used no" not in text
