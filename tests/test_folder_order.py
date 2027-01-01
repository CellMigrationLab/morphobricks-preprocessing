"""Folders in the order repeat / condition give what condition / repeat gives (1 January 2027).

One made experiment is written in both orders, with the same images and masks. Everything after
the labels must be the same: the description, the design, every table and the report, apart from
the paths. The hint is tested on names of both kinds, and must stay silent on ordinary
condition-first folders.
"""

import csv
import html
import json
import os
import re
import shutil
from dataclasses import replace
from pathlib import Path

import numpy as np
import pytest
import tifffile

import morphobricks_preprocessing as mp
from morphobricks_preprocessing import consumer_describe
from morphobricks_preprocessing import workflow as wf
from morphobricks_preprocessing.cli import main
from morphobricks_preprocessing.dataset import biological_repeats
from morphobricks_preprocessing.dataset_folder import FolderAnswers, prepare_folder
from morphobricks_preprocessing.discovery import discover_experiment
from morphobricks_preprocessing.field_source import source_state
from morphobricks_preprocessing.folder_order import (
    CONDITION_FIRST,
    ORDER_FILENAME,
    REPEAT_FIRST,
    order_hint,
    order_text,
    read_order,
)
from morphobricks_preprocessing.image_bank import write_bank
from morphobricks_preprocessing.report import label_tree
from morphobricks_preprocessing.run.description_file import publish_description
from plane_table_rows import text_rows
from zarr_tree import zarr_major

DAY = "2026-12-31"
ORDERS = (CONDITION_FIRST, REPEAT_FIRST)
UNITS = (  # condition, repeat, wells; repeat_03 has no wells and more images, repeat_04 no treated
    *((c, r, ("A01", "A02")) for c in ("ctrl", "treated") for r in ("repeat_01", "repeat_02")),
    *((c, "repeat_03", ("",)) for c in ("ctrl", "treated")),
    ("ctrl", "repeat_04", ("",)),
)
DESCRIBE = ["--channels", "DNA,ACTIN", "--image-type", "channels", "--accept-ids", "--comparable"]
DESCRIBE += ["--confirmed-on", DAY, "--publish"]


def folder(order, condition, repeat, well=""):
    return Path(*((repeat, condition) if order == REPEAT_FIRST else (condition, repeat)), well)


def image(path, seed):
    path.parent.mkdir(parents=True, exist_ok=True)
    data = np.random.default_rng(seed).poisson(300 + 9 * seed, (2, 48, 48)).astype(np.uint16)
    metadata = {"axes": "CYX", "Channel": {"Name": ["DNA", "ACTIN"]}}
    metadata |= {f"PhysicalSize{a}": 0.5 for a in "XY"}
    tifffile.imwrite(path, data, ome=True, photometric="minisblack", metadata=metadata)


def mask(path, seed):
    path.parent.mkdir(parents=True, exist_ok=True)
    data = np.zeros((48, 48), np.uint16)
    data[4 : 14 + seed % 5, 4:20], data[28:40, 26:40] = 1, 2
    tifffile.imwrite(path, data, photometric="minisblack")


def more_images(condition, repeat):
    return (condition, repeat) == ("treated", "repeat_03")


def write(base, order, units=UNITS):
    """One experiment and its masks; the pixels depend on the labels, not on the order."""
    seed = 0
    for condition, repeat, wells in units:
        for well in wells:
            for name in [f"f{i + 1}" for i in range(10 if more_images(condition, repeat) else 2)]:
                seed += 1
                where = folder(order, condition, repeat, well)
                image(base / "exp" / where / f"{name}.ome.tif", seed)
                mask(base / "masks" / "Cells" / where / f"{name}.tif", seed)
    return base / "exp"


def describe(base, order, *more):
    asked = ["--folder-order", order] if order == REPEAT_FIRST else []
    return main(
        ["describe", str(base / "exp"), "--output", str(base / "out"), *DESCRIBE, *asked, *more]
    )


def run(base):
    out = str(base / "out")
    assert main(["declare-masks", "--output", out, "--type", "Cells=instances"]) == 0
    masks = ["--masks", str(base / "masks")]
    assert main(["run", str(base / "exp"), "--output", out, *masks]) == 0
    assert main(["masks", "--output", out]) == 0


@pytest.fixture(scope="module")
def both(tmp_path_factory):
    """The experiment in both orders, described, run and its masks checked on the command line."""
    made = {}
    for order in ORDERS:
        made[order] = tmp_path_factory.mktemp(order)
        write(made[order], order)
        assert describe(made[order], order) == 0
        run(made[order])
    return made


def same_paths(text, base):
    """``text`` with the folder of the test left out and its paths condition first."""
    text = text.replace(str(base), "")
    return re.sub(r"(repeat_0\d)/(ctrl|treated)\b", r"\2/\1", text)


def test_the_description_is_the_same_to_the_byte(both):
    a, b = (both[order] / "out" for order in ORDERS)
    for name in ("morphobricks.toml", "experiment_design.csv"):
        assert (a / name).read_bytes() == (b / name).read_bytes()
    assert not (a / ORDER_FILENAME).exists()  # nothing was stated
    assert read_order(b) == REPEAT_FIRST


def test_the_tables_and_masks_are_the_same(both):
    def rows(path, base):
        with open(path, newline="") as file:
            found = [{k: same_paths(v, base) for k, v in r.items()} for r in csv.DictReader(file)]
        return sorted(found, key=lambda row: sorted(row.items()))

    def planes(base):
        found = text_rows(base / "out" / "plane_histograms.parquet")
        return sorted(same_paths(json.dumps(row, default=str), base) for row in found)

    a, b = (both[order] for order in ORDERS)
    assert rows(a / "out/image_qc.csv", a) == rows(b / "out/image_qc.csv", b)
    assert planes(a) == planes(b)


def test_a_later_brick_reads_the_same_labels(both):
    def read(base):
        inputs = mp.RunInputs.open(base / "out")
        assert not inputs.resolve_request(mp.Request(channel_ids=("DNA",))).refusals
        manifest = mp.read_manifest(base / "out" / mp.MANIFEST_FILENAME)
        return sorted((*f.labels, same_paths(f.relative_path, base)) for f in manifest.files)

    first, second = (read(both[order]) for order in ORDERS)
    assert first == second
    assert {row[0] for row in second} == {"ctrl", "treated"}
    assert {row[2] for row in second} == {"A01", "A02", "single"}


def test_the_image_bank_has_the_same_labels(both, tmp_path):
    """Its table names the condition and the repeat; its images lie in the folders as they are."""
    if zarr_major() < 3:
        pytest.skip("the image bank is OME-NGFF 0.5")
    found = {}
    for order in ORDERS:
        output = Path(shutil.copytree(both[order] / "out", tmp_path / order))
        assert write_bank(output, 2**30) == []
        bank = mp.ImageBank.open(output)
        rows = bank.objects.to_pylist()
        for row in rows[::9]:
            named = folder(order, row["condition"], row["biological_repeat"])
            path = row["source_relative_path"]
            assert path.startswith(named.as_posix() + "/")
            assert (output / "image_bank" / path.replace(".ome.tif", ".ome.zarr")).is_dir()
            view = bank.read(path, object=(row["mask_type"], row["label_id"]))
            y0, y1, x0, x1 = view.bounds
            original = tifffile.imread(both[order] / "exp" / path)
            assert np.array_equal(view.pixels, original[:, y0:y1, x0:x1])
        rows = [{k: same_paths(str(v), both[order]) for k, v in row.items()} for row in rows]
        found[order] = sorted(rows, key=lambda row: sorted(row.items()))
    assert found[CONDITION_FIRST] == found[REPEAT_FIRST] and len(rows) > 40
    assert {row["condition"] for row in found[REPEAT_FIRST]} == {"ctrl", "treated"}


def test_the_report_says_the_same(both):
    def said(base):
        text = (base / "out/report.html").read_text(encoding="utf-8")
        text = re.sub(r"<(script|style)\b.*?</\1>|<svg\b.*?</svg>", "", text, flags=re.S)
        text = same_paths(html.unescape(re.sub(r"<[^>]+>", "\n", text)), base)
        text = re.sub(r"20\d\d-\d\d-\d\d[T ]\d\d:\d\d\S*( UTC)?|[0-9a-f]{12,}", "", text)
        text = text.replace(ORDER_FILENAME, "")
        return sorted(line.strip() for line in text.splitlines() if line.strip())

    first, second = (said(both[order]) for order in ORDERS)
    assert first == second
    assert any("most in treated, repeat_03" in line for line in second)


def test_the_findings_name_the_same_conditions(both):
    """In ``report_findings.json`` too, of an experiment that is not balanced."""

    def found(base):
        record = json.loads((base / "out/report_findings.json").read_text(encoding="utf-8"))
        listed = [*record["findings"], *record["others"]]
        return {f["code"]: (f["title"], f["conditions"]) for f in listed}

    first, second = (found(both[order]) for order in ORDERS)
    assert first == second
    assert second["unbalanced_images"][1] == ["treated"]
    assert "repeat_missing_conditions" in second


def test_the_folders_are_listed_by_their_labels(both):
    first, second = (mp.scan_dataset(both[o] / "exp", both[o] / "out").discovery for o in ORDERS)
    assert [leaf.labels for leaf in first.leaves] == [leaf.labels for leaf in second.leaves]


def test_the_order_is_a_record_of_the_run(both, tmp_path, monkeypatch):
    """The page lists the file, a live session sees it change, and it is put in place first."""
    out = both[REPEAT_FIRST] / "out"
    assert ORDER_FILENAME in (out / "report.html").read_text(encoding="utf-8")
    copy = Path(shutil.copytree(out, tmp_path / "out"))
    before = source_state(copy)
    (copy / ORDER_FILENAME).write_text(order_text(REPEAT_FIRST) + "\n")
    assert source_state(copy) != before

    placed, replace_file = [], os.replace

    def spy(source, target):
        placed.append(Path(target).name)
        replace_file(source, target)

    monkeypatch.setattr(os, "replace", spy)
    write(tmp_path, REPEAT_FIRST, UNITS[:1])
    shutil.rmtree(copy)
    assert describe(tmp_path, REPEAT_FIRST) == 0
    assert placed.index(ORDER_FILENAME) < placed.index("morphobricks.toml")


def test_a_second_run_reads_nothing_again(both):
    plan = mp.plan_preprocessing(both[REPEAT_FIRST] / "exp", both[REPEAT_FIRST] / "out")
    assert plan.ready, plan.problems
    again = mp.preprocess_dataset(plan)
    assert not again.read and len(again.unchanged) == 30


def test_python_states_it_once(tmp_path):
    root = write(tmp_path, REPEAT_FIRST, UNITS[:4])
    scan = mp.scan_dataset(root, tmp_path / "out", folder_order=REPEAT_FIRST)
    assert scan.ok and scan.draft.folder_order == REPEAT_FIRST
    assert all(len(repeat.members) == 2 for repeat in scan.draft.repeats.values())
    assert scan.open_questions  # the pairing is still asked
    answers = {"channels": ["DNA", "ACTIN"], "image_type": "channels", "accept_ids": True}
    unsaid = mp.FastStatements(**answers, comparable=False, confirmed_on=DAY)
    assert not mp.register_dataset(scan, unsaid).published
    said = replace(unsaid, comparable=True)
    assert mp.register_dataset(scan, said).published
    assert mp.scan_dataset(root, tmp_path / "out").discovery.folder_order == REPEAT_FIRST
    with pytest.raises(ValueError, match="condition_first or repeat_first"):
        mp.scan_dataset(root, folder_order="repeats")


def test_a_saved_draft_keeps_the_order(tmp_path):
    from morphobricks_preprocessing.run.draft_file import save_draft

    root = write(tmp_path, REPEAT_FIRST)
    draft = mp.scan_dataset(root, tmp_path / "out", folder_order=REPEAT_FIRST).draft
    save_draft(tmp_path / "out", draft, wf.DraftAnswers("absent", wf.SPEC_COMMIT))
    assert set(mp.scan_dataset(root, tmp_path / "out").draft.conditions) == {"ctrl", "treated"}


def test_an_experiment_described_before_is_read_as_before(tmp_path, capsys):
    """No file: condition first. The other order is then refused, and nothing changes."""
    write(tmp_path, CONDITION_FIRST, UNITS[:2])
    assert describe(tmp_path, CONDITION_FIRST) == 0
    before = {p: p.read_bytes() for p in (tmp_path / "out").iterdir() if p.is_file()}
    assert ORDER_FILENAME not in {p.name for p in before}
    capsys.readouterr()
    assert describe(tmp_path, REPEAT_FIRST) == 1
    assert "already described in this output folder with the order" in capsys.readouterr().out
    assert before == {p: p.read_bytes() for p in (tmp_path / "out").iterdir() if p.is_file()}
    run(tmp_path)


def test_condition_first_can_be_stated_later(tmp_path, capsys):
    """Said once for an experiment described before: kept, and the hint stops."""
    write(tmp_path, REPEAT_FIRST, UNITS[:4])  # read condition first, its names look like repeats
    check = ["check", str(tmp_path / "exp"), "--output", str(tmp_path / "out")]
    assert describe(tmp_path, CONDITION_FIRST) == 0
    capsys.readouterr()
    main(check)
    assert "look like biological repeats" in capsys.readouterr().out
    for said in ("The order of the folders is now kept too.", "Nothing was written."):
        assert describe(tmp_path, CONDITION_FIRST, "--folder-order", CONDITION_FIRST) == 0
        assert said in capsys.readouterr().out
        assert read_order(tmp_path / "out") == CONDITION_FIRST
    main(check)
    assert "look like biological repeats" not in capsys.readouterr().out


def test_a_misspelt_term_of_a_publication_is_refused(tmp_path):
    with pytest.raises(TypeError, match="write_desing"):
        publish_description(tmp_path, None, base_sha256="absent", write_desing=True)


def test_the_later_program_is_checked_in_the_same_order(tmp_path, monkeypatch):
    """Before the order is kept in the output folder, ``describe`` hands it on."""
    seen, check = [], consumer_describe.check_folder

    def spy(*args, **options):
        seen.append(check(*args, **options))
        return seen[-1]

    monkeypatch.setattr(consumer_describe, "check_folder", spy)
    write(tmp_path, REPEAT_FIRST, UNITS[:1])
    describe(tmp_path, REPEAT_FIRST, "--consumer", "toolx")
    assert seen and all(c.checked.discovery.folder_order == REPEAT_FIRST for c in seen)


def test_an_order_file_that_cannot_be_read_stops_the_check(tmp_path):
    root, out = write(tmp_path, REPEAT_FIRST, UNITS[:1]), tmp_path / "out"
    out.mkdir()
    for text in (order_text("other"), "version = 2\n", "not toml"):
        (out / ORDER_FILENAME).write_text(text)
        assert [i.code for i in discover_experiment(root, out).issues] == ["folder_order_invalid"]


def test_missing_levels(tmp_path):
    """Only repeats: one condition, ``single``. Some repeats with conditions: refused."""
    for repeat in ("repeat_01", "repeat_02"):
        image(tmp_path / "flat" / repeat / "f1.ome.tif", 1)
        image(tmp_path / "mixed" / repeat / "f1.ome.tif", 1)
    found = mp.scan_dataset(tmp_path / "flat", folder_order=REPEAT_FIRST)
    assert found.ok and set(found.draft.conditions) == {"single"}
    assert set(found.draft.repeats) == {"repeat_01", "repeat_02"}
    folders = [repeat.folder for repeat in biological_repeats(found.discovery)]
    assert folders == ["repeat_01", "repeat_02"]
    assert label_tree(found.discovery).count("condition and technical repeat: single") == 2
    image(tmp_path / "mixed/repeat_03/ctrl/f1.ome.tif", 1)
    found = mp.scan_dataset(tmp_path / "mixed", folder_order=REPEAT_FIRST)
    assert [issue.code for issue in found.issues if issue.is_error] == ["condition_folder_missing"]


def test_folders_and_images_added_later(tmp_path):
    """The same command adds a new day and a condition; a live image takes its labels."""
    write(tmp_path, REPEAT_FIRST, UNITS[:1])
    planned = ["--planned", "repeat_09/ctrl/A01"]
    assert describe(tmp_path, REPEAT_FIRST, *planned) == 0
    write(tmp_path, REPEAT_FIRST, UNITS[:3])
    assert (
        main(["describe", str(tmp_path / "exp"), "--output", str(tmp_path / "out"), *DESCRIBE]) == 0
    )
    assert main(["run", str(tmp_path / "exp"), "--output", str(tmp_path / "out")]) == 0
    images = ("repeat_01/treated/A01/f9.ome.tif", "repeat_09/ctrl/A01/f1.ome.tif")
    for index, new in enumerate(images):
        image(tmp_path / "exp" / new, 50 + index)
        made = wf.register_field(new, tmp_path / "out", tmp_path / f"live{index}", settle_seconds=0)
        entry = mp.read_manifest(made.output_folder / mp.MANIFEST_FILENAME).files[0]
        repeat, condition, well, _ = new.split("/")
        assert tuple(entry.labels) == (condition, repeat, well)
        assert read_order(made.output_folder) == REPEAT_FIRST


def test_ome_zarr_copies_keep_the_folders(tmp_path, capsys):
    pytest.importorskip("zarr")
    write(tmp_path, REPEAT_FIRST, UNITS[:4])
    assert describe(tmp_path, REPEAT_FIRST) == 0
    capsys.readouterr()
    copies, out = tmp_path / "copies", tmp_path / "out"
    asked = ["--output", str(out), "--axes", "CYX", "--store", "ome-zarr", "--to", str(copies)]
    assert main(["convert", str(tmp_path / "exp"), *asked]) == 0
    printed = capsys.readouterr().out
    assert "--folder-order repeat_first" in printed and "look like" not in printed
    scan = mp.scan_dataset(copies, tmp_path / "out2", folder_order=REPEAT_FIRST)
    assert scan.ok and set(scan.draft.conditions) == {"ctrl", "treated"}
    assert scan.discovery.images[0].endswith(".zarr")
    (out / ORDER_FILENAME).write_text("not toml [")
    assert main(["convert", str(tmp_path / "exp"), *asked[:-1], str(tmp_path / "more")]) == 1
    assert "Put the file back as it was. Nothing was written." in capsys.readouterr().err
    assert not (tmp_path / "more").exists()


def test_a_small_window_can_state_it(tmp_path):
    root = write(tmp_path, REPEAT_FIRST, UNITS[:3])
    answers = FolderAnswers(
        channels=["DNA", "ACTIN"],
        image_type="channels",
        accept_ids=True,
        comparable=True,
        confirmed_on=DAY,
        masks={"Cells": "instances"},
        folder_order=REPEAT_FIRST,
    )
    (tmp_path / "saved").mkdir()
    made = prepare_folder(root, tmp_path / "masks", answers, tmp_path / "saved", check=False)
    files = mp.read_manifest(made.output_folder / mp.MANIFEST_FILENAME).files
    assert {f.labels[0] for f in files} == {"ctrl", "treated"}


# --- The hint --------------------------------------------------------------------------------

REPEATS = ["repeat_01", "repeat_02", "repeat_03"]
REPEAT_FIRST_NAMES = [
    (REPEATS, ["ctrl", "treated"]),
    (["N1", "N2"], ["siCtrl", "siGene"]),
    (["2024-05-01", "2024-05-08"], ["WT", "KO"]),
    (["20240501", "20240508"], ["DMSO", "drug-25"]),
    (["12Mar2024", "19Mar2024"], ["ctrl", "KO"]),
    (["Biological_repeat_1", "Biological_repeat_2"], ["Condition_1", "Condition_2"]),
    (["BioRep1", "BioRep2"], ["Ctrl", "LatA"]),
    (["day1", "day2"], ["DMSO", "10nM"]),
    (["20240501_GJ", "20240508_EK"], ["ctrl", "KO"]),
    (["01", "02"], ["DMSO", "Y-27632"]),
    (["donorA", "donorB"], ["ctrl", "TGFb"]),
    (["patient_01", "patient_02"], ["tumour", "normal"]),
    (["1", "2", "3"], ["ctrl", "drug"]),
    (["Exp 1", "Exp 2"], ["0nM", "10nM", "100nM"]),
]
OTHER_NAMES = [  # condition first, or names that say nothing: no warning
    (["2021_04_26", "2021_06_07"], ["D07", "J20"]),  # a plate's days, then wells
    (["day1", "day7"], ["rep1", "rep2"]),  # time as the condition
    (["day1", "day7"], ["well_01", "well_02"]),
    (["day0", "day7"], ["HD01", "HD02"]),  # numbered samples
    (["WT", "KO"], ["ctrl", "drug"]),
    (["10nM", "100nM"], ["exp1", "exp2"]),
    (["D1", "D2"], ["1", "2"]),
    (["rep1", "rep2"], ["fov1", "fov2"]),
    (["Repeat_1", "Repeat_2"], ["Technical_repeat_1"]),
    (["images", "masks"], ["sample_ctrl", "sample_drug"]),
]


def hints(first, second, order=None):
    return order_hint([(a, b) for a in first for b in second], order)


@pytest.mark.parametrize(("repeats", "conditions"), REPEAT_FIRST_NAMES)
def test_the_hint_is_given_for_the_other_order_only(repeats, conditions):
    assert hints(repeats, conditions) and hints(conditions, repeats, REPEAT_FIRST)
    assert not hints(conditions, repeats) and not hints(repeats, conditions, REPEAT_FIRST)
    assert not hints(repeats, conditions, CONDITION_FIRST)  # stated: not asked again


@pytest.mark.parametrize(("first", "second"), OTHER_NAMES)
def test_no_false_alarm(first, second):
    assert not hints(first, second)


def test_repeats_without_all_their_conditions():
    pairs = [(r, c) for r in REPEATS for c in ("ctrl", "treated")]
    assert order_hint(pairs[:-1] + [("repeat_04", "ctrl"), ("repeat_04", "treated")], None)
    assert not order_hint([("repeat_01", "ctrl"), ("repeat_02", "treated")], None)


def test_the_hint_shows_both_readings_and_changes_nothing(tmp_path, capsys):
    root = write(tmp_path, REPEAT_FIRST, UNITS[:4])
    found = mp.scan_dataset(root)
    assert found.ok and set(found.draft.conditions) == {"repeat_01", "repeat_02"}
    (hint,) = [issue for issue in found.issues if issue.code == "folder_order_unsure"]
    assert not hint.is_error
    assert "read now as repeat_01 (condition) / ctrl (biological repeat)" in hint.message
    assert "read as repeat_01 (biological repeat) / ctrl (condition)" in hint.message
    assert "--folder-order repeat_first" in hint.action
    main(["describe", str(root), "--output", str(tmp_path / "out")])
    assert "look like biological repeats" in capsys.readouterr().out
    assert main(["describe", str(root), "--folder-order", REPEAT_FIRST]) == 0
    said = capsys.readouterr().out
    assert "look like biological repeats" not in said and "Confirm it only if that is true" in said


# --- The notebook ----------------------------------------------------------------------------


def test_the_notebook_keeps_an_order_for_its_experiment(tmp_path):
    """The default output folder is read too; another experiment starts with none chosen."""
    pytest.importorskip("ipywidgets")
    pytest.importorskip("matplotlib")
    from morphobricks_preprocessing.notebook_folder_inputs import open_copies
    from morphobricks_preprocessing.notebook_ui import PreprocessingNotebook

    root = write(tmp_path / "a", REPEAT_FIRST, UNITS[:4])
    other = write(tmp_path / "b", CONDITION_FIRST, UNITS[:4])
    assert main(["describe", str(root), *DESCRIBE, "--folder-order", REPEAT_FIRST]) == 0
    nb = PreprocessingNotebook(str(root))
    nb.steps()
    assert nb.folder_order.value == REPEAT_FIRST
    nb._quick_scan()
    assert {leaf.condition for leaf in nb._scan.leaves} == {"ctrl", "treated"}
    nb.folder.value = str(other)
    assert nb.folder_order.value == ""
    nb.scan_button.click()
    assert {leaf.condition for leaf in nb._scan.leaves} == {"ctrl", "treated"}
    nb.folder_order.value = REPEAT_FIRST
    nb.output.value = str(tmp_path / "out")  # the same experiment: still as chosen
    assert nb.folder_order.value == REPEAT_FIRST
    open_copies(nb, tmp_path / "copies", tmp_path / "out")
    assert nb.folder_order.value == REPEAT_FIRST


def test_the_notebook_never_keeps_a_refused_order(tmp_path):
    """Described without an order: the other one is refused, and choosing again goes back."""
    pytest.importorskip("ipywidgets")
    pytest.importorskip("matplotlib")
    from morphobricks_preprocessing.notebook_ui import PreprocessingNotebook

    root, out = write(tmp_path, CONDITION_FIRST, UNITS[:4]), tmp_path / "out"
    assert describe(tmp_path, CONDITION_FIRST) == 0
    nb = PreprocessingNotebook(str(root), output_folder=str(out))
    nb.steps()

    def check(order):
        nb.folder_order.value = order
        nb._quick_scan()
        nb.check_button.click()
        return [issue.code for issue in nb.preflight.issues if issue.is_error]

    kept = [(REPEAT_FIRST, None), ("", None), (REPEAT_FIRST, None)]
    kept += [(CONDITION_FIRST, CONDITION_FIRST), (REPEAT_FIRST, CONDITION_FIRST)]
    for order, then in kept:
        refused = ["folder_order_differs"] if order == REPEAT_FIRST else []
        assert (check(order), read_order(out)) == (refused, then)
    assert main(["check", str(root), "--output", str(out)]) == 0
    (out / ORDER_FILENAME).write_text("not toml [")
    assert check(CONDITION_FIRST) == ["folder_order_invalid"]
    assert "ValueError" not in nb.folder_status.value + nb.folder_issues.value


def test_an_order_chosen_before_the_folder_is_kept(tmp_path):
    pytest.importorskip("ipywidgets")
    pytest.importorskip("matplotlib")
    from morphobricks_preprocessing.notebook_ui import PreprocessingNotebook

    root = str(write(tmp_path, REPEAT_FIRST, UNITS[:4]))
    nb = PreprocessingNotebook()
    nb.steps()
    nb.folder_order.value = REPEAT_FIRST
    for typed in (root[:-2], root):
        nb.folder.value = typed
    nb._quick_scan()
    assert {leaf.condition for leaf in nb._scan.leaves} == {"ctrl", "treated"}


def test_the_notebook_asks_for_the_order(tmp_path):
    pytest.importorskip("ipywidgets")
    pytest.importorskip("matplotlib")
    from morphobricks_preprocessing.notebook_ui import PreprocessingNotebook

    root, out = write(tmp_path, REPEAT_FIRST, UNITS[:4]), tmp_path / "out"

    def opened():
        nb = PreprocessingNotebook(str(root), output_folder=str(out))
        nb.steps()
        nb.scan_button.click()
        return nb

    nb = opened()
    assert nb.folder_order.value == ""  # not chosen: condition first
    assert "look like biological repeats" in nb.scan_status.value
    nb.folder_order.value = REPEAT_FIRST
    assert nb.check_button.disabled  # the scan was of the other order
    nb.scan_button.click()
    assert "look like biological repeats" not in nb.scan_status.value
    nb.check_button.click()
    assert set(nb.draft.conditions) == {"ctrl", "treated"}
    nb.folder_order.value = CONDITION_FIRST  # a check of the other order is not kept
    assert nb.preflight is None
    nb.scan_button.click()
    assert "look like biological repeats" not in nb.scan_status.value  # stated: not asked again

    assert describe(tmp_path, REPEAT_FIRST) == 0
    again = opened()
    assert again.folder_order.value == REPEAT_FIRST  # as the output folder holds it
    again.check_button.click()
    assert set(again.preflight.discovery.leaves[0].labels) >= {"ctrl", "repeat_01"}
