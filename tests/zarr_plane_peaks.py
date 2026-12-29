"""Measure the peak memory of an OME-Zarr ``read_plane`` in a fresh Python process (#569).

``tests/test_zarr_plane_memory.py`` checks that the plan :func:`.planes.read_plane` admits an
OME-Zarr plane under (whole, or a reduced preview read in blocks) bounds the traced peak of
the read. As for windows (``window_peaks``), the peak is measured in a child process after a
first read (imports and first-use state) and the interned-string table's forced rebuild::

    python tests/zarr_plane_peaks.py '{"path": ..., "axes": "CZYX", "limit": ..., ...}'

It prints ``{"peak", "plan", "step", "sha256", "test_run"}`` as JSON: the traced peak above the
memory held at the start, the plan (the whole plane's ``memory_estimate``, or a preview's
block estimate plus the reduced preview it fills) and the SHA-256 of the pixels returned.
"""

from __future__ import annotations

import hashlib
import json
import math
import sys

from window_peaks import _peak, force_intern_rebuild, in_test_run


def measure(path, axes, limit, preview=False, coordinates=None):
    """Return the peak, the plan, the preview step and the digest of one ``read_plane``."""
    from morphobricks_preprocessing import planes, prefill_mapping
    from morphobricks_preprocessing.plane_binning import Binning

    mapping, coordinates = prefill_mapping(axes), coordinates or {}
    planes.read_plane(path, mapping, memory_limit=2**40, **coordinates)  # first-use state
    image = planes._open_zarr(path)
    layout = planes._zarr_layout(image, mapping, path, Binning(histogram=False), limit)
    plan = layout.memory_estimate
    if layout.in_blocks or not layout.fits:
        step = planes._preview_step(layout)
        blocks = planes._whole_or_preview(
            layout, path, True, planes._zarr_reblock(image, mapping, path)
        )
        reduced = math.prod(math.ceil(n / step) for n in layout.plane_shape)
        plan = blocks.block_memory_estimate + reduced * layout.dtype.itemsize
    force_intern_rebuild()
    found = []
    peak = _peak(
        lambda: found.append(
            planes.read_plane(path, mapping, memory_limit=limit, preview=preview, **coordinates)
        )
    )
    pixels = found[0].pixels
    digest = hashlib.sha256(pixels.tobytes()).hexdigest()
    return {"peak": peak, "plan": plan, "step": found[0].step, "sha256": digest}


if __name__ == "__main__":
    answer = measure(**json.loads(sys.argv[1]))
    print(json.dumps({**answer, "test_run": in_test_run()}))
