"""The tissue mask is written compressed with a purpose (Spec ADR 0015 I3, F3; roadmap B3; #666).

Only the file's compression and the lineage line's ``purpose`` change: the pixels are the ones
``main`` wrote before this change (``ed04945e``), pinned here by their lineage digest and their
SHA-256, on both routes, and an uncompressed file written as ``main`` wrote it decodes to the
same pixels as the compressed one. Both routes still write the same bytes (TM1). A line written
before ADR 0015 (no ``purpose``) is read, but never taken for this computation: the retry is
refused, never overwritten.
"""

from __future__ import annotations

import hashlib
import json

import numpy as np
import pytest
import tifffile

pytest.importorskip("skimage")

from he_tissue_tiles_tree import BIG, IMAGE, both_routes, he_like  # noqa: E402
from he_tissue_tree import IDENTITY_PATCH, identities, rgb_run, synthetic_he, tree  # noqa: E402
from morphobricks_preprocessing import he_tissue_tiles  # noqa: E402
from morphobricks_preprocessing.he_tissue_route import TileGeometry, he_tissue_mask  # noqa: E402
from morphobricks_preprocessing.lineage_schema import BM15_LINE_KEYS  # noqa: E402
from morphobricks_preprocessing.mask_lineage import (  # noqa: E402
    LINEAGE_FILENAME,
    content_sha256,
    read_lineage,
)
from morphobricks_preprocessing.mask_tiff import strip_rows, write_array, write_strips  # noqa: E402

SMALL = TileGeometry(64, 50)
MAIN = {  # the masks main (ed04945e) wrote, uncompressed: their lineage digest and pixels' SHA-256
    ("synthetic", "he_tissue_v1"): (
        "ec40c74e511359fb9a3d6795ffcd3267c14a3530e94704d6a2c142ad79abc15c",
        "1b0f02afecbb305089ba9d23920f804d505cdd8321cade702bb4d1b3d7c536b8",
        7406,
    ),
    ("he_like", "he_tissue_v2"): (
        "5b1df886604528daaf5286f4c0815503865651f0fccd6c7711c164d41ca47c8d",
        "d6c924e8c4cc928dc75518f92f2617ba738e6c48e007cb1c8798dd2d6eea4ad6",
        51618,
    ),
}


@pytest.fixture
def verified(monkeypatch):
    monkeypatch.setattr(IDENTITY_PATCH, lambda: identities())


def _plane(name):
    return synthetic_he()[0] if name == "synthetic" else he_like((300, 260), seed=3)


def _decoded(data, tmp_path, name):
    path = tmp_path / name
    path.write_bytes(data)
    with tifffile.TiffFile(path) as tif:
        page = tif.pages[0]
        return page.asarray(), page.compression, page.predictor


@pytest.mark.parametrize(("image", "rule"), sorted(MAIN))
def test_both_routes_write_mains_pixels_deflate_compressed_with_a_purpose(
    tmp_path, verified, image, rule
):
    digest, pixels_sha, kept = MAIN[(image, rule)]
    found = both_routes(tmp_path / "run", _plane(image), rule, SMALL)
    (whole, whole_line, _), (tiled, tiled_line, _) = found["whole_plane"], found["tiled"]
    assert whole == tiled and whole_line == tiled_line  # TM1: the same bytes on both routes
    pixels, compression, predictor = _decoded(whole, tmp_path, "new.tif")
    assert (int(compression), int(predictor)) == (8, 1)  # deflate (Adobe), no predictor
    assert hashlib.sha256(pixels.tobytes()).hexdigest() == pixels_sha  # main's pixels
    assert pixels.dtype == np.uint8 and int(pixels.sum()) == kept
    line = json.loads(whole_line)
    assert tuple(line) == BM15_LINE_KEYS and line["purpose"] == "tissue_region"
    assert line["output"]["content_sha256"] == digest == content_sha256(pixels, axes="YX")
    # The file main wrote (uncompressed, as its publish_output wrote it) decodes to the same.
    old = tmp_path / "old.tif"
    tifffile.imwrite(old, pixels, photometric="minisblack", metadata={"axes": "YX"})
    old_pixels, old_compression, _ = _decoded(old.read_bytes(), tmp_path, "old2.tif")
    assert int(old_compression) == 1 and np.array_equal(old_pixels, pixels)
    assert len(whole) < len(old.read_bytes())


def test_the_strip_layout_is_fixed_by_the_shape_and_bands_give_the_arrays_bytes(tmp_path):
    rng = np.random.default_rng(5)
    for shape in ((1, 1), (5, 70000), (600, 700), (1031, 17)):
        mask = (rng.random(shape) > 0.7).astype(np.uint8)
        write_array(tmp_path / "a.tif", mask)
        bands = (mask[top : top + 13] for top in range(0, shape[0], 13))
        write_strips(tmp_path / "b.tif", shape, bands)
        assert (tmp_path / "a.tif").read_bytes() == (tmp_path / "b.tif").read_bytes()
        with tifffile.TiffFile(tmp_path / "a.tif") as tif:
            page = tif.pages[0]
            assert page.rowsperstrip == min(shape[0], strip_rows(shape[1]))
            assert np.array_equal(page.asarray(), mask)
    with pytest.raises(ValueError, match="rows of the plane"):
        write_strips(tmp_path / "c.tif", (4, 3), [np.zeros((3, 3), np.uint8)])
    with pytest.raises(ValueError, match="more than"):
        write_strips(tmp_path / "c.tif", (2, 3), [np.zeros((3, 3), np.uint8)])


def test_a_mask_written_before_adr_0015_is_read_and_never_overwritten(tmp_path, verified):
    run = rgb_run(tmp_path)
    result = run.he_tissue_mask(IMAGE, output_mask_id="HETissue")
    folder = run.masks_root / "HETissue"
    line = json.loads(result.line)
    old = {key: value for key, value in line.items() if key != "purpose"}  # main's line
    (folder / LINEAGE_FILENAME).write_text(json.dumps(old) + "\n", encoding="utf-8")
    pixels = tifffile.imread(run.masks_root / result.path)
    (run.masks_root / result.path).unlink()
    tifffile.imwrite(  # main's uncompressed file
        run.masks_root / result.path, pixels, photometric="minisblack", metadata={"axes": "YX"}
    )
    assert [item.record for item in read_lineage(folder)] == [old]
    before = tree(run.masks_root)
    for route in ("whole_plane", "tiled"):
        with pytest.raises(ValueError, match=r"differs in: purpose\)"):
            run.he_tissue_mask(IMAGE, output_mask_id="HETissue", route=route)
    assert tree(run.masks_root) == before
    again = run.he_tissue_mask(IMAGE, output_mask_id="HETissue_v2")
    assert json.loads(again.line)["purpose"] == "tissue_region"
    assert np.array_equal(tifffile.imread(run.masks_root / again.path), pixels)


def test_the_tiled_route_leaves_no_scratch_file_written_or_refused(tmp_path, verified, monkeypatch):
    run = rgb_run(tmp_path, {"a.tif": he_like((300, 260), seed=3)})
    options = {"route": "tiled", "memory_limit": BIG, "geometry": SMALL}

    def broken(*args, **kwargs):
        raise OSError("disk full")

    monkeypatch.setattr(he_tissue_tiles, "write_strips", broken)
    with pytest.raises(OSError, match="disk full"):
        he_tissue_mask(run, IMAGE, output_mask_id="HET", **options)
    assert not (run.masks_root / "HET").exists()  # nothing published, no scratch left
    monkeypatch.undo()
    monkeypatch.setattr(IDENTITY_PATCH, lambda: identities())
    result = he_tissue_mask(run, IMAGE, output_mask_id="HET", **options)
    assert result.published
    names = sorted(p.name for p in (run.masks_root / "HET").rglob("*") if p.is_file())
    assert names == ["a.tif", LINEAGE_FILENAME]
