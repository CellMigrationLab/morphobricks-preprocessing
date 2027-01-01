"""Command-line gaps a new user met before the next brick (v0.10.1).

1. Fast ``describe`` with images fewer than three folder levels deep (``condition/img.tif``,
   an image in the experiment folder itself).
2. ``describe --rgb-header-override``: RGB TIFFs whose header says ``minisblack``.
3. ``check`` reports an undeclared mask type as ``run`` refuses it; ``declare-masks`` names
   the right next commands.
4. Fast ``describe`` lists open questions only while some remain.
5. ``check`` and ``run`` suggest ``rgb`` for RGB OME-Zarr copies the description declares rgb.
6. ``convert --store ome-zarr``.
"""

from __future__ import annotations

import numpy as np
import pytest
import tifffile

from morphobricks_preprocessing.cli import main
from morphobricks_preprocessing.description import description_from_bytes
from morphobricks_preprocessing.description_file import DESCRIPTION_FILENAME
from morphobricks_preprocessing.mask_declare import declared_types
from morphobricks_preprocessing.run.description_run import load_description
from zarr_tree import needs_zarr3

DAY = "2026-12-03"
YES = ["--accept-ids", "--comparable", "--confirmed-on", DAY]
CHANNELS = ["--channels", "DNA,ACTIN", "--image-type", "channels", *YES]
COLOUR = ["--channels", "R,G,B", "--image-type", "rgb", *YES]


def _ome(path, names=("DAPI", "Phalloidin")):
    path.parent.mkdir(parents=True, exist_ok=True)
    tifffile.imwrite(
        path,
        np.zeros((len(names), 8, 8), np.uint8),
        ome=True,
        photometric="minisblack",
        metadata={"axes": "CYX", "Channel": {"Name": list(names)}},
    )


def _scanner(path, colour="minisblack"):
    """Write an H&E-like TIFF: R, G and B interleaved, the header saying ``colour``."""
    path.parent.mkdir(parents=True, exist_ok=True)
    pixels = np.random.default_rng(0).integers(0, 255, (8, 8, 3), dtype=np.uint8)
    tifffile.imwrite(
        path, pixels, photometric=colour, planarconfig="contig", metadata={"axes": "YXS"}
    )


def _units(out):
    published = description_from_bytes((out / DESCRIPTION_FILENAME).read_bytes())
    return {
        (cid, rid, tid): unit
        for rid, repeat in published.repeats.items()
        for cid, member in repeat.members.items()
        for tid, unit in member.technical_repeats.items()
    }


# --- 1. Images fewer than three levels deep -----------------------------------------------


def test_fast_describe_publishes_images_directly_in_condition_folders(tmp_path, capsys):
    root, out = tmp_path / "exp", tmp_path / "out"
    for condition in ("condition_x", "condition_y"):
        _ome(root / condition / "img.ome.tif")
    assert main(["describe", str(root), "--output", str(out), *CHANNELS, "--publish"]) == 0
    text = capsys.readouterr().out
    assert "tagged unit condition_x / single / single, header names ['DAPI', 'Phalloidin']" in (
        text
    )
    published = description_from_bytes((out / DESCRIPTION_FILENAME).read_bytes())
    assert published.channels["DNA"].header_names == ("DAPI",)  # the tagged image was found
    assert set(_units(out)) == {
        ("condition_x", "single", "single"),
        ("condition_y", "single", "single"),
    }


def test_fast_describe_publishes_one_ome_zarr_in_the_experiment_folder(tmp_path, capsys):
    from zarr_tree import write_ngff

    root, out = tmp_path / "exp", tmp_path / "out"
    write_ngff(root / "mosaic.zarr", np.zeros((2, 8, 8), np.uint8), axes="cyx")
    assert main(["describe", str(root), "--output", str(out), *CHANNELS, "--publish"]) == 0
    assert "tagged unit single / single / single" in capsys.readouterr().out
    assert set(_units(out)) == {("single", "single", "single")}


# --- 2. The RGB header override -------------------------------------------------------------


def _scanner_tree(root):
    for path in ("tumour/core1.tif", "tumour/core2.tif", "normal/core3.tif"):
        _scanner(root / path)
    return root


def test_a_minisblack_rgb_contradiction_names_the_describe_option(tmp_path, capsys):
    root, out = _scanner_tree(tmp_path / "exp"), tmp_path / "out"
    assert main(["describe", str(root), "--output", str(out), *COLOUR, "--publish"]) == 1
    text = capsys.readouterr().out
    assert "R_FAST_LAYOUT_CONTRADICTION" in text or "contradict the experiment" in text
    assert "--rgb-header-override FOLDER" in text  # describe's own line
    assert text.count("declare the RGB header override") == 1  # the action, once
    assert text.count("On the command line: describe again with --rgb-header-override") == 1
    assert not (out / DESCRIPTION_FILENAME).exists()


def test_an_image_the_override_cannot_lift_gets_no_override_hint(tmp_path, capsys):
    root, out = tmp_path / "exp", tmp_path / "out"
    _scanner(root / "a" / "x.tif")
    path = root / "b" / "y.tif"  # four interleaved samples: never R, G and B
    path.parent.mkdir(parents=True)
    tifffile.imwrite(
        path,
        np.zeros((8, 8, 4), np.uint8),
        photometric="minisblack",
        planarconfig="contig",
        metadata={"axes": "YXS"},
    )
    command = ["describe", str(root), "--output", str(out), *COLOUR, "--publish"]
    assert main([*command, "--rgb-header-override"]) == 1
    text = capsys.readouterr().out
    assert "R_RGB_OVERRIDE_NOT_THREE_SAMPLES" in text or "not three interleaved" in text
    assert "declare the RGB header override" not in text and "On the command line" not in text


def test_the_texts_run_shares_never_name_the_describe_option(tmp_path):
    from morphobricks_preprocessing.description_run_text import physical_issue
    from morphobricks_preprocessing.physical_unit import (
        IMAGE_TYPE_CONTRADICTS_HEADER,
        PhysicalIssue,
    )

    issue = PhysicalIssue(IMAGE_TYPE_CONTRADICTS_HEADER, None, "a.tif", "a", None, "x")
    text = physical_issue(issue).message + physical_issue(issue).action
    assert "--rgb-header-override" not in text


def test_rgb_header_override_for_every_unit_is_recorded_as_the_notebook_records_it(tmp_path):
    root, out = _scanner_tree(tmp_path / "exp"), tmp_path / "out"
    command = ["describe", str(root), "--output", str(out), *COLOUR, "--publish"]
    assert main([*command, "--rgb-header-override"]) == 0
    units = _units(out)
    assert {u.rgb_header_override for u in units.values()} == {True}
    assert {(u.image_type, u.channels_from) for u in units.values()} == {("rgb", "experiment")}
    data = (out / DESCRIPTION_FILENAME).read_text()
    assert data.count("rgb_header_override = true") == 2


def test_rgb_header_override_per_folder_names_only_that_unit(tmp_path, capsys):
    root, out = tmp_path / "exp", tmp_path / "out"
    _scanner(root / "tumour" / "core1.tif")
    _scanner(root / "normal" / "core3.tif", colour="rgb")  # its header says colour
    command = ["describe", str(root), "--output", str(out), *COLOUR, "--publish"]
    assert main([*command, "--rgb-header-override", "tumour/"]) == 0
    units = _units(out)
    assert units["tumour", "single", "single"].rgb_header_override is True
    assert units["normal", "single", "single"].rgb_header_override is None


def test_rgb_header_override_refuses_an_unknown_folder_and_a_channel_list(tmp_path, capsys):
    root, out = _scanner_tree(tmp_path / "exp"), tmp_path / "out"
    command = ["describe", str(root), "--output", str(out), *YES, "--publish"]
    colour = ["--channels", "R,G,B", "--image-type", "rgb"]
    assert main([*command, *colour, "--rgb-header-override", "tumor"]) == 1
    text = capsys.readouterr().out
    assert "--rgb-header-override tumor: not an acquisition folder" in text
    assert "normal, tumour" in text
    channels = ["--channels", "A,B,C", "--image-type", "channels"]
    assert main([*command, *channels, "--rgb-header-override"]) == 1
    assert "for a colour (RGB) list only" in capsys.readouterr().out
    assert not out.exists()


def test_rgb_header_override_without_channels_says_what_is_missing(tmp_path, capsys):
    root, out = _scanner_tree(tmp_path / "exp"), tmp_path / "out"
    assert main(["describe", str(root), "--output", str(out), "--rgb-header-override"]) == 1
    assert "add --channels R,G,B --image-type rgb" in capsys.readouterr().out
    assert not out.exists()


def test_rgb_header_override_in_strict_mode_or_on_a_published_file_is_refused(tmp_path, capsys):
    root, out = _scanner_tree(tmp_path / "exp"), tmp_path / "out"
    command = ["describe", str(root), "--output", str(out)]
    assert main([*command, "--strict", "--rgb-header-override"]) == 1
    assert "statement of a new fast-mode description" in capsys.readouterr().out
    assert main([*command, *COLOUR, "--rgb-header-override", "--publish"]) == 0
    capsys.readouterr()
    assert main([*command, "--rgb-header-override"]) == 1
    assert "statement of a new fast-mode description" in capsys.readouterr().out


def test_rgb_header_override_refuses_every_acquisition_and_folders_together(tmp_path, capsys):
    root, out = _scanner_tree(tmp_path / "exp"), tmp_path / "out"
    command = ["describe", str(root), "--output", str(out), *COLOUR, "--publish"]
    assert main([*command, "--rgb-header-override", "--rgb-header-override", "tumor"]) == 1
    assert "give one or the other" in capsys.readouterr().out
    assert not out.exists()


# --- 3. Masks: check as run, declare-masks' next commands -----------------------------------


def _labelled(tmp_path):
    from zarr_tree import write_labels, write_ngff

    root, out = tmp_path / "exp", tmp_path / "out"
    for condition in ("a", "b"):
        image = write_ngff(root / condition / "img.zarr", np.zeros((2, 8, 8), np.uint8), "cyx")
        labels = np.zeros((8, 8), np.uint8)
        labels[2:5, 2:5] = 1
        write_labels(image, {"cells": labels}, axes="yx")
    assert main(["describe", str(root), "--output", str(out), *CHANNELS, "--publish"]) == 0
    return root, out


def test_check_reports_an_undeclared_ome_zarr_label_mask_as_run_refuses_it(tmp_path, capsys):
    root, out = _labelled(tmp_path)
    capsys.readouterr()
    assert main(["check", str(root), "--output", str(out)]) == 1
    checked = capsys.readouterr().out
    assert main(["run", str(root), "--output", str(out)]) == 1
    ran = capsys.readouterr().out
    message = (
        "The mask type 'cells' was found but has not been declared. Choose how its pixel "
        "values should be interpreted."
    )
    # Every representation is offered with what it means; none is guessed from the name.
    action = (
        "If every object has its own positive label, declare it as instance labels (replacing "
        "OUTPUT with your output folder):\n"
        "    morphobricks-preprocessing declare-masks --output OUTPUT --type cells=instances\n"
    )
    for text in (checked, ran):
        assert message in text and action in text
        assert "declare-masks --output OUTPUT --ignore cells" in text  # owner, 4 Dec 2026
        assert "For a foreground/background mask, use cells=binary instead." in text
        assert "For labels grouping several objects, use cells=parent_labels." in text
    assert "beside the images" not in checked  # masks live in a masks folder, never there
    import json

    report = json.loads((out / "discovery_report.json").read_text())
    assert "R_MASK_TYPE_NOT_DECLARED" in json.dumps(report)  # the check's report records it


def test_an_undeclared_mask_type_with_a_space_is_quoted_in_the_fix():
    from morphobricks_preprocessing.description_run_text import physical_issue
    from morphobricks_preprocessing.physical_check import MASK_TYPE_NOT_DECLARED
    from morphobricks_preprocessing.physical_unit import PhysicalIssue
    from morphobricks_preprocessing.shell_words import quote_word as q  # the system's quoting

    issue = physical_issue(PhysicalIssue(MASK_TYPE_NOT_DECLARED, None, detail="Cell outlines"))
    assert f"--type {q('Cell outlines=instances')}" in issue.action
    assert f"--ignore {q('Cell outlines')}" in issue.action
    assert f"use {q('Cell outlines=binary')}" in issue.action
    named = physical_issue(
        PhysicalIssue(MASK_TYPE_NOT_DECLARED, None, detail="cells"), "/data/my out"
    )
    assert f"declare-masks --output {q('/data/my out')} --type cells=instances" in named.action
    assert "OUTPUT" not in named.action


def test_declare_masks_ignore_skips_a_label_image_and_the_run_records_it(tmp_path, capsys):
    import json

    from morphobricks_preprocessing.run_inputs import RunInputs

    root, out = _labelled(tmp_path)
    capsys.readouterr()
    assert main(["declare-masks", "--output", str(out), "--ignore", "cells"]) == 0
    text = capsys.readouterr().out
    assert "Mask types the runs skip (ignored_masks.toml): cells." in text
    assert (out / "ignored_masks.toml").read_text() == (
        "# Mask types and OME-Zarr label images the runs of this output folder skip.\n"
        "# Written by declare-masks --ignore; declare a type to use it again.\n"
        'version = 1\nignore = ["cells"]\n'
    )
    assert main(["declare-masks", "--output", str(out), "--ignore", "cells"]) == 0
    assert "Already skipped" in capsys.readouterr().out  # a retry writes nothing
    assert main(["check", str(root), "--output", str(out)]) == 0
    assert main(["run", str(root), "--output", str(out)]) == 0
    capsys.readouterr()
    manifest = json.loads((out / "run_manifest.json").read_text())
    assert manifest["ignored_masks"]["types"] == ["cells"]
    run = RunInputs.open(out)  # the label images are skipped, not unrecorded
    assert run.manifest.masks is None or not run.manifest.masks.get("files")
    # The list changed after the run: the run folder is stale until preprocessing runs again.
    (out / "ignored_masks.toml").write_text('version = 1\nignore = ["cells", "other"]\n')
    with pytest.raises(ValueError, match="RUN_FOLDER_STALE|ignored_masks.toml"):
        RunInputs.open(out)


def test_declaring_an_ignored_type_takes_it_off_the_list_and_both_at_once_is_refused(
    tmp_path, capsys
):
    root, out = _labelled(tmp_path)
    capsys.readouterr()
    assert main(["declare-masks", "--output", str(out), "--ignore", "cells"]) == 0
    capsys.readouterr()
    both = ["declare-masks", "--output", str(out), "--type", "cells=instances"]
    assert main([*both, "--ignore", "cells"]) == 1
    assert "a declared mask type is not ignored" in capsys.readouterr().out
    assert main(both) == 0
    assert "none (the file was removed)" in capsys.readouterr().out
    assert not (out / "ignored_masks.toml").exists()
    assert main(["run", str(root), "--output", str(out)]) == 0  # cells is used now
    assert main(["declare-masks", "--output", str(out)]) == 1
    assert "Give at least one --type" in capsys.readouterr().out


def test_without_comparable_the_blocker_points_to_the_notebook(tmp_path, capsys):
    # Review of v0.10.1: a repeat that is not comparable has no command-line answer.
    root, out = tmp_path / "exp", tmp_path / "out"
    _ome(root / "CTRL" / "rep1" / "img.ome.tif")
    command = ["describe", str(root), "--output", str(out), "--channels", "DNA,ACTIN"]
    rest = ["--image-type", "channels", "--accept-ids", "--confirmed-on", DAY, "--publish"]
    assert main([*command, *rest]) == 1
    printed = capsys.readouterr().out
    assert "--comparable" in printed and "Check and save card" in printed
    assert not (out / DESCRIPTION_FILENAME).exists()


def test_a_refused_ignore_declares_nothing_given_with_type(tmp_path, capsys):
    # Review of v0.10.1: --type was published and then --ignore refused, leaving half a change.
    _, out = _labelled(tmp_path)
    found, _ = load_description(out)
    before = (out / DESCRIPTION_FILENAME).read_bytes() if found is not None else None
    capsys.readouterr()
    command = ["declare-masks", "--output", str(out), "--type", "cells=instances"]
    assert main([*command, "--ignore", "bad/name"]) == 1
    assert "Nothing was written." in capsys.readouterr().out
    after = (out / DESCRIPTION_FILENAME).read_bytes() if found is not None else None
    assert after == before and "cells" not in declared_types(out)
    assert not (out / "ignored_masks.toml").exists()


def test_an_invalid_ignore_file_stops_check_and_run(tmp_path, capsys):
    root, out = _labelled(tmp_path)
    capsys.readouterr()
    (out / "ignored_masks.toml").write_text('version = 2\nignore = ["cells"]\n')
    assert main(["check", str(root), "--output", str(out)]) == 1
    checked = capsys.readouterr().out
    assert "The ignored-mask list cannot be read" in checked
    # declare-masks reads the list first, so the fix moves the file out before recreating it.
    assert "Move ignored_masks.toml out of the output folder and keep it as a backup" in checked
    assert f"declare-masks --output {out.as_posix()} --ignore TYPE" in checked
    assert main(["declare-masks", "--output", str(out), "--ignore", "x"]) == 1
    refused = capsys.readouterr().out
    assert "this release reads version 1" in refused
    assert "Move ignored_masks.toml out of the output folder" in refused
    (out / "ignored_masks.toml").rename(tmp_path / "ignored_masks.toml.bak")  # as it says
    assert main(["declare-masks", "--output", str(out), "--ignore", "cells"]) == 0
    assert main(["check", str(root), "--output", str(out)]) == 0


def test_declare_masks_without_a_masks_folder_names_no_placeholder_folder(tmp_path, capsys):
    root, out = _labelled(tmp_path)
    capsys.readouterr()
    assert main(["declare-masks", "--output", str(out), "--type", "cells=instances"]) == 0
    text = capsys.readouterr().out
    assert f"morphobricks-preprocessing run EXPERIMENT --output {out}\n" in text
    assert f"morphobricks-preprocessing masks EXPERIMENT --output {out}\n" in text
    assert "--masks MASKS" not in text and "OME-Zarr label images" in text
    assert main(["check", str(root), "--output", str(out)]) == 0
    assert main(["run", str(root), "--output", str(out)]) == 0  # now recorded
    capsys.readouterr()
    assert main(["declare-masks", "--output", str(out), "--type", "cells=instances"]) == 0
    text = capsys.readouterr().out
    assert f"morphobricks-preprocessing run --output {out}\n" in text  # the recorded experiment


@pytest.mark.parametrize("command", ["check", "run", "masks"])
def test_a_drive_or_root_folder_without_output_is_refused_with_its_code(tmp_path, capsys, command):
    # Review of #640: default_output_folder raised "has an empty name" for C:\ or /.
    assert main([command, tmp_path.anchor]) == 1
    said = capsys.readouterr().out
    assert "is a drive or root folder" in said and "(output_folder_needed)" in said
    assert "--output" in said


def test_declare_masks_with_a_masks_folder_names_it(tmp_path, capsys):
    from morphobricks_preprocessing.cli_declare_masks import next_commands
    from morphobricks_preprocessing.shell_words import quote_word  # the system's quoting

    lines = next_commands(str(tmp_path / "out"), str(tmp_path / "my masks"))
    run_line = next(line for line in lines if "morphobricks-preprocessing run" in line)
    assert run_line.endswith(f"--masks {quote_word(str(tmp_path / 'my masks'))}")
    assert all("Add --masks" not in line for line in lines)


# --- 4. Open questions in fast mode ---------------------------------------------------------


def test_fast_describe_lists_open_questions_only_while_some_remain(tmp_path, capsys):
    root, out = tmp_path / "exp", tmp_path / "out"
    for condition in ("CTRL", "DrugA"):
        _ome(root / condition / "rep1" / "img.ome.tif")
    assert main(["describe", str(root), "--output", str(out), *CHANNELS, "--publish"]) == 0
    text = capsys.readouterr().out
    assert "answered by you, in the notebook" not in text
    assert "open questions are answered by your options" in text
    partial = ["--channels", "DNA,ACTIN", "--image-type", "channels", "--accept-ids"]
    assert main(["describe", str(root), "--output", str(tmp_path / "o2"), *partial]) == 0
    text = capsys.readouterr().out
    assert "1 open question (answer them with --comparable and --confirmed-on" in text
    assert "confirm, only if it is true, that the samples of repeat rep1" in text
    assert "choose the ID" not in text  # --accept-ids answered those


def test_an_id_with_no_proposal_stays_open_under_accept_ids(tmp_path, capsys):
    root = tmp_path / "exp"
    for condition in ("files", "DrugB"):  # files is no ID: nothing is proposed
        _ome(root / condition / "rep1" / "img.ome.tif")
    command = ["describe", str(root), "--output", str(tmp_path / "out"), *CHANNELS]
    assert main(command) in (0, 1)
    text = capsys.readouterr().out
    assert "are answered by your options" not in text
    assert "1 open question (answer them with --id FOLDER=ID, or in the notebook)" in text
    assert "needs another identifier because 'files' is reserved" in text
    assert "add --id files=files_1" in text and "<ID>" not in text


# --- 4b. describe --id FOLDER=ID (owner, 4 December 2026) ----------------------------------


def test_describe_id_names_a_forbidden_folder_and_publishes(tmp_path, capsys):
    root, out = tmp_path / "exp", tmp_path / "out"
    for condition in ("control", "DrugA"):  # control is a forbidden ID: no proposal
        _ome(root / condition / "rep1" / "img.ome.tif")
    command = ["describe", str(root), "--output", str(out), *CHANNELS, "--publish"]
    assert main(command) == 1
    text = capsys.readouterr().out
    assert "answer them with --id FOLDER=ID, or in the notebook" in text
    assert "--accept-ids, " not in text.split("open question")[1].split("\n")[0]
    assert "The condition folder 'control' needs another identifier because 'control' is" in text
    assert "Keep the folder name and add --id control=ctrl" in text and "<ID>" not in text
    assert not (out / DESCRIPTION_FILENAME).exists()
    assert main([*command, "--id", "control=ctrl"]) == 0
    assert "Experiment description saved to" in capsys.readouterr().out
    published = description_from_bytes((out / DESCRIPTION_FILENAME).read_bytes())
    assert published.conditions["ctrl"].source_folder == "control"
    assert set(published.conditions) == {"ctrl", "DrugA"}


def test_describe_id_refuses_what_the_notebook_refuses_and_names_the_option(tmp_path, capsys):
    root, out = tmp_path / "exp", tmp_path / "out"
    for condition in ("control", "DrugA"):
        _ome(root / condition / "rep1" / "img.ome.tif")
    base = ["describe", str(root), "--output", str(out), *CHANNELS, "--publish"]
    for given, said in [
        (
            "control=files",
            "This name is reserved. Choose another identifier (E_FORBIDDEN_FIELD). For "
            "example: --id control=ctrl",
        ),
        ("control=druga", "only in upper/lower case. Choose a distinct identifier"),
        ("control=DrugA", "already been used for another entry. Choose an unused identifier"),
        ("nowhere=x", "'nowhere' is not a condition, biological-repeat or technical-repeat"),
        ("control", "write it as FOLDER=ID"),
    ]:
        extra = ["--id", "DrugA=DrugA"] if given.endswith(("druga", "DrugA")) else []
        assert main([*base, *extra, "--id", given]) == 1, given
        text = capsys.readouterr().out
        assert "Nothing was written. These IDs cannot be used:" in text
        assert said in text, (given, text)
        assert not out.exists()


def test_describe_id_without_channels_shows_the_named_id(tmp_path, capsys):
    root = tmp_path / "exp"
    _ome(root / "control" / "rep1" / "img.ome.tif")
    out = tmp_path / "out"
    assert main(["describe", str(root), "--output", str(out), "--id", "control=ctrl"]) == 0
    text = capsys.readouterr().out
    assert "control: ID 'ctrl' (yours, --id)" in text
    assert "condition control" not in text  # its question is answered


def test_describe_id_needs_the_level_for_a_label_of_two_levels(tmp_path, capsys):
    root, out = tmp_path / "exp", tmp_path / "out"
    _ome(root / "a" / "rep1" / "a" / "img.ome.tif")
    _ome(root / "b" / "rep1" / "a" / "img.ome.tif")
    base = ["describe", str(root), "--output", str(out), *CHANNELS, "--publish"]
    assert main([*base, "--id", "a=A1"]) == 1
    text = capsys.readouterr().out
    assert "the name 'a' occurs at more than one folder level. Specify which level" in text
    assert "--id condition:a=A1 or --id technical:a=A1" in text
    assert main([*base, "--id", "condition:a=A1"]) == 0
    published = description_from_bytes((out / DESCRIPTION_FILENAME).read_bytes())
    assert published.conditions["A1"].source_folder == "a"


def test_describe_id_is_refused_for_a_published_or_strict_description(tmp_path, capsys):
    root, out = tmp_path / "exp", tmp_path / "out"
    _ome(root / "CTRL" / "rep1" / "img.ome.tif")
    assert (
        main(["describe", str(root), "--output", str(tmp_path / "s"), "--strict", "--id", "CTRL=c"])
        == 1
    )
    assert "--id names the IDs of a new fast-mode description" in capsys.readouterr().out
    assert main(["describe", str(root), "--output", str(out), *CHANNELS, "--publish"]) == 0
    capsys.readouterr()
    assert main(["describe", str(root), "--output", str(out), "--id", "CTRL=c"]) == 1
    assert "--id names the IDs of a new fast-mode description" in capsys.readouterr().out


def test_describe_refuses_fast_options_that_would_change_a_published_description(tmp_path, capsys):
    # Independent review of v0.10.1: --channels and the other fast-mode statements were ignored
    # for a published description, so a changed channel list looked accepted.
    root, out = tmp_path / "exp", tmp_path / "out"
    _ome(root / "CTRL" / "rep1" / "img.ome.tif")
    assert main(["describe", str(root), "--output", str(out), *CHANNELS, "--publish"]) == 0
    before = (out / DESCRIPTION_FILENAME).read_bytes()
    capsys.readouterr()
    changed = ["--channels", "DNA,TUBULIN", *CHANNELS[2:]]
    assert main(["describe", str(root), "--output", str(out), *changed, "--publish"]) == 1
    printed = capsys.readouterr().out
    assert "--channels" in printed and "would change the published description" in printed
    assert (out / DESCRIPTION_FILENAME).read_bytes() == before
    assert main(["describe", str(root), "--output", str(out), "--publish"]) == 0


# --- 5. and 6. RGB as OME-Zarr: convert --store ome-zarr, then the suggestion ---------------


@needs_zarr3
def test_convert_store_ome_zarr_writes_every_image_as_ome_zarr(tmp_path, capsys):
    pytest.importorskip("zarr")
    src, copies = tmp_path / "src", tmp_path / "copies"
    for condition in ("a", "b"):
        _scanner(src / condition / "img.tif", colour="rgb")
    command = ["convert", str(src), "--to", str(copies), "--axes", "YXC", "--store", "ome-zarr"]
    assert main(command) == 0
    text = capsys.readouterr().out
    assert "written as OME-Zarr with your roles: 2 images" in text
    assert sorted(p.relative_to(copies).as_posix() for p in copies.rglob("*.ome.zarr")) == [
        "a/img.ome.zarr",
        "b/img.ome.zarr",
    ]
    out = tmp_path / "out"
    assert main(["describe", str(copies), "--output", str(out), *COLOUR, "--publish"]) == 0
    capsys.readouterr()
    assert main(["check", str(copies), "--output", str(out)]) == 0
    assert "Suggested image type: rgb, because the published description declares" in (
        capsys.readouterr().out
    )
    assert main(["run", str(copies), "--output", str(out)]) == 0
    assert "Image type: rgb\n" in capsys.readouterr().out
    import json

    assert json.loads((out / "run_manifest.json").read_text())["image_type"] == "rgb"


def test_convert_store_is_ome_tiff_by_default_and_refuses_another(tmp_path, capsys):
    src = tmp_path / "src"
    _scanner(src / "a" / "img.tif", colour="rgb")
    with pytest.raises(SystemExit):
        main(["convert", str(src), "--to", str(tmp_path / "c"), "--axes", "YXC", "--store", "x"])
    assert "invalid choice: 'x'" in capsys.readouterr().err


def test_the_suggestion_follows_only_a_description_declaring_every_unit_rgb():
    from types import SimpleNamespace as NS

    from morphobricks_preprocessing.image_type import declared_image_type

    def described(*types):
        units = {f"t{i}": NS(image_type=kind) for i, kind in enumerate(types)}
        return NS(repeats={"r": NS(members={"c": NS(technical_repeats=units)})})

    assert declared_image_type(described("rgb", "rgb")) == "rgb"
    assert declared_image_type(described("rgb", None)) is None
    assert declared_image_type(described()) is None
    assert declared_image_type(None) is None
