"""A folder of copies made before the name of a single channel was kept (issue #856)."""

from __future__ import annotations

import json

import numpy as np
import pytest
import tifffile

from morphobricks_preprocessing import AxisMapping, convert_experiment
from morphobricks_preprocessing.conversion_record import RECORD_FILENAME
from morphobricks_preprocessing.fingerprint import current_fingerprint
from morphobricks_preprocessing.manifest import file_sha256

SWAPPED = AxisMapping("YX", ("X", "Y"))
NAMES = ("c/a.tif", "c/b.tif")


def image(path, start=0):
    path.parent.mkdir(parents=True, exist_ok=True)
    pixels = np.arange(start, start + 54, dtype=np.uint16).reshape(6, 9)
    named = {"axes": "YX", "Channel": {"Name": ["DAPI"]}}
    tifffile.imwrite(path, pixels, ome=True, metadata=named)


@pytest.fixture
def earlier(tmp_path):
    """An experiment and its copies as 0.11.3 left them: no channel name, in copy or record."""
    exp, copies = tmp_path / "exp", tmp_path / "copies"
    for name in NAMES:
        image(exp / name)
    assert convert_experiment(exp, SWAPPED, copies).written

    def strip(data):
        data["versions"]["morphobricks-preprocessing"] = "0.11.3"
        for entry in data["files"]:
            copy = copies / entry["relative_path"]
            assert entry["channel_names"] == ["DAPI"]
            tifffile.tiffcomment(copy, tifffile.tiffcomment(copy).replace(' Name="DAPI"', ""))
            assert "DAPI" not in tifffile.tiffcomment(copy)
            found = current_fingerprint(copy)
            entry["copy"] = {"size": found.size, "mtime_ns": found.mtime_ns}
            entry.update(channel_names=[], copy_sha256=file_sha256(copy))

    _edit(copies, strip)
    return exp, copies


def _edit(copies, change):
    path = copies / RECORD_FILENAME
    data = json.loads(path.read_text(encoding="utf-8"))
    change(data)
    path.write_text(json.dumps(data, indent=2), encoding="utf-8")


def _files(folder):
    return {p: p.read_bytes() for p in sorted(folder.rglob("*")) if p.is_file()}


def test_the_whole_folder_is_kept_with_its_record(earlier):
    exp, copies = earlier
    before = _files(copies)
    again = convert_experiment(exp, SWAPPED, copies)
    assert again.written and again.reused == NAMES and not again.converted
    assert again.record_sha256 == file_sha256(copies / RECORD_FILENAME)
    assert _files(copies) == before


def _newer(exp, copies):
    _edit(copies, lambda d: d["versions"].update({"morphobricks-preprocessing": "0.12.0"}))


def _unknown(exp, copies):
    _edit(copies, lambda d: d["versions"].update({"morphobricks-preprocessing": "0.0.0+unknown"}))


def _no_version(exp, copies):
    _edit(copies, lambda d: d["versions"].pop("morphobricks-preprocessing"))


def _image_added(exp, copies):
    image(exp / "c" / "new.tif")


def _image_removed(exp, copies):
    (exp / "c" / "b.tif").unlink()


def _source_changed(exp, copies):
    image(exp / "c" / "b.tif", start=1)


def _copy_changed(exp, copies):
    data = bytearray((copies / "c" / "b.tif").read_bytes())
    data[-1] ^= 1
    (copies / "c" / "b.tif").write_bytes(data)


def _other_difference(exp, copies):
    _edit(copies, lambda d: d["files"][1].update(significant_bits=12))


def _one_has_the_name(exp, copies):
    _edit(copies, lambda d: d["files"][1].update(channel_names=["DAPI"]))


def _other_experiment(exp, copies):
    _edit(copies, lambda d: d.update(source_root="/another/experiment"))


@pytest.mark.parametrize(
    "change",
    [
        _newer,
        _unknown,
        _no_version,
        _image_added,
        _image_removed,
        _source_changed,
        _copy_changed,
        _other_difference,
        _one_has_the_name,
        _other_experiment,
    ],
)
def test_any_other_difference_is_refused_and_nothing_is_written(earlier, change):
    exp, copies = earlier
    change(exp, copies)
    before = _files(copies)
    again = convert_experiment(exp, SWAPPED, copies)
    assert not again.written and "copy_differs" in {i.code for i in again.issues}
    assert _files(copies) == before


def test_other_options_are_refused(earlier):
    exp, copies = earlier
    again = convert_experiment(exp, SWAPPED, copies, missing_as_singleton=True)
    assert not again.written and [i.code for i in again.issues] == ["copy_differs"]
