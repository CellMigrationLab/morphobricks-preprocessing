"""OpticalFlow3D testing strategy on real volumes (Z-stack plan §8b; not a gate).

Opt-in: skipped unless ``MB_REAL_VOLUMES`` names the local test-data store's ``datasets`` folder.
The gate stays closed: ``z_gate.open_gate`` opens it for this test only, and ``RunInputs``'
refusal of volumes is lifted here alone, to record whether it can open the run (#801).

For each input (OpticalFlow3D's synthetic TZYX movie, BBBC050 embryo volumes with their QCANet
label masks, IDR idr0062A B1_C1 ZCYX):

- the run read-checks every ``(t, z, c)`` once (Z2), stages the check and its pictures, writes no
  statistics table, and publishes;
- every voxel the run's reader gives (``planes.iter_planes``, the reader the read check uses)
  equals OpticalFlow3D's own TIFF reader (``image_io.read_frames``, when ``MB_OF3D_SRC`` is
  given) and ``tifffile``, exactly. ``RunInputs.open`` cannot open a run of volumes only before
  Z3 (no statistics table; issue #801): its outcome is recorded, not asserted;
- each check's peak traced memory stays under the run's memory limit; times are measured.

``MB_OF3D_RECORD`` names a JSON file for the record (plan §11 A1 fields: inputs with SHA-256,
axes, extents, dtypes, mask IDs, versions, per-row pass/fail, time and peak memory).
"""

from __future__ import annotations

import hashlib
import json
import os
import platform
import shutil
import subprocess
import sys
import time
import tracemalloc
from importlib import metadata
from pathlib import Path

import numpy as np
import pytest
import tifffile

from described_tree import run_described
from morphobricks_preprocessing import AxisMapping, RunInputs, run_inputs
from morphobricks_preprocessing.planes import iter_planes
from morphobricks_preprocessing.run import volume_read
from morphobricks_preprocessing.run.modes import RunMode
from z_gate import open_gate

STORE = os.environ.get("MB_REAL_VOLUMES")
pytestmark = pytest.mark.skipif(not STORE, reason="MB_REAL_VOLUMES is not set (opt-in)")

LIMIT = 256 * 2**20
RECORD: dict = {"rows": []}


def _sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for block in iter(lambda: handle.read(2**20), b""):
            digest.update(block)
    return digest.hexdigest()


def _pinned(dataset: str, relative: str) -> Path:
    """Return a store file after checking it against the store's pinned SHA-256."""
    store = Path(STORE)
    sums = store.parent / "sums" / f"{dataset}.sha256"
    pins = dict(line.split()[::-1] for line in sums.read_text().splitlines() if line.strip())
    path = store / dataset / relative
    expected = pins[f"data/{relative}"]
    assert _sha256(path) == expected, f"{path} is not the pinned file"
    return path


def _of3d():
    """Return OpticalFlow3D's modules (``synthetic``, ``image_io``, ``config``) or None."""
    src = os.environ.get("MB_OF3D_SRC")
    if not src:
        return None
    sys.path.insert(0, src)
    from opticalflow3d_profiler import config, image_io, synthetic  # noqa: PLC0415

    return synthetic, image_io, config


@pytest.fixture
def gate(monkeypatch):
    """Open the Z-stack gate and RunInputs' volume refusal for this test only."""
    open_gate(monkeypatch)
    monkeypatch.setattr(run_inputs, "refuse_volumes", lambda manifest: None)
    return monkeypatch


@pytest.fixture
def checks(gate):
    """Every read check of the run: its result, wall time and traced peak."""
    found = {}
    original = volume_read.check_volume

    def measured(path, *args, **kwargs):
        tracemalloc.start()
        start = time.perf_counter()
        try:
            result = original(path, *args, **kwargs)
        finally:
            peak = tracemalloc.get_traced_memory()[1]
            tracemalloc.stop()
        found["/".join(Path(path).parts[-3:])] = (result, time.perf_counter() - start, peak, kwargs)
        return result

    gate.setattr(volume_read, "check_volume", measured)
    return found


def _run(root: Path, out: Path, mapping: AxisMapping, **kwargs):
    start = time.perf_counter()
    result = run_described(
        root,
        mapping,
        output_folder=out,
        memory_limit=LIMIT,
        mode=RunMode("restart", workers=1),
        **kwargs,
    )
    return result, time.perf_counter() - start


def _readback(out: Path, root: Path, mapping: AxisMapping, reference) -> dict:
    """Compare every plane the run's reader gives with ``reference(rel)`` (T, Z, C, Y, X).

    ``RunInputs`` cannot open a run of volumes before Z3 (#801: no statistics table; it stops at
    the table), so this is recorded, and the planes are read with the reader the read check
    uses (:func:`.planes.iter_planes`), by file.
    """
    try:
        RunInputs.open(out)
        opened = "opened"
    except Exception as error:  # noqa: BLE001 (recorded as found)
        opened = f"{type(error).__name__}: {error}"
    compared = {"run_inputs_open": opened}
    data = json.loads((out / "run_manifest.json").read_text(encoding="utf-8"))
    for entry in data["files"]:
        rel = entry["relative_path"]
        expected = reference(rel)
        count = 0
        for plane in iter_planes(root / rel, mapping, memory_limit=LIMIT, measure=False):
            t, z, c = (0 if v is None else v for v in (plane.t, plane.z, plane.c))
            got = plane.pixels if plane.pixels is not None else _assembled(plane)
            assert got.dtype == expected.dtype
            assert np.array_equal(got, expected[t, z, c]), (rel, t, z, c)
            count += 1
        assert count == int(np.prod(expected.shape[:3]))
        compared[rel] = list(expected.shape)
    return compared


def _assembled(plane) -> np.ndarray:
    whole = np.empty(plane.shape, plane.dtype)
    for block in plane.blocks():
        rows, columns = block.pixels.shape
        whole[block.y : block.y + rows, block.x : block.x + columns] = block.pixels
    return whole


def _row(name, inputs, mapping, result, seconds, checks, compared, extra=None):
    volumes = []
    for file, (check, took, peak, kwargs) in sorted(checks.items()):
        volumes.append(
            {
                "file": file,
                "sizes_tzc": list(check.sizes),
                "planes_read": check.planes_read,
                "pictures": [[p.kind, p.channel, p.thumbnail.regions] for p in check.pictures],
                "pictures_left_out": check.pictures_left_out,
                "choice": None
                if check.choice is None
                else [check.choice.z, check.choice.reason, list(check.choice.mask_ids)],
                "memory_plan": {"reading": check.memory.reading, "pictures": check.memory.pictures},
                "memory_limit": kwargs.get("memory_limit"),
                "peak_traced_bytes": peak,
                "seconds": round(took, 3),
            }
        )
        assert check.planes_read == int(np.prod(check.sizes))
        assert check.pictures and check.pictures_left_out is None
        assert peak <= kwargs["memory_limit"], (file, peak)
        assert peak <= check.memory.reading + check.memory.pictures, (file, peak)  # the plan
    row = {
        "row": name,
        "inputs": inputs,
        "axes": {"stored": mapping.axes, "roles": list(mapping.roles)},
        "run_seconds": round(seconds, 3),
        "published": bool(result.written),
        "volumes": volumes,
        "read_back_equal": compared,
        "result": "pass",
        **(extra or {}),
    }
    RECORD["rows"].append(row)
    _write_record()


def _write_record():
    target = os.environ.get("MB_OF3D_RECORD")
    if not target:
        return
    RECORD["packages"] = {
        name: metadata.version(name)
        for name in ("morphobricks-preprocessing", "numpy", "tifffile", "zarr")
        if _installed(name)
    }
    RECORD["python"] = platform.python_version()
    here = Path(__file__).resolve().parents[1]
    head = subprocess.run(
        ["git", "-C", str(here), "rev-parse", "HEAD"], capture_output=True, text=True, check=False
    )
    RECORD["preprocessing_source"] = {"tree": str(here), "head": head.stdout.strip()}
    RECORD["of3d_source"] = os.environ.get("MB_OF3D_SRC")
    RECORD["memory_limit"] = LIMIT
    Path(target).write_text(json.dumps(RECORD, indent=1) + "\n", encoding="utf-8")


def _installed(name: str) -> bool:
    try:
        metadata.version(name)
    except metadata.PackageNotFoundError:
        return False
    return True


def _no_tables(out: Path) -> None:
    data = json.loads((out / "run_manifest.json").read_text(encoding="utf-8"))
    assert data["statistics_artifacts"]["state"] == "not_computed"
    assert {f["image_kind"] for f in data["files"]} == {"volume"}
    assert not (out / "plane_histograms.parquet").exists()


def test_of3d_synthetic_tzyx_movie(tmp_path, checks):
    of3d = _of3d()
    if of3d is None:
        pytest.skip("MB_OF3D_SRC is not set")
    synthetic, image_io, config = of3d
    root = tmp_path / "exp"
    stacks = {}
    for condition, velocity in (("ctrl", (0.0, 0.0, 0.0)), ("drug", (0.0, 0.3, 0.5))):
        movie = synthetic.SyntheticMovie(shape=(9, 11, 128, 128), n_nuclei=20, velocity=velocity)
        stack = synthetic.render(movie)
        path = root / condition / "rep1" / "fov1.tif"
        path.parent.mkdir(parents=True)
        tifffile.imwrite(
            path,
            stack,
            imagej=True,
            metadata={"axes": "TZYX", "spacing": 2.0, "unit": "um"},
            resolution=(1 / 0.65, 1 / 0.65),
        )
        stacks[f"{condition}/rep1/fov1.tif"] = stack
    mapping = AxisMapping("TZYX", "TZYX")
    out = tmp_path / "out"
    result, seconds = _run(root, out, mapping)
    assert result.ok and result.written
    _no_tables(out)

    def of3d_reader(rel):
        path = root / rel
        header = image_io.inspect_tiff(path)
        spec = config.ImageSpec(path=path, axes="TZYX")
        frames = image_io.read_frames(spec, header, list(range(header.shape[0])))
        assert np.array_equal(frames, stacks[rel])  # OpticalFlow3D's reader == the written
        return frames[:, :, None] if frames.ndim == 4 else frames

    compared = _readback(
        out, root, mapping, lambda rel: of3d_reader(rel).reshape(9, 11, 1, 128, 128)
    )
    inputs = [
        {
            "file": rel,
            "source": "OpticalFlow3D synthetic.render",
            "dtype": str(s.dtype),
            "shape_tzyx": list(s.shape),
            "sha256": _sha256(root / rel),
        }
        for rel, s in stacks.items()
    ]
    _row("of3d_synthetic_tzyx", inputs, mapping, result, seconds, checks, compared)


def test_bbbc050_embryo_volumes_with_label_masks(tmp_path, checks):
    root, masks, out = tmp_path / "exp", tmp_path / "masks", tmp_path / "out"
    inputs, reference = [], {}
    for name in ("Emb1_t001.tif", "Emb1_t051.tif", "Emb1_t101.tif"):
        image = _pinned("bbbc050", f"Images/Images/test/Images/{name}")
        mask = _pinned("bbbc050", f"GroundTruth/GroundTruth/test/GroundTruth_QCANet/{name}")
        rel = f"test/Emb1/{name}"
        (root / rel).parent.mkdir(parents=True, exist_ok=True)
        (masks / "Nuclei" / rel).parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(image, root / rel)
        shutil.copyfile(mask, masks / "Nuclei" / rel)
        data = tifffile.imread(image)
        reference[rel] = data[None, :, None]
        inputs.append(
            {
                "file": f"bbbc050/Images/Images/test/Images/{name}",
                "sha256": _sha256(image),
                "mask": f"bbbc050/GroundTruth/GroundTruth/test/GroundTruth_QCANet/{name}",
                "mask_sha256": _sha256(mask),
                "dtype": str(data.dtype),
                "shape_zyx": list(data.shape),
                "mask_ids": ["Nuclei"],
            }
        )
    mapping = AxisMapping("QYX", "ZYX")  # plain stacks: tifffile names the depth Q
    result, seconds = _run(root, out, mapping, masks_folder=masks, mask_axes={"Nuclei": "ZYX"})
    assert result.ok and result.written, result
    _no_tables(out)
    compared = _readback(out, root, mapping, lambda rel: reference[rel])
    for check, *_ in checks.values():
        assert check.choice.mask_ids == ("Nuclei",)
    _row("bbbc050_test_emb1", inputs, mapping, result, seconds, checks, compared)


def test_idr0062a_b1_c1_zcyx(tmp_path, checks):
    image = _pinned("idr0062a_6001240", "B1_C1.tif")
    root, out = tmp_path / "exp", tmp_path / "out"
    rel = "ctrl/rep1/B1_C1.tif"
    (root / rel).parent.mkdir(parents=True)
    shutil.copyfile(image, root / rel)
    data = tifffile.imread(image)  # ZCYX
    mapping = AxisMapping("ZCYX", "ZCYX")
    result, seconds = _run(root, out, mapping)
    assert result.ok and result.written, result
    _no_tables(out)
    compared = _readback(out, root, mapping, lambda _: data[None])
    inputs = [
        {
            "file": "idr0062a_6001240/B1_C1.tif",
            "sha256": _sha256(image),
            "dtype": str(data.dtype),
            "shape_zcyx": list(data.shape),
        }
    ]
    _row(
        "idr0062a_b1_c1_tif",
        inputs,
        mapping,
        result,
        seconds,
        checks,
        compared,
        {"note": "the TIFF of the store, not the v0.4 OME-Zarr of the A1 matrix (Colab pin)"},
    )
