"""Small experiments of volumes (Z-stacks) and plane images for the Spec ADR 0010 tests."""

from __future__ import annotations

import json
from pathlib import Path

import numpy as np
import tifffile

from described_tree import run_described
from morphobricks_preprocessing import AxisMapping, RunMode

CALIBRATED = {
    "PhysicalSizeX": 0.1,
    "PhysicalSizeXUnit": "µm",
    "PhysicalSizeY": 0.15,
    "PhysicalSizeYUnit": "µm",
    "PhysicalSizeZ": 0.7,
    "PhysicalSizeZUnit": "µm",
}
"""Anisotropic X, Y and Z steps in the header (P59, P85)."""
ZYX = AxisMapping("ZYX", "ZYX")
TZYX = AxisMapping("TZYX", "TZYX")
CZYX = AxisMapping("CZYX", "CZYX")


def stack(z=5, t=None, c=None, y=6, x=8, start=0):
    """Return a uint16 stack whose every (t, z, c) plane holds distinct values."""
    shape = tuple(n for n in (t, z, c) if n is not None) + (y, x)
    return (np.arange(int(np.prod(shape))).reshape(shape) + start).astype(np.uint16)


def write_ome(path: Path, data: np.ndarray, axes: str, **metadata) -> Path:
    """Write an OME-TIFF with its axes (and any physical sizes) in the header."""
    Path(path).parent.mkdir(parents=True, exist_ok=True)
    header = {"axes": axes, **metadata}
    tifffile.imwrite(path, data, ome=True, photometric="minisblack", metadata=header)
    return Path(path)


def state(output: Path, text: str) -> Path:
    """Write ``calibration.csv`` lines (``target,axis,size,unit``) into the output folder."""
    output.mkdir(parents=True, exist_ok=True)
    path = output / "calibration.csv"
    path.write_text("target,axis,size,unit\n" + text, encoding="utf-8")
    return path


def volumes(root: Path, count=2, z=5, **metadata) -> list[str]:
    """Write ``count`` ZYX volumes under ``ctrl/rep1``; return their paths."""
    paths = [f"ctrl/rep1/s{i}.ome.tif" for i in range(count)]
    for i, rel in enumerate(paths):
        write_ome(root / rel, stack(z=z, start=100 * i), "ZYX", **metadata)
    return paths


KEEP = RunMode(keep_z_stacks=True)
"""The explicit choice to keep Z-stacks as volumes (owner answer of 2 December 2026)."""


def published(root: Path, output: Path, mapping=ZYX, **kwargs):
    """Describe and run, keeping the Z-stacks as volumes; return the result, which is written."""
    kwargs.setdefault("mode", KEEP)
    result = run_described(root, mapping, output_folder=output, **kwargs)
    assert result.written, [(i.code, i.message) for i in result.issues if i.is_error]
    return result


def manifest_data(output: Path) -> dict:
    """Return the run manifest as JSON data."""
    return json.loads((output / "run_manifest.json").read_text(encoding="utf-8"))


def write_manifest_data(output: Path, data: dict) -> None:
    """Write edited manifest data back (a hand-edited run folder)."""
    (output / "run_manifest.json").write_text(json.dumps(data, indent=2), encoding="utf-8")


def entry(data: dict, path: str) -> dict:
    """Return one file entry of manifest data."""
    return next(e for e in data["files"] if e["relative_path"] == path)


def size(data_entry: dict, role: str) -> dict:
    """Return one ``pixel_sizes`` entry of a file entry."""
    return next(s for s in data_entry["pixel_sizes"] if s["role"] == role)
