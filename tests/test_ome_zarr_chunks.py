"""OME-Zarr copies in spatial chunks, readable in windows (v0.10.1).

``convert --store ome-zarr`` wrote each plane as one chunk, so a later brick's windowed route
(``RunInputs.window_reader``) decoded the whole plane for every window and refused the first patch
of a slide (``WindowMemoryError``) after ``check`` had passed. Copies are now written in compressed
chunks of one plane by about 1024 x 1024 pixels that fit the image, block by block; ``check`` warns
about a store whose chunks no window reader can serve (``chunks_too_large_for_windows``), and the
reader refuses it when opened, with the same advice. The TIFF slides are written lazily, tile by
tile, and the large single-chunk stores hold metadata only.
"""

from __future__ import annotations

import gc
import json
import tracemalloc

import numpy as np
import pytest
import tifffile

pytest.importorskip("zarr")

from morphobricks_preprocessing.axes import AxisMapping, prefill_mapping  # noqa: E402
from morphobricks_preprocessing.cli import main  # noqa: E402
from morphobricks_preprocessing.conversion import convert_experiment  # noqa: E402
from morphobricks_preprocessing.ome_zarr_copy import chunk_shape  # noqa: E402
from morphobricks_preprocessing.window_chunks import (  # noqa: E402
    CODE,
    check_window_chunks,
    window_chunk_need,
)
from morphobricks_preprocessing.window_reader import WindowReader, cache_plan  # noqa: E402
from morphobricks_preprocessing.windows import WindowMemoryError, read_window  # noqa: E402
from zarr_tree import Unwritten, write_ngff  # noqa: E402

C, Y, X, TILE = 2, 3000, 2600, 256
PLANE = Y * X * 2  # one channel, uint16
REL = "ctrl/rep1/slide.tif"
COPY = "ctrl/rep1/slide.ome.zarr"
MAPPING = AxisMapping("CYX", ("C", "Y", "X"))
MIB = 2**20


def pixels(c, y0, y1, x0, x1):
    """Return the slide's values in a box: a pattern, so every pixel's place is checked."""
    y, x = np.ogrid[y0:y1, x0:x1]
    return ((c * 7919 + y * 31 + x * 17) % 65521).astype(np.uint16)


def write_slide(path):
    """Write the slide tile by tile (never whole in memory), as a scanner's tiled TIFF."""

    def tiles():
        for c in range(C):
            for y in range(0, Y, TILE):
                for x in range(0, X, TILE):
                    tile = np.zeros((TILE, TILE), np.uint16)  # edge tiles are padded
                    part = pixels(c, y, min(y + TILE, Y), x, min(x + TILE, X))
                    tile[: part.shape[0], : part.shape[1]] = part
                    yield tile

    path.parent.mkdir(parents=True, exist_ok=True)
    tifffile.imwrite(
        path,
        tiles(),
        shape=(C, Y, X),
        dtype=np.uint16,
        tile=(TILE, TILE),
        photometric="minisblack",
        metadata={"axes": "CYX"},
    )


@pytest.fixture(scope="module")
def converted(tmp_path_factory):
    tmp = tmp_path_factory.mktemp("slide")
    root, dest = tmp / "exp", tmp / "copies"
    write_slide(root / REL)
    gc.collect()
    tracemalloc.start()
    try:
        result = convert_experiment(
            root, prefill_mapping("CYX"), dest, store="ome-zarr", memory_limit=8 * MIB
        )
        peak = tracemalloc.get_traced_memory()[1]
    finally:
        tracemalloc.stop()
    assert result.written and list(result.converted) == [COPY]
    assert [i.code for i in result.issues] == ["planes_read_in_blocks"]
    return dest, peak


def test_the_copy_is_written_in_chunks_that_fit_it_one_plane_deep(converted):
    dest, _ = converted
    store = dest / COPY
    array = json.loads((store / "0/.zarray").read_text(encoding="utf-8"))
    assert array["shape"] == [C, Y, X]
    assert array["chunks"] == [1, 1000, 867] == list(chunk_shape((C, Y, X)))
    # 3 x 3 chunk files per channel, compressed
    found = (store / "0").rglob("[0-9]")
    files = sorted(p.relative_to(store / "0").as_posix() for p in found if p.is_file())
    assert files == [f"{c}/{r}/{k}" for c in range(C) for r in range(3) for k in range(3)]
    assert sum((store / "0" / f).stat().st_size for f in files) < 0.5 * C * PLANE


def test_the_copy_holds_every_pixel_and_was_never_held_whole(converted):
    import zarr

    dest, peak = converted
    data = zarr.open(str(dest / COPY / "0"), mode="r")
    for c in range(C):
        assert np.array_equal(data[c], pixels(c, 0, Y, 0, X))
    assert peak < 0.75 * PLANE, peak / PLANE  # never one plane, let alone the image


def test_a_small_plane_is_one_chunk_no_larger_than_itself():
    assert chunk_shape((3, 4, 16, 20)) == (1, 1, 16, 20)
    assert chunk_shape((5000, 700)) == (1000, 700)
    assert chunk_shape((5, 1080, 1080)) == (1, 1080, 1080)  # never stored as 2048 x 2048


def test_a_window_of_the_copy_is_read_within_the_memory_limit(converted):
    dest, _ = converted
    path, limit = dest / COPY, 64 * MIB
    assert window_chunk_need(path, MAPPING, limit) < limit
    assert check_window_chunks(dest, {COPY: MAPPING}, memory_limit=limit) == []
    plan = cache_plan(path, MAPPING, window=(512, 512), margin=(32, 32), channels=[0, 1])
    with WindowReader(path, MAPPING, cache_bytes=plan.cache_bytes, memory_limit=limit) as reader:
        bounds = (900, 1700, 1000, 1800)  # across four chunks
        window = reader.read_window(bounds=bounds, channels=[1, 0])
        assert reader.window_plan(bounds=bounds, channels=[1, 0]).memory_estimate <= limit
    expected = np.stack([pixels(c, 900, 1700, 1000, 1800) for c in (1, 0)])
    assert np.array_equal(window, expected)


def test_the_same_image_in_one_chunk_per_plane_is_named_and_refused(tmp_path):
    # The copy as v0.10.1 wrote it before the fix: the same pixels, one chunk per plane.
    data = np.stack([pixels(c, 0, Y, 0, X) for c in range(C)])
    root, rel, limit = tmp_path / "exp", "ctrl/rep1/slide.ome.zarr", 32 * MIB
    path = write_ngff(root / rel, data, axes="cyx")
    assert window_chunk_need(path, MAPPING, limit) > 4 * PLANE
    (issue,) = check_window_chunks(root, {rel: MAPPING}, memory_limit=limit)
    assert issue.code == CODE and not issue.is_error and issue.paths == (rel,)
    assert "cannot be read in parts" in issue.message
    assert "reading one pixel needs up to" in issue.message
    assert "convert the original images again into a new folder" in issue.action
    assert "1024 x 1024" in issue.action
    with pytest.raises(WindowMemoryError) as opened:
        WindowReader(path, MAPPING, cache_bytes=MIB, memory_limit=limit)
    text = str(opened.value)
    assert f"chunks of {Y} x {X} pixels" in text and "convert the original images" in text
    with pytest.raises(WindowMemoryError) as read:  # without a reader, the same advice
        read_window(path, MAPPING, bounds=(0, 1, 0, 1), channels=[0], memory_limit=limit)
    assert f"chunks of {Y} x {X} pixels" in str(read.value)


def test_check_warns_about_a_slide_stored_in_one_chunk_per_plane(tmp_path, capsys):
    # A 12000 x 12000 slide (metadata only): preprocessing reads it in blocks, so the run's
    # check passes, but a 275 MiB chunk is decoded whole for every window: no reader serves it.
    root, out = tmp_path / "exp", tmp_path / "out"
    for condition in ("a", "b"):
        write_ngff(root / condition / "slide.zarr", Unwritten((2, 12000, 12000), "uint16"), "cyx")
    describe = ["describe", str(root), "--output", str(out), "--channels", "DNA,ACTIN"]
    describe += ["--image-type", "channels", "--accept-ids", "--comparable"]
    assert main([*describe, "--confirmed-on", "2026-12-04", "--publish"]) == 0
    capsys.readouterr()
    assert main(["check", str(root), "--output", str(out)]) == 0  # a warning, not an error
    text = capsys.readouterr().out
    assert "2 OME-Zarr images cannot be read in parts within the memory limit of 1.0 GiB" in text
    assert "  - a/slide.zarr\n  - b/slide.zarr" in text
    assert "convert the original images again" in text
    report = json.loads((out / "discovery_report.json").read_text(encoding="utf-8"))
    assert CODE in json.dumps(report)
