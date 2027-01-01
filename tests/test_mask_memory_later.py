"""What a mask that keeps its planes together means after the mask step (review of #712).

The mask step takes a higher memory limit; ``RunInputs.read_mask`` and ``read_objects`` do not. The
step warns of a mask they will refuse, and the conversion takes the limit it is given.
"""

from __future__ import annotations

import pytest
import tifffile

from conversion_tree import run_with
from described_tree import run_described
from morphobricks_preprocessing import RunInputs, prefill_mapping
from morphobricks_preprocessing.cli import main
from morphobricks_preprocessing.dataset_mask_convert import convert_masks
from morphobricks_preprocessing.dataset_masks import check_mask_step
from morphobricks_preprocessing.masks.parts import MaskMemoryError
from morphobricks_preprocessing.masks.read import memory_beside_plane
from morphobricks_preprocessing.run import mask_step
from morphobricks_preprocessing.run.mask_step import OVER_READ_LIMIT, prepare_mask_step
from tiff_tree import write_data

TOGETHER = {"volumetric": True, "tile": (3, 16, 16), "compression": "zstd"}
SEVERAL_GIB = 1 << 21  # counts the small masks below as masks of several GiB
LIMIT = 1 << 50


@pytest.fixture
def together(tmp_path):
    """A run of one time-lapse whose ``TumorRegion`` mask keeps its three time points together."""
    run, image, masks = run_with(tmp_path, t=3, mask_step=False)
    path = masks / "tumor_region" / image
    write_data(path, tifffile.imread(path), "TYX", **TOGETHER)
    return run, image, masks


def _rerun(tmp_path, run, masks):
    out = run.output_folder
    run_described(tmp_path / "exp", prefill_mapping("TCYX"), output_folder=out, masks_folder=masks)
    return out


def test_the_mask_step_warns_of_a_mask_that_later_reads_refuse(
    tmp_path, together, monkeypatch, capsys
):
    run, image, masks = together
    out = _rerun(tmp_path, run, masks)
    assert not check_mask_step(prepare_mask_step(None, out, memory_limit=LIMIT)).issues
    monkeypatch.setattr("morphobricks_preprocessing.masks.read.READ_FACTOR", SEVERAL_GIB)
    checked = check_mask_step(prepare_mask_step(None, out, memory_limit=LIMIT))
    assert checked.failure is None and checked.report is not None
    (issue,) = checked.issues
    assert (issue.code, issue.is_error) == (OVER_READ_LIMIT, False)
    assert issue.paths == (f"tumor_region/{image}",)  # not the nuclei, saved one page per plane
    assert "whatever the limit" in issue.message and "File > Save As > Tiff" in issue.action
    with pytest.raises(MaskMemoryError, match="it does not help when the mask is read afterwards"):
        RunInputs.open(out).read_mask(image, "tumor_region", t=1)
    assert main(["masks", "--output", str(out), "--memory-limit", "1048576GiB"]) == 0
    assert "the next steps will refuse them, whatever the limit" in " ".join(
        capsys.readouterr().out.split()
    )


def test_no_header_is_opened_for_the_warning_within_the_usual_limit(
    tmp_path, together, monkeypatch
):
    run, _, masks = together
    out = _rerun(tmp_path, run, masks)
    step = prepare_mask_step(None, out)

    def opened(*args):
        raise AssertionError("a mask was opened for nothing")

    monkeypatch.setattr(mask_step, "memory_beside_plane", opened)
    assert mask_step.over_read_limit(step.masks, tmp_path, step.memory_limit) == ()
    with pytest.raises(AssertionError):
        mask_step.over_read_limit(step.masks, tmp_path, step.memory_limit + 1)


def test_the_warning_counts_what_the_reader_refuses(tmp_path, together):
    run, _, masks = together
    out = _rerun(tmp_path, run, masks)
    inventory = prepare_mask_step(None, out).masks
    needed = {m.mask_type: memory_beside_plane(m, masks, tmp_path) for m in inventory.files}
    assert needed == {"nuclei": 0, "tumor_region": 4 * 3 * 16 * 16}


def test_the_conversion_takes_the_limit_it_is_given(tmp_path, together, monkeypatch, capsys):
    run, image, masks = together
    out = _rerun(tmp_path, run, masks)
    check_mask_step(prepare_mask_step(None, out))
    monkeypatch.setattr("morphobricks_preprocessing.masks.read.READ_FACTOR", SEVERAL_GIB)
    refused = convert_masks(out, "TumorRegion", to_instances="FirstTry")
    assert refused.failed is not None and "more than the limit of 1.0 GiB" in refused.failed[1]
    made = convert_masks(out, "TumorRegion", to_instances="FirstTry", memory_limit=LIMIT)
    assert made.complete and (masks / "FirstTry" / image).is_file()
    command = ["convert-mask", "--output", str(out), "--mask", "TumorRegion", "--to-instances"]
    assert main([*command, "SecondTry"]) == 1
    assert main([*command, "SecondTry", "--memory-limit", "1048576GiB"]) == 0
    capsys.readouterr()
    cards = pytest.importorskip("morphobricks_preprocessing.notebook_mask_conversion")
    for limit, converted in ((1 << 30, False), (LIMIT, True)):
        card = cards.MaskConversionCard(lambda limit=limit: limit)
        card.refresh(out)
        card.source.value, card.name.value = "TumorRegion", "ThirdTry"
        assert (card.convert() is not None) == converted, card.status.value
