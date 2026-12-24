"""The masks of one new image, made with Cellpose as the experiment's other masks were.

A stand-in Cellpose (``cellpose_stub``) whose labels follow the image it is given. With
``MORPHOBRICKS_REAL_CELLPOSE=1`` the first test's comparison also runs on the real one.
"""

from __future__ import annotations

import dataclasses
import json
from pathlib import Path

import numpy as np
import pytest
import tifffile

from cellpose_stub import install
from morphobricks_preprocessing import field_segment
from morphobricks_preprocessing import workflow as wf
from morphobricks_preprocessing.field_files import FieldRefused
from morphobricks_preprocessing.field_segment import FieldSegmenter, recorded_way
from morphobricks_preprocessing.segmentation_cellpose import Settings
from morphobricks_preprocessing.segmentation_record import mask_sha256, read_record, record_path
from test_dataset_field import NEW, _experiment, _files, _image, _register
from test_field_masks import _mask, _whole
from test_segmentation_cellpose_real import ASKED, _weights

SETTINGS = Settings(diameter=40.0, flow_threshold=0.5, cellprob_threshold=-1.0, batch_size=2)
SIZE = 128
CELLS = wf.SegmentationChoice(
    mask_type="Cells",
    channels=("ACTIN", "DNA"),
    model="cpsam_v2",
    device="cpu",
    settings=SETTINGS,
    output="cells",
    channel_roles=("cell", "nuclear"),
)
NUCLEI = wf.SegmentationChoice(
    mask_type="Nuclei", channels=("DNA",), model="cpsam_v2", device="cpu"
)


def _segmented(tmp_path, *choices):
    """Return the experiment whose first images were segmented, declared and run with masks."""
    root, out = _experiment(tmp_path)
    masks = tmp_path / "masks"
    for choice in choices:
        assert wf.segment_dataset(out, choice, masks_folder=masks).complete
    kinds = {choice.mask_type: "instances" for choice in choices}
    wf.register_masks(out, kinds, masks_folder=masks)
    _whole(root, out, masks)
    return root, out, masks


@pytest.fixture
def stub(monkeypatch, tmp_path):
    """The stand-in Cellpose; its labels depend on the image, so masks can be compared."""
    state = install(monkeypatch, tmp_path)
    state.labels = lambda stack: (np.asarray(stack)[0] > 100).astype(np.int32)
    return state


def _cells(path):
    """Save an image of two bright discs on noise, which the real Cellpose finds."""
    rng, (yy, xx) = np.random.default_rng(7), np.mgrid[:SIZE, :SIZE]
    data = rng.normal(20, 2, (2, SIZE, SIZE))
    for cy, cx in ((40, 36), (88, 90)):
        distance = (yy - cy) ** 2 + (xx - cx) ** 2
        data[0, distance < 10**2] += 180
        data[1, distance < 22**2] += 180
    metadata = {"axes": "CYX", "Channel": {"Name": ["DAPI", "Actin"]}}
    pixels = data.clip(0, 255).astype(np.uint8)
    tifffile.imwrite(path, pixels, ome=True, photometric="minisblack", metadata=metadata)


def _refused(call, code):
    with pytest.raises(FieldRefused) as refused:
        call()
    assert refused.value.code == code, refused.value
    return refused.value


def _as_the_whole_run(tmp_path):
    """Segment a new image alone; compare with every image of the experiment segmented at once."""
    root, out, masks = _segmented(tmp_path, CELLS, NUCLEI)
    before = _files(root), _files(out)
    _cells(root / NEW)
    segmenter = FieldSegmenter(out, ["Cells", "Nuclei"])
    made = segmenter.segment(NEW, tmp_path / "small", settle_seconds=0)
    assert made == ("Cells", "Nuclei")
    (root / NEW).rename(tmp_path / "aside.tif")
    assert (_files(root), _files(out)) == before  # only read
    (tmp_path / "aside.tif").rename(root / NEW)
    field = _register(out, tmp_path / "field", masks=["Cells", "Nuclei"])
    assert field.record.is_file()

    _whole(root, out)  # once acquisition has ended
    for choice in (CELLS, NUCLEI):
        kept = wf.segment_dataset(out, choice, masks_folder=masks)
        assert kept.counts["skipped"] == 7, kept.batch.rows()  # recorded and unchanged
        assert wf.segment_dataset(out, choice, masks_folder=tmp_path / "again").complete
        paths = [folder / choice.mask_type / NEW for folder in (masks, tmp_path / "again")]
        alone, whole = map(tifffile.imread, paths)
        assert np.array_equal(alone, whole) and alone.max() > 0
        old, new = (
            read_record(masks, choice.mask_type).latest(i)[0]
            for i in ("ctrl/repeat_1/image_01.tif", NEW)
        )
        assert new.parameters | {"weights_downloaded": 0} == old.parameters | {
            "weights_downloaded": 0
        }
        assert (new.model_sha256, new.channel_ids) == (old.model_sha256, old.channel_ids)


def test_the_masks_are_those_the_whole_experiment_gets(tmp_path, stub):
    _as_the_whole_run(tmp_path)


@pytest.mark.skipif(not ASKED, reason="opt-in: set MORPHOBRICKS_REAL_CELLPOSE=1")
@pytest.mark.skipif(_weights() is None, reason="Cellpose or its weights not on disk")
def test_the_real_cellpose_gives_the_masks_the_whole_experiment_gets(tmp_path):
    _as_the_whole_run(tmp_path)


def test_one_model_is_loaded_once_and_only_its_record_is_kept(tmp_path, stub):
    root, out, masks = _segmented(tmp_path, CELLS, NUCLEI)
    stub.constructed.clear()
    segmenter = FieldSegmenter(out, ["Cells", "Nuclei"])
    for n in (3, 4):
        image = f"treated/repeat_1/image_0{n}.tif"
        _image(root / image, n)
        segmenter.segment(image, tmp_path / f"small{n}", settle_seconds=0)
        assert not (tmp_path / f"small{n}" / "experiment").exists()  # the copy of the image
        batch, _ = read_record(masks, "Cells").latest(image)
        assert batch.run_folder == str(tmp_path / f"small{n}" / "preprocessing")
        assert (tmp_path / f"small{n}" / "preprocessing" / "run_manifest.json").is_file()
    assert len(stub.constructed) == 1


def test_a_mask_already_there_is_kept(tmp_path, stub):
    root, out, masks = _segmented(tmp_path, CELLS, NUCLEI)
    _image(root / NEW, 99)
    _mask(masks / "Cells" / NEW)
    mine = (masks / "Cells" / NEW).read_bytes()
    made = FieldSegmenter(out, ["Cells", "Nuclei"]).segment(
        NEW, tmp_path / "small", settle_seconds=0
    )
    assert made == ("Nuclei",) and (masks / "Cells" / NEW).read_bytes() == mine


def test_no_object_found_is_a_mask_of_zeros(tmp_path, stub):
    root, out, masks = _segmented(tmp_path, CELLS)
    stub.labels = lambda stack: np.zeros(np.asarray(stack).shape[1:], np.int32)
    _image(root / NEW, 99)
    FieldSegmenter(out, ["Cells"]).segment(NEW, tmp_path / "small", settle_seconds=0)
    assert not tifffile.imread(masks / "Cells" / NEW).any()
    assert _register(out, tmp_path / "field", masks=["Cells"]).record.is_file()


def test_a_failure_of_cellpose_refuses_the_image_with_its_reason(tmp_path, stub):
    root, out, masks = _segmented(tmp_path, CELLS)
    segmenter = FieldSegmenter(out, ["Cells"])
    _image(root / NEW, 99)

    def out_of_memory(stack):
        raise RuntimeError("out of memory")

    stub.fail = out_of_memory
    refused = _refused(
        lambda: segmenter.segment(NEW, tmp_path / "small", settle_seconds=0), "field_not_segmented"
    )
    assert "out of memory" in refused.message
    assert not (masks / "Cells" / NEW).exists()


def test_an_image_without_the_channel_is_refused(tmp_path, stub):
    root, out, masks = _segmented(tmp_path, CELLS)
    segmenter = FieldSegmenter(out, ["Cells"])
    way = segmenter.ways["Cells"]
    lacking = dataclasses.replace(way.choice, channels=("ACTIN", "TUBULIN"))
    segmenter.ways = {"Cells": dataclasses.replace(way, choice=lacking)}
    _image(root / NEW, 99)
    refused = _refused(
        lambda: segmenter.segment(NEW, tmp_path / "small", settle_seconds=0), "field_not_segmented"
    )
    assert "TUBULIN" in refused.message and not (masks / "Cells" / NEW).exists()


def test_a_stop_leaves_no_mask_and_no_folder(tmp_path, stub):
    root, out, masks = _segmented(tmp_path, CELLS)
    segmenter = FieldSegmenter(out, ["Cells"])
    _image(root / NEW, 99)

    def stop(stack):
        raise KeyboardInterrupt

    stub.fail = stop
    with pytest.raises(KeyboardInterrupt):
        segmenter.segment(NEW, tmp_path / "small", settle_seconds=0)
    assert not (tmp_path / "small").exists() and not (masks / "Cells" / NEW).exists()


def test_a_stop_at_the_second_mask_keeps_the_run_the_first_ones_record_names(tmp_path, stub):
    root, out, masks = _segmented(tmp_path, CELLS, NUCLEI)
    segmenter = FieldSegmenter(out, ["Cells", "Nuclei"])
    _image(root / NEW, 99)
    calls = []

    def stop_at_the_second(stack):
        calls.append(1)
        if len(calls) == 2:
            raise KeyboardInterrupt

    stub.fail = stop_at_the_second
    with pytest.raises(KeyboardInterrupt):
        segmenter.segment(NEW, tmp_path / "small", settle_seconds=0)
    assert (masks / "Cells" / NEW).is_file() and not (masks / "Nuclei" / NEW).exists()
    named = Path(read_record(masks, "Cells").latest(NEW)[0].run_folder)
    assert (named / "run_manifest.json").is_file() and named.is_relative_to(tmp_path / "small")
    assert not (tmp_path / "small" / "experiment").exists()  # the copy of the image

    stub.fail = None
    assert segmenter.segment(NEW, tmp_path / "other", settle_seconds=0) == ("Nuclei",)


def test_after_a_failure_another_folder_is_needed(tmp_path, stub):
    root, out, _ = _segmented(tmp_path, CELLS)
    segmenter = FieldSegmenter(out, ["Cells"])
    _image(root / NEW, 99)

    def fail(stack):
        raise RuntimeError("out of memory")

    stub.fail = fail
    options = {"settle_seconds": 0}
    _refused(lambda: segmenter.segment(NEW, tmp_path / "a", **options), "field_not_segmented")
    stub.fail = None
    _refused(lambda: segmenter.segment(NEW, tmp_path / "a", **options), "field_folder_exists")
    assert segmenter.segment(NEW, tmp_path / "b", **options) == ("Cells",)


def test_masks_made_in_two_ways_are_refused(tmp_path, stub):
    _, out, masks = _segmented(tmp_path, CELLS)
    other = dataclasses.replace(CELLS, settings=Settings(diameter=20.0), overwrite=True)
    one = ["ctrl/repeat_1/image_01.tif"]
    assert wf.segment_dataset(out, other, masks_folder=masks, images=one).complete
    refused = _refused(lambda: FieldSegmenter(out, ["Cells"]), "masks_made_differently")
    assert "2 ways" in refused.message
    (masks / "Cells" / one[0]).unlink()  # the only mask made the other way
    assert recorded_way(masks, "Cells").choice == CELLS


@pytest.mark.parametrize("left", [0, 1, 5])
def test_the_settings_of_masks_all_replaced_since_are_refused(tmp_path, stub, left):
    """One mask as recorded is enough: the others may be corrected by hand."""
    _, _, masks = _segmented(tmp_path, CELLS)
    found = sorted((masks / "Cells").rglob("*.tif"))
    assert len(found) == 6
    for path in found[: len(found) - left]:
        tifffile.imwrite(path, np.ones_like(tifffile.imread(path)), photometric="minisblack")
    if left:
        assert recorded_way(masks, "Cells").choice == CELLS
        return
    refused = _refused(lambda: recorded_way(masks, "Cells"), "masks_not_recorded")
    assert "replaced or changed since" in refused.message and "overwrite" in refused.action


def test_no_more_masks_are_hashed_than_needed(tmp_path, stub, monkeypatch):
    _, _, masks = _segmented(tmp_path, CELLS)
    hashed = []
    monkeypatch.setattr(
        field_segment, "mask_sha256", lambda path: hashed.append(path) or mask_sha256(path)
    )
    assert recorded_way(masks, "Cells").choice == CELLS
    assert len(hashed) == 1


def test_masks_without_a_record_are_refused(tmp_path, stub):
    _, out, masks = _segmented(tmp_path, CELLS)
    record_path(masks, "Cells").unlink()
    _refused(lambda: FieldSegmenter(out, ["Cells"]), "masks_not_recorded")


@pytest.mark.parametrize(
    ("change", "code", "says"),
    [
        (lambda b: b.update(tool="stardist"), "masks_not_from_cellpose", "stardist"),
        (lambda b: b["model"].update(sha256="0" * 64), "segmentation_differs", "model file"),
        (lambda b: b["parameters"].update(min_size=5), "segmentation_differs", "min_size"),
        (lambda b: b["parameters"].pop("tile_overlap"), "segmentation_differs", "tile_overlap"),
        (lambda b: b["parameters"].pop("diameter"), "masks_not_recorded", "diameter"),
        (lambda b: b.update(device="cuda"), "segmentation_not_available", "GPU"),
    ],
)
def test_what_cannot_be_made_the_same_way_is_refused(tmp_path, stub, change, code, says):
    _, out, masks = _segmented(tmp_path, CELLS)
    path = record_path(masks, "Cells")
    record = json.loads(path.read_text("utf-8"))
    change(record["batches"][0])
    path.write_text(json.dumps(record), "utf-8")
    assert says in _refused(lambda: FieldSegmenter(out, ["Cells"]), code).message
