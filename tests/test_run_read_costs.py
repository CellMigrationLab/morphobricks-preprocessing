"""What a run and its later reads do once per image or per table, not again (#77, #425, #672)."""

import numpy as np
import pytest
import tifffile
from morphobricks_normalization import parquet_io
from pyarrow import parquet

from many_images_tree import build
from morphobricks_preprocessing import (
    RunInputs,
    histogram_parts,
    preflight,
    run_inputs_semantic,
    tiff_pieces,
)
from morphobricks_preprocessing.histogram_parts import PartsUnusable, checked_content_sha256
from morphobricks_preprocessing.mask_scan import scan_masks
from morphobricks_preprocessing.mask_scan_windows import WINDOWED, plan_reads
from morphobricks_preprocessing.run_inputs_error import RunInputsError

TABLE = "plane_histograms.parquet"


@pytest.fixture
def whole_reads(monkeypatch):
    """The whole reads of a histogram table, counted."""
    reads, real = [], parquet.read_table
    monkeypatch.setattr(
        parquet, "read_table", lambda path, **kw: reads.append(path) or real(path, **kw)
    )
    return reads


def test_a_run_digests_its_table_in_parts(tmp_path, whole_reads):
    output = build(tmp_path, 8, 2)
    assert not whole_reads  # the run read its finished table whole
    recorded = RunInputs.open(output).manifest.histogram_table_content_sha256
    assert recorded == parquet_io.content_sha256(output / TABLE)


def test_a_table_that_cannot_be_read_in_parts_is_digested_whole(tmp_path, monkeypatch, whole_reads):
    table = build(tmp_path, 8, 2) / TABLE
    expected = checked_content_sha256(table)
    assert not whole_reads

    def other_version():
        raise PartsUnusable("another version")

    monkeypatch.setattr(histogram_parts, "check_reviewed", other_version)
    assert checked_content_sha256(table) == expected and len(whole_reads) == 1
    table.write_bytes(b"not a table")
    with pytest.raises(ValueError, match="earlier|Parquet|not"):  # the whole read's own refusal
        checked_content_sha256(table)


def test_the_units_are_compared_when_the_run_is_opened_only(tmp_path, monkeypatch):
    output = build(tmp_path, 8, 2)
    compared, real = [], run_inputs_semantic.check_declared_overrides
    monkeypatch.setattr(
        run_inputs_semantic, "check_declared_overrides", lambda *a: compared.append(1) or real(*a)
    )
    inputs = RunInputs.open(output)
    assert len(compared) == 1
    for fov in inputs.fovs():
        inputs.mask_check_status("Cells", fov)
    assert len(compared) == 1
    path = output / "morphobricks.toml"
    path.write_bytes(path.read_bytes() + b"\n# changed\n")
    with pytest.raises(RunInputsError):  # still read, and compared with its SHA-256, each time
        inputs.mask_check_status("Cells", inputs.manifest.files[0].relative_path)


def _tiled_mask(tmp_path, side=1024):
    pixels = np.kron(np.arange(1, 65).reshape(8, 8), np.ones((side // 8, side // 8), int))
    pixels = np.where(np.indices((side, side)).sum(axis=0) % 7 == 0, 0, pixels).astype(np.uint16)
    root, folder = tmp_path / "exp", tmp_path / "masks"
    root.mkdir()
    (folder / "Cells").mkdir(parents=True)
    tifffile.imwrite(root / "a.tif", np.zeros((side, side), np.uint8), metadata={"axes": "YX"})
    options = {"tile": (256, 256), "compression": "zlib", "metadata": {"axes": "YX"}}
    tifffile.imwrite(folder / "Cells" / "a.tif", pixels, **options)
    inventory = preflight(root, masks_folder=folder, bind_headers=True).masks
    assert inventory.ok, inventory.issues
    return root, inventory


@pytest.fixture
def decodes(monkeypatch):
    """The stored pieces decoded, in order."""
    found, real = [], tiff_pieces._decode_segment
    monkeypatch.setattr(
        tiff_pieces, "_decode_segment", lambda p, i, *a: found.append(i) or real(p, i, *a)
    )
    return found


def test_thin_bands_decode_each_tile_of_a_mask_once(tmp_path, decodes):
    root, inventory = _tiled_mask(tmp_path)
    whole = scan_masks(inventory, root, memory_limit=2**30)
    decodes.clear()
    limit = 16 * 2**20
    plan = plan_reads(inventory, root, limit)["a.tif"]
    assert plan.route == WINDOWED and plan.rows < 256
    assert plan.caches == {"Cells": 4 * 256 * 256 * 2}  # one row of tiles
    assert plan.estimate <= limit // 2
    banded = scan_masks(inventory, root, memory_limit=limit)
    assert sorted(decodes) == list(range(16))  # main: each tile once per band that crosses it
    assert banded == whole


def test_a_row_of_tiles_is_kept_even_when_the_bands_become_much_thinner(tmp_path, decodes):
    """Fewer than half the rows are left for a band, and each tile is still decoded once."""
    root, inventory = _tiled_mask(tmp_path)
    whole = scan_masks(inventory, root, memory_limit=2**30)
    limit = 4 * 2**20
    plan = plan_reads(inventory, root, limit)["a.tif"]
    assert plan.route == WINDOWED and plan.caches == {"Cells": 4 * 256 * 256 * 2}
    assert plan.rows < 4 and plan.estimate <= limit // 2  # 6 rows without the tiles kept
    decodes.clear()
    assert scan_masks(inventory, root, memory_limit=limit) == whole
    assert sorted(decodes) == list(range(16))


def test_a_limit_too_small_for_a_row_of_tiles_keeps_none(tmp_path, decodes):
    root, inventory = _tiled_mask(tmp_path)
    whole = scan_masks(inventory, root, memory_limit=2**30)
    limit = 3 * 2**20
    plan = plan_reads(inventory, root, limit)["a.tif"]
    assert plan.route == WINDOWED and plan.caches == {}
    decodes.clear()
    assert scan_masks(inventory, root, memory_limit=limit) == whole
    assert len(decodes) > 16
