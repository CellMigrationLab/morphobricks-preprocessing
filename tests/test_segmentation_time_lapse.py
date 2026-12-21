"""Time-lapses through the Cellpose hand-off (#744): one label plane per time point, plane by plane.

A registered ``TYX`` run (four images of three time points, one channel) segmented with the
stand-in Cellpose: each time point is segmented on its own, the mask has one page per time point
with its axes named ``TYX`` (the mask step needs no ``mask_axes``), the image is recorded once
all its planes are written, the write lock is not held while the planes are segmented, and an
image with Z > 1 is still refused.
"""

from __future__ import annotations

import dataclasses
import threading
import time

import numpy as np
import pytest
import tifffile

import morphobricks_preprocessing as mp
from cellpose_stub import install
from morphobricks_preprocessing import segmentation_cellpose as cp
from morphobricks_preprocessing import segmentation_handoff as handoff
from morphobricks_preprocessing import segmentation_record as record
from morphobricks_preprocessing import workflow as wf
from morphobricks_preprocessing.lock_file import exclusive_lock
from morphobricks_preprocessing.notebook_cellpose import CellStop
from morphobricks_preprocessing.segmentation_handoff import (
    images_to_segment,
    mask_path,
    resolve_segmentation,
    stray_backups,
    write_mask,
)
from morphobricks_preprocessing.segmentation_left_over import stray_temporaries
from morphobricks_preprocessing.segmentation_mask_stack import stage_stack, time_points
from morphobricks_preprocessing.segmentation_record import (
    WRITE_LOCK_FILENAME,
    SegmentationError,
    read_record,
)
from test_notebook_cellpose import BATCH, CHANNELS, MODEL, OPEN, PREVIEW, run_cell
from test_python_api import fast

TIMES, SIZE = 3, 16
IMAGES = [f"{c}/repeat_1/image_0{j}.tif" for c in ("ctrl", "treated") for j in (1, 2)]


def _time_lapse_run(tmp_path):
    """Register and preprocess four OME-TIFF time-lapses (T=3, one channel DAPI -> DNA).

    Every pixel of time point ``t`` is ``10 * (t + 1)``, so a stack read says its time point.
    """
    root, out = tmp_path / "experiment", tmp_path / "out"
    for image in IMAGES:
        data = np.zeros((TIMES, 1, SIZE, SIZE), np.uint8)
        for t in range(TIMES):
            data[t] = 10 * (t + 1)
        path = root / image
        path.parent.mkdir(parents=True, exist_ok=True)
        tifffile.imwrite(
            path,
            data,
            ome=True,
            photometric="minisblack",
            metadata={"axes": "TCYX", "Channel": {"Name": ["DAPI"]}},
        )
    mp.register_dataset(mp.scan_dataset(root, out), fast(channels=("DNA",)))
    assert mp.preprocess_dataset(mp.plan_preprocessing(root, out)).written
    return type("R", (), {"root": root, "out": out, "masks": tmp_path / "masks"})()


@pytest.fixture
def lapse(tmp_path, monkeypatch):
    """The run, the stand-in Cellpose, and segment_image giving each plane its time point + 1."""
    run = _time_lapse_run(tmp_path)
    run.stub = install(monkeypatch, tmp_path)
    run.locked = []  # whether the write lock was held while each plane was segmented

    def segment(loaded, settings, stack):
        run.locked.append((run.masks / "Nuclei" / WRITE_LOCK_FILENAME).exists())
        return np.full(stack.shape[1:], int(stack[0, 0, 0]) // 10, np.uint16)

    monkeypatch.setattr(cp, "segment_image", segment)
    return run


def nuclei(**changes):
    values = dict(mask_type="Nuclei", channels=("DNA",), model="cpsam_v2", device="cpu")
    return wf.SegmentationChoice(**{**values, **changes})


def test_each_time_point_is_one_label_plane_and_the_mask_step_reads_it(lapse):
    told = []
    done = wf.segment_dataset(
        lapse.out,
        nuclei(),
        masks_folder=lapse.masks,
        plane_progress=lambda image, n, total: told.append((image, n, total)),
    )
    assert done.complete and done.counts["written"] == len(IMAGES)
    assert told == [(image, n, TIMES) for image in IMAGES for n in range(TIMES + 1)]
    assert lapse.locked == [False] * (TIMES * len(IMAGES))  # the lock waits for the planes
    for image in IMAGES:
        with tifffile.TiffFile(lapse.masks / "Nuclei" / image) as tif:
            series = tif.series[0]
            assert (series.axes, series.shape, series.dtype.name) == ("TYX", (3, 16, 16), "int32")
            assert len(tif.pages) == TIMES
            assert series.asarray()[:, 0, 0].tolist() == [1, 2, 3]  # in the order of time
    (batch,) = read_record(lapse.masks, "Nuclei").batches
    assert all("3 time points" in i.message and "not linked" in i.message for i in batch.images)
    assert not list(lapse.masks.rglob(".*.tmp"))
    again = wf.segment_dataset(lapse.out, nuclei(), masks_folder=lapse.masks)
    assert again.counts["skipped"] == len(IMAGES)  # verified against the record

    assert wf.register_masks(lapse.out, {"Nuclei": "instances"}, masks_folder=lapse.masks).added
    plan = mp.plan_preprocessing(lapse.root, lapse.out, masks_folder=lapse.masks)
    rerun = mp.preprocess_dataset(plan)  # no mask_axes: the masks name their axes
    assert rerun.written, rerun.issues
    checked = wf.validate_masks(output_folder=lapse.out)
    assert checked.ok, checked.issues


def test_a_plane_that_fails_leaves_no_mask_and_no_temporary_file(lapse, monkeypatch):
    def failing(loaded, settings, stack):
        if int(stack[0, 0, 0]) == 20:  # the second time point
            raise RuntimeError("out of memory")
        return np.ones(stack.shape[1:], np.uint16)

    monkeypatch.setattr(cp, "segment_image", failing)
    done = wf.segment_dataset(lapse.out, nuclei(), masks_folder=lapse.masks)
    assert done.counts["failed"] == len(IMAGES) and not done.batch.stopped
    assert all("out of memory" in message for _, _, message in done.batch.rows())
    assert not list((lapse.masks / "Nuclei").rglob("*.tif*"))
    assert not list(lapse.masks.rglob(".*.tmp"))


def test_an_interrupted_time_lapse_is_segmented_again_from_its_first_plane(lapse, monkeypatch):
    seen, stop = [], [True]

    def interrupted(loaded, settings, stack):
        seen.append(int(stack[0, 0, 0]))
        if stop[0] and len(seen) == TIMES + 2:  # the second image, its second time point
            raise KeyboardInterrupt
        return np.ones(stack.shape[1:], np.uint16)

    monkeypatch.setattr(cp, "segment_image", interrupted)
    with pytest.raises(KeyboardInterrupt):
        wf.segment_dataset(lapse.out, nuclei(), masks_folder=lapse.masks)
    (batch,) = read_record(lapse.masks, "Nuclei").batches
    assert [(i.image, i.status) for i in batch.images] == [(IMAGES[0], "written")]
    assert not list(lapse.masks.rglob(".*.tmp"))
    inputs = mp.RunInputs.open(lapse.out)
    left = [f.relative_path for f in images_to_segment(inputs, "Nuclei", lapse.masks)]
    assert left == IMAGES[1:]  # resumed at the image: its planes are made again
    seen.clear()
    stop[0] = False
    done = wf.segment_dataset(lapse.out, nuclei(), masks_folder=lapse.masks)
    assert done.counts == {"written": 3, "skipped": 1, "needs_attention": 0, "failed": 0}
    assert seen == [10, 20, 30] * 3


def test_write_mask_takes_one_plane_per_time_point_and_refuses_any_other_count(lapse):
    inputs = mp.RunInputs.open(lapse.out)
    fov = inputs.fovs()[0]
    plane = np.ones((SIZE, SIZE), np.int32)
    refusals = {
        "fewer": (time_points(lambda t: plane, TIMES - 1), "Only 2 label plane"),
        "more": ([plane] * (TIMES + 1), "More than 3 label planes"),
        "2D": (plane, r"one label plane per time point, \(3, Y, X\)"),
        "size": ([plane, plane, plane[:4]], r"time point 3 of 3\) are 4 x 16"),
        "float": (np.ones((TIMES, SIZE, SIZE)), "float64"),
    }
    for labels, words in refusals.values():
        with pytest.raises(SegmentationError, match=words):
            write_mask(lapse.masks, "Nuclei", fov, labels, inputs)
        assert not list(lapse.masks.rglob("*.tif*")) and not list(lapse.masks.rglob(".*.tmp"))
    stack = np.arange(TIMES * SIZE * SIZE, dtype=np.int64).reshape(TIMES, SIZE, SIZE)
    path = write_mask(lapse.masks, "Nuclei", fov, stack, inputs)
    assert path == mask_path(lapse.masks, "Nuclei", fov)
    assert np.array_equal(tifffile.imread(path), stack)


def test_a_staged_stack_is_written_one_plane_at_a_time(tmp_path):
    """Segmenting and writing alternate: each plane is on disk before the next is segmented."""
    target, noise = tmp_path / "Nuclei" / "a.tif", np.random.default_rng(0)
    sizes, done = [], []

    def written():  # the bytes of the temporary file so far (incompressible planes)
        (temporary,) = target.parent.glob(".a.tif.*.tmp")
        return temporary.stat().st_size

    def segment(t):
        sizes.append(written())
        return noise.integers(0, 2**31 - 1, (128, 128), dtype=np.int32)

    def progress(n, total):
        if n == total:
            done.append(written())

    planes = time_points(segment, 5, progress)
    staged = stage_stack(target, planes, 5, (128, 128), "a.tif")
    assert all(b > a for a, b in zip(sizes, sizes[1:], strict=False))  # a list(planes) fails
    (at_done,) = done
    assert at_done - sizes[-1] > 128 * 128  # "done" came once the last plane was on disk
    assert staged.parent == target.parent and not target.exists()
    with tifffile.TiffFile(staged) as tif:
        assert tif.series[0].axes == "TYX" and len(tif.pages) == 5


def test_a_twin_published_while_a_stack_is_staged_is_refused_and_leaves_no_file(lapse):
    inputs = mp.RunInputs.open(lapse.out)
    fov = inputs.fovs()[0]
    target = mask_path(lapse.masks, "Nuclei", fov)

    def segment(t):
        if t == 1:  # another writer publishes this image's mask meanwhile
            tifffile.imwrite(
                target, np.zeros((TIMES, SIZE, SIZE), np.int32), photometric="minisblack"
            )
        return np.ones((SIZE, SIZE), np.int32)

    with pytest.raises(SegmentationError, match="already exists"):
        write_mask(lapse.masks, "Nuclei", fov, time_points(segment, TIMES), inputs)
    assert not list(lapse.masks.rglob(".*.tmp"))  # the finished stack is not left behind
    assert not tifffile.imread(target).any()  # the other writer's mask is untouched


def test_an_image_with_several_z_planes_is_still_refused(lapse):
    inputs = mp.RunInputs.open(lapse.out)
    deep = dataclasses.replace(inputs.fovs()[0], z_count=4)
    plan = resolve_segmentation(inputs, ("DNA",))
    for call in (
        lambda: plan.read(deep),
        lambda: write_mask(lapse.masks, "Nuclei", deep, np.zeros((SIZE, SIZE)), inputs),
    ):
        with pytest.raises(SegmentationError, match="has 4 Z planes.*time-lapses are supported"):
            call()
    assert not lapse.masks.exists()


def test_the_notebook_previews_a_chosen_time_point_and_segments_every_one(lapse, monkeypatch):
    monkeypatch.undo()  # the stand-in Cellpose itself, through the notebook's own cells
    lapse.stub = install(monkeypatch, lapse.masks.parent)
    ns = {}
    run_cell(ns, OPEN, run_folder=str(lapse.out), masks_folder=str(lapse.masks))
    workflow = ns["workflow"]
    assert "4 image(s) are time-lapses" in workflow.shown[-1]
    run_cell(ns, CHANNELS, mask_type="Nuclei")
    workflow.picker.cell.value = "DNA"  # no nuclear channel
    run_cell(ns, MODEL, device="cpu")
    run_cell(ns, PREVIEW, preview_image=IMAGES[1], preview_time_point=2)
    (call,) = lapse.stub.calls
    assert int(call.x[0, 0, 0]) == 20 and not lapse.masks.exists()
    assert f"{IMAGES[1]}, time point 2 of 3" in workflow.shown[-1]
    with pytest.raises(CellStop, match="choose a time point from 1 to 3, not 4"):
        run_cell(ns, PREVIEW, preview_image=IMAGES[1], preview_time_point=4)
    lapse.stub.calls.clear()
    run_cell(ns, BATCH)
    assert workflow.result.counts()["written"] == len(IMAGES)
    assert [int(c.x[0, 0, 0]) for c in lapse.stub.calls] == [10, 20, 30] * len(IMAGES)
    assert tifffile.imread(lapse.masks / "Nuclei" / IMAGES[0]).shape == (TIMES, SIZE, SIZE)


# A finished stack waits for a briefly held write lock (#759) -----------------------------------


def _held_by_another_writer(lock, release):
    """Hold ``lock`` in a thread until ``release`` is set; return the thread, once it holds it."""
    holding = threading.Event()

    def other_writer():
        with exclusive_lock(lock):
            holding.set()
            release.wait(10)

    thread = threading.Thread(target=other_writer)
    thread.start()
    assert holding.wait(5)
    return thread


def test_a_finished_stack_waits_for_a_write_lock_released_within_the_bound(lapse, monkeypatch):
    monkeypatch.setattr(handoff, "STAGED_LOCK_WAIT", 10.0)
    monkeypatch.setattr(record, "LOCK_POLL", 0.05)
    inputs = mp.RunInputs.open(lapse.out)
    fov = inputs.fovs()[0]
    lock, release = lapse.masks / "Nuclei" / WRITE_LOCK_FILENAME, threading.Event()
    lock.parent.mkdir(parents=True)
    thread = _held_by_another_writer(lock, release)

    def segment(t):
        if t == TIMES - 1:  # the other writer lets go shortly after the stack is finished
            threading.Timer(0.3, release.set).start()
        return np.full((SIZE, SIZE), t + 1, np.int32)

    path = write_mask(lapse.masks, "Nuclei", fov, time_points(segment, TIMES), inputs)
    thread.join()
    assert tifffile.imread(path)[:, 0, 0].tolist() == [1, 2, 3]
    assert not lock.exists() and not stray_temporaries(lapse.masks, "Nuclei")


def test_a_finished_stack_is_refused_once_the_wait_is_over_and_leaves_no_file(lapse, monkeypatch):
    monkeypatch.setattr(handoff, "STAGED_LOCK_WAIT", 0.4)
    monkeypatch.setattr(record, "LOCK_POLL", 0.05)
    inputs = mp.RunInputs.open(lapse.out)
    fov = inputs.fovs()[0]
    lock, release = lapse.masks / "Nuclei" / WRITE_LOCK_FILENAME, threading.Event()
    lock.parent.mkdir(parents=True)
    thread = _held_by_another_writer(lock, release)
    planes = np.ones((TIMES, SIZE, SIZE), np.int32)
    started = time.monotonic()
    try:
        with pytest.raises(SegmentationError, match=r"being written by .*\(waited 0.4 s\)"):
            write_mask(lapse.masks, "Nuclei", fov, planes, inputs)
        assert time.monotonic() - started >= 0.4  # it did wait
        files = [p.name for p in (lapse.masks / "Nuclei").rglob("*") if p.is_file()]
        assert files == [WRITE_LOCK_FILENAME]  # the stack was not left behind, no mask made
    finally:
        release.set()
        thread.join()


def test_a_held_lock_without_a_wait_is_refused_at_once(tmp_path, monkeypatch):
    monkeypatch.setattr(record, "LOCK_POLL", 5.0)
    lock = tmp_path / WRITE_LOCK_FILENAME
    with exclusive_lock(lock):
        started = time.monotonic()
        with pytest.raises(SegmentationError, match=r"\)\. Wait for it to finish"):
            with record.hold_lock(lock, "The test masks"):
                pass
        assert time.monotonic() - started < 1  # never slept
        started = time.monotonic()
        with pytest.raises(SegmentationError, match=r"\(waited 0.2 s\)"):
            with record.hold_lock(lock, "The test masks", wait=0.2):
                pass
        assert 0.2 <= time.monotonic() - started < 1  # never sleeps past the wait


# Unfinished masks of a killed run are reported, never deleted (#760) ---------------------------


def test_unfinished_masks_are_reported_with_the_backups_and_never_deleted(lapse):
    folder = lapse.masks / "Nuclei" / "ctrl" / "repeat_1"
    folder.mkdir(parents=True)
    killed = folder / ".image_01.tif.x7k2a9.tmp"  # a staging killed by SIGKILL
    backup = folder / ".image_02.tif.previous.p0q1r2"  # a killed overwrite
    others = [folder / ".segmentation_record.json.abc.tmp", folder / ".notes.tmp"]
    for path in (killed, backup, *others):
        path.write_bytes(b"left")
    assert stray_temporaries(lapse.masks, "Nuclei") == (killed,)
    assert stray_temporaries(lapse.masks, "Cells") == ()  # no such type folder
    done = wf.segment_dataset(lapse.out, nuclei(), masks_folder=lapse.masks)
    assert done.complete and done.counts["written"] == len(IMAGES)
    assert set(done.left_over) == {killed, backup}
    assert backup in stray_backups(lapse.masks, "Nuclei")
    assert all(p.read_bytes() == b"left" for p in (killed, backup, *others))
