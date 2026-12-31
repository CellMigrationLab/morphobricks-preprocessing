"""Numbered tissue cores: ``RunInputs.tissue_to_cores`` (Spec ADR 0005 BM12, MSK-076)."""

from __future__ import annotations

import dataclasses
import json
from unittest.mock import Mock

import numpy as np
import pytest
import tifffile
from scipy import ndimage

import morphobricks_preprocessing.mask_scan_windows as bands
import morphobricks_preprocessing.report_page as report_page
import morphobricks_preprocessing.report_page_masks as report_page_masks
import morphobricks_preprocessing.tissue_cores as tissue_cores
from conversion_tree import independent_digest, lines, run_with, tree
from morphobricks_preprocessing import MaskRequest, Request, RunInputs, __version__
from morphobricks_preprocessing.cli import main
from morphobricks_preprocessing.core_pieces import CorePieces
from morphobricks_preprocessing.dataset_mask_convert import convert_masks
from morphobricks_preprocessing.mask_binding import MaskChangedError
from morphobricks_preprocessing.mask_lineage import read_lineage
from morphobricks_preprocessing.recorded_sizes import RecordedSize
from morphobricks_preprocessing.report_page_masks import mask_cards
from morphobricks_preprocessing.report_page_summary import experiment_card

SIDE = 64
PIXEL = 50.0  # µm: a piece of 20 pixels is 0.05 mm²


def sheet():
    """Cores and dust: a U whose arms meet last, one cut by the border, a corner joint, limits."""
    plane = np.zeros((SIDE, SIDE), np.uint8)
    plane[4:40, 6:9] = plane[4:40, 20:23] = plane[37:40, 6:23] = 1  # the U
    plane[2:12, 40:50] = 1
    plane[30:40, 56:64] = 1  # cut by the right border
    plane[44:48, 30:34] = plane[48:52, 34:38] = 1  # 16 + 16 pixels, joined at a corner
    plane[56:60, 5:10] = 1  # 20 pixels: exactly the limit
    plane[56:59, 20:26] = plane[59, 20] = 1  # 19 pixels
    plane[10, 12] = plane[30:32, 30:32] = 1  # dust
    return plane


def expected(plane, least=20):
    """The kept pieces of ``label_binary``'s labels, numbered again without gaps."""
    labels, count = ndimage.label(plane, np.ones((3, 3)))
    kept = [n for n in range(1, count + 1) if (labels == n).sum() >= least]
    found = np.zeros(plane.shape, np.int32)
    for number, label in enumerate(kept, start=1):
        found[labels == label] = number
    return found


@pytest.fixture
def calibrated(monkeypatch):
    size = {r: RecordedSize(r, PIXEL, "µm", "stated") for r in "YX"}
    monkeypatch.setattr(RunInputs, "pixel_sizes", lambda self, fov: size)


def number(run, image, **options):
    return run.tissue_to_cores(image, "TumorRegion", output_mask_id="Cores", **options)


def test_the_large_pieces_are_numbered_and_the_line_is_exact(tmp_path, calibrated):
    run, image, masks = run_with(tmp_path, sheet())
    before = tree(masks)
    result = number(run, image)
    (output,) = result.outputs
    written = tifffile.imread(masks / output.path)
    assert written.dtype == np.int32
    np.testing.assert_array_equal(written, expected(sheet()))
    assert result.representation == "instances"
    assert result.note == "5 cores; please check this number on the image"
    line = json.loads(lines(masks, "Cores"))
    source = line["source"]
    assert source["content_sha256"] == independent_digest(sheet(), "YX")
    assert line == {
        "source": source,
        "output": {
            "root": "masks",
            "mask_id": "Cores",
            "path": f"Cores/{image}",
            "axes": "YX",
            "shape": [SIDE, SIDE],
            "dtype": "<i4",
            "content_sha256": independent_digest(written, "YX"),
        },
        "operation": "tissue_to_cores",
        "connectivity": 8,
        "class_value": None,
        "helper": "morphobricks_preprocessing.RunInputs.tissue_to_cores",
        "helper_version": __version__,
        "smallest_area_mm2": 0.05,
        "pixel_size_um": {"Y": PIXEL, "X": PIXEL},
        "count": 5,
        "touching_border": [3],
    }
    assert list(line)[-4:] == ["smallest_area_mm2", "pixel_size_um", "count", "touching_border"]
    after = tree(masks)
    assert {path: after[path] for path in before} == before  # no other mask changed


def test_the_same_call_again_changes_nothing_and_another_limit_is_refused(tmp_path, calibrated):
    run, image, masks = run_with(tmp_path, sheet())
    number(run, image)
    before = tree(masks)
    assert not number(run, image).outputs[0].published
    with pytest.raises(ValueError, match="is not this conversion's output"):
        number(run, image, smallest_core_mm2=0.2)
    assert tree(masks) == before


@pytest.mark.parametrize("rows", [1, 2, 7, 38, 64])
def test_the_bands_change_no_byte(tmp_path, calibrated, monkeypatch, rows):
    run, image, masks = run_with(tmp_path, sheet())
    whole = number(run, image)
    file, line = (masks / whole.outputs[0].path).read_bytes(), lines(masks, "Cores")
    (masks / whole.outputs[0].path).unlink()
    plan = bands.plan_bands
    monkeypatch.setattr(
        tissue_cores, "plan_bands", lambda *a: dataclasses.replace(plan(*a), rows=rows)
    )
    again = number(run, image)
    assert (masks / again.outputs[0].path).read_bytes() == file
    assert lines(masks, "Cores") == line


@pytest.mark.parametrize("seed", range(12))
def test_random_planes_equal_the_whole_plane_labelling(seed):
    rng = np.random.default_rng(seed)
    plane = (rng.random((41, 37)) < rng.choice([0.2, 0.4, 0.6])).astype(np.uint8)
    least = int(rng.integers(1, 30))
    wanted = expected(plane, least)
    edge = np.concatenate([wanted[0], wanted[-1], wanted[:, 0], wanted[:, -1]])
    for rows in (1, 2, 5, 41):
        pieces = CorePieces(plane.shape, 1.0, least)
        parts = [plane[y : y + rows] for y in range(0, 41, rows)]
        for part in parts:
            pieces.add(part)
        cores = pieces.cores()
        made = np.concatenate([cores.numbered(i, part) for i, part in enumerate(parts)])
        np.testing.assert_array_equal(made, wanted)
        assert cores.count == wanted.max()
        assert list(cores.touching_border) == sorted(set(edge.tolist()) - {0})


def test_no_tissue_gives_a_mask_without_a_core(tmp_path, calibrated):
    run, image, masks = run_with(tmp_path, np.zeros((SIDE, SIDE), np.uint8))
    result = number(run, image)
    assert result.note.startswith("0 cores")
    assert not tifffile.imread(masks / result.outputs[0].path).any()


def test_refused_before_anything_is_written(tmp_path, calibrated, monkeypatch):
    run, image, masks = run_with(tmp_path, sheet())
    before = tree(masks)
    with pytest.raises(ValueError, match="cores are numbered in a tissue mask declared binary"):
        run.tissue_to_cores(image, "Nuclei", output_mask_id="Cores")
    for area in (0, -1, float("nan"), True, "0.05"):
        with pytest.raises(ValueError, match="must be a number of mm² above 0"):
            number(run, image, smallest_core_mm2=area)
    for unit in (None, "pixel"):
        size = {r: RecordedSize(r, None if unit is None else 1.0, unit) for r in "YX"}
        monkeypatch.setattr(RunInputs, "pixel_sizes", lambda self, fov, size=size: size)
        with pytest.raises(ValueError, match="has no recorded pixel size in a unit of length"):
            number(run, image)
    assert tree(masks) == before


def test_several_time_points_are_refused(tmp_path, calibrated):
    run, image, masks = run_with(tmp_path, sheet()[:8, :8], t=2)
    with pytest.raises(ValueError, match="several depth slices or time points"):
        number(run, image)
    assert lines(masks, "Cores") is None


def test_a_source_that_changes_while_it_is_read_leaves_nothing(tmp_path, calibrated, monkeypatch):
    run, image, masks = run_with(tmp_path, sheet())
    before = tree(masks)
    monkeypatch.setattr(tissue_cores, "current_fingerprint", lambda path: None)
    with pytest.raises(MaskChangedError):
        number(run, image)
    assert tree(masks) == before


@pytest.mark.parametrize(
    "change",
    [
        lambda line: line.pop("count"),
        lambda line: line.update(operation="binary_to_instances"),
        lambda line: line.update(count=line.pop("count")),  # another order
        lambda line: line.update(count=1),  # below a border core's number
        lambda line: line.update(smallest_area_mm2=0),
        lambda line: line.update(pixel_size_um={"X": 1.0, "Y": 1.0}),
        lambda line: line.update(touching_border=[2, 1]),
    ],
)
def test_a_line_of_another_form_is_refused(tmp_path, calibrated, change):
    run, image, masks = run_with(tmp_path, sheet())
    number(run, image)
    path = masks / "Cores" / "mask_lineage.jsonl"
    line = json.loads(path.read_text(encoding="utf-8"))
    change(line)
    path.write_text(json.dumps(line) + "\n", encoding="utf-8")
    with pytest.raises(ValueError, match="line 1"):
        read_lineage(masks / "Cores")


def test_the_command_writes_the_same_mask_and_asks_to_check_the_number(
    tmp_path, calibrated, capsys
):
    run, image, masks = run_with(tmp_path, sheet())
    args = ["convert-mask", "--output", str(run.output_folder), "--mask", "TumorRegion"]
    assert main([*args, "--to-cores", "Cores"]) == 0
    printed = capsys.readouterr().out
    assert f"Cores/{image} (written): 5 cores; please check this number on the image" in printed
    assert "declare the mask Cores (source type Cores) as instances" in printed
    before = tree(masks)
    assert convert_masks(run, "TumorRegion", to_cores="Cores").complete
    assert tree(masks) == before


def test_the_report_shows_the_numbers_and_asks_to_check_them(tmp_path, calibrated, monkeypatch):
    first_card = Mock(wraps=experiment_card)
    monkeypatch.setattr(report_page, "experiment_card", first_card)
    run, image, masks = run_with(tmp_path / "first", sheet())
    number(run, image)
    declared = (("Cores", "Cores", "instances"),)
    again, _, _ = run_with(tmp_path / "second", sheet(), masks=masks, declared=declared)
    (selected,) = again.resolve_request(Request((), (MaskRequest("Cores"),))).require()
    objects = again.read_objects(selected, "Cores", t=0, z=0)  # as every brick reads them
    np.testing.assert_array_equal(objects, expected(sheet()))
    page = (again.output_folder / "report.html").read_text(encoding="utf-8")
    assert "Please check the number of cores: 5 in 1 image" in page
    card = page[page.index("Please check the number of cores") :]
    picture = card[: card.index("</figure>")]
    assert "In Cores, look for dirt with a number, two cores with one number" in page
    assert "Look for tissue that is left out" in page
    assert "An object without an outline is not counted." in page  # it holds nuclei too
    inputs = first_card.call_args.args[0]
    alone = tuple(m for m in inputs.masks.declared if m[0] != "Nuclei")
    inputs = dataclasses.replace(inputs, masks=dataclasses.replace(inputs.masks, declared=alone))
    monkeypatch.setattr(report_page_masks, "mask_content_lines", lambda masks: ["a comparison"])
    shown = experiment_card(inputs) + "".join(card.body for card in mask_cards(inputs, set()))
    assert "A core without a number is not counted." in shown
    assert "A core without a number is in none of these counts" in shown
    assert "A cell without" not in shown
    assert [f">{n}</span>" in picture for n in (1, 2, 3, 4, 5, 6)] == [True] * 5 + [False]


def test_a_run_without_cores_has_no_card_on_them(tmp_path):
    run, _, _ = run_with(tmp_path)
    assert "number of cores" not in (run.output_folder / "report.html").read_text(encoding="utf-8")


def test_the_smallest_area_can_be_set_from_the_command(tmp_path, calibrated, capsys):
    run, image, masks = run_with(tmp_path, sheet())
    args = ["convert-mask", "--output", str(run.output_folder), "--mask", "TumorRegion"]
    assert main([*args, "--to-cores", "Cores", "--smallest-core-mm2", "0.2"]) == 0
    written = tifffile.imread(masks / f"Cores/{image}")
    np.testing.assert_array_equal(written, expected(sheet(), 80))
    assert json.loads(lines(masks, "Cores"))["smallest_area_mm2"] == 0.2
    before = tree(masks)
    assert convert_masks(run, "TumorRegion", to_cores="Cores", smallest_core_mm2=0.2).complete
    assert main([*args, "--to-instances", "Objects", "--smallest-core-mm2", "0.2"]) == 1
    assert "--smallest-core-mm2 needs --to-cores" in capsys.readouterr().out
    with pytest.raises(ValueError, match="smallest_core_mm2 needs to_cores"):
        convert_masks(run, "TumorRegion", to_instances="Objects", smallest_core_mm2=0.2)
    with pytest.raises(TypeError, match="smallest_core"):
        convert_masks(run, "TumorRegion", to_cores="Cores", smallest_core=0.2)
    assert tree(masks) == before
