"""An experiment of many 16-bit images, run without its mask step (roadmap A3).

:func:`build` writes ``images`` ``uint16`` images of ``channels`` channels (random pixels from 0
to 4000, so each channel histogram has 65,536 bins: about 1 MiB per channel and plane once its
representative values are computed), in two conditions of four biological repeats, with one
``instances`` mask per image, publishes its description and runs preprocessing into
``folder/output`` without the mask step. ``tools/benchmark_histogram_parts.py`` measures the
mask step on it; ``tests/test_histogram_parts.py`` bounds its memory.
"""

from __future__ import annotations

from pathlib import Path

import numpy as np
import tifffile

from morphobricks_preprocessing.axes import prefill_mapping
from morphobricks_preprocessing.description import (
    Channel,
    Condition,
    Description,
    Mask,
    Member,
    Repeat,
    Unit,
)
from morphobricks_preprocessing.testing_described import publish_and_run

CONDITIONS = ("ctrl", "drug")
REPEATS = ("rep1", "rep2", "rep3", "rep4")
SIDE = 64


def build(folder: Path, images: int, channels: int) -> Path:
    """Write the experiment and run preprocessing (once); return the output folder."""
    output = folder / "output"
    if (output / "run_manifest.json").is_file():
        return output
    per_member = images // (len(CONDITIONS) * len(REPEATS))
    rng = np.random.default_rng(0)
    for condition in CONDITIONS:
        for repeat in REPEATS:
            for index in range(per_member):
                name = f"img{index:04d}.tif"
                path = folder / "experiment" / condition / repeat / name
                path.parent.mkdir(parents=True, exist_ok=True)
                pixels = rng.integers(0, 4000, (channels, SIDE, SIDE), dtype=np.uint16)
                tifffile.imwrite(path, pixels, photometric="minisblack", metadata={"axes": "CYX"})
                labels = np.zeros((SIDE, SIDE), np.uint16)
                labels[2:9, 2:9], labels[-9:-2, -9:-2] = 1, 2
                mask = folder / "masks" / "Cells" / condition / repeat / name
                mask.parent.mkdir(parents=True, exist_ok=True)
                tifffile.imwrite(mask, labels, photometric="minisblack", metadata={"axes": "YX"})
    ids = tuple(f"ch{index + 1}" for index in range(channels))
    unit = {"single": Unit("single", ids)}
    description = Description(
        conditions={c: Condition(c) for c in CONDITIONS},
        channels={channel: Channel() for channel in ids},
        repeats={
            r: Repeat(True, "2026-01-01", {c: Member(r, per_member, unit) for c in CONDITIONS})
            for r in REPEATS
        },
        used_ids={
            "conditions": CONDITIONS,
            "channels": ids,
            "repeats": REPEATS,
            "technical_repeats": ("single",),
        },
        masks={"Cells": Mask("Cells", "instances")},
    )
    publish_and_run(
        folder,
        folder / "experiment",
        folder / "masks",
        prefill_mapping("CYX"),
        description,
        mask_step=False,
    )
    return output
