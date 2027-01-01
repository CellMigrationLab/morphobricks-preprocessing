"""What an image bank holds: its names, its record and its table of objects.

The run folder names its bank in ``image_bank.json``, written last: without it there is no
complete bank. It lists, for every image, its identity, its place in the bank and what it was
written from: the fingerprint of the image and of each mask, as the run recorded them. The same
lines are in the image's own metadata, so an interrupted run goes on with the images it had
finished, and a bank made from other images or masks than the run's is never read as the run's.

``image_bank/objects.parquet`` has one row per object, mask type and plane.
"""

from __future__ import annotations

import json
import math
from collections.abc import Iterable, Mapping
from pathlib import Path

import pyarrow as pa
import pyarrow.parquet as pq

from ._io import write_text_atomic
from .discovery import FOV_KEY
from .fingerprint import Fingerprint
from .manifest import FileEntry
from .ome_zarr_copy import zarr_copy_name
from .plane_issues import format_bytes

BANK_RECORD = "image_bank.json"
BANK_FOLDER = "image_bank"
OBJECTS_FILENAME = "objects.parquet"
BANK_VERSION = "1"
COMPRESSED = 1.1
"""The most the lossless copy took of an already compressed microscopy image, rounded up."""
IDENTITY = (*FOV_KEY, "source_relative_path")
"""The columns that name an image, as in the run's other tables."""
OBJECT_SCHEMA = pa.schema(
    [
        *((name, pa.string()) for name in (*IDENTITY, "mask_type")),
        *((name, pa.int64()) for name in ("t", "z", "label_id")),
        *((name, pa.float64()) for name in ("center_y", "center_x")),
        *((name, pa.int64()) for name in ("y0", "y1", "x0", "x1")),
    ]
)


def bank_item(entry: FileEntry, masks: Iterable[Mapping], kinds: Mapping[str, str]) -> dict:
    """Return what the bank holds of one image: a line of the record.

    Parameters
    ----------
    entry
        The image in the run's manifest.
    masks
        Its masks there.
    kinds
        The representation of each mask type, as the description declares it.
    """
    source = Fingerprint.recorded(entry).to_data() | {"content_sha256": entry.content_sha256}
    return {
        **dict(zip(IDENTITY, (*entry.labels, entry.position_id, entry.relative_path), strict=True)),
        "image": zarr_copy_name(entry.relative_path),
        "source": source,
        "channels": list(entry.channel_ids),
        "masks": {
            mask["type"]: {
                "source": Fingerprint.recorded(mask).to_data(),
                "axes": mask["roles"],
                "shape": list(mask["shape"]),
                "representation": kinds.get(mask["type"]),
            }
            for mask in masks
        },
    }


def bank_items(manifest: object, kinds: Mapping[str, str]) -> list[dict]:
    """Return :func:`bank_item` of every image of a run's manifest, sorted by path."""
    masks: dict[str, list] = {}
    for mask in (manifest.masks or {}).get("files", ()):
        masks.setdefault(mask["image"], []).append(mask)
    entries = sorted(manifest.files, key=lambda entry: entry.relative_path)
    return [bank_item(entry, masks.get(entry.relative_path, ()), kinds) for entry in entries]


def read_bank_record(output: Path) -> dict | None:
    """Return the record of the run folder's bank, or None when it has no complete one."""
    try:
        found = json.loads((output / BANK_RECORD).read_text(encoding="utf-8"))
    except (FileNotFoundError, ValueError):
        return None
    return found if found.get("version") == BANK_VERSION else None


def write_bank_record(output: Path, manifest_sha256: str, items: list[dict]) -> None:
    """Write the record: the bank is complete."""
    record = {
        "version": BANK_VERSION,
        "manifest_sha256": manifest_sha256,
        "folder": BANK_FOLDER,
        "objects": OBJECTS_FILENAME,
        "images": items,
    }
    text = json.dumps(record, indent=1, sort_keys=True, ensure_ascii=False) + "\n"
    write_text_atomic(output / BANK_RECORD, text, sync=True)


def write_objects(path: Path, tables: Iterable[pa.Table]) -> None:
    """Write the table of objects."""
    pq.write_table(pa.concat_tables([OBJECT_SCHEMA.empty_table(), *tables]), path)


def expected_bytes(images: Iterable[tuple], masks: Iterable[tuple]) -> int:
    """Return about how large a bank will be, from the headers.

    Each image and mask is ``(shape, dtype, file size, colour)``. A fluorescence image takes
    about its own size again and never more than its uncompressed pixels. A colour image is often
    stored with loss (JPEG), so its uncompressed pixels are counted.
    """
    total = 0
    for shape, dtype, size, colour in (*images, *masks):
        pixels = math.prod(shape) * dtype.itemsize
        total += pixels if colour else min(pixels, math.ceil(COMPRESSED * size))
    return total


def bank_text(need: int, free: int | None) -> str:
    """Return the sentence said before a bank is written."""
    room = "" if free is None else f" ({format_bytes(free)} are free)"
    return (
        "The image bank is a second copy of your images at full size, with the outlines of the "
        f"objects, for other programs to read: about {format_bytes(need)} in the folder "
        f"{BANK_FOLDER} of the output folder{room}. Your images are not changed."
    )


__all__ = [
    "BANK_FOLDER",
    "BANK_RECORD",
    "IDENTITY",
    "OBJECTS_FILENAME",
    "OBJECT_SCHEMA",
    "bank_item",
    "bank_items",
    "bank_text",
    "expected_bytes",
    "read_bank_record",
    "write_bank_record",
    "write_objects",
]
