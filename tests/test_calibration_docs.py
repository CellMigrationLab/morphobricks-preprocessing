"""The complete examples of ``docs/advanced/calibration-and-conversion.md`` run as written.

Each runs in a fresh folder holding the inputs the page draws: the registered first analysis
(calibration), plain stacks that do not name their axes (named-axis copies) or ZCYX Z-stacks
(kept as volumes, or projected). Python and the command line run on copies of the same images,
and every file each writes in its output folder is compared (Spec ADR 0014 G10); the stated
sizes, the copies' recorded conversion and the projection are checked through ``RunInputs``.
"""

from __future__ import annotations

from pathlib import Path

import numpy as np
import pytest
import tifffile

import morphobricks_preprocessing as mp
from doc_examples import (
    ADVANCED,
    assert_same,
    copy,
    experiment,
    run_cli,
    run_python,
    same_conversion,
    written,
)
from same_memory import same_memory  # noqa: F401 (autouse: every route the same memory)
from test_python_api import _plain
from zarr_tree import needs_zarr3

PAGE = ADVANCED / "calibration-and-conversion.md"
PYTHON = ADVANCED / "python.md"


def _routes(tmp_path, monkeypatch, source: Path, name: str, before=None) -> dict:
    """Run the Python and the command-line example ``name`` on copies of ``source``."""
    found = {}
    for route in ("python", "cli"):
        folder = tmp_path / route
        copy(source, folder)
        monkeypatch.chdir(folder)
        if before is not None:
            before()
        if route == "python":
            run_python(PAGE, name)
        else:
            run_cli(PAGE, f"{name}-cli")
        found[route] = folder
    return found


def test_stated_pixel_sizes_from_python_and_the_cli(tmp_path, monkeypatch):
    source = experiment(tmp_path / "source")

    def registered():  # the page's starting point: the first analysis, registered
        assert run_python(PYTHON, "quick-start")["result"].written

    folders = _routes(tmp_path, monkeypatch, source, "calibration", registered)
    out = "my_experiment_MorphoBricks_Preprocessing"
    csv = {
        route: (folder / out / "calibration.csv").read_bytes() for route, folder in folders.items()
    }
    assert csv["python"] == csv["cli"]
    for folder in folders.values():
        sizes = mp.RunInputs.open(folder / out).manifest.files[0].pixel_sizes
        stated = {size.role: (size.value, size.source) for size in sizes if size.value is not None}
        assert stated == {"X": (0.65, "stated"), "Y": (0.65, "stated")}
    assert_same({r: written(f / out, f / "my_experiment") for r, f in folders.items()})


def test_named_axis_copies_from_python_and_the_cli(tmp_path, monkeypatch):
    for condition in ("ctrl", "treated"):
        for j in (1, 2):
            _plain(
                tmp_path / "source" / "plain" / condition / "repeat_01" / f"field_0{j}.tif", seed=j
            )
    folders = _routes(tmp_path, monkeypatch, tmp_path / "source" / "plain", "named-axis-copies")
    out = "plain_named_MorphoBricks_Preprocessing"
    for folder in folders.values():
        inputs = mp.RunInputs.open(folder / out)
        assert inputs.manifest.conversion_record_sha256 is not None
        assert [f.axes_from for f in inputs.manifest.files] == ["header"] * 4
    same_conversion(*(f / "plain_named" for f in folders.values()))
    roots = {r: (f / "plain_named", f / "plain") for r, f in folders.items()}
    assert_same({r: written(f / out, *roots[r], generated=True) for r, f in folders.items()})


def _stacks(source: Path) -> Path:
    """Write the page's ``my_zstacks`` (ZCYX, three depth slices) into ``source``."""
    for condition in ("ctrl", "treated"):
        for j in (1, 2):
            path = source / "my_zstacks" / condition / "repeat_01" / f"field_0{j}.tif"
            path.parent.mkdir(parents=True, exist_ok=True)
            data = np.random.default_rng(j).integers(0, 200, (3, 2, 16, 16), dtype=np.uint8)
            metadata = {"axes": "ZCYX", "Channel": {"Name": ["COL", "FN"]}}
            tifffile.imwrite(path, data, ome=True, photometric="minisblack", metadata=metadata)
    return source / "my_zstacks"


def test_z_stacks_kept_as_volumes_from_python_and_the_cli(tmp_path, monkeypatch):
    folders = _routes(tmp_path, monkeypatch, _stacks(tmp_path / "source"), "keep-z-stacks")
    out = "my_zstacks_MorphoBricks_Preprocessing"
    for folder in folders.values():
        inputs = mp.RunInputs.open(folder / out)
        assert inputs.manifest.z_handling == "kept"
        assert {field.z_count for field in inputs.fovs()} == {3}
        # What the page says of a run of volumes only: no table and no quality measures.
        assert not (folder / out / "plane_histograms.parquet").exists()
        assert not (folder / out / "image_qc.csv").exists()
        assert (folder / out / "report.html").is_file()
    assert_same({r: written(f / out, f / "my_zstacks") for r, f in folders.items()})


def test_maximum_projections_from_python_and_the_cli(tmp_path, monkeypatch):
    folders = _routes(tmp_path, monkeypatch, _stacks(tmp_path / "source"), "projection")
    out = "my_zstacks_max_MorphoBricks_Preprocessing"
    for folder in folders.values():
        assert mp.RunInputs.open(folder / out).projection.method == "max"
    same_conversion(*(f / "my_zstacks_max" for f in folders.values()))
    roots = {r: (f / "my_zstacks_max", f / "my_zstacks") for r, f in folders.items()}
    assert_same({r: written(f / out, *roots[r], generated=True) for r, f in folders.items()})


@needs_zarr3
def test_rgb_ome_zarr_copies_from_python_and_the_cli(tmp_path, monkeypatch):
    pytest.importorskip("zarr")  # reading the copies needs the zarr extra
    for condition in ("ctrl", "treated"):
        for j in (1, 2):
            path = tmp_path / "source" / "my_experiment" / condition / "repeat_01"
            path = path / f"field_0{j}.tif"
            path.parent.mkdir(parents=True, exist_ok=True)
            data = np.random.default_rng(j).integers(0, 255, (16, 16, 3), dtype=np.uint8)
            tifffile.imwrite(path, data, photometric="rgb")
    source = tmp_path / "source" / "my_experiment"
    folders = _routes(tmp_path, monkeypatch, source, "ome-zarr-rgb")
    out = "my_experiment_image_bank_MorphoBricks_Preprocessing"
    for folder in folders.values():
        root = folder / "my_experiment_image_bank"
        copies = sorted(p.relative_to(root).as_posix() for p in root.rglob("*.ome.zarr"))
        units = [f"{c}/repeat_01" for c in ("ctrl", "treated")]
        expected = [f"{unit}/field_0{j}.ome.zarr" for unit in units for j in (1, 2)]
        assert copies == expected
        inputs = mp.RunInputs.open(folder / out)
        assert inputs.manifest.image_type == "rgb"
        assert set(mp.scan_dataset(root).description.channels) == {"R", "G", "B"}
        assert len(inputs.histograms()) == 4
    same_conversion(*(f / "my_experiment_image_bank" for f in folders.values()))
    roots = {r: (f / "my_experiment_image_bank", f / "my_experiment") for r, f in folders.items()}
    assert_same({r: written(f / out, *roots[r], generated=True) for r, f in folders.items()})
