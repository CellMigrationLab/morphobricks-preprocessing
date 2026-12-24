"""Whose fault an error of reading is (contract §21.1): one test per kind of error."""

from __future__ import annotations

import gzip
import os

import numpy as np
import pytest
import tifffile

from damaged_zarr import damage, pieces, write_store
from morphobricks_preprocessing import (
    MASK_DAMAGED,
    AxisMapping,
    MaskFile,
    PlaneMemoryError,
    PlaneReadError,
    RunInputsError,
    entry_error_json,
    image_at_fault,
    read_mask,
    read_plane,
)
from morphobricks_preprocessing.mask_rules import MaskContradictsRepresentationError
from morphobricks_preprocessing.masks import FOLDER, OME_ZARR, read_mask_file
from morphobricks_preprocessing.masks.header import (
    MaskDamagedError,
    MaskLossyCodecError,
    _mask_header,
)
from morphobricks_preprocessing.masks.parts import MaskMemoryError
from morphobricks_preprocessing.masks.window import open_mask_windows, read_mask_window
from morphobricks_preprocessing.plane_errors import CompressionNotBoundedError
from morphobricks_preprocessing.run_folder_errors import run_folder_stale
from morphobricks_preprocessing.window_reader import WindowReader, WindowReaderClosedError
from morphobricks_preprocessing.windows import (
    WindowBoundsError,
    WindowChannelError,
    WindowLayoutError,
    WindowLevelError,
    WindowMemoryError,
    WindowSourceChangedError,
    read_window,
)
from morphobricks_preprocessing.zarr_input import NgffError, ZarrUnavailableError
from zarr_tree import write_labels, write_ngff

YX = AxisMapping("YX", "YX")
CYX = AxisMapping("CYX", "CYX")
DATA = np.random.default_rng(1).integers(1, 900, (64, 64)).astype(np.uint16)
WINDOW = (0, 20, 0, 64)


class UnknownCodecError(ValueError):
    """As zarr and numcodecs name it."""


def _caused(error, cause):
    """Return ``error`` as raised from ``cause``."""
    error.__cause__ = cause
    return error


def _raised(read, *args, **kwargs):
    with pytest.raises(Exception) as said:  # noqa: PT011 - the test is about which error it is
        read(*args, **kwargs)
    return said.value


def _tiff(path, damaged=True, **how):
    """Write a compressed TIFF plane, with its pixels overwritten when ``damaged``."""
    tifffile.imwrite(path, DATA, compression="zlib", metadata={"axes": "YX"}, **how)
    if damaged:
        with tifffile.TiffFile(path) as tif:
            offsets, counts = tif.pages[0].dataoffsets, tif.pages[0].databytecounts
        content = bytearray(path.read_bytes())
        content[offsets[0] : offsets[0] + counts[0]] = b"\xff" * counts[0]
        path.write_bytes(content)
    return path


def _mask(folder):
    axes, shape, dtype = _mask_header(MaskFile("", "", "m.tif", FOLDER), folder, folder)
    return MaskFile("", "", "m.tif", FOLDER, shape, dtype, axes)


THE_IMAGE = {
    "not decoded": PlaneReadError("Page 0 of a.tif cannot be decoded"),
    "not decoded, from a codec": _caused(PlaneReadError("a.tif"), RuntimeError("zlib")),
    "a codec's TypeError": _caused(PlaneReadError("a.tif"), TypeError("a damaged header")),
    "a damaged gzip piece": _caused(PlaneReadError("a.zarr"), gzip.BadGzipFile("not gzip")),
    "a codec that is not bounded": CompressionNotBoundedError("webp"),
    "pages not in parts": WindowLayoutError("a.tif"),
    "a damaged mask": MaskDamagedError("m.tif"),
    "a lossy mask": MaskLossyCodecError("m.tif", "JPEG", 7),
    "a label out of range": ValueError("the mask m.tif holds labels above 2147483647"),
    "a damaged OME-Zarr header": NgffError("the metadata cannot be read"),
}
NOT_THE_IMAGE = {
    "memory": MemoryError(),
    "memory, two errors down": _caused(
        ValueError("m"), _caused(PlaneReadError("a"), MemoryError())
    ),
    "a plane over the limit": PlaneMemoryError("a.tif needs 2 GiB"),
    "a window over the limit": WindowMemoryError("a.tif needs 2 GiB"),
    "a mask over the limit": MaskMemoryError("m.tif needs 2 GiB"),
    "permission": PermissionError(13, "Permission denied"),
    "permission, decoding": _caused(PlaneReadError("a.tif"), PermissionError(13, "no")),
    "a file that is gone": FileNotFoundError(2, "No such file"),
    "a disk or network error": _caused(PlaneReadError("a.tif"), OSError(5, "Input/output error")),
    "no package": ModuleNotFoundError("No module named 'imagecodecs'"),
    "no zarr": _caused(PlaneReadError("a.zarr"), ZarrUnavailableError("OME-Zarr needs zarr")),
    "no codec": _caused(PlaneReadError("a.zarr"), UnknownCodecError("codec 'x'")),
    "a changed file": run_folder_stale(["a.tif"], "fingerprint", at_read=True),
    "a refusal without a code": RunInputsError("the run cannot be used"),
    "a mask that is not as described": MaskContradictsRepresentationError("m.tif"),
    "window bounds": WindowBoundsError("outside"),
    "window level": WindowLevelError("level 1"),
    "window channel": WindowChannelError("no channel 4"),
    "a closed reader": WindowReaderClosedError("closed"),
    "a changed window source": WindowSourceChangedError("a.tif changed"),
    "TypeError": TypeError("z is not a whole number"),
    "IndexError": IndexError("z=9 is outside the image"),
    "AttributeError": AttributeError("no attribute"),
    "KeyError": KeyError("x"),
    "NameError": NameError("x"),
    "RuntimeError": RuntimeError("x"),
}


@pytest.mark.parametrize("kind", THE_IMAGE)
def test_the_image_is_at_fault(kind):
    assert image_at_fault(THE_IMAGE[kind]) is True


@pytest.mark.parametrize("kind", NOT_THE_IMAGE)
def test_the_image_is_not_at_fault(kind):
    assert image_at_fault(NOT_THE_IMAGE[kind]) is False


@pytest.mark.parametrize("read", ["plane", "window"])
def test_a_damaged_tiff_image_is_at_fault(tmp_path, read):
    path = _tiff(tmp_path / "a.tif")
    if read == "plane":
        error = _raised(read_plane, path, YX)
    else:
        error = _raised(read_window, path, YX, bounds=WINDOW, channels=[0])
    assert isinstance(error, PlaneReadError)
    assert image_at_fault(error)


def test_a_file_that_is_no_image_is_at_fault_and_one_that_is_gone_is_not(tmp_path):
    path = tmp_path / "a.tif"
    assert not image_at_fault(_raised(read_plane, path, YX))
    path.write_bytes(b"not a picture")
    assert image_at_fault(_raised(read_plane, path, YX))


@pytest.mark.skipif(not hasattr(os, "geteuid") or os.geteuid() == 0, reason="root reads any file")
def test_an_image_or_mask_without_permission_is_not_at_fault(tmp_path):
    path, mask = _tiff(tmp_path / "a.tif", damaged=False), _tiff(tmp_path / "m.tif", damaged=False)
    path.chmod(0)
    mask.chmod(0)
    for error in (_raised(read_plane, path, YX), _raised(read_mask_file, mask)):
        assert not image_at_fault(error)
        assert getattr(error, "code", None) is None


@pytest.mark.parametrize("lack", [MemoryError(), ImportError("no decoder"), OSError(5, "disk")])
def test_what_this_computer_lacks_while_decoding_is_not_the_image_s_fault(
    tmp_path, monkeypatch, lack
):
    path = _tiff(tmp_path / "m.tif", damaged=False)
    mask = _mask(tmp_path)

    def fail(*args, **kwargs):
        raise lack

    monkeypatch.setattr(tifffile.TiffPage, "asarray", fail)
    monkeypatch.setattr(tifffile.TiffPage, "decode", property(lambda self: fail))
    for error in (
        _raised(read_plane, path, YX),
        _raised(read_mask, mask, tmp_path, tmp_path),
        _raised(read_mask_window, mask, tmp_path, tmp_path, bounds=WINDOW),
    ):
        assert not image_at_fault(error), repr(error)
        assert getattr(error, "code", None) is None


def test_a_damaged_mask_has_the_code_however_it_is_read(tmp_path):
    path = _tiff(tmp_path / "m.tif")
    mask = _mask(tmp_path)
    errors = [
        _raised(read_mask, mask, tmp_path, tmp_path),
        _raised(read_mask_file, path),
        _raised(read_mask_window, mask, tmp_path, tmp_path, bounds=WINDOW),
    ]
    with open_mask_windows(mask, tmp_path, tmp_path, memory_limit=1 << 30) as windows:
        errors.append(_raised(windows.read, WINDOW))
    path.write_bytes(b"not a mask")
    errors.append(_raised(read_mask_file, path))
    errors.append(_raised(read_mask_window, mask, tmp_path, tmp_path, bounds=WINDOW))
    for error in errors:
        assert isinstance(error, ValueError)
        assert error.code == MASK_DAMAGED == "MASK_DAMAGED"
        assert image_at_fault(error)
        assert MASK_DAMAGED not in str(error)
        assert '"MASK_DAMAGED"' in str(entry_error_json(error))
    assert isinstance(errors[2], PlaneReadError)  # as a window read always raised


def test_a_damaged_ome_zarr_mask_has_the_code_however_it_is_read(tmp_path):
    pytest.importorskip("zarr")
    path = write_ngff(tmp_path / "a.ome.zarr", DATA, "yx")
    write_labels(path, {"m": DATA}, "yx")
    mask = MaskFile("", "", "a.ome.zarr/labels/m", OME_ZARR, DATA.shape, DATA.dtype, "YX")
    damage(pieces(path / "labels" / "m")[0], "cut")
    errors = [
        _raised(read_mask, mask, None, tmp_path),
        _raised(read_mask_window, mask, None, tmp_path, bounds=WINDOW),
    ]
    with open_mask_windows(mask, None, tmp_path, memory_limit=1 << 30) as windows:
        errors.append(_raised(windows.read, WINDOW))
    for error in errors:
        assert error.code == MASK_DAMAGED, repr(error)
        assert image_at_fault(error)


@pytest.mark.parametrize("store", ["v2 blosc", "v2 zstd"])
def test_a_damaged_piece_of_an_ome_zarr_image_is_at_fault(tmp_path, store):
    path = write_store(tmp_path / "a.ome.zarr", DATA[None], "cyx", store, (1, 32, 32))
    damage(pieces(path)[0], "overwritten")
    assert image_at_fault(_raised(read_plane, path, CYX, c=0))
    assert image_at_fault(_raised(read_window, path, CYX, bounds=WINDOW, channels=[0]))


def test_a_closed_reader_s_window_is_not_the_image_s_fault(tmp_path):
    with WindowReader(_tiff(tmp_path / "a.tif", damaged=False), YX, cache_bytes=1 << 20) as reader:
        pass
    error = _raised(reader.read_window, bounds=WINDOW, channels=[0], z=None, t=None)
    assert isinstance(error, WindowReaderClosedError)
    assert not image_at_fault(error)
