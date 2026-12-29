"""Which measure and which limit tell a blurred image from one with few cells or a weak stain.

    python experiments/sharpness_study/study.py

Takes the 12 example images of the package, cuts each in 4 (8 pieces per condition and biological
repeat, 3 channels) and changes one piece at a time: blurred, dimmer, brighter, noisier, with fewer
cells. Prints how often the changed piece is named. The changed pieces are made by this script:
the blur is a Gaussian with the camera's noise added again, a removed cell is filled with drawn
background. Four kinds of group are tried, as an image is compared with others that may be weak or
noisy themselves. Uses the package's own measures and rule; takes under a minute.
"""

from __future__ import annotations

import os
from collections import defaultdict
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import numpy as np
import tifffile
from morphobricks_normalization.histogram import compute_plane_histogram
from scipy.ndimage import binary_dilation, convolve, gaussian_filter

import morphobricks_preprocessing
from morphobricks_preprocessing.image_qc import ImageQc, PlaneQc
from morphobricks_preprocessing.report_limits import ReportLimits
from morphobricks_preprocessing.report_page_sharpness import shares_of_middle, sharpness

DATA = Path(morphobricks_preprocessing.__file__).parent / "example_data"
CHANNELS = ("DNA", "AGP", "Mito")
SIDE = 196
LEAST = 5
"""``min_images``, as by default."""
LIMITS = (0.7, 0.6, 0.55, 0.5, 0.45, 0.4)
CHOSEN = ReportLimits().sharpness_limit
GROUPS = {
    "ordinary": (1.0, 1.0),
    "all with a weak stain (x0.1)": (0.1, 1.0),
    "all with a very weak stain (x0.03)": (0.03, 1.0),
    "all noisy (x8)": (1.0, 8.0),
}
"""What is done to every piece of a group: the signal and the noise are multiplied by these."""
BLURS = {f"blur {s:g} px": s for s in (0.5, 1, 2, 3, 6)}
LEVELS = {
    **{f"signal x{f:g}": (f, 1.0) for f in (0.5, 0.25, 0.1, 2, 4)},
    **{f"noise x{k:g}": (1.0, k) for k in (2, 4)},
}
CELLS = {f"{f:.0%} of the cells": f for f in (0.5, 0.25, 0.1, 0)}
KINDS = ("unchanged", *BLURS, *LEVELS, *CELLS)
MEASURES = {
    "laplacian_variance < 0.5": (lambda q: q.laplacian_variance, 0.5),
    "tenengrad < 0.5": (lambda q: q.tenengrad, 0.5),
    **{f"new < {limit}": (sharpness, limit) for limit in LIMITS},
}


def noise_of(pixels: np.ndarray) -> float:
    """Return the standard deviation of the noise (Immerkaer's mask, which sees no slope)."""
    seen = convolve(pixels, np.array([[1, -2, 1], [-2, 4, -2], [1, -2, 1]], float))[1:-1, 1:-1]
    return 1.4826 * float(np.median(np.abs(seen - np.median(seen)))) / 6


def measure(pixels: np.ndarray) -> ImageQc:
    """Return the measures preprocessing records for a plane."""
    plane = np.clip(np.rint(pixels), 0, 65535).astype(np.uint16)
    qc = PlaneQc(plane.shape, plane.dtype)
    qc.add(0, 0, plane)
    return qc.finish(compute_plane_histogram(plane))


def without_cells(
    pixels: np.ndarray, cells: np.ndarray, kept: float, rng: np.random.Generator
) -> np.ndarray:
    """Return the piece with only the share ``kept`` of its cells, the others drawn over."""
    ids = np.setdiff1d(cells, [0])
    stay = np.isin(cells, rng.permutation(ids)[: round(len(ids) * kept)])
    gone = binary_dilation((cells > 0) & ~stay, iterations=3) & ~stay
    drawn = np.percentile(pixels, 1) + rng.normal(0, noise_of(pixels), pixels.shape)
    return np.where(gone, drawn, pixels)


def pieces(job: tuple[str, str, int, np.ndarray, np.ndarray]) -> tuple:
    """Return the measures of one piece, by kind of group and by what was done to it."""
    group, name, seed, pixels, cells = job
    pixels, found = pixels.astype(float), {}
    noise, dark = noise_of(pixels), np.percentile(pixels, 1)
    for number, (kind, (signal, grain)) in enumerate(GROUPS.items()):
        rng = np.random.default_rng([seed, number])

        def made(image, f=1.0, k=1.0, own=1.0, s=signal, g=grain, r=rng):
            """Signal times ``f``, noise times ``k``; ``own``: the share of noise ``image`` has."""
            lack = max(0.0, (g * k) ** 2 - (s * f * own) ** 2)
            return dark + s * f * (image - dark) + r.normal(0, noise * lack**0.5, image.shape)

        changed = {"unchanged": made(pixels)}
        for label, sigma in BLURS.items():
            changed[label] = made(gaussian_filter(pixels, sigma), own=0.0)
        for label, (f, k) in LEVELS.items():
            changed[label] = made(pixels, f, k)
        for label, kept in CELLS.items():
            changed[label] = made(without_cells(pixels, cells, kept, rng))
        found[kind] = {label: measure(image) for label, image in changed.items()}
    return group, name, found


def jobs() -> list[tuple]:
    """Return every piece of the example images: group, name, seed, pixels, cell numbers."""
    found = []
    for path in sorted((DATA / "my_experiment").rglob("*.tif")):
        name = path.relative_to(DATA / "my_experiment")
        planes, cells = tifffile.imread(path), tifffile.imread(DATA / "my_masks/Cells" / name)
        for channel, plane in zip(CHANNELS, planes, strict=True):
            for y in (0, SIDE):
                for x in (0, SIDE):
                    cut = np.s_[y : y + SIDE, x : x + SIDE]
                    group = f"{name.parts[0]}/{name.parts[1]}/{channel}"
                    piece = f"{name.as_posix()}#{y}-{x}"
                    found.append((group, piece, len(found), plane[cut], cells[cut]))
    return found


def named(results: list[tuple], kind: str, value, limit: float) -> dict[str, tuple[set, set]]:
    """Return, by what was done, the ``(piece, channel)`` named, and those not compared."""
    groups = defaultdict(dict)
    for group, name, found in results:
        groups[group][name] = {label: value(qc) for label, qc in found[kind].items()}
    told = {label: (set(), set()) for label in KINDS}
    for group, members in groups.items():
        plain = {name: values["unchanged"] for name, values in members.items()}
        for name, values in members.items():
            for label, new in values.items():
                given = {n: v for n, v in {**plain, name: new}.items() if v is not None}
                share = shares_of_middle(given, LEAST).get(name)
                if share is None or share < limit:
                    told[label][share is None].add((name, group.rsplit("/", 1)[1]))
    return told


def main() -> None:
    """Print the tables."""
    with ProcessPoolExecutor(min(4, os.cpu_count() or 1)) as pool:
        results = list(pool.map(pieces, jobs(), chunksize=6))
    every = len(results)
    images = len({name for _, name, _ in results})
    print(f"{every} pieces x channels ({images} pieces). Named; (n): not compared.\n")
    for kind in GROUPS:
        told = {m: named(results, kind, *rule) for m, rule in MEASURES.items()}
        print(f"\nGroup: {kind}\n| one piece is | " + " | ".join(MEASURES) + " |")
        print("|---" * (len(MEASURES) + 1) + "|")
        for label in KINDS:
            row = [told[m][label] for m in MEASURES]
            cells = [f"{len(n)}" + (f" ({len(u)})" if u else "") for n, u in row]
            print(f"| {label} | " + " | ".join(cells) + " |")
    print(f"\nPieces named in at least one channel, of {images}; new measure\n| limit | " +
          " | ".join(KINDS) + " |\n" + "|---" * (len(KINDS) + 1) + "|")  # fmt: skip
    for limit in LIMITS:
        told = named(results, "ordinary", sharpness, limit)
        row = [str(len({name for name, _ in told[label][0]})) for label in KINDS]
        print(f"| {limit} | " + " | ".join(row) + " |")
    told = named(results, "ordinary", sharpness, CHOSEN)
    print(f"\nBy channel at {CHOSEN}, ordinary group, of {images}")
    for channel in CHANNELS:
        print(channel, {k: sum(c == channel for _, c in told[k][0]) for k in KINDS})


if __name__ == "__main__":
    main()
