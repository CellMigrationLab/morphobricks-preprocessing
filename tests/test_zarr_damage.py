"""A damaged OME-Zarr image or mask is refused by name, with what to do (issue #735).

zarr gives the codec's own error ("error during blosc decompression: -1"), which names no file.
Every read of an image and of a mask says which one it is, that it is damaged or incomplete, and
to copy it again, as for TIFF files. Pixels changed inside an uncompressed chunk cannot be found.
A chunk with no file is read as the fill value (#739), which these tests keep as it is.
"""

from __future__ import annotations

import gc
import json
import logging

import numpy as np
import pytest

from damaged_zarr import DAMAGES, STORES, damage, pieces, write_store
from described_tree import run_described
from morphobricks_preprocessing import AxisMapping, MaskFile, prefill_mapping, read_mask
from morphobricks_preprocessing.cli import main
from morphobricks_preprocessing.masks import OME_ZARR, read_mask_file
from morphobricks_preprocessing.masks.window import read_mask_window
from morphobricks_preprocessing.plane_channels import read_xyc_plane
from morphobricks_preprocessing.plane_errors import PlaneReadError
from morphobricks_preprocessing.planes import plane_layout, read_plane
from morphobricks_preprocessing.preview import read_plane as read_preview
from morphobricks_preprocessing.window_reader import WindowReader
from morphobricks_preprocessing.windows import read_window
from morphobricks_preprocessing.zarr_damage import ZarrReadError, metadata_problem, reading_pixels
from morphobricks_preprocessing.zarr_input import NgffError, open_ngff
from zarr_tree import write_labels, write_ngff, zarr_major

pytest.importorskip("zarr")
if zarr_major() < 3:
    STORES = [s for s in STORES if s.startswith("v2")]

DATA = np.random.default_rng(1).integers(1, 900, (2, 64, 64)).astype(np.uint16)
CYX = AxisMapping("CYX", "CYX")
CHUNKS = (1, 32, 32)
ADVICE = r"is damaged or incomplete: copy it again from the original$"
CASES = [
    (store, how)
    for store in STORES
    for how in (*DAMAGES, *(("index", "chunk") if store.endswith("shard") else ()))
    if (store.split()[1], how) != ("none", "overwritten")
]


def _window(path, c):
    with WindowReader(path, CYX, cache_bytes=1 << 20) as reader:
        return reader.read_window(bounds=(0, 20, 0, 64), channels=[c], z=None, t=None)


IMAGE_READS = {
    "plane": lambda path, c: read_plane(path, CYX, c=c).pixels,
    "every channel": lambda path, c: read_xyc_plane(path, CYX),
    "window": lambda path, c: read_window(path, CYX, bounds=(0, 20, 0, 64), channels=[c]),
    "window reader": _window,
    "preview": lambda path, c: read_preview(path, CYX, c=c, max_side=64).pixels,
}


@pytest.mark.parametrize(("store", "how"), CASES)
def test_every_read_of_a_damaged_image_names_it_and_says_what_to_do(tmp_path, store, how):
    path = write_store(tmp_path / "a.ome.zarr", DATA, "cyx", store, CHUNKS)
    damage(pieces(path)[0], how)
    for name, read in IMAGE_READS.items():
        with pytest.raises(Exception, match=r"a\.ome\.zarr cannot be read: .* " + ADVICE) as said:
            read(path, 0)
        assert isinstance(said.value, PlaneReadError) or name == "preview"
        if name != "every channel":
            assert np.asarray(read(path, 1)).size  # the other channel's files are whole


@pytest.mark.parametrize("store", [s for s in STORES if s.endswith("blosc")])
def test_a_cut_chunk_of_noise_is_refused_not_read_past_its_end(tmp_path, store):
    # blosc keeps noise as it is, so it copies the missing bytes from whatever follows in memory.
    noise = np.random.default_rng(4).integers(0, 1 << 16, DATA.shape).astype(np.uint16)
    path = write_store(tmp_path / "a.ome.zarr", noise, "cyx", store, CHUNKS)
    np.testing.assert_array_equal(read_plane(path, CYX, c=0).pixels, noise[0])
    last = pieces(path)[3]
    last.write_bytes(last.read_bytes()[:-1])
    key = r"0\.1\.1" if store.startswith("v2") else "c/0/1/1"  # its key in the store
    said = rf"chunk {key} is cut short: (\d+) of (\d+) bytes\. It " + ADVICE
    with pytest.raises(PlaneReadError, match=said):
        read_plane(path, CYX, c=0)
    assert read_window(path, CYX, bounds=(0, 32, 0, 64), channels=[0]).size  # crosses whole chunks


@pytest.mark.parametrize("store", [s for s in STORES if s.endswith("blosc")])
def test_an_overwritten_blosc_chunk_is_damaged_not_cut_short(tmp_path, store):
    path = write_store(tmp_path / "a.ome.zarr", DATA, "cyx", store, CHUNKS)
    damage(pieces(path)[0], "overwritten")
    with pytest.raises(PlaneReadError, match=ADVICE) as said:
        read_plane(path, CYX, c=0)
    assert "cut short" not in str(said.value)


@pytest.mark.parametrize(
    "selection", [(0, [0, 1], slice(None)), (-1, slice(None), slice(None)), (5, 0, 0), (0, 0)]
)
def test_a_selection_in_error_is_not_called_damage(tmp_path, selection):
    import zarr

    path = write_store(tmp_path / "a.ome.zarr", DATA, "cyx", "v2 blosc", CHUNKS)
    array = zarr.open_array(str(path / "0"), mode="r")
    try:
        with reading_pixels(array, selection):
            array[selection]
    except Exception as exc:  # zarr's own error, as it is
        assert not isinstance(exc, ZarrReadError)
        assert "damaged" not in str(exc)


def test_a_damaged_image_read_in_blocks_is_named_too(tmp_path):
    data = np.random.default_rng(2).integers(1, 900, (1, 512, 512)).astype(np.uint16)
    path = write_ngff(tmp_path / "a.ome.zarr", data, "cyx", chunks=(1, 64, 64))
    limit = 4_000_000
    assert plane_layout(path, CYX, memory_limit=limit).in_blocks
    np.testing.assert_array_equal(read_plane(path, CYX, c=0, memory_limit=limit).pixels, data[0])
    damage(pieces(path)[-1], "cut")
    with pytest.raises(PlaneReadError, match=r"a\.ome\.zarr cannot be read: .* " + ADVICE):
        read_plane(path, CYX, c=0, memory_limit=limit)


def _mask(path, data, axes):
    name = f"{path.name}/labels/cells"
    return MaskFile(path.name, "cells", name, OME_ZARR, data.shape, data.dtype, axes)


def _labelled(tmp_path, store, chunks, data=DATA):
    """An image whose label image ``cells`` (``TYX``) is stored as ``store`` says."""
    version = "0.5" if store.startswith("v3") else "0.4"
    path = write_ngff(tmp_path / "a.ome.zarr", data, "tyx", version=version)
    write_labels(path, {"cells": data}, "tyx", version=version)
    attributes = (path / "labels/cells") / ("zarr.json" if version == "0.5" else ".zattrs")
    kept = attributes.read_bytes()
    write_store(path / "labels/cells", data, "tyx", store, chunks)
    attributes.write_bytes(kept)
    return path, _mask(path, data, "TYX")


@pytest.mark.parametrize(("store", "how"), CASES)
def test_every_read_of_a_damaged_mask_names_it_and_says_what_to_do(tmp_path, store, how):
    path, mask = _labelled(tmp_path, store, CHUNKS)
    damage(pieces(path / "labels/cells")[0], how)
    said = r"the mask \S*a\.ome\.zarr/labels/cells cannot be read: .* " + ADVICE
    for read in (
        lambda t: read_mask(mask, None, tmp_path, t=t),
        lambda t: read_mask_file(path / "labels/cells", t=t),
        lambda t: read_mask_window(mask, None, tmp_path, bounds=(0, 20, 0, 64), t=t),
    ):
        with pytest.raises(ValueError, match=said):
            read(0)
        assert read(1).size


def test_a_damaged_chunk_of_several_planes_is_refused_when_read_in_parts(tmp_path):
    data = np.kron(DATA, np.ones((1, 4, 4))).astype(np.uint16)
    path, mask = _labelled(tmp_path, "v2 blosc", (2, 64, 64), data)
    low = 500_000
    np.testing.assert_array_equal(read_mask(mask, None, tmp_path, t=1, memory_limit=low), data[1])
    damage(pieces(path / "labels/cells")[0], "cut")
    for limit in (low, 1 << 30):  # one chunk at a time, and all of them by one read
        with pytest.raises(ValueError, match=r"labels/cells cannot be read: .* " + ADVICE):
            read_mask(mask, None, tmp_path, t=1, memory_limit=limit)


METADATA = {"cut": b'{"a": ', "emptied": b"", "no text": b"\xff\xfe", "no object": b"[]"}


@pytest.mark.parametrize("content", METADATA)
@pytest.mark.parametrize("store", [s for s in STORES if s.endswith("blosc")])
def test_metadata_that_cannot_be_read_is_one_refusal_with_what_to_do(tmp_path, store, content):
    path, mask = _labelled(tmp_path, store, CHUNKS)
    array = "0/.zarray" if store.startswith("v2") else "0/zarr.json"
    group = ".zattrs" if store.startswith("v2") else "zarr.json"
    again = r".*may be damaged or incomplete: copy it again from the original$"
    for place in (f"labels/cells/{array}", f"labels/{group}", f"labels/cells/{group}"):
        kept = (path / place).read_bytes()
        (path / place).write_bytes(METADATA[content])
        for read in (
            lambda: read_mask(mask, None, tmp_path, t=0),
            lambda: read_mask_file(path / "labels/cells", t=0),
            lambda: read_mask_window(mask, None, tmp_path, bounds=(0, 9, 0, 9), t=0),
        ):
            with pytest.raises(
                ValueError, match=r"^the mask \S*/cells could not be opened: " + again
            ):
                read()
        (path / place).write_bytes(kept)
    for place in (array, group):
        kept = (path / place).read_bytes()
        (path / place).write_bytes(METADATA[content])
        with pytest.raises(NgffError, match=again):
            open_ngff(path)
        with pytest.raises(
            PlaneReadError, match=r"a\.ome\.zarr cannot be opened as an OME-Z" + again
        ):
            read_plane(path, AxisMapping("TYX", "TYX"), t=0)
        (path / place).write_bytes(kept)


def test_an_array_header_without_its_fields_is_refused(tmp_path):
    path = write_ngff(tmp_path / "a.zarr", DATA, "cyx")
    header = json.loads((path / "0/.zarray").read_text())
    del header["shape"]
    for content in ({}, header):
        (path / "0/.zarray").write_text(json.dumps(content))
        with pytest.raises(NgffError, match="level-0 array '0'"):
            open_ngff(path)


def test_what_is_not_damage_is_not_called_damage():
    class UnknownCodecError(ValueError):
        pass

    for exc in (PermissionError("not allowed"), UnknownCodecError("no codec 'x'")):
        assert "damaged" not in metadata_problem("its metadata cannot be read", exc)
    with pytest.raises(ZarrReadError, match=r"^not allowed$"), reading_pixels(None, ()):
        raise PermissionError("not allowed")
    with pytest.raises(MemoryError), reading_pixels(None, ()):
        raise MemoryError


@pytest.mark.parametrize("store", STORES)
def test_a_chunk_or_shard_with_no_file_is_still_read_as_zeros(tmp_path, store):
    path = write_store(tmp_path / "a.ome.zarr", DATA, "cyx", store, CHUNKS)
    pieces(path)[0].unlink()
    side = 64 if store.endswith("shard") else 32
    expected = DATA[0].copy()
    expected[:side, :side] = 0
    np.testing.assert_array_equal(read_plane(path, CYX, c=0).pixels, expected)


def test_a_refused_read_leaves_no_message_of_python_behind(tmp_path, caplog):
    path = write_store(tmp_path / "a.ome.zarr", DATA, "cyx", "v2 blosc", (1, 8, 8))
    damage(pieces(path)[0], "cut")
    with caplog.at_level(logging.ERROR, logger="asyncio"):
        with pytest.raises(PlaneReadError):
            read_plane(path, CYX, c=0)
        gc.collect()
    assert not caplog.records


@pytest.fixture
def experiment(tmp_path):
    """An experiment of two images, each with a label image of 64 objects."""
    labels = np.kron(np.arange(1, 65).reshape(8, 8), np.ones((32, 32))).astype(np.uint16)
    for name in "ab":
        pixels = np.random.default_rng(1).integers(1, 900, (2, 256, 256)).astype(np.uint16)
        path = tmp_path / "exp/ctrl/rep1" / f"{name}.ome.zarr"
        write_ngff(path, pixels, "cyx", chunks=(1, 64, 64))
        write_labels(path, {"cells": labels}, "yx", chunks=(64, 64))
    return tmp_path / "exp", tmp_path / "out"


@pytest.mark.parametrize("limit", ["1GiB", "900KiB"])  # whole planes, and bands
def test_the_mask_step_names_a_damaged_label_image(experiment, capsys, limit):
    root, out = experiment
    damage(pieces(root / "ctrl/rep1/a.ome.zarr/labels/cells")[3], "cut")
    assert run_described(root, prefill_mapping("CYX"), output_folder=out).written
    assert main(["masks", "--output", str(out), "--memory-limit", limit]) == 1
    said = " ".join(capsys.readouterr().out.split())
    assert "The masks cannot be used: the mask ctrl/rep1/a.ome.zarr/labels/cells cannot be" in said
    assert "It is damaged or incomplete: copy it again from the original" in said


def test_a_run_names_a_damaged_image(experiment):
    root, out = experiment
    damage(pieces(root / "ctrl/rep1/a.ome.zarr")[1], "cut")
    result = run_described(root, prefill_mapping("CYX"), output_folder=out)
    assert not result.written
    (issue,) = [i for i in result.issues if i.code == "unreadable_planes"]
    assert "a.ome.zarr cannot be read: " in issue.message
    assert "It is damaged or incomplete: copy it again" in issue.message


@pytest.mark.skipif(zarr_major() < 3, reason="zarr 2 reads in the calling thread, with no loop")
def test_a_read_that_fails_ends_the_tasks_it_leaves_behind(caplog):
    import asyncio

    from morphobricks_preprocessing.zarr_input import _run_on_own_loop

    async def chunks():
        for _ in range(3):  # the other chunks, still waiting when one fails
            asyncio.ensure_future(asyncio.sleep(60))
        await asyncio.sleep(0)
        raise ValueError("error during blosc decompression: -1")

    with caplog.at_level(logging.ERROR, logger="asyncio"):
        with pytest.raises(ValueError, match="blosc"):
            _run_on_own_loop(chunks())
        gc.collect()
    assert not [r for r in caplog.records if "destroyed but it is pending" in r.getMessage()]
