"""Declaring masks added after preprocessing without the notebook (#587).

Before: ``run --masks`` refused masks of a type the description does not declare
(``R_MASK_TYPE_NOT_DECLARED``) and nothing but the notebook could declare one, so a headless
user had to edit ``morphobricks.toml`` by hand.
"""

from __future__ import annotations

import os
import shlex
import shutil
from dataclasses import replace

import numpy as np
import pytest
import tifffile

from morphobricks_preprocessing import MaskRequest, Request, RunInputs, dataset_masks
from morphobricks_preprocessing.cli import main
from morphobricks_preprocessing.cli_declare_masks import parse_type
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


def pasted(text, *start):
    """Return the arguments of the one printed command that starts with ``start``."""
    found = [
        shlex.split(line, posix=os.name != "nt")[1:]
        for line in text.splitlines()
        if line.strip().startswith(f"morphobricks-preprocessing {' '.join(start)}")
    ]
    assert len(found) == 1, text
    return [word.strip('"') for word in found[0]]


def test_a_wrong_mask_type_is_corrected_on_purpose_and_old_results_are_not_used(described, capsys):
    """Declared binary by mistake: the refusal's own command corrects it (first user's test).

    Before: the mask step said "Declare it instances", and declare-masks sent the user to the
    notebook.
    """
    run, masks = described
    out, given = str(run.output), ["--masks", str(masks)]
    for path in masks.rglob("*.tif"):  # two objects in every mask
        labels = tifffile.imread(path)
        labels[:3, :3], labels[-3:, -3:] = 1, 2
        tifffile.imwrite(path, labels, metadata={"axes": "YX"})
    assert main(["declare-masks", "--output", out, "--type", "Cells=binary", *given]) == 0
    assert main(["run", str(run.experiment), "--output", out, *given]) == 0
    capsys.readouterr()
    assert main(["masks", "--output", out]) == 1
    assert "--change-type" in pasted(capsys.readouterr().out, "declare-masks")

    assert main(["declare-masks", "--output", out, "--type", "Cells=instances", *given]) == 1
    said = capsys.readouterr().out
    assert "mask_already_declared" in said and "Nothing was written" in said
    before = _published(run.output)
    assert main(pasted(said, "declare-masks")) == 0
    said = capsys.readouterr().out
    assert "Cells was binary and is now instances" in said and "not used any more" in said
    changed = _published(run.output)
    assert changed.masks["Cells"] == replace(before.masks["Cells"], representation="instances")
    assert replace(changed, masks=before.masks) == before

    with pytest.raises(ValueError, match="RUN_FOLDER_STALE"):  # the run of the old type
        RunInputs.open(run.output)
    assert main(pasted(said, "run")) == 0
    refused = RunInputs.open(run.output).resolve_request(Request(masks=(MaskRequest("Cells"),)))
    assert "A_MASK_UNCHECKED" in {item.code for item in refused.refusals}
    assert main(pasted(said, "masks")) == 0
    request = Request(masks=(MaskRequest("Cells"),))
    assert not RunInputs.open(run.output).resolve_request(request).refusals


def test_a_mask_declared_binary_that_holds_several_values_is_said_at_once(described, capsys):
    """One mask is read, the warning's command corrects the type, and 0/255 gives no warning."""
    run, masks = described
    first, *others = sorted((masks / "Cells").rglob("*.tif"))
    asked = ["declare-masks", "--output", str(run.output), "--masks", str(masks), "--type"]
    labels = np.zeros((16, 20), np.uint16)
    labels[:3, :3], labels[5:8, 5:8] = 1, 2
    tifffile.imwrite(first, (labels > 0) * np.uint8(255), metadata={"axes": "YX"})
    assert main([*asked, "Cells=binary"]) == 0
    assert "Warning" not in capsys.readouterr().out
    tifffile.imwrite(first, labels, metadata={"axes": "YX"})
    for path in others:  # never opened here
        path.write_bytes(b"not a TIFF")
    assert main([*asked, "Cells=binary"]) == 0
    said = capsys.readouterr().out
    name = first.relative_to(masks).as_posix()
    assert f"Warning: {name} holds the values 1, 2, but a binary mask holds 0 and one other" in said
    assert main(pasted(said, "declare-masks")) == 0
    said = capsys.readouterr().out
    assert "Cells was binary and is now instances" in said and "Warning" not in said


def test_only_the_representation_is_changed_on_purpose_never_the_id(described):
    run, _ = described
    declare_masks(run.output, [MaskDeclaration("nuclei-mask", "binary", "nuclei")])
    done = declare_masks(run.output, {"nuclei-mask": "instances"}, change_type=True)
    assert done.added == () and done.changed == (("nuclei", "binary", "instances"),)
    with pytest.raises(MaskDeclarationRefused) as refused:
        other = MaskDeclaration("nuclei-mask", "instances", "other")
        declare_masks(run.output, [other], change_type=True)
    assert refused.value.codes == ("mask_already_declared",) and not refused.value.changeable


def test_a_misspelt_mask_folder_is_said_and_no_other_types_id_is_proposed(described, capsys):
    """``Cell`` beside the folders Cells and Nuclei: before, the ID ``Nuclei`` was proposed."""
    run, masks = described
    shutil.copytree(masks / "Cells", masks / "Nuclei")
    before = (run.output / DESCRIPTION_FILENAME).read_bytes()
    asked = ["declare-masks", "--output", str(run.output), "--type", "Cell=instances"]
    asked += ["--type", "Nuclei=instances"]
    assert main([*asked, "--masks", str(masks)]) == 1
    said = capsys.readouterr().out
    assert "There is no folder 'Cell'" in said
    assert "The folders there are: Cells, Nuclei." in said
    assert ":Nuclei" not in said and "Nothing was written" in said
    assert (run.output / DESCRIPTION_FILENAME).read_bytes() == before

    assert main(asked) == 1  # without the masks folder: an ID of its own, from its own name
    said = capsys.readouterr().out
    assert ":Nuclei" not in said and "Cell=instances:Cell_mask" in said
    # a misspelt name that is a valid ID is declared as before, with a warning
    asked = ["declare-masks", "--output", str(run.output), "--masks", str(masks)]
    assert main([*asked, "--type", "Celsl=instances"]) == 0
    assert "Warning: There is no folder 'Celsl'" in capsys.readouterr().out


@pytest.mark.parametrize("name", ["Cell", "nuclei-mask", "1st", "é", "in"])
def test_the_example_id_is_valid_and_free(name):
    used = {"Nuclei"}
    base, _ = with_declared_masks(clean_description(1), [MaskDeclaration("Nuclei", "instances")])
    for _ in range(3):
        with pytest.raises(MaskDeclarationRefused) as refused:
            with_declared_masks(base, [MaskDeclaration(name, "binary")])
        example = shlex.split(str(refused.value).split("--type ")[1].splitlines()[0])[0]
        given = parse_type(example.removesuffix("."))
        assert given.source_type == name and given.mask_id not in used
        used.add(given.mask_id)
        taken = MaskDeclaration(f"other{len(used)}", "binary", given.mask_id)
        base, _ = with_declared_masks(base, [taken])


def test_the_next_commands_name_the_experiment_beside_its_default_output_folder(
    described, tmp_path, monkeypatch, capsys
):
    """Before the first run nothing records the experiment, but the default folder's name does."""
    run, masks = described
    (tmp_path / "my images").mkdir()
    shutil.copytree(run.experiment, tmp_path / "my images/exp 1")
    output = tmp_path / "my images/exp 1_MorphoBricks_Preprocessing"
    output.mkdir()
    shutil.copy2(run.output / DESCRIPTION_FILENAME, output)
    monkeypatch.chdir(tmp_path)
    asked = ["declare-masks", "--type", "Cells=instances", "--masks", str(masks), "--output"]
    assert main([*asked, os.path.join("my images", output.name)]) == 0
    said = capsys.readouterr().out
    assert "EXPERIMENT" not in said
    assert pasted(said, "run")[1] == os.path.join("my images", "exp 1")
    assert main(pasted(said, "run")) == 0 and main(pasted(said, "masks")) == 0

    other = output.rename(tmp_path / "elsewhere")  # not known: said before the commands
    shutil.rmtree(other)
    other.mkdir()
    shutil.copy2(run.output / DESCRIPTION_FILENAME, other)
    capsys.readouterr()
    assert main([*asked, "elsewhere"]) == 0
    said = capsys.readouterr().out
    assert "These commands do not work as they are: first replace EXPERIMENT" in said
