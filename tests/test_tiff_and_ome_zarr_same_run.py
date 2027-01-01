"""One experiment as TIFF and as OME-Zarr gives the same run (owner, 24 December 2026).

Each case writes a small TIFF experiment with instance masks and makes two stores of every image:
the brick's own copy (``convert --store ome-zarr``) used with the same TIFF masks, and
an OME-NGFF 0.5 image in small chunks, its masks as label images inside it. All go through the run
and the mask step; the image quality table, the plane histograms, the design table and the mask
counts must be equal to the last digit. The image file names, which a store changes, are the only
values set aside; the file records of the manifest (paths, sizes, hashes) are not compared.
"""

import csv
import json
from dataclasses import dataclass

import numpy as np
import pytest

pytest.importorskip("zarr", minversion="3")

from morphobricks_preprocessing import plane_layout  # noqa: E402
from morphobricks_preprocessing.axes import AxisMapping, prefill_mapping  # noqa: E402
from morphobricks_preprocessing.cli import main  # noqa: E402
from morphobricks_preprocessing.conversion import convert_experiment  # noqa: E402
from morphobricks_preprocessing.run_inputs import RunInputs  # noqa: E402
from plane_table_rows import text_rows  # noqa: E402
from tiff_tree import write_data  # noqa: E402
from zarr_tree import write_labels, write_ngff  # noqa: E402

IMAGES = ("ctrl/r1/a", "drug/r1/a")
SIDE = 96


@dataclass(frozen=True)
class Case:
    """An image layout: its TIFF axes, its shape, its pixel type and how it is read."""

    axes: str
    shape: tuple[int, ...]
    dtype: type = np.uint16
    in_blocks: bool = False
    keep_z: bool = False

    @property
    def rgb(self) -> bool:
        return self.axes == "YXC"

    @property
    def mapping(self) -> AxisMapping:
        """The confirmed roles of the TIFF's axes (an RGB TIFF names its colours ``S``)."""
        return AxisMapping("YXS", ("Y", "X", "C")) if self.rgb else prefill_mapping(self.axes)


CASES = {
    "channels": Case("CYX", (3, SIDE, SIDE)),
    "channels_in_blocks": Case("CYX", (3, SIDE, SIDE), in_blocks=True),
    "float": Case("CYX", (2, SIDE, SIDE), np.float32),
    "rgb": Case("YXC", (SIDE, SIDE, 3), np.uint8),
    "time_series": Case("TYX", (3, SIDE, SIDE), np.uint8),
    "z_stack_kept": Case("ZCYX", (4, 2, SIDE, SIDE), keep_z=True),
}


def pixels(case, seed):
    """Return an image of bright discs on an uneven, noisy background."""
    rng = np.random.default_rng(seed)
    y, x = np.indices((SIDE, SIDE))
    plane = 20 + y / 8 + 80 * (labels() > 0) * (1 + x / SIDE)
    size = (*[n for n, a in zip(case.shape, case.axes, strict=True) if a not in "YX"],)
    data = plane * rng.uniform(0.7, 1.3, (*size, 1, 1)) + rng.normal(0, 5, (*size, SIDE, SIDE))
    data = np.clip(data, 0, 255) / (3 if case.dtype is np.float32 else 1)
    return (np.moveaxis(data, 0, -1) if case.rgb else data).astype(case.dtype)


def labels():
    """Return four labelled discs, one of them cut by the border."""
    y, x = np.indices((SIDE, SIDE))
    out = np.zeros((SIDE, SIDE), np.uint16)
    for label, (cy, cx, r) in enumerate(((20, 22, 10), (60, 30, 14), (45, 70, 12), (92, 80, 9)), 1):
        out[(y - cy) ** 2 + (x - cx) ** 2 <= r * r] = label
    return out


def write_experiments(tmp_path, case):
    """Write the TIFF experiment, its masks and the two OME-Zarr experiments."""
    planes = "".join(a for a in case.axes if a != "C")
    count = tuple(n for n, a in zip(case.shape, case.axes, strict=True) if a in planes)
    cells = np.broadcast_to(labels(), count[:-2] + (SIDE, SIDE)).copy()
    for seed, name in enumerate(IMAGES):
        data = pixels(case, seed)
        colour = {"photometric": "rgb"} if case.rgb else {"rowsperstrip": 8}
        write_data(tmp_path / f"tiff/{name}.tif", data, case.axes.replace("YXC", "YXS"), **colour)
        write_data(tmp_path / f"masks/Cells/{name}.tif", cells, planes)
        store = np.moveaxis(data, -1, 0) if case.rgb else data
        axes = "cyx" if case.rgb else case.axes.lower()
        chunks = (*(1,) * (store.ndim - 2), 32, 32)
        path = write_ngff(
            tmp_path / f"other/{name}.ome.zarr", store, axes, version="0.5", chunks=chunks
        )
        mask_chunks = (*(1,) * (cells.ndim - 2), 32, 32)
        write_labels(path, {"Cells": cells}, planes.lower(), version="0.5", chunks=mask_chunks)
    copy = convert_experiment(tmp_path / "tiff", case.mapping, tmp_path / "copy", store="ome-zarr")
    assert copy.written and len(copy.converted) == len(IMAGES), copy.issues


def memory_limit(tmp_path, case):
    """Return a limit under which every plane is read in blocks, for each kind of file."""
    files = [tmp_path / f"tiff/{IMAGES[0]}.tif"]
    files += [tmp_path / f"{store}/{IMAGES[0]}.ome.zarr" for store in ("copy", "other")]
    layouts = [plane_layout(file, case.mapping, memory_limit=1) for file in files]
    limit = max(layout.block_memory_estimate for layout in layouts)
    assert limit < min(layout.memory_estimate for layout in layouts)
    return limit


def command(*arguments):
    """Run one preprocessing command as a user would; it must succeed."""
    assert main([str(a) for a in arguments]) == 0, arguments


def results(tmp_path, kind, case, limit):
    """Describe, run and scan the masks; return every measured value, the file names set aside."""
    root, out = tmp_path / kind, tmp_path / f"out_{kind}"
    channels = case.shape[case.axes.index("C")] if "C" in case.axes else 1
    masks = () if kind == "other" else ("--masks", tmp_path / "masks")
    answers = ("--accept-ids", "--comparable", "--confirmed-on", "2026-12-24", "--publish")
    image_type = ("--image-type", "rgb" if case.rgb else "channels")
    axes = "CYX" if case.rgb and kind != "tiff" else case.axes
    if kind == "copy":  # the copy has the order OME-Zarr requires
        axes = "".join(a for a in "TCZYX" if a in axes)
    names = "R,G,B" if case.rgb else ",".join(("DNA", "Actin", "Mito")[:channels])
    command(
        *("describe", root, "--output", out, "--axes", axes, "--channels", names),
        *(*image_type, *answers),
    )
    command("declare-masks", "--output", out, *masks, "--type", "Cells=instances")
    options = ("--keep-z-stacks",) if case.keep_z else ()
    options += () if limit is None else ("--memory-limit", limit)
    command("run", root, "--output", out, "--axes", axes, *masks, *options)
    command("masks", "--output", out)
    found = {}
    for name in ("image_qc.csv", "experiment_design.csv"):
        if (out / name).exists():
            found[name] = (out / name).read_text(encoding="utf-8").replace(".ome.zarr", ".tif")
    histograms = out / "plane_histograms.parquet"
    if histograms.exists():
        found["histograms"] = [
            {column: text.replace(".ome.zarr", ".tif") for column, text in row.items()}
            for row in text_rows(histograms)
        ]
    found["masks"] = json.loads((out / "mask_relationships.json").read_text(encoding="utf-8"))
    assert found["masks"]["masks"]["Cells"]["images"] == len(IMAGES)
    RunInputs.open(out)  # the run a later step opens
    return found


@pytest.mark.parametrize("name", CASES)
def test_the_same_experiment_as_tiff_and_as_ome_zarr_gives_the_same_run(tmp_path, name):
    case = CASES[name]
    write_experiments(tmp_path, case)
    limit = memory_limit(tmp_path, case) if case.in_blocks else None
    tiff = results(tmp_path, "tiff", case, limit)
    assert case.keep_z or {"image_qc.csv", "histograms"} <= set(tiff)
    if case.in_blocks:
        rows = csv.DictReader(tiff["image_qc.csv"].splitlines())
        assert {row["read_in_blocks"] for row in rows} == {"true"}
    for kind in ("copy", "other"):
        found = results(tmp_path, kind, case, limit)
        assert set(found) == set(tiff)
        for table, values in tiff.items():
            assert found[table] == values, (kind, table)
