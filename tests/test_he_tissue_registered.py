"""``tissue-mask`` writes a compressed registered mask, its ``purpose`` and its inspection outputs.

Spec ADR 0015 I1, I2, I3 (roadmap B3), on both routes of ``RunInputs.he_tissue_mask``:

- **I3.** The mask is TIFF deflate, in strips of ``rows_per_strip`` rows, decoded to the very
  pixels it had uncompressed; its BM15 line ends with ``purpose`` ``"tissue_region"``. The
  routes write the same bytes, the inspection folder included.
- **I1/I2.** ``inspection = "thumbnails"`` (the default) writes the mask type's ``inspection/``
  (how images share it: ``test_he_tissue_inspection_folder.py``), exactly the declared inventory
  (IC1), from what the run measured; ``"none"`` writes nothing but the mask; a reused mask keeps
  its inspection and says so; mask discovery and the masks step never take the pictures for
  masks.
- **Earlier masks** (uncompressed, a line without ``purpose``): read, never reused, never mixed
  with new masks, refused before any pixel naming the rebuild.
"""

from __future__ import annotations

import gc
import json
import os
import shutil
import tracemalloc
import zlib

import numpy as np
import pytest
import tifffile

pytest.importorskip("skimage")

from he_tissue_tiles_tree import IMAGE, he_like  # noqa: E402
from he_tissue_tree import declared, description, identities, rgb_run, tree  # noqa: E402
from morphobricks_preprocessing import (  # noqa: E402
    RunInputs,
    he_tissue_route,
    he_tissue_tiles,
    mask_lineage,
    prefill_mapping,
)
from morphobricks_preprocessing import he_tissue_file as mask_file  # noqa: E402
from morphobricks_preprocessing import he_tissue_inspection as pictures  # noqa: E402
from morphobricks_preprocessing import he_tissue_mask as helper  # noqa: E402
from morphobricks_preprocessing.discovery import discover_experiment  # noqa: E402
from morphobricks_preprocessing.entry_declaration import read_declaration  # noqa: E402
from morphobricks_preprocessing.he_tissue_route import TileGeometry, he_tissue_mask  # noqa: E402
from morphobricks_preprocessing.he_tissue_tiled import (  # noqa: E402
    B_INSPECTION,
    B_SHOWN,
    whole_plane_estimate,
)
from morphobricks_preprocessing.inspection_inventory import (  # noqa: E402
    SETTING_DECLARATION,
    SETTING_KEY,
)
from morphobricks_preprocessing.inspection_output import (  # noqa: E402
    ImageKey,
    InspectionError,
    check_inspection,
)
from morphobricks_preprocessing.lineage_schema import (  # noqa: E402
    BM15_LINE_KEYS,
    EARLIER_BM15_LINE_KEYS,
)
from morphobricks_preprocessing.mask_lineage import (  # noqa: E402
    LINEAGE_FILENAME,
    read_lineage,
    staging_prefix,
)
from morphobricks_preprocessing.masks.files import _folder_masks  # noqa: E402
from morphobricks_preprocessing.testing_described import publish_and_run  # noqa: E402

SMALL = TileGeometry(64, 50)
BIG = 8 << 30
ROUTES = ("whole_plane", "tiled")
FOLDER = "HET/inspection"
PICTURES = sorted(
    [
        f"CTRL/rep1/single/a/{item}.{channel}.png"
        for item in ("input", "tissue")
        for channel in ("R", "G", "B")
    ]
    + [f"CTRL/rep1/single/a/{n}.png" for n in ("excluded", "stain_eosin", "stain_hematoxylin")]
)


@pytest.fixture
def verified(monkeypatch):
    monkeypatch.setattr(helper, "code_identities", identities)


def make(run, route, **options):
    return he_tissue_mask(
        run, IMAGE, output_mask_id="HET", route=route, memory_limit=BIG, **options
    )


def files(folder):
    return {
        p.relative_to(folder).as_posix(): p.read_bytes()
        for p in sorted(folder.rglob("*"))
        if p.is_file()
    }


def no_reads(monkeypatch):
    def refuse(*args, **kwargs):
        raise AssertionError("a pixel was read")

    monkeypatch.setattr(RunInputs, "read_plane", refuse)
    monkeypatch.setattr(RunInputs, "window_reader", refuse)


# I3: compressed, with its purpose -------------------------------------------------------------


@pytest.mark.parametrize("route", ROUTES)
def test_the_mask_is_deflate_strips_with_the_same_pixels_and_its_purpose(tmp_path, route):
    run = rgb_run(tmp_path, {"a.tif": he_like((700, 520), seed=3)})
    preview = run.preview_he_tissue_mask(IMAGE)
    made = make(run, route, geometry=SMALL)
    path = run.masks_root / made.path
    with tifffile.TiffFile(path) as tif:
        page = tif.pages[0]
        assert (int(page.compression), int(page.predictor), page.is_tiled) == (8, 1, False)
        assert page.rowsperstrip == mask_file.rows_per_strip(520) == 504
        assert len(page.dataoffsets) == 2  # 504 + 196 rows, each compressed on its own
    written = tifffile.imread(path)
    assert np.array_equal(written, preview.components.keep.astype(np.uint8))
    assert path.stat().st_size < written.size  # compressed (uncompressed: one byte a pixel)
    record = made.record
    assert tuple(record) == BM15_LINE_KEYS and BM15_LINE_KEYS[-1] == "purpose"
    assert record["purpose"] == "tissue_region"
    assert record["output"]["content_sha256"] == mask_lineage.content_sha256(written, axes="YX")


def test_the_routes_write_the_same_bytes_inspection_included_with_a_reduced_thumbnail(tmp_path):
    # 1300 px wide: the thumbnail factor is 2, and the tiled route's bands of 69 rows do not end
    # on blocks, so its windows are regrouped (aligned_bands) before they are reduced.
    run = rgb_run(tmp_path, {"a.tif": he_like((1100, 1300), seed=8)})
    found = {}
    for route in ROUTES:
        made = make(run, route, geometry=TileGeometry(512, 300))
        assert made.execution["route"] == route and made.published
        found[route] = files(run.masks_root / "HET")
        shutil.rmtree(run.masks_root / "HET")
    assert found["whole_plane"] == found["tiled"]
    record = json.loads(found["tiled"]["inspection/inspection.json"])
    entry = record["files"]["CTRL/rep1/single/a/tissue.R.png"]
    assert (entry["factor"], entry["size"], entry["source_size"]) == (2, [550, 650], [1100, 1300])


@pytest.mark.parametrize("route", ROUTES)
def test_each_strip_is_deflate_at_level_6(tmp_path, route):
    run = rgb_run(tmp_path, {"a.tif": he_like((700, 520), seed=3)})
    made = make(run, route, geometry=SMALL)
    path = run.masks_root / made.path
    with tifffile.TiffFile(path) as tif:
        page = tif.pages[0]
        spans = list(zip(page.dataoffsets, page.databytecounts, strict=True))
    data = path.read_bytes()
    assert len(spans) == 2
    for offset, size in spans:
        stored = data[offset : offset + size]
        assert zlib.compress(zlib.decompress(stored), 6) == stored


def test_bands_with_rows_left_over_are_refused():
    mask = np.ones((2 * 504 + 3, 520), np.uint8)  # two strips of 504 rows, then 3 rows
    with pytest.raises(ValueError, match="exactly its 1008 rows"):
        tuple(mask_file._strips((1008, 520), iter([mask])))
    with pytest.raises(ValueError, match="exactly its 1008 rows"):
        tuple(mask_file._strips((1008, 520), iter([mask[:1008], mask[:3]])))
    assert len(tuple(mask_file._strips((1011, 520), iter([mask])))) == 3


def test_the_strips_do_not_depend_on_the_bands_given():
    mask = (np.random.default_rng(1).random((1000, 300)) > 0.4).astype(np.uint8)
    seen = set()
    for rows in (1, 7, 873, 1000):
        bands = (mask[y : y + rows] for y in range(0, 1000, rows))
        seen.add(tuple(mask_file._strips(mask.shape, bands)))
    assert len(seen) == 1
    with pytest.raises(ValueError, match="exactly its 1000 rows"):
        tuple(mask_file._strips(mask.shape, iter([mask[:999]])))
    with pytest.raises(ValueError, match="exactly its 1000 rows"):
        tuple(mask_file._strips(mask.shape, iter([mask, mask[:1]])))


def test_a_reader_refuses_a_purpose_other_than_the_operations(tmp_path, verified):
    run = rgb_run(tmp_path, {"a.tif": he_like((120, 130), seed=1)})
    made = make(run, "whole_plane")
    lineage = run.masks_root / "HET" / LINEAGE_FILENAME
    lineage.write_text(made.line.replace('"tissue_region"', '"cells"'), encoding="utf-8")
    with pytest.raises(ValueError, match="purpose 'cells'"):
        read_lineage(run.masks_root / "HET")


def test_a_compressed_file_unlike_the_checked_working_file_is_not_published(tmp_path, monkeypatch):
    run = rgb_run(tmp_path, {"a.tif": he_like((120, 130), seed=1)})
    before, real = tree(run.masks_root), he_tissue_route.compress

    def wrong(scratch, target, plan):
        real(scratch, target, plan)
        pixels = tifffile.imread(target)
        pixels[0, 0] ^= 1
        mask_file.write_mask(target, pixels.shape, mask_file.array_bands(pixels))

    monkeypatch.setattr(he_tissue_route, "compress", wrong)
    with pytest.raises(ValueError, match="did not re-read as computed; nothing was published"):
        make(run, "tiled", geometry=SMALL)
    assert tree(run.masks_root) == before


def test_a_file_of_another_layout_is_not_published(tmp_path, monkeypatch):
    run = rgb_run(tmp_path, {"a.tif": he_like((120, 130), seed=1)})
    before = tree(run.masks_root)

    def uncompressed(path, shape, bands):  # the same pixels, so the digest alone would pass
        tifffile.imwrite(path, np.concatenate(list(bands)), metadata={"axes": "YX"})

    monkeypatch.setattr(mask_file, "write_mask", uncompressed)
    with pytest.raises(mask_file.EarlierLayoutError):
        make(run, "whole_plane")
    assert tree(run.masks_root) == before


# I1/I2: the inspection outputs ----------------------------------------------------------------


@pytest.mark.parametrize("route", ROUTES)
def test_both_plans_count_the_pictures_and_the_measured_peak_stays_within(tmp_path, route):
    shape = (300, 310)
    run = rgb_run(tmp_path, {"a.tif": he_like(shape, seed=2)})
    pictures_bytes = 300 * 310 * (B_INSPECTION + B_SHOWN)  # a factor of 1: a pixel each
    whole = whole_plane_estimate(shape, white=True)
    assert whole_plane_estimate(shape, white=True, inspection=True) == whole + pictures_bytes
    gc.collect()
    tracemalloc.start()
    try:
        made = make(run, route, geometry=TileGeometry(64, 128))
        peak = tracemalloc.get_traced_memory()[1]
    finally:
        tracemalloc.stop()
    assert made.inspection is not None and peak <= made.execution["memory_estimate"], peak
    if route == "tiled":
        shutil.rmtree(run.masks_root / "HET")
        without = make(run, route, geometry=TileGeometry(64, 128), inspection="none")
        found = made.execution["memory_estimate"] - without.execution["memory_estimate"]
        assert found == pictures_bytes


@pytest.mark.parametrize("route", ROUTES)
def test_thumbnails_write_the_declared_inventory_in_the_mask_type_s_folder(tmp_path, route):
    run = rgb_run(tmp_path, {"a.tif": he_like((260, 300), seed=5)})
    made = make(run, route, geometry=SMALL)
    assert made.inspection == "HET/inspection/CTRL/rep1/single/a"
    folder = run.masks_root / FOLDER
    assert sorted(files(folder)) == sorted([*PICTURES, "inspection.json"])
    check_inspection(folder, pictures.declaration(), {"common.inspection": "thumbnails"},
                     [ImageKey(("CTRL", "rep1", "single", "a"))], run)  # fmt: skip
    record = json.loads((folder / "inspection.json").read_text("utf-8"))
    assert (record["brick"], record["inspection"]) == ("tissue-mask", "thumbnails")
    tissue = record["files"]["CTRL/rep1/single/a/tissue.G.png"]
    assert tissue["source"]["mask"] == "HET" and tissue["source"]["image"] == IMAGE
    assert tissue["regions"] == 1 and tissue["colour_scale"] == "measured"
    assert record["files"]["CTRL/rep1/single/a/input.G.png"]["limits"] == [0.0, 255.0]
    assert not [p for p in run.masks_root.iterdir() if p.name.startswith(".")]  # no leftover


@pytest.mark.parametrize("route", ROUTES)
def test_none_writes_nothing_beside_the_mask(tmp_path, monkeypatch, route):
    run = rgb_run(tmp_path, {"a.tif": he_like((260, 300), seed=5)})
    for module, name in ((pictures, "reduce_windows"), (pictures, "reduce_array"),
                         (he_tissue_tiles, "read_reduced"), (pictures, "plane_shown"),
                         (he_tissue_route, "shown_sums")):  # fmt: skip
        monkeypatch.setattr(module, name, None)  # nothing is reduced either
    made = make(run, route, geometry=SMALL, inspection="none")
    assert made.inspection is None
    assert sorted(files(run.masks_root / "HET")) == ["CTRL/rep1/a.tif", LINEAGE_FILENAME]


def test_full_writes_the_thumbnails_only_and_says_so(tmp_path):
    run = rgb_run(tmp_path, {"a.tif": he_like((120, 130), seed=5)})
    made = make(run, "whole_plane", inspection="full")
    assert made.inspection == "HET/inspection/CTRL/rep1/single/a"
    folder = run.masks_root / FOLDER
    assert sorted(files(folder)) == sorted([*PICTURES, "inspection.json"])
    assert json.loads((folder / "inspection.json").read_text("utf-8"))["inspection"] == "full"


def test_an_unknown_inspection_is_refused_before_anything(tmp_path, monkeypatch):
    run = rgb_run(tmp_path, {"a.tif": he_like((120, 130), seed=5)})
    no_reads(monkeypatch)
    before = tree(run.masks_root)
    with pytest.raises(ValueError, match="inspection is one of thumbnails, none, full"):
        make(run, "whole_plane", inspection="all")
    assert tree(run.masks_root) == before


@pytest.mark.parametrize("route", ROUTES)
def test_a_reused_mask_keeps_its_inspection_and_says_so(tmp_path, verified, route):
    run = rgb_run(tmp_path, {"a.tif": he_like((120, 130), seed=5)})
    make(run, "whole_plane", inspection="none")
    before = tree(run.masks_root)
    again = make(run, route, geometry=SMALL)
    assert not again.published and again.inspection is None
    # no pictures of it: what it was written with is not known, and not claimed
    assert (
        "is reused as it is and has no inspection pictures in HET/inspection"
        in again.inspection_note
    )
    assert tree(run.masks_root) == before
    same = make(run, route, geometry=SMALL, inspection="none")
    assert same.inspection_note is None


def test_an_ic1_failure_blocks_the_publication(tmp_path, monkeypatch):
    run = rgb_run(tmp_path, {"a.tif": he_like((120, 130), seed=5)})
    base = pictures.declaration()
    inventory = {**pictures.INVENTORY, "extra": {"kind": "input"}}  # declared, never written
    wider = read_declaration(
        pictures.BRICK,
        {"common": {}},
        {SETTING_KEY: {**SETTING_DECLARATION, "help": "h", "unit": ""}, "inspection": inventory},
    )
    assert wider != base
    monkeypatch.setattr(pictures, "declaration", lambda: wider)
    before = tree(run.masks_root)
    for route in ROUTES:
        with pytest.raises(InspectionError, match="extra"):
            make(run, route, geometry=SMALL)
        assert tree(run.masks_root) == before  # no mask, line, picture or hidden folder


@pytest.mark.parametrize("route", ROUTES)
def test_a_staged_folder_left_behind_is_removed_by_the_rollback(
    tmp_path, verified, monkeypatch, route
):
    run = rgb_run(tmp_path, {"a.tif": he_like((120, 130), seed=5)})
    stale = run.masks_root / f"{staging_prefix('HET/' + IMAGE)}0123456789abcdef.conversion.tmp"
    (stale / "CTRL").mkdir(parents=True)  # a process killed while it wrote the pictures
    (stale / "inspection.json").write_text("{}", encoding="utf-8")
    other = run.masks_root / f"{staging_prefix('HET/CTRL/rep1/b.tif')}00.conversion.tmp"
    other.mkdir()  # another output's: kept
    made = make(run, route, geometry=SMALL)
    assert made.published and not stale.exists() and other.exists()
    other.rmdir()
    real_rename = os.rename

    def refused(source, target):
        if str(source).endswith(".conversion.tmp") and ".inspection." in str(source):
            raise OSError("rename refused")
        return real_rename(source, target)

    shutil.rmtree(run.masks_root / "HET")
    with monkeypatch.context() as patched:  # the verified identities stay patched
        patched.setattr(pictures.os, "rename", refused)
        with pytest.raises(OSError, match="they are left at"):
            make(run, route, geometry=SMALL)  # the mask is published, its pictures are not
    assert [p.name for p in run.masks_root.iterdir() if p.name.startswith(".")]
    again = make(run, route, geometry=SMALL)  # reused: the leftover is removed
    assert not again.published
    assert not [p for p in run.masks_root.iterdir() if p.name.startswith(".")]
    assert "has no inspection pictures in HET/inspection" in again.inspection_note
    assert 'written with inspection = "none" and' not in again.inspection_note


def test_a_failed_publication_leaves_no_inspection_folder(tmp_path, monkeypatch):
    run = rgb_run(tmp_path, {"a.tif": he_like((120, 130), seed=5)})

    def broken(*args, **kwargs):
        raise OSError("disk full")

    before = tree(run.masks_root)
    monkeypatch.setattr(mask_lineage, "_write_lines", broken)
    with pytest.raises(OSError, match="disk full"):
        make(run, "whole_plane")
    assert tree(run.masks_root) == before  # no mask, line, picture or hidden folder


def test_a_leftover_inspection_folder_is_replaced_and_anything_else_refused(tmp_path, monkeypatch):
    run = rgb_run(tmp_path, {"a.tif": he_like((120, 130), seed=5)})
    made = make(run, "whole_plane")
    folder = run.masks_root / FOLDER
    written = files(folder)
    (run.masks_root / made.path).unlink()  # the mask removed, exactly its pictures left
    again = make(run, "whole_plane")
    assert again.published and files(folder) == written
    refused = "is not exactly an inspection folder tissue-mask wrote"
    for change in ("a file added", "a folder added", "a picture removed", "no record"):
        (run.masks_root / made.path).unlink()
        if change == "a file added":
            (folder / "note.txt").write_text("mine", encoding="utf-8")
        elif change == "a folder added":
            (folder / "CTRL" / "notes").mkdir()
        elif change == "a picture removed":
            (folder / PICTURES[0]).unlink()
        else:
            (folder / "inspection.json").unlink()
        changed = tree(run.masks_root)
        with monkeypatch.context() as patched:
            no_reads(patched)
            with pytest.raises(ValueError, match=refused):
                make(run, "whole_plane")
        assert tree(run.masks_root) == changed  # the user's files are never removed
        shutil.rmtree(folder)
        for name, data in written.items():
            (folder / name).parent.mkdir(parents=True, exist_ok=True)
            (folder / name).write_bytes(data)
        again = make(run, "whole_plane")
        assert again.published and files(folder) == written, change


def test_an_image_key_the_writer_cannot_name_is_refused_before_any_read(tmp_path, monkeypatch):
    run = rgb_run(tmp_path, {"a#b.tif": he_like((120, 130), seed=5)})
    no_reads(monkeypatch)
    with pytest.raises(ValueError, match="--inspection none"):
        he_tissue_mask(run, "CTRL/rep1/a#b.tif", output_mask_id="HET")
    assert not (run.masks_root / "HET").exists()


def test_the_masks_step_never_takes_the_pictures_for_masks(tmp_path, verified):
    run = rgb_run(tmp_path, {"a.tif": he_like((120, 130), seed=5)})
    made = run.he_tissue_mask(IMAGE, output_mask_id="HETissue", inspection="full")
    assert made.inspection is not None
    assert run._type_files("HETissue") == [made.path]
    discovery = discover_experiment(run.experiment_root, run.output_folder)
    found, issues = _folder_masks(run.masks_root, discovery, {IMAGE})
    assert sorted(m.path for m in found) == sorted([made.path, "NucleusMasks/" + IMAGE])
    assert issues == []
    publish_and_run(
        tmp_path,
        run.experiment_root,
        run.masks_root,
        prefill_mapping("YXS"),
        declared(description(1)),
    )  # fmt: skip  (the mask step passes with the pictures in the type folder)
    again = RunInputs.open(run.output_folder)
    assert np.array_equal(again.read_mask(IMAGE, "HETissue"), tifffile.imread(
        run.masks_root / made.path))  # fmt: skip


# Masks of the earlier layout ------------------------------------------------------------------


def _earlier(run, made):
    """Rewrite a mask as tissue-mask wrote it before B3: uncompressed, a line without purpose."""
    path = run.masks_root / made.path
    tifffile.imwrite(path, tifffile.imread(path), photometric="minisblack",
                     metadata={"axes": "YX"})  # fmt: skip
    record = {key: made.record[key] for key in EARLIER_BM15_LINE_KEYS}
    lineage = run.masks_root / "HET" / LINEAGE_FILENAME
    lineage.write_text(json.dumps(record, ensure_ascii=False) + "\n", encoding="utf-8")
    shutil.rmtree(run.masks_root / FOLDER)


@pytest.mark.parametrize("route", ROUTES)
def test_an_earlier_mask_is_read_but_refused_before_any_pixel_naming_the_rebuild(
    tmp_path, verified, monkeypatch, route
):
    run = rgb_run(tmp_path, {"a.tif": he_like((120, 130), seed=5), "b.tif": he_like((90, 80))})
    made = make(run, "whole_plane")
    _earlier(run, made)
    (line,) = read_lineage(run.masks_root / "HET")  # still read (ADR 0005, decision 13)
    assert "purpose" not in line.record
    before = tree(run.masks_root)
    no_reads(monkeypatch)
    for image in (IMAGE, "CTRL/rep1/b.tif"):  # never reused, and never mixed with new masks
        with pytest.raises(ValueError) as caught:
            he_tissue_mask(run, image, output_mask_id="HET", route=route, geometry=SMALL)
        text = str(caught.value)
        assert "written by an earlier tissue-mask" in text and "HET/CTRL/rep1/a.tif" in text
        assert "--to on the command line, for example HET_v2" in text
        assert "Nothing was read or written" in text
    assert tree(run.masks_root) == before


@pytest.mark.parametrize("route", ROUTES)
def test_one_mask_id_never_mixes_two_rules(tmp_path, verified, monkeypatch, route):
    # Review of PR #865: v3, the new default, was written beside v2's masks under one ID.
    run = rgb_run(tmp_path, {"a.tif": he_like((120, 130), seed=5), "b.tif": he_like((90, 80))})
    he_tissue_mask(run, IMAGE, output_mask_id="HET", rule="he_tissue_v2")
    (run.masks_root / "HET_v3").mkdir()  # the first name it would suggest
    before = tree(run.masks_root)
    for image in (IMAGE, "CTRL/rep1/b.tif"):
        with monkeypatch.context() as patch, pytest.raises(ValueError) as caught:
            no_reads(patch)
            he_tissue_mask(run, image, output_mask_id="HET", route=route, geometry=SMALL)
        text = str(caught.value)
        assert "HET already holds tissue masks made with another rule (he_tissue_v2" in text
        assert "for example --to HET_v3_2; or, to continue HET" in text
        assert 'add --rule he_tissue_v2 (in Python, rule="he_tissue_v2")' in text
    assert tree(run.masks_root) == before
    again = dict(output_mask_id="HET", rule="he_tissue_v2", route=route, geometry=SMALL)
    assert he_tissue_mask(run, "CTRL/rep1/b.tif", **again).published  # the rule it names works


@pytest.mark.parametrize("route", ROUTES)
def test_an_uncompressed_file_under_a_new_line_is_never_reused(tmp_path, verified, route):
    run = rgb_run(tmp_path, {"a.tif": he_like((120, 130), seed=5)})
    made = make(run, "whole_plane")
    path = run.masks_root / made.path
    tifffile.imwrite(path, tifffile.imread(path), photometric="minisblack",
                     metadata={"axes": "YX"})  # fmt: skip
    with pytest.raises(ValueError, match="stored uncompressed, as tissue-mask wrote"):
        make(run, route, geometry=SMALL)
    with pytest.raises(mask_file.EarlierLayoutError):
        mask_file.check_written(path, (120, 130))
