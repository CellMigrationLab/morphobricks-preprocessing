"""The ``inspection`` setting, the inventory block and the inspection folder (Spec ADR 0015 I1, I2).

A stand-in brick on a run from Spec fixture v01: it reads each plane once, writes a table (its
scientific output), and renders what it measured through :class:`InspectionWriter`: the input
per channel, a thresholded channel (a transform depending on a setting) and the bright region
over the input (written only when a setting asks). Rows IC1 (the declared inventory, nothing
missing or extra, ``inspection.json`` complete, in the record's outputs, within the size limit),
IC2 (byte-identical runs) and IC4 (``"none"`` writes nothing; ``"full"`` writes compressed
OME-TIFF equal to what was measured).
"""

from __future__ import annotations

import json
import re

import numpy as np
import pytest
import tifffile

from morphobricks_preprocessing import RunInputs
from morphobricks_preprocessing import entry_record as entry
from morphobricks_preprocessing import inspection_inventory as inventory
from morphobricks_preprocessing.entry_errors import EntryError
from morphobricks_preprocessing.entry_settings import (
    SPEC_DEFAULTS,
    DeclarationError,
    read_declaration,
    resolve_settings,
)
from morphobricks_preprocessing.inspection_output import (
    ImageKey,
    InspectionError,
    InspectionWriter,
    check_inspection,
    expected_inventory,
    png_size,
    reuse_note,
)
from morphobricks_preprocessing.inspection_render import MAX_SIDE, reduce_array
from morphobricks_preprocessing.testing import make_described_run
from spec_pin import fixtures

VALID = {item.name.split("_")[0]: item for item in fixtures("valid")}
DEFAULTS = {
    "settings_version": 1,
    "common": {
        "level": {"unit": "1", "help": "Threshold, as a share of the plane's maximum."},
        "show_region": {"unit": "", "help": "Draw the bright region."},
    },
}
INSPECTION = {**inventory.SETTING_DECLARATION, "help": "Inspection outputs."}
INVENTORY = {
    "input": {"kind": "input", "channels": {"from_folder": "channel_ids"}},
    "threshold": {
        "kind": "transform",
        "settings": ["common.level"],
        "channels": {"from_folder": "channel_ids"},
        "full": True,
    },
    "bright": {
        "kind": "region",
        "settings": ["common.level"],
        "when": {"setting": "common.show_region", "equals": True},
    },
}
DECLARED = {
    "common.level": {"type": "number"},
    "common.show_region": {"type": "boolean"},
    "common.inspection": INSPECTION,
    "inspection": INVENTORY,
}
BRICK = {
    "brick_id": "demo",
    "distribution": "demo",
    "version": "1.0",
    "code": {"record_sha256": "0" * 64, "vcs_commit": None, "verified": True, "reason": None},
    "python": "3.13",
    "machine": "x86_64",
    "libraries": {},
    "provider_manifest_sha256": None,
    "weights": {},
    "threads": {"environment": {}},
    "uncertain": None,
}
KEYS = 3  # the first image keys of the run: enough for several folders, fast


def _declaration(**changes):
    return read_declaration("demo", DEFAULTS, {**DECLARED, **changes})


@pytest.fixture(scope="module")
def run(tmp_path_factory):
    return make_described_run(tmp_path_factory.mktemp("v01"), VALID["v01"].data)


def _given(inspection=None, level=0.5, show_region=True):
    common = {"level": level, "show_region": show_region}
    if inspection is not None:
        common["inspection"] = inspection
    return {"common": common}


def _brick(run, output, inspection=None, show_region=True):
    """The stand-in brick's orchestration: measure, render what it measured, record, publish."""
    inputs = RunInputs.open(run.output)
    declaration = _declaration()
    settings = resolve_settings(
        declaration, _given(inspection, show_region=show_region), inputs=inputs
    )
    staging = entry.staging_folder(output)
    writer = InspectionWriter(staging / "inspection", declaration, settings, inputs=inputs)
    rows, keys = ["image,channel,mean,bright"], []
    for fov in inputs.fovs()[:KEYS]:
        key = ImageKey(fov.key)
        plane = inputs.read_plane(fov).astype(np.float64)  # (C, Y, X), read once
        cut = settings.values["common.level"] * plane.max(axis=(1, 2), keepdims=True)
        bright = plane > cut
        inputs_reduced = reduce_array(plane, axes="CYX")
        thresholds = reduce_array(bright.astype(np.float64), axes="CYX")
        for index, channel in enumerate(fov.channel_ids):
            source = {"image": fov.relative_path, "c": index, "t": 0, "z": 0}
            rows.append(
                f"{fov.relative_path},{channel},{plane[index].mean()!r},{int(bright[index].sum())}"
            )
            writer.channel(
                key, "input", inputs_reduced[index], source=source,
                colour_scale="display_only", channel=channel,
            )  # fmt: skip
            writer.channel(
                key, "threshold", thresholds[index], source=source,
                colour_scale="measured", limits=(0.0, 1.0), channel=channel,
            )  # fmt: skip
            writer.full(key, "threshold", bright[index], source=source, channel=channel)
        if settings.values["common.show_region"]:
            region = reduce_array(bright[0])[0]
            writer.overlay(
                key, "bright", inputs_reduced[0], [region],
                source={"image": fov.relative_path, "c": 0, "mask": "bright"},
                colour_scale="display_only",
            )  # fmt: skip
        keys.append(key)
    (staging / "table.csv").write_text("\n".join(rows) + "\n", encoding="utf-8", newline="\n")
    written = writer.finish(keys)
    outputs = entry.output_files(staging)
    record = entry.build_record(
        brick=BRICK,
        run_folder=entry.run_folder_part(inputs),
        source={},
        resolver={"resolver_version": 4},
        settings=settings,
        outputs=outputs,
    )
    entry.write_entry_record(staging, record)
    check_inspection(staging / "inspection", declaration, settings, keys, inputs, outputs=outputs)
    entry.publish(staging, output)
    return written, record, keys, settings


def _files(folder):
    return {
        path.relative_to(folder).as_posix(): path.read_bytes()
        for path in sorted(folder.rglob("*"))
        if path.is_file()
    }


# --- the setting -------------------------------------------------------------------------


def test_the_setting_is_the_spec_default_and_outside_the_identity(run):
    inputs = RunInputs.open(run.output)
    settings = resolve_settings(_declaration(), _given(), inputs=inputs)
    assert settings.values["common.inspection"] == "thumbnails"
    assert settings.record()["common.inspection"] == {
        "value": "thumbnails",
        "source": "spec_default",
        "spec": "ADR 0015 I2",
        "affects_values": False,
    }
    assert "common.inspection" not in settings.identity()
    assert SPEC_DEFAULTS["inspection"].value == inventory.THUMBNAILS
    assert SPEC_DEFAULTS["inspection"].citation == inventory.SPEC_CITATION


@pytest.mark.parametrize("mode", ["thumbnails", "none", "full"])
def test_each_value_is_given(run, mode):
    settings = resolve_settings(_declaration(), _given(mode), inputs=RunInputs.open(run.output))
    assert settings.values["common.inspection"] == mode
    assert settings.sources["common.inspection"] == "given"


@pytest.mark.parametrize("value", ["all", "Thumbnails", "", True, 1, ["none"]])
def test_another_value_is_refused(run, value):
    with pytest.raises(EntryError) as raised:
        resolve_settings(_declaration(), _given(value), inputs=RunInputs.open(run.output))
    assert raised.value.code == "ENTRY_SETTING_INVALID"
    assert raised.value.subjects == ("common.inspection",)


@pytest.mark.parametrize(
    "field",
    [
        {**INSPECTION, "affects_values": True},
        {k: v for k, v in INSPECTION.items() if k != "affects_values"},
        {**INSPECTION, "allowed": ["thumbnails", "none"]},
        {**INSPECTION, "allowed": ["none", "thumbnails", "full"]},
        {k: v for k, v in INSPECTION.items() if k not in ("default", "spec")},
        {**INSPECTION, "required": "never"},
    ],
)
def test_the_setting_is_declared_the_same_in_every_brick(field):
    with pytest.raises(DeclarationError, match="ADR 0015 I2|closed list"):
        _declaration(**{"common.inspection": field})


# --- the inventory block -----------------------------------------------------------------


def test_the_inventory_is_read_with_the_declaration():
    found = _declaration().inspection
    assert list(found) == ["bright", "input", "threshold"]
    assert found["threshold"] == inventory.InventoryItem(
        "threshold", "transform", ("common.level",), None, {"from_folder": "channel_ids"}, True
    )
    assert "inspection" not in _declaration().settings


def test_a_brick_without_inspection_declares_neither():
    declared = {k: v for k, v in DECLARED.items() if "inspection" not in k}
    assert read_declaration("demo", DEFAULTS, declared).inspection == {}


def test_the_setting_and_the_inventory_go_together():
    with pytest.raises(DeclarationError, match="without an inspection inventory"):
        read_declaration("demo", DEFAULTS, {k: v for k, v in DECLARED.items() if k != "inspection"})
    with pytest.raises(DeclarationError, match="needs the setting common.inspection"):
        read_declaration(
            "demo", DEFAULTS, {k: v for k, v in DECLARED.items() if k != "common.inspection"}
        )


@pytest.mark.parametrize(
    "block",
    [
        {},
        [],
        {"Input": {"kind": "input"}},
        {"in-put": {"kind": "input"}},
        {"input": {"kind": "picture"}},
        {"input": {"kind": "input", "colour": "red"}},
        {"input": {"kind": "input", "full": True}},
        {"input": {"kind": "transform", "full": "yes"}},
        {"input": {"kind": "transform", "settings": ["common.unknown"]}},
        {"input": {"kind": "transform", "settings": "common.level"}},
        {"input": {"kind": "input", "when": {"setting": "common.unknown", "equals": 1}}},
        {"input": {"kind": "input", "when": {"folder": "plates"}}},
        {"input": {"kind": "input", "when": True}},
        {"input": {"kind": "input", "channels": {"from_folder": "mask_ids"}}},
        {"input": {"kind": "input", "channels": {"setting": "common.unknown"}}},
        {"input": {"kind": "input", "channels": "all"}},
    ],
)
def test_a_malformed_inventory_is_refused(block):
    with pytest.raises(DeclarationError, match="inspection"):
        _declaration(inspection=block)


# --- the folder and the record -----------------------------------------------------------


def test_thumbnails_write_the_declared_inventory_and_its_record(run, tmp_path):
    written, record, keys, settings = _brick(run, tmp_path / "out")
    folder = tmp_path / "out" / "inspection"
    expected = expected_inventory(_declaration(), settings.values, keys, RunInputs.open(run.output))
    assert set(written) == {*expected, "inspection.json"} == set(_files(folder))
    first = keys[0].path
    assert first == "/".join(keys[0].fov)
    assert sorted(n for n in expected if n.startswith(first + "/")) == [
        f"{first}/bright.png",
        f"{first}/input.ACTIN.png",
        f"{first}/input.DNA.png",
        f"{first}/threshold.ACTIN.png",
        f"{first}/threshold.DNA.png",
    ]
    # Every file is in the record's outputs, with its SHA-256 (ADR 0007's completeness check).
    for name in written:
        assert record["outputs"][f"inspection/{name}"] == entry.file_sha256(folder / name)
    text = (folder / "inspection.json").read_text(encoding="utf-8")
    data = json.loads(text)
    assert text == entry.canonical_json(data) + "\n"
    assert (data["inspection_version"], data["brick"], data["inspection"]) == (
        1,
        "demo",
        "thumbnails",
    )
    assert sorted(data["files"]) == sorted(expected)
    dna = data["files"][f"{first}/threshold.DNA.png"]
    image = RunInputs.open(run.output).fovs()[0].relative_path
    assert dna["image_key"] == {"fov": list(keys[0].fov), "t": None, "z": None}
    assert (dna["item"], dna["kind"], dna["channel"]) == ("threshold", "transform", "DNA")
    assert dna["source"] == {"image": image, "c": 0, "t": 0, "z": 0}
    assert dna["transform"] == {"name": "threshold", "settings": {"common.level": 0.5}}
    assert (dna["colour_scale"], dna["limits"]) == ("measured", [0.0, 1.0])
    shown = data["files"][f"{first}/input.DNA.png"]
    assert shown["colour_scale"] == "display_only" and len(shown["limits"]) == 2
    assert shown["transform"] == {"name": "input", "settings": {}}
    region = data["files"][f"{first}/bright.png"]
    assert (region["kind"], region["regions"], region["source"]["mask"]) == ("region", 1, "bright")
    for name in expected:
        assert max(png_size(folder / name)) <= MAX_SIDE
        assert data["files"][name]["size"] == list(png_size(folder / name))


def test_a_picture_whose_when_does_not_hold_is_not_expected(run, tmp_path):
    written, _, keys, _ = _brick(run, tmp_path / "out", show_region=False)
    assert not [name for name in written if name.endswith("bright.png")]
    assert len(written) == 4 * len(keys) + 1


def test_two_runs_write_byte_identical_inspection_folders(run, tmp_path):
    for mode in ("thumbnails", "full"):
        _brick(run, tmp_path / f"a-{mode}", mode)
        _brick(run, tmp_path / f"b-{mode}", mode)
        first = _files(tmp_path / f"a-{mode}" / "inspection")
        assert first == _files(tmp_path / f"b-{mode}" / "inspection")


def test_none_writes_nothing_and_the_other_outputs_are_unchanged(run, tmp_path):
    written, off, keys, settings = _brick(run, tmp_path / "off", "none")
    assert written == ()
    assert not (tmp_path / "off" / "inspection").exists()
    assert not any(name.startswith("inspection") for name in off["outputs"])
    check_inspection(tmp_path / "off" / "inspection", _declaration(), settings, keys)
    _, on, _, _ = _brick(run, tmp_path / "on")
    outside = {k: v for k, v in on["outputs"].items() if not k.startswith("inspection/")}
    assert outside == off["outputs"]  # every byte outside inspection/ (ADR 0007 RE7)
    assert on["identity"] == off["identity"]
    on_files, off_files = _files(tmp_path / "on"), _files(tmp_path / "off")
    assert {k: v for k, v in on_files.items() if k.startswith("table")} == {
        k: v for k, v in off_files.items() if k.startswith("table")
    }


def test_none_renders_nothing(run, tmp_path):
    settings = resolve_settings(_declaration(), _given("none"))
    writer = InspectionWriter(tmp_path / "inspection", _declaration(), settings)
    key = ImageKey(("a", "b", "c", "d"))
    assert not writer.enabled
    # Not even an invalid picture is looked at: nothing is rendered or checked.
    assert writer.channel(key, "nothing", None, source={}, colour_scale="x") is None
    assert writer.full(key, "nothing", None, source={}) is None
    assert writer.finish([key]) == ()
    assert not (tmp_path / "inspection").exists()


def test_a_reused_output_keeps_its_inspection_and_says_so(run, tmp_path):
    _, first, _, _ = _brick(run, tmp_path / "out")
    inputs = RunInputs.open(run.output)
    other = resolve_settings(_declaration(), _given("none"), inputs=inputs)
    request = entry.build_record(
        brick=BRICK,
        run_folder=entry.run_folder_part(inputs),
        source={},
        resolver={"resolver_version": 4},
        settings=other,
        outputs={},
    )
    reused = entry.reuse_or_refuse(tmp_path / "out", request, supported_resolver_versions=(4,))
    assert reused.reused
    note = reuse_note(reused.record["settings"], "none")
    assert note.startswith('This output was written with inspection = "thumbnails"')
    assert reuse_note(first["settings"], "thumbnails") is None


def test_full_writes_compressed_ome_tiff_equal_to_what_was_measured(run, tmp_path):
    written, _, keys, _ = _brick(run, tmp_path / "out", "full")
    folder = tmp_path / "out" / "inspection"
    full = sorted(name for name in written if "/full/" in name)
    assert full == sorted(
        f"{key.path}/full/threshold.{c}.ome.tif" for key in keys for c in ("ACTIN", "DNA")
    )
    inputs = RunInputs.open(run.output)
    plane = inputs.read_plane(inputs.fovs()[0]).astype(np.float64)
    measured = plane[0] > 0.5 * plane[0].max()
    with tifffile.TiffFile(folder / f"{keys[0].path}/full/threshold.DNA.ome.tif") as tiff:
        assert tiff.is_ome
        assert tiff.pages[0].compression == tifffile.COMPRESSION.ADOBE_DEFLATE
        np.testing.assert_array_equal(tiff.asarray(), measured.astype(np.uint8))
    record = json.loads((folder / "inspection.json").read_text(encoding="utf-8"))
    entry_ = record["files"][f"{keys[0].path}/full/threshold.DNA.ome.tif"]
    assert (entry_["format"], entry_["compression"], entry_["dtype"]) == (
        "ome-tiff",
        "deflate",
        "|u1",
    )
    assert entry_["transform"] == {"name": "threshold", "settings": {"common.level": 0.5}}


def test_full_on_an_ome_zarr_run_is_refused_before_any_picture(tmp_path):
    settings = resolve_settings(_declaration(), _given("full"))
    with pytest.raises(InspectionError, match="not implemented yet"):
        InspectionWriter(tmp_path / "i", _declaration(), settings, image_format="ome-zarr")
    assert not (tmp_path / "i").exists()


# --- refusals ------------------------------------------------------------------------------


@pytest.fixture
def writer(tmp_path):
    settings = resolve_settings(_declaration(), _given(show_region=False))
    return InspectionWriter(tmp_path / "inspection", _declaration(), settings)


KEY = ImageKey(("CTRL", "rep1", "single", "img0"))
REDUCED = reduce_array(np.arange(12.0).reshape(3, 4))[0]
SOURCE = {"image": "a.tif"}
SHOWN = {"source": SOURCE, "colour_scale": "display_only"}


@pytest.mark.parametrize(
    ("call", "match"),
    [
        (lambda w: w.channel(KEY, "other", REDUCED, **SHOWN),
         "declares no inspection picture 'other'"),
        (lambda w: w.overlay(KEY, "input", REDUCED, [], **SHOWN), "of kind region"),
        (lambda w: w.overlay(KEY, "bright", REDUCED, [], **SHOWN),
         "not written with these settings"),
        # No folder: the image has no channel IDs here.
        (lambda w: w.channel(KEY, "input", REDUCED, **SHOWN), "channel None is not one of"),
        (lambda w: w.full(KEY, "input", np.zeros((2, 2)), source=SOURCE),
         None),
    ],
)  # fmt: skip
def test_a_picture_not_in_the_inventory_is_refused(writer, call, match):
    if match is None:  # "thumbnails": a full-resolution file is not written
        assert call(writer) is None
        return
    with pytest.raises(InspectionError, match=match):
        call(writer)


def test_a_source_names_an_image_or_a_mask(run, tmp_path):
    inputs = RunInputs.open(run.output)
    settings = resolve_settings(_declaration(), _given(), inputs=inputs)
    writer = InspectionWriter(tmp_path / "i", _declaration(), settings, inputs=inputs)
    with pytest.raises(InspectionError, match="source names the image or mask"):
        writer.channel(
            KEY, "input", REDUCED, source={"plane": 0}, colour_scale="display_only", channel="DNA"
        )
    with pytest.raises(InspectionError, match="not plain JSON"):
        writer.channel(
            KEY, "input", REDUCED, source={"image": object()},
            colour_scale="display_only", channel="DNA",
        )  # fmt: skip
    writer.channel(KEY, "input", REDUCED, source=SOURCE, colour_scale="display_only", channel="DNA")
    with pytest.raises(InspectionError, match="given twice"):
        writer.channel(
            KEY, "input", REDUCED, source=SOURCE, colour_scale="display_only", channel="DNA"
        )


def test_a_missing_or_extra_file_fails_the_inventory_check(run, tmp_path):
    inputs = RunInputs.open(run.output)
    settings = resolve_settings(_declaration(), _given(show_region=False), inputs=inputs)
    writer = InspectionWriter(tmp_path / "i", _declaration(), settings, inputs=inputs)
    writer.channel(KEY, "input", REDUCED, source=SOURCE, colour_scale="display_only", channel="DNA")
    with pytest.raises(InspectionError, match=r"missing \['CTRL/rep1/single/img0/input.ACTIN"):
        writer.finish([KEY])
    _, _, keys, done = _brick(run, tmp_path / "out")
    folder = tmp_path / "out" / "inspection"
    check_inspection(folder, _declaration(), done, keys, inputs)
    last = re.escape(keys[-1].path)
    with pytest.raises(InspectionError, match=rf"missing \[\], extra \['{last}'"):
        check_inspection(folder, _declaration(), done, keys[:-1], inputs)
    with pytest.raises(InspectionError, match="the record's outputs do not list"):
        check_inspection(folder, _declaration(), done, keys, inputs, outputs={})


@pytest.mark.parametrize(
    ("fov", "t", "z"),
    [
        (("a", "b", "c"), None, None),
        (("a", "b", "c", "../d"), None, None),
        (("a", "b", "c", ".d"), None, None),
        (("a", "b", "c", "d "), None, None),
        (("a", "b", "c", "d\u00e9"), None, None),
        (("a", "b", "c", "d"), -1, None),
        (("a", "b", "c", "d"), None, True),
    ],
)
def test_an_image_key_that_cannot_be_a_folder_is_refused(fov, t, z):
    with pytest.raises(InspectionError):
        ImageKey(fov, t, z)


def test_an_image_key_names_its_planes():
    assert ImageKey(("a", "b", "c", "d"), t=2, z=0).path == "a/b/c/d/t2/z0"
    assert ImageKey(("a", "b", "c", "d"), z=5).record() == {
        "fov": ["a", "b", "c", "d"],
        "t": None,
        "z": 5,
    }


def test_a_png_is_only_its_three_chunks(run, tmp_path):
    written, *_ = _brick(run, tmp_path / "out")
    data = (tmp_path / "out" / "inspection" / written[0]).read_bytes()
    chunks, at = [], 8
    while at < len(data):
        (length,) = np.frombuffer(data[at : at + 4], ">u4")
        chunks.append(data[at + 4 : at + 8])
        at += 12 + int(length)
    assert chunks == [b"IHDR", b"IDAT", b"IEND"]
