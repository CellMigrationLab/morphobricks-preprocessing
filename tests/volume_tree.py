"""Small images with Z, T and C axes, and run manifests as JSON data (Spec ADR 0010 tests)."""

from __future__ import annotations

import json
from pathlib import Path

import numpy as np
import tifffile

CALIBRATED = {
    "PhysicalSizeX": 0.1,
    "PhysicalSizeXUnit": "µm",
    "PhysicalSizeY": 0.15,
    "PhysicalSizeYUnit": "µm",
    "PhysicalSizeZ": 0.7,
    "PhysicalSizeZUnit": "µm",
}
"""Anisotropic X, Y and Z steps in the header."""


def stack(z=None, t=None, c=None, y=6, x=8, start=0):
    """Return a uint16 image whose every pixel is different."""
    shape = (*(n for n in (t, z, c) if n is not None), y, x)
    return (np.arange(int(np.prod(shape))).reshape(shape) + start).astype(np.uint16)


def write_ome(path: Path, data: np.ndarray, axes: str, **metadata) -> Path:
    """Write an OME-TIFF with its axes (and any physical sizes) in the header."""
    Path(path).parent.mkdir(parents=True, exist_ok=True)
    header = {"axes": axes, **metadata}
    tifffile.imwrite(path, data, ome=True, photometric="minisblack", metadata=header)
    return Path(path)


def calibrate_all(output: Path) -> None:
    """State X and Y for the whole experiment: a run with no image left without a size."""
    Path(output).mkdir(parents=True, exist_ok=True)
    text = "target,axis,size,unit\n.,X,0.5,um\n.,Y,0.5,um\n"
    (Path(output) / "calibration.csv").write_text(text, encoding="utf-8")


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
