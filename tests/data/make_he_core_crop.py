"""Write ``he_core_1B_D9_crop.npz``: a crop of a real H&E TMA core for the tissue mask tests.

The crop is rows 500 to 819 and columns 80 to 399 (320 x 320, ``uint8`` ``(Y, X, 3)`` R, G, B)
of ``validation2/1B_D9_WB.tif`` from Zenodo record 4550300, "Multimodal Biomedical Dataset for
Evaluating Registration Methods (Full-size TMA Cores)", by Kevin Eliceiri, Bin Li and Adib
Keikhosravi (2021), doi 10.5281/zenodo.4550300, licensed CC-BY-4.0
(https://creativecommons.org/licenses/by/4.0/). The crop is unchanged otherwise: its pixels are
the file's. It spans the core's edge: grey glass on the left, stroma with nuclei and a lumen on the
right. The scanner's glass is near (127, 135, 145), not white, and the file's photometric tag says
MINISBLACK although its three samples are R, G, B (the run reads it with the RGB header override):
the images on which a rule with a fixed white kept 0 % (issue of 3 December 2026).

Run once, from the repository root, with the record's ``validation2.zip`` downloaded:

    python tests/data/make_he_core_crop.py path/to/validation2.zip

The digests below are checked before anything is written.
"""

from __future__ import annotations

import hashlib
import io
import sys
import zipfile
from pathlib import Path

import numpy as np
import tifffile

ZIP_SHA256 = "f7eb874bc22c4df339f903f021992d4dcdc8f6c095c3a5bc90a97f23957945f8"
MEMBER = "validation2/1B_D9_WB.tif"
MEMBER_SHA256 = "8c74caddfd9e7f2f29950637f4cd1118d1f4781e8acba29233f3db1e6ddcc099"
ROWS, COLUMNS = slice(500, 820), slice(80, 400)
TARGET = Path(__file__).with_name("he_core_1B_D9_crop.npz")


def main(zip_path: str) -> None:
    """Check the downloaded zip and its member, then write the crop next to this script."""
    data = Path(zip_path).read_bytes()
    if hashlib.sha256(data).hexdigest() != ZIP_SHA256:
        raise SystemExit(f"{zip_path} is not the record's validation2.zip (SHA-256 differs)")
    member = zipfile.ZipFile(io.BytesIO(data)).read(MEMBER)
    if hashlib.sha256(member).hexdigest() != MEMBER_SHA256:
        raise SystemExit(f"{MEMBER} differs from the one this crop was taken from")
    with tifffile.TiffFile(io.BytesIO(member)) as tif:
        rgb = tif.series[0].asarray()
    crop = np.ascontiguousarray(rgb[ROWS, COLUMNS])
    assert crop.shape == (320, 320, 3) and crop.dtype == np.uint8
    np.savez_compressed(TARGET, rgb=crop)
    print(f"wrote {TARGET} ({TARGET.stat().st_size} bytes)")


if __name__ == "__main__":
    main(sys.argv[1])
