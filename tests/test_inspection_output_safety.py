"""The inspection folder's safety and its check (Spec ADR 0015 IC1, IC2; review of #683).

No file is written through a link or over another; a stray file, folder or link, a record that
does not name the files or misses a field, and a thumbnail over the size limit fail the check;
a full-resolution file holds no library version; names a file system cannot hold are refused.
The stand-in brick and its declaration are :mod:`test_inspection_output`'s.
"""

from __future__ import annotations

import json
import os
import zlib

import numpy as np
import pytest
import tifffile

from morphobricks_preprocessing import RunInputs
from morphobricks_preprocessing import inspection_inventory as inventory
from morphobricks_preprocessing.entry_settings import read_declaration, resolve_settings
from morphobricks_preprocessing.inspection_output import (
    InspectionError,
    InspectionWriter,
    check_inspection,
)
from morphobricks_preprocessing.inspection_render import MAX_SIDE, png_bytes
from morphobricks_preprocessing.testing import make_described_run
from test_inspection_output import (
    DECLARED,
    DEFAULTS,
    INVENTORY,
    KEY,
    REDUCED,
    SOURCE,
    VALID,
    _brick,
    _declaration,
    _given,
)


@pytest.fixture(scope="module")
def run(tmp_path_factory):
    return make_described_run(tmp_path_factory.mktemp("v01"), VALID["v01"].data)


# --- review of #683: links, stray entries, the record's fields, overwriting ---------------


def _done(run, tmp_path):
    """A published stand-in output with thumbnails, and what checking it needs."""
    _, _, keys, settings = _brick(run, tmp_path / "out")
    return tmp_path / "out" / "inspection", keys, settings, RunInputs.open(run.output)


def _full_writer(run, tmp_path, declaration=None):
    declaration = declaration or _declaration()
    inputs = RunInputs.open(run.output)
    settings = resolve_settings(declaration, _given("full"), inputs=inputs)
    return InspectionWriter(tmp_path / "i", declaration, settings, inputs=inputs)


BRIGHT = np.zeros((3, 4), bool)


def test_a_full_file_is_never_written_through_a_dangling_link(run, tmp_path):
    writer = _full_writer(run, tmp_path)
    target = tmp_path / "outside.ome.tif"
    place = tmp_path / "i" / KEY.path / "full"
    place.mkdir(parents=True)
    (place / "threshold.DNA.ome.tif").symlink_to(target)
    with pytest.raises(FileExistsError):
        writer.full(KEY, "threshold", BRIGHT, source=SOURCE, channel="DNA")
    assert not target.exists()


def test_inspection_json_is_never_written_through_a_dangling_link(run, tmp_path):
    writer = _full_writer(run, tmp_path)
    target = tmp_path / "outside.json"
    folder = tmp_path / "i"
    folder.mkdir()
    try:
        (folder / "inspection.json").symlink_to(target)
    except OSError:
        pytest.skip("symbolic links cannot be created here")
    with pytest.raises(FileExistsError):
        writer.finish([])
    assert not target.exists()


@pytest.mark.parametrize("linked", ["key", "full", "root"])
def test_an_inspection_folder_that_is_a_link_is_refused(run, tmp_path, linked):
    writer = _full_writer(run, tmp_path)
    outside = tmp_path / "outside"
    outside.mkdir()
    folder = {
        "root": tmp_path / "i",
        "key": tmp_path / "i" / "CTRL",
        "full": tmp_path / "i" / KEY.path / "full",
    }[linked]
    folder.parent.mkdir(parents=True, exist_ok=True)
    folder.symlink_to(outside, target_is_directory=True)
    with pytest.raises(InspectionError, match="is a link"):
        writer.full(KEY, "threshold", BRIGHT, source=SOURCE, channel="DNA")
    assert list(outside.iterdir()) == []


@pytest.mark.parametrize("name", ["full/threshold.DNA.ome.tif", "threshold.DNA.png"])
def test_an_existing_file_is_never_overwritten(run, tmp_path, name):
    writer = _full_writer(run, tmp_path)
    path = tmp_path / "i" / KEY.path / name
    path.parent.mkdir(parents=True)
    path.write_bytes(b"keep")
    with pytest.raises(FileExistsError):
        if name.endswith(".png"):
            writer.channel(
                KEY, "threshold", REDUCED, source=SOURCE, colour_scale="display_only",
                channel="DNA",
            )  # fmt: skip
        else:
            writer.full(KEY, "threshold", BRIGHT, source=SOURCE, channel="DNA")
    assert path.read_bytes() == b"keep"


def test_an_existing_record_is_never_overwritten(run, tmp_path):
    writer = _full_writer(run, tmp_path)
    (tmp_path / "i").mkdir()
    (tmp_path / "i" / "inspection.json").write_text("keep", encoding="utf-8")
    with pytest.raises(FileExistsError):
        writer.finish([])
    assert (tmp_path / "i" / "inspection.json").read_text(encoding="utf-8") == "keep"


def test_a_full_file_has_fixed_metadata_and_deflate_level(run, tmp_path):
    writer = _full_writer(run, tmp_path)
    array = np.arange(12, dtype=np.uint16).reshape(3, 4)
    relative = writer.full(KEY, "threshold", array, source=SOURCE, channel="DNA")
    data = (tmp_path / "i" / relative).read_bytes()
    assert b"tifffile" not in data  # no version of the writing library in the bytes
    assert b'Creator="morphobricks_preprocessing inspection"' in data
    with tifffile.TiffFile(tmp_path / "i" / relative) as tiff:
        assert tiff.pages[0].software == "morphobricks_preprocessing inspection"
        strip = tiff.filehandle
        page = tiff.pages[0]
        strip.seek(page.dataoffsets[0])
        compressed = strip.read(page.databytecounts[0])
    # A zlib stream at level 6: its header says so, and it holds the array as measured.
    assert compressed[:2] == b"\x78\x9c"
    assert zlib.decompress(compressed) == array.tobytes()


def test_a_mode_outside_the_three_is_refused_by_the_writer(tmp_path):
    values = {"common.level": 0.5, "common.show_region": True, "common.inspection": "all"}
    with pytest.raises(InspectionError, match="is one of"):
        InspectionWriter(tmp_path / "i", _declaration(), values)
    with pytest.raises(InspectionError, match="is one of"):
        check_inspection(tmp_path / "i", _declaration(), values, [])


def test_a_writer_needs_an_inventory(tmp_path):
    declared = {k: v for k, v in DECLARED.items() if "inspection" not in k}
    bare = read_declaration("demo", DEFAULTS, declared)
    with pytest.raises(InspectionError, match="declares no inspection inventory"):
        InspectionWriter(tmp_path / "i", bare, {"common.inspection": "thumbnails"})


def test_an_item_not_declared_full_is_never_written_at_full_resolution(run, tmp_path):
    changed = {**INVENTORY, "threshold": {**INVENTORY["threshold"], "full": False}}
    writer = _full_writer(run, tmp_path, _declaration(inspection=changed))
    with pytest.raises(InspectionError, match="is not declared full"):
        writer.full(KEY, "threshold", BRIGHT, source=SOURCE, channel="DNA")
    assert not (tmp_path / "i" / KEY.path / "full").exists()


@pytest.mark.parametrize(
    "channel",
    ["../x", "a/b", ".hidden", "CON", "nul.txt", "Com1", "dna.", "a" * 256, "", " dna", "dna ",
     "CON .txt", "a\tb", "a\nb", "dna\n", "a\u00a0b", "a:b", "a#b", "d\u00e9", ")a"],
)  # fmt: skip
def test_an_unsafe_channel_id_is_refused(channel):
    item = inventory.InventoryItem("x", "input", channels={"setting": "common.c"})
    with pytest.raises(inventory.InventoryError):
        inventory.item_channels(item, {"common.c": [channel]}, ())
    with pytest.raises(inventory.InventoryError):
        inventory.item_channels(inventory.InventoryItem("x", "input", channels={
            "from_folder": "channel_ids"}), {}, (channel,))  # fmt: skip


def test_a_safe_name_up_to_255_bytes_is_kept():
    assert inventory.safe_part("a" * 255, "x") == "a" * 255
    assert inventory.safe_part("CONTROL.v2", "x") == "CONTROL.v2"


@pytest.mark.parametrize("name", ["Image (1)", "(1) image", "a b", "CON (1)", "a  b (2).v2", "a+b"])
def test_a_name_with_spaces_and_parentheses_is_kept(name):
    """Owner decision of 15 December 2026: microscopes and Windows copies name files so."""
    assert inventory.safe_part(name, "x") == name
    assert inventory.key_path(("CTRL 1", "rep (1)", "single", name)) == (
        f"CTRL 1/rep (1)/single/{name}"
    )


def test_a_stray_file_with_a_consistent_record_is_refused(run, tmp_path):
    folder, keys, settings, inputs = _done(run, tmp_path)
    (folder / keys[0].path / "stray.png").write_bytes(b"")
    with pytest.raises(InspectionError, match=r"missing \[\], extra \['.*/stray.png'\]"):
        check_inspection(folder, _declaration(), settings, keys, inputs)


@pytest.mark.parametrize("kind", ["empty", "link"])
def test_a_stray_folder_or_a_link_is_refused(run, tmp_path, kind):
    folder, keys, settings, inputs = _done(run, tmp_path)
    if kind == "empty":
        (folder / keys[0].path / "spare").mkdir()
        match = r"extra \['.*/spare'\]"
    else:
        (tmp_path / "elsewhere").mkdir()
        (tmp_path / "elsewhere" / "x.png").write_bytes(b"")
        os.symlink(tmp_path / "elsewhere", folder / keys[0].path / "spare")
        match = "is a link"
    with pytest.raises(InspectionError, match=match):
        check_inspection(folder, _declaration(), settings, keys, inputs)


def _edit_record(folder, change):
    data = json.loads((folder / "inspection.json").read_text(encoding="utf-8"))
    change(data["files"])
    (folder / "inspection.json").write_text(json.dumps(data), encoding="utf-8")


def test_the_record_must_name_exactly_the_files(run, tmp_path):
    folder, keys, settings, inputs = _done(run, tmp_path)
    name = f"{keys[0].path}/input.DNA.png"
    _edit_record(folder, lambda files: files.update({"elsewhere.png": files.pop(name)}))
    with pytest.raises(InspectionError, match="does not name exactly"):
        check_inspection(folder, _declaration(), settings, keys, inputs)


@pytest.mark.parametrize("field", ["source", "transform", "colour_scale"])
def test_each_entry_names_its_source_transform_and_colour_scale(run, tmp_path, field):
    folder, keys, settings, inputs = _done(run, tmp_path)
    name = f"{keys[0].path}/input.DNA.png"
    _edit_record(folder, lambda files: files[name].pop(field))
    with pytest.raises(InspectionError, match="has no source, transform or colour_scale"):
        check_inspection(folder, _declaration(), settings, keys, inputs)


def test_a_thumbnail_over_1024_pixels_is_refused(run, tmp_path):
    folder, keys, settings, inputs = _done(run, tmp_path)
    path = folder / keys[0].path / "input.DNA.png"
    path.unlink()
    path.write_bytes(png_bytes(np.zeros((1, MAX_SIDE + 1), np.uint8)))
    with pytest.raises(InspectionError, match="over 1024 pixels"):
        check_inspection(folder, _declaration(), settings, keys, inputs)


def test_none_refuses_an_existing_folder(tmp_path):
    values = {"common.level": 0.5, "common.show_region": True, "common.inspection": "none"}
    (tmp_path / "i").mkdir()
    with pytest.raises(InspectionError, match='"none" writes nothing'):
        check_inspection(tmp_path / "i", _declaration(), values, [])
