#!/usr/bin/env python3
"""Make the example experiment the package ships (``src/morphobricks_preprocessing/example_data``).

    python tools/build_example.py SOURCE

It was run once; it is kept to show how the images were made. SOURCE holds fields of the public
JUMP Cell Painting set (``cpg0016-jump``, ``source_4``; see ``example_data/README.md`` for the
source, the licence and the masks), already joined to one file per field, pixels unchanged:

- ``jump/<compound>/<date>/<well>/<plate>_<well>_f<field>.tif``: uint16, axes CYX, the channels
  DNA, ER, RNA, AGP, Mito;
- ``jump_masks/.../<plate>_<well>_f<field>_cells.tif`` and ``..._nuclei.tif``: the published labels.

The rule, fixed before any measurement: the plates, the two compounds and their two wells are all
that SOURCE holds of them. In each well, the image is the field (of nine) and the square of
``SIDE`` pixels that hold the most whole cells; of equals, the first field, then the topmost
and leftmost square. No intensity is looked at.

An image is stored as a TIFF compressed with lossless JPEG XL (a third smaller than deflate, and
the package already depends on ``imagecodecs``); ``morphobricks_preprocessing.example`` writes it
back as an ordinary uncompressed TIFF. The masks are ordinary TIFFs (deflate), copied as they are.
"""

from __future__ import annotations

import argparse
import csv
import shutil
from pathlib import Path

import numpy as np
import tifffile
from scipy.ndimage import find_objects

TARGET = Path(__file__).resolve().parents[1] / "src/morphobricks_preprocessing/example_data"
CONDITIONS = ("DMSO", "FK-866")
SOURCE_CHANNELS = ("DNA", "ER", "RNA", "AGP", "Mito")
CHANNELS = ("DNA", "AGP", "Mito")
SIDE = 392
PIXEL_SIZE_UM = 0.5979760809567617
"""``Metadata_ImageResolutionX/Y`` of the three plates' ``load_data.csv``, in micrometres."""


def best_square(cells: np.ndarray, side: int) -> tuple[int, int, int]:
    """Return ``(count, y, x)`` of the square with the most cells that do not touch its edge."""
    rows, columns = (length - side + 1 for length in cells.shape)
    change = np.zeros((rows + 1, columns + 1), dtype=np.int64)
    for box in find_objects(cells.astype(np.int32)):
        if box is None:
            continue
        # The squares holding this cell with at least one pixel around it start in y0..y1, x0..x1.
        y0, x0 = (max(part.stop - side + 1, 0) for part in box)
        y1 = min(box[0].start - 1, rows - 1)
        x1 = min(box[1].start - 1, columns - 1)
        if y0 <= y1 and x0 <= x1:
            change[y0, x0] += 1
            change[y1 + 1, x0] -= 1
            change[y0, x1 + 1] -= 1
            change[y1 + 1, x1 + 1] += 1
    counts = change.cumsum(axis=0).cumsum(axis=1)[:rows, :columns]
    y, x = np.unravel_index(int(counts.argmax()), counts.shape)
    return int(counts[y, x]), int(y), int(x)


def write_field(source: Path, image: Path, square: tuple[int, int], name: Path) -> None:
    """Cut one field and its two masks and write them under ``TARGET``."""
    y, x = square
    cut = (..., slice(y, y + SIDE), slice(x, x + SIDE))
    order = [SOURCE_CHANNELS.index(channel) for channel in CHANNELS]
    target = TARGET / "my_experiment" / name
    target.parent.mkdir(parents=True, exist_ok=True)
    tifffile.imwrite(
        target,
        tifffile.imread(image)[order][cut],
        ome=True,
        photometric="minisblack",
        compression="jpegxl",
        compressionargs={"lossless": True, "effort": 9},
        metadata={
            "axes": "CYX",
            "UUID": "00000000-0000-0000-0000-000000000000",  # tifffile's is random
            "PhysicalSizeX": PIXEL_SIZE_UM,
            "PhysicalSizeXUnit": "µm",
            "PhysicalSizeY": PIXEL_SIZE_UM,
            "PhysicalSizeYUnit": "µm",
            "Channel": {"Name": list(CHANNELS)},
        },
    )
    masks = source / "jump_masks" / image.relative_to(source / "jump").parent
    for mask_type, ending in (("Cells", "cells"), ("Nuclei", "nuclei")):
        labels = tifffile.imread(masks / f"{image.stem}_{ending}.tif")
        if labels.max() > np.iinfo(np.uint16).max:
            raise SystemExit(f"{image.stem}: a label does not fit in 16 bits")
        path = TARGET / "my_masks" / mask_type / name
        path.parent.mkdir(parents=True, exist_ok=True)
        tifffile.imwrite(
            path,
            labels[cut].astype(np.uint16),
            photometric="minisblack",
            compression="zlib",
            compressionargs={"level": 9},
            metadata={"axes": "YX"},
        )


def main() -> None:
    """Choose the twelve images by the rule, write them and list them in ``fields.csv``."""
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("source", type=Path)
    source = parser.parse_args().source
    for folder in ("my_experiment", "my_masks"):
        shutil.rmtree(TARGET / folder, ignore_errors=True)
    listed = []
    for condition in CONDITIONS:
        dates = sorted((source / "jump" / condition).iterdir())
        for number, date in enumerate(dates, start=1):
            for well in sorted(date.iterdir()):
                found = []
                for image in sorted(well.glob("*_f*.tif")):
                    labels = source / "jump_masks" / image.relative_to(source / "jump")
                    cells = tifffile.imread(labels.with_name(f"{image.stem}_cells.tif"))
                    found.append((best_square(cells, SIDE), image))
                (count, y, x), image = max(
                    found, key=lambda item: item[0][0]
                )  # the first of equals
                plate, _, field = image.stem.split("_")
                name = Path(condition, f"repeat_{number:02}", well.name, f"field_{field[1:]}.tif")
                write_field(source, image, (y, x), name)
                listed.append(
                    [
                        name.as_posix(),
                        condition,
                        plate,
                        date.name,
                        well.name,
                        field[1:],
                        y,
                        x,
                        count,
                    ]
                )
                print(*listed[-1])
    with (TARGET / "fields.csv").open("w", encoding="utf-8", newline="") as handle:
        writer = csv.writer(handle, lineterminator="\n")
        writer.writerow("image compound plate date well field top left whole_cells".split())
        writer.writerows(listed)


if __name__ == "__main__":
    main()
