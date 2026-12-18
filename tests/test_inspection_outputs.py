"""The inspection setting, the declared inventory and the inspection writer (Spec ADR 0015; B2).

I1a: a brick declares its inventory in ``entry_settings.json`` beside ``common.inspection`` (the
one setting of I2, default ``"thumbnails"`` from ADR 0007's closed list, ``affects_values``
false). IC1: the written ``inspection/`` is checked against the declaration, so a missing or an
undeclared thumbnail is refused before anything is written, and a written folder is checked
file by file. IC2: equal inputs write equal bytes. IC4: ``"none"`` writes nothing, ``"full"``
writes deflate-compressed OME-TIFF whose pixels are the array measured. RE7 as amended: the
files and the setting are outside the identity, so an output is reused across ``inspection``
and keeps the inspection it was written with.
"""

from __future__ import annotations

import copy
import json

import numpy as np
import pytest
import tifffile

from morphobricks_preprocessing import entry_record as entry
from morphobricks_preprocessing import inspection_render as render
from morphobricks_preprocessing.entry_settings import (
    SPEC_DEFAULTS,
    DeclarationError,
    read_declaration,
    resolve_settings,
    settings_template,
)
from morphobricks_preprocessing.inspection_inventory import ImageKey, InventoryError, expected_files
from morphobricks_preprocessing.inspection_outputs import (
    FullImage,
    InspectionError,
    InspectionItem,
    check_inspection,
    inspection_kept,
    inspection_root,
    write_image_key,
)

CITED = SPEC_DEFAULTS["inspection"].citation
DEFAULTS = {
    "settings_version": 1,
    "common": {"workers": {"default": 1, "unit": "1", "help": "Threads."}},
    "run": {
        "stain": {"unit": "", "help": "The stain."},
        "patch_size": {"default": 128, "unit": "px", "help": "Patch side."},
    },
}
SETTING = {
    "type": "string",
    "allowed": ["thumbnails", "none", "full"],
    "affects_values": False,
    "default": "thumbnails",
    "spec": CITED,
}
BLOCK = {
    "input": {"kind": "channel", "per_channel": True, "help": "The input as read."},
    "stain_map": {
        "kind": "channel",
        "settings": ["run.stain"],
        "when": {"setting": "run.stain", "equals": "he"},
        "full": True,
    },
    "region": {"kind": "overlay", "full": True},
    "classes": {"kind": "classes"},
}
DECLARED = {
    "run.stain": {"type": "string", "allowed": ["he", "none"]},
    "run.patch_size": {"type": "integer"},
    "common.workers": {"type": "integer", "affects_values": False},
    "common.inspection": SETTING,
    "inspection": BLOCK,
}
KEY = ImageKey(("CTRL", "rep1", "single", "a"))
CHANNELS = ("DNA", "ACTIN")


def declaration(**changes):
    return read_declaration("demo", DEFAULTS, {**DECLARED, **changes})


def values(mode="thumbnails", stain="he"):
    return {"run.stain": stain, "run.patch_size": 64, "common.inspection": mode}


def plane(seed=0):
    rng = np.random.default_rng(seed)
    return rng.integers(0, 4000, (90, 70)).astype(np.uint16)


def items(mode="thumbnails", stain="he", seed=0):
    """Return the thumbnails of every declared transform, as a brick's run renders them."""
    image = plane(seed)
    (channel,) = render.reduce_array(image)
    region = image > 2000
    (reduced_region,) = render.reduce_array(region)
    classes = (image % 3).astype(np.uint8)
    found = [
        InspectionItem("input", render.render_channel(channel, "display_only"), {"image": "a.tif",
                       "channel": c, "t": 0, "z": 0}, channel=c)
        for c in CHANNELS
    ]  # fmt: skip
    full = mode == "full"
    if stain == "he":
        stain_map = image / 4000.0
        (reduced,) = render.reduce_array(stain_map)
        found.append(
            InspectionItem(
                "stain_map",
                render.render_channel(reduced, "measured", (0.0, 1.0)),
                {"image": "a.tif", "t": 0, "z": 0},
                full=FullImage(stain_map) if full else None,
            )
        )
    found.append(
        InspectionItem(
            "region",
            render.render_overlay(channel, [reduced_region], "display_only"),
            {"image": "a.tif", "mask_id": "HETissue"},
            full=FullImage(region) if full else None,
        )
    )
    reduced_classes = render.reduce_class_array(classes, classes=(0, 1, 2))
    found.append(InspectionItem("classes", render.render_classes(reduced_classes), {"image": "a"}))
    return found


def write(tmp_path, mode="thumbnails", stain="he", given=None, **options):
    inventory = declaration().inspection
    return write_image_key(
        inspection_root(tmp_path),
        KEY,
        items(mode, stain) if given is None else given,
        inventory=inventory,
        values=values(mode, stain),
        channels=CHANNELS,
        **options,
    )


def check(tmp_path, mode="thumbnails", stain="he", outputs=None):
    return check_inspection(
        inspection_root(tmp_path),
        inventory=declaration().inspection,
        values=values(mode, stain),
        keys={KEY: CHANNELS},
        outputs=outputs,
        outputs_prefix="",
    )


def files(folder):
    return {
        p.relative_to(folder).as_posix(): p.read_bytes() for p in folder.rglob("*") if p.is_file()
    }


# The setting and the declared inventory (I1a, I2; #664) ---------------------------------


def test_the_setting_is_the_closed_lists_default_and_outside_the_identity():
    assert (SPEC_DEFAULTS["inspection"].type, SPEC_DEFAULTS["inspection"].value) == (
        "string",
        "thumbnails",
    )
    found = resolve_settings(declaration(), {"run": {"stain": "he", "patch_size": 64}})
    assert found.values["common.inspection"] == "thumbnails"
    assert found.sources["common.inspection"] == "spec_default"
    assert found.record()["common.inspection"] == {
        "value": "thumbnails",
        "source": "spec_default",
        "spec": CITED,
        "affects_values": False,
    }
    assert "common.inspection" not in found.identity()
    text = settings_template(declaration())
    assert f'inspection = "thumbnails"  # Spec default: {CITED}' in text


def test_the_inventory_is_read_with_its_rows():
    inventory = declaration().inspection
    assert list(inventory.rows) == ["input", "stain_map", "region", "classes"]
    stain = inventory.rows["stain_map"]
    assert (stain.kind, stain.settings, stain.when, stain.full) == (
        "channel",
        ("run.stain",),
        ("run.stain", "he"),
        True,
    )
    plain = {key: value for key, value in DECLARED.items() if "inspection" not in key}
    assert read_declaration("demo", DEFAULTS, plain).inspection is None


@pytest.mark.parametrize(
    ("changes", "match"),
    [
        ({"inspection": None}, "declared together"),
        ({"common.inspection": None}, "declared together"),
        ({"run.inspection": SETTING}, "the inspection setting is common.inspection only"),
        ({"common.inspection": {**SETTING, "affects_values": True}}, "the same in every brick"),
        ({"common.inspection": {**SETTING, "allowed": ["thumbnails", "none"]}}, "the same"),
        ({"inspection": {"input": {"kind": "picture"}}}, "kind 'picture'"),
        ({"inspection": {"Input": {"kind": "channel"}}}, r"\[a-z\]"),
        ({"inspection": {"input": {"kind": "channel", "colour": 1}}}, "not an object"),
        ({"inspection": {"input": {"kind": "channel", "settings": ["run.x"]}}}, "undeclared"),
        ({"inspection": {"a": {"kind": "channel", "when": {"setting": "x", "equals": 1}}}}, "x"),
        ({"inspection": {"a": {"kind": "channel", "full": "yes"}}}, "true or false"),
        ({"inspection": {}}, "an object of the transforms"),
    ],
)
def test_a_malformed_setting_or_block_is_a_declaration_error(changes, match):
    declared = {**DECLARED, **changes}
    declared = {key: value for key, value in declared.items() if value is not None}
    with pytest.raises(DeclarationError, match=match):
        read_declaration("demo", DEFAULTS, declared)


def test_the_expected_files_follow_the_settings_and_the_channels():
    inventory = declaration().inspection
    thumbs = expected_files(inventory, values(), CHANNELS, "thumbnails")
    assert thumbs == (
        "classes.png",
        "input.ACTIN.png",
        "input.DNA.png",
        "inspection.json",
        "region.png",
        "stain_map.png",
    )
    assert "stain_map.png" not in expected_files(inventory, values(stain="none"), CHANNELS, "full")
    full = expected_files(inventory, values("full"), CHANNELS, "full")
    assert set(full) - set(thumbs) == {"full/region.ome.tif", "full/stain_map.ome.tif"}
    assert expected_files(inventory, values("none"), CHANNELS, "none") == ()
    with pytest.raises(InventoryError, match="one of thumbnails | none | full"):
        expected_files(inventory, values(), CHANNELS, "all")
    with pytest.raises(InventoryError, match="differing only in case"):
        expected_files(inventory, values(), ("DNA", "dna"), "thumbnails")


# The writer and IC1 -----------------------------------------------------------------------


def test_one_image_key_is_written_as_declared_with_its_record(tmp_path):
    written = write(tmp_path)
    folder = inspection_root(tmp_path) / "CTRL/rep1/single/a"
    assert sorted(written) == [f"CTRL/rep1/single/a/{n}" for n in expected_files(
        declaration().inspection, values(), CHANNELS, "thumbnails")]  # fmt: skip
    assert check(tmp_path, outputs=written) == []
    record = json.loads((folder / "inspection.json").read_text(encoding="utf-8"))
    assert record["inspection_version"] == 1 and record["inspection"] == "thumbnails"
    assert record["image_key"] == {"fov_key": ["CTRL", "rep1", "single", "a"], "t": None, "z": None}
    stain = record["files"]["stain_map.png"]
    assert stain["transform"] == {"name": "stain_map", "kind": "channel",
                                  "settings": {"run.stain": "he"}}  # fmt: skip
    assert (stain["colour_scale"], stain["limits"]) == ("measured", [0.0, 1.0])
    assert stain["source"] == {"image": "a.tif", "t": 0, "z": 0}
    dna = record["files"]["input.DNA.png"]
    assert (dna["channel"], dna["colour_scale"]) == ("DNA", "display_only")
    assert record["files"]["classes.png"]["classes"] == [0, 1, 2]
    assert (folder / "inspection.json").read_bytes().endswith(b"}\n")


def test_two_runs_write_byte_identical_inspection_files(tmp_path):
    write(tmp_path / "one")
    write(tmp_path / "two")
    one, two = files(tmp_path / "one"), files(tmp_path / "two")
    assert one == two and len(one) == 6


@pytest.mark.parametrize("drop", ["input", "stain_map", "classes"])
def test_a_missing_thumbnail_is_refused_and_nothing_is_written(tmp_path, drop):
    given = [item for item in items() if item.name != drop][:-1] if drop == "input" else [
        item for item in items() if item.name != drop]  # fmt: skip
    with pytest.raises(InspectionError, match="missing"):
        write(tmp_path, given=given)
    assert not inspection_root(tmp_path).exists()


def test_an_undeclared_or_misplaced_thumbnail_is_refused_and_nothing_is_written(tmp_path):
    base = items()
    extra = InspectionItem("fibre_map", base[0].thumbnail, {"image": "a"})
    with pytest.raises(InspectionError, match="not a transform the brick declares"):
        write(tmp_path, given=[*base, extra])
    with pytest.raises(InspectionError, match="not a transform the brick declares"):
        write(tmp_path, stain="none", given=base)  # stain_map is not written for stain none
    wrong_kind = [*base[:-1], InspectionItem("classes", base[0].thumbnail, {"image": "a"})]
    with pytest.raises(InspectionError, match="not a classes thumbnail"):
        write(tmp_path, given=wrong_kind)
    no_source = [*base[:-1], InspectionItem("classes", base[-1].thumbnail, {"plane": 0})]
    with pytest.raises(InspectionError, match="source names the image or the mask_id"):
        write(tmp_path, given=no_source)
    twice = [*base, base[0]]
    with pytest.raises(InspectionError, match="given twice"):
        write(tmp_path, given=twice)
    assert not inspection_root(tmp_path).exists()


def test_an_image_keys_folder_is_never_overwritten(tmp_path):
    write(tmp_path)
    before = files(tmp_path)
    with pytest.raises(InspectionError, match="never overwritten"):
        write(tmp_path)
    assert files(tmp_path) == before


def test_none_writes_nothing_and_takes_no_thumbnail(tmp_path):
    assert write(tmp_path, "none", given=[]) == {}
    assert not inspection_root(tmp_path).exists()
    assert check(tmp_path, "none") == []
    with pytest.raises(InspectionError, match="writes no thumbnail"):
        write(tmp_path, "none")


def test_full_writes_deflate_ome_tiff_of_the_arrays_measured_byte_for_byte(tmp_path):
    written = write(tmp_path / "one", "full")
    write(tmp_path / "two", "full")
    assert files(tmp_path / "one") == files(tmp_path / "two")  # IC2, the OME UUID included
    assert check(tmp_path / "one", "full", outputs=written) == []
    folder = inspection_root(tmp_path / "one") / KEY.folder / "full"
    image = plane()
    for name, expected in (("stain_map", image / 4000.0), ("region", image > 2000)):
        with tifffile.TiffFile(folder / f"{name}.ome.tif") as tif:
            assert tif.is_ome and int(tif.pages[0].compression) == 8
            pixels = tif.asarray()
        assert np.array_equal(pixels, expected.astype(pixels.dtype))
        assert pixels.dtype == (np.uint8 if name == "region" else np.float64)
    record = json.loads((folder.parent / "inspection.json").read_text(encoding="utf-8"))
    region = record["files"]["full/region.ome.tif"]
    assert (region["colour_scale"], region["limits"], region["dtype"]) == ("measured", None, "|u1")


def test_full_without_its_arrays_or_of_an_ome_zarr_run_is_refused(tmp_path):
    with pytest.raises(InspectionError, match="full-resolution array is written here"):
        write(tmp_path, "full", given=items("thumbnails"))
    with pytest.raises(InspectionError, match="full-resolution array is not written here"):
        write(tmp_path, "thumbnails", given=items("full"))
    with pytest.raises(InspectionError, match="OME-Zarr"):
        write(tmp_path, "full", container="ome-zarr")
    assert not inspection_root(tmp_path).exists()


def test_the_check_finds_a_missing_an_extra_and_an_unlisted_file(tmp_path):
    written = write(tmp_path)
    folder = inspection_root(tmp_path) / KEY.folder
    (folder / "region.png").unlink()
    (folder / "notes.txt").write_text("x", encoding="utf-8")
    (inspection_root(tmp_path) / "stray.png").write_bytes(b"x")
    problems = check(tmp_path, outputs=written)
    assert any("missing ['region.png'], not declared ['notes.txt']" in p for p in problems)
    assert any("stray.png: not in the folder of an image key" in p for p in problems)
    other = ImageKey(("CTRL", "rep1", "single", "b"))
    missing = check_inspection(
        inspection_root(tmp_path), inventory=declaration().inspection, values=values(),
        keys={other: CHANNELS},
    )  # fmt: skip
    assert any("no folder for this image key" in p for p in missing)


def test_the_check_finds_a_file_not_in_the_records_outputs_or_too_large(tmp_path):
    written = write(tmp_path)
    changed = {**written, f"{KEY.folder}/region.png": "0" * 64}
    assert any("not in the record's outputs" in p for p in check(tmp_path, outputs=changed))
    folder = inspection_root(tmp_path) / KEY.folder
    big = render.render_channel(render.reduce_array(np.zeros((2, 1025)))[0], "display_only")
    (folder / "classes.png").write_bytes(big.png[:16] + (1025).to_bytes(4, "big") + big.png[20:])
    assert any("at most 1024 pixels" in p for p in check(tmp_path))
    (folder / "inspection.json").write_text("{}", encoding="utf-8")
    assert any("cannot be read" in p for p in check(tmp_path))


def test_an_image_key_with_planes_and_unsafe_keys():
    assert ImageKey(("c", "b", "t", "p"), t=3, z=0).folder == "c/b/t/p/t3/z0"
    for bad in (("c", "b", "t"), ("c", "b", "..", "p"), ("c", "b/x", "t", "p")):
        with pytest.raises(InventoryError, match="FOV key"):
            ImageKey(bad)
    with pytest.raises(InventoryError, match="plane index"):
        ImageKey(("c", "b", "t", "p"), t=-1)


# Outside the identity (ADR 0007 RE7 as amended; ADR 0015 answer 3) ------------------------


def test_inspection_files_and_setting_never_enter_the_identity():
    settings = resolve_settings(declaration(), {"run": {"stain": "he", "patch_size": 64}})
    none = resolve_settings(
        declaration(), {"run": {"stain": "he", "patch_size": 64}, "common": {"inspection": "none"}}
    )
    base = {"brick": {"brick_id": "demo"}, "run_folder": {"plane_histograms": {}},
            "source": {}, "resolver": {}}  # fmt: skip
    one = entry.build_record(**base, settings=settings, outputs={"table.csv": "1" * 64,
                             "inspection/CTRL/rep1/single/a/input.DNA.png": "2" * 64})  # fmt: skip
    two = entry.build_record(**base, settings=none, outputs={"table.csv": "1" * 64})
    assert (
        one["settings"]["common.inspection"]["value"]
        != two["settings"]["common.inspection"]["value"]
    )
    assert one["identity"] == two["identity"] == entry.identity_digest(two)
    other = copy.deepcopy(two)
    other["settings"]["run.patch_size"]["value"] = 32  # a value setting still counts
    assert entry.identity_digest(other) != two["identity"]


def test_a_reused_output_keeps_its_inspection_and_says_so():
    record = {"settings": {"common.inspection": {"value": "none"}}}
    assert inspection_kept(record, "none") is None
    said = inspection_kept(record, "thumbnails")
    assert 'inspection = "none"' in said and 'inspection = "thumbnails"' in said
    assert "Give another --output" in said


def _with_inspection(record, value):
    found = copy.deepcopy(record)
    found["settings"]["common.inspection"] = {
        "value": value,
        "source": "given",
        "affects_values": False,
    }
    found["identity"] = entry.identity_digest(found)
    return found


def test_an_output_written_with_thumbnails_is_reused_for_none_and_says_so(tmp_path):
    from morphobricks_preprocessing.testing import make_described_run
    from test_entry_record import VALID, _record

    run = make_described_run(tmp_path / "run", VALID["v01"].data)
    output = entry.default_output(run.output, "demo")
    staging = entry.staging_folder(output)
    write(staging)
    record = _with_inspection(_record(run, outputs=entry.output_files(staging)), "thumbnails")
    assert any(name.startswith("inspection/") for name in record["outputs"])
    entry.write_entry_record(staging, record)
    entry.publish(staging, output)
    again = _with_inspection(_record(run), "none")
    result = entry.reuse_or_refuse(output, again, supported_resolver_versions=(3,))
    assert result.reused and result.record["identity"] == record["identity"]
    assert 'inspection = "thumbnails"' in inspection_kept(result.record, "none")
    assert check_inspection(
        inspection_root(output), inventory=declaration().inspection, values=values(),
        keys={KEY: CHANNELS}, outputs=result.record["outputs"],
    ) == []  # fmt: skip
