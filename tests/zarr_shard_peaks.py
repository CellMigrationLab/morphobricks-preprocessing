"""Measure the peak memory of reads of a sharded OME-Zarr image in a fresh process (#691, #692).

``tests/test_zarr_shard_memory.py`` checks that the plan of a window, of a mask window and of
every channel of a plane bounds the traced peak of its read. As for windows
(``window_peaks``), the peaks are measured in a child process, after a first read (imports and
first-use state) and the interned-string table's forced rebuild::

    python tests/zarr_shard_peaks.py '{"path": ..., "axes": "CYX", "windows": [...]}'

It prints ``[what, peak, plan, sha256]`` for each read as JSON. With ``mask`` (the name of a
label image of the store) the windows are read from that mask.
"""

from __future__ import annotations

import functools
import hashlib
import json
import sys
from pathlib import Path

from window_peaks import _peak, force_intern_rebuild


def _image_reads(path, axes, windows):
    """Return ``[what, read, plan]`` of the windows and of every channel of the plane."""
    from morphobricks_preprocessing import prefill_mapping
    from morphobricks_preprocessing.plane_channels import read_xyc_plane, xyc_plane_memory
    from morphobricks_preprocessing.windows import read_window, window_plan

    mapping = prefill_mapping(axes)
    reads = []
    for bounds in windows:
        asked = {"bounds": tuple(bounds), "channels": [0]}
        plan = window_plan(path, mapping, **asked).memory_estimate
        reads.append(["window", functools.partial(read_window, path, mapping, **asked), plan])
    whole = functools.partial(read_xyc_plane, path, mapping, memory_limit=2**40)
    reads.append(["plane", whole, xyc_plane_memory(path, mapping, memory_limit=2**40)])
    return reads


def _mask_reads(path, name, windows):
    """Return ``["mask window", read, plan]`` of each window of a label image of the store."""
    from morphobricks_preprocessing.masks.window import mask_window_plan, read_mask_window
    from test_mask_windows import mask_of

    root = path.parent
    mask = mask_of(path / "labels" / name, root)
    reads = []
    for bounds in windows:
        asked = {"bounds": tuple(bounds)}
        plan = mask_window_plan(mask, None, root, **asked).memory_estimate
        reads.append(
            ["mask window", functools.partial(read_mask_window, mask, None, root, **asked), plan]
        )
    return reads


def measure(path, windows, axes=None, mask=None):
    """Return ``[what, peak, plan, sha256]`` of every read."""
    path = Path(path)
    reads = _mask_reads(path, mask, windows) if mask else _image_reads(path, axes, windows)
    for _, read, _ in reads:
        read()  # imports and first-use state
    force_intern_rebuild()
    results = []
    for what, read, plan in reads:
        found = []
        peak = _peak(lambda read=read, found=found: found.append(read()))
        results.append([what, peak, plan, hashlib.sha256(found[0].tobytes()).hexdigest()])
    return results


if __name__ == "__main__":
    print(json.dumps(measure(**json.loads(sys.argv[1]))))
