"""Write the pixels of an open image, and its masks, as the files preprocessing reads.

An image viewer gives pixels without their axes, channel names or pixel size. The image is written
here with all three in its header (:class:`.copy_axes.CopyLayout`, the header of every copy
preprocessing makes), so nothing has to be stated again and it is not taken for a colour image.
"""

from __future__ import annotations

import hashlib
from collections.abc import Mapping
from pathlib import Path
from uuid import uuid5

import numpy as np
import tifffile

from .copy_axes import CopyLayout
from .ome_tiff_copy import UUID_NAMESPACE, needs_bigtiff
from .recorded_sizes import RecordedSize


def write_open_image(
    path: Path, planes: Mapping[str, np.ndarray], pixel_size: float | None
) -> None:
    """Write 2-D planes of one shape and pixel type as one OME-TIFF, pixel for pixel.

    Parameters
    ----------
    path
        The file to write; its folder is made.
    planes
        ``{channel name: plane}`` in stored order; the names are written in the header.
    pixel_size
        The side of a pixel in micrometres, or None when it is not known.
    """
    first = next(iter(planes.values()))
    sizes = (
        ()
        if pixel_size is None
        else tuple(RecordedSize(role, pixel_size, "micrometer", "header") for role in "XY")
    )
    layout = CopyLayout("CYX", (len(planes), *first.shape), sizes, channel_names=tuple(planes))
    digest = hashlib.sha256(repr(layout.ome_metadata()).encode())
    for plane in planes.values():
        digest.update(np.ascontiguousarray(plane).data)
    # A fixed UUID, from what is written, so the same image is the same bytes.
    metadata = {
        **layout.ome_metadata(),
        "UUID": f"urn:uuid:{uuid5(UUID_NAMESPACE, digest.hexdigest())}",
    }
    path.parent.mkdir(parents=True, exist_ok=True)
    tifffile.imwrite(
        path,
        (np.ascontiguousarray(plane) for plane in planes.values()),
        shape=layout.shape,
        dtype=first.dtype,
        ome=True,
        photometric="minisblack",
        bigtiff=needs_bigtiff(layout, first.dtype),
        metadata=metadata,
    )


def write_open_mask(path: Path, labels: np.ndarray) -> None:
    """Write one 2-D mask as a TIFF that names its axes; its folder is made.

    True and false are stored as 1 and 0, and 64-bit labels as 32-bit ones, the largest a
    label may be (:data:`.masks.LARGEST_LABEL`, checked by the caller).
    """
    if labels.dtype.kind == "b":
        labels = labels.astype(np.uint8)
    elif labels.dtype.itemsize == 8:
        labels = labels.astype(np.int32)
    path.parent.mkdir(parents=True, exist_ok=True)
    tifffile.imwrite(
        path, labels, photometric="minisblack", compression="zlib", metadata={"axes": "YX"}
    )


__all__ = ["write_open_image", "write_open_mask"]
