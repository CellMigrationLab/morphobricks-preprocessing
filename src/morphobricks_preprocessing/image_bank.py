"""Write the image bank of a run: a second, compressed copy of its images with their outlines.

Optional and off by default (``image_bank`` in the settings; owner, 1 January 2027). One
OME-Zarr image (OME-NGFF 0.5) per image of the run, in the folders of the experiment: the whole
field with its raw pixels, every channel, slice and time point, and each mask as a label image as it
is stored. The table of objects says where each object is. Other programs read the bank with
:class:`.image_bank_read.ImageBank`, without opening the originals.

:func:`write_bank` is the last step of a run, under the run's lock, once its results are
published: a bank that cannot be written never costs the results. Each image is written under a
working name and renamed when it is whole, and ``image_bank.json`` comes last, so an interrupted
run leaves no bank that looks complete. The next run with the option keeps the images that are
there and unchanged.
"""

from __future__ import annotations

import json
import logging
import shutil
from collections.abc import Callable, Mapping
from dataclasses import replace
from pathlib import Path

import numpy as np
import pyarrow as pa

from ._io import free_space
from .copy_axes import OME_UNITS, CopyLayout
from .image_bank_read import bank_plane
from .image_bank_record import (
    BANK_FOLDER,
    BANK_RECORD,
    IDENTITY,
    OBJECT_SCHEMA,
    OBJECTS_FILENAME,
    bank_items,
    bank_text,
    expected_bytes,
    read_bank_record,
    write_bank_record,
    write_objects,
)
from .masks import check_labels
from .masks.read import open_mask
from .object_places import object_places
from .ome_zarr_copy import finish_bank_image, start_bank_image, start_bank_labels, write_planes
from .plane_issues import format_bytes
from .recorded_sizes import RecordedSize
from .run.phases import BANK
from .run.preflight import Preflight
from .run.result import RunResult
from .run_inputs import RunInputs
from .run_inputs_error import RunInputsError
from .validation import ValidationIssue, error, told
from .zarr_input import ZarrUnavailableError, _zarr_major

logger = logging.getLogger(__name__)
_PARTIAL = ".partial"
Progress = Callable[[str, int, int, str], None]


def planned_bank(pre: Preflight, image_type: str | None, output: Path) -> tuple[int, int | None]:
    """Return about how large the bank will be and the free space, in bytes (headers only)."""
    bound, files = pre.header_fingerprints, pre.metadata.files
    root = pre.discovery.root
    images = [
        (f.shape, np.dtype(f.dtype), _bytes(bound.get(f.relative_path), root / f.relative_path),
         image_type == "rgb")
        for f in files
    ]  # fmt: skip
    masks = [] if pre.masks is None else pre.masks.files
    counted = [
        (m.shape, np.dtype(m.dtype), _bytes(m.bound, m.location(pre.masks.folder, root)), False)
        for m in masks
        if m.dtype is not None
    ]
    return expected_bytes(images, counted), free_space(output)


def bank_refusal(need: int, free: int | None, output: Path) -> ValidationIssue | None:
    """Return why the bank cannot be written, before anything is read; None when it can."""
    try:
        if _zarr_major() < 3:
            raise ZarrUnavailableError("The image bank needs version 3 of the zarr package.")
    except ZarrUnavailableError as exc:
        action = (
            "Install zarr 3 (Python 3.11 or later): pip install --upgrade "
            '"morphobricks-preprocessing[zarr]". Or run without the image bank.'
        )
        return error("image_bank_needs_zarr", str(exc), (), action)
    room = None if free is None else free + _bytes(None, output / BANK_FOLDER)
    if room is None or room >= need:
        return None
    return error(
        "image_bank_no_room",
        f"The image bank needs about {format_bytes(need)}, and {format_bytes(free)} are free on "
        "the disk of the output folder. Nothing was written.",
        [str(output)],
        "Free some space, choose an output folder on a larger disk, or run without the image bank.",
    )


def with_bank(result: RunResult, memory_limit: int, checking: Progress | None) -> RunResult:
    """Return a run's result once its bank is written; a warning says why when it is not."""
    if not result.written:
        return result
    try:
        folder = write_bank(result.output_folder, memory_limit, checking)
    except (OSError, ValueError, RunInputsError) as exc:
        logger.debug("The image bank was not written", exc_info=True)
        found = told("image_bank_not_written", [BANK_FOLDER], reason=str(exc))
        return replace(result, issues=(*result.issues, found))
    return replace(result, image_bank=folder)


def write_bank(output: Path, memory_limit: int, checking: Progress | None = None) -> Path:
    """Write the bank of the run in ``output``, whose lock the caller holds; return its folder."""
    inputs = RunInputs.open(output, verify_content=False)  # the run has just checked it
    kinds = {m.source_type: m.representation for m in inputs.mask_semantics().values()}
    items, bank = bank_items(inputs.manifest, kinds), output / BANK_FOLDER
    earlier = read_bank_record(output)
    if earlier is not None and earlier["images"] == items:
        if all(_written(bank / item["image"]) == item for item in items):
            return bank
    (output / BANK_RECORD).unlink(missing_ok=True)
    kept = {item["image"] for item in items}
    for item in () if earlier is None else earlier["images"]:
        if item["image"] not in kept:
            _clear(bank / item["image"])
    tables = []
    for done, item in enumerate(items):
        if checking is not None:
            checking(BANK, done, len(items), item["source_relative_path"])
        if _written(bank / item["image"]) != item:
            _write_image(inputs, item, bank, memory_limit)
        tables += _objects(item, bank, memory_limit)
    write_objects(bank / OBJECTS_FILENAME, tables)
    write_bank_record(output, inputs.manifest_sha256, items)
    if checking is not None:
        checking(BANK, len(items), len(items), "")
    return bank


def _bytes(fingerprint: object, path: Path) -> int:
    """Return the size of a file or folder, from its fingerprint when it was taken."""
    if fingerprint is not None:
        return fingerprint.size
    if path.is_dir():
        return sum(file.stat().st_size for file in path.rglob("*") if file.is_file())
    return path.stat().st_size if path.exists() else 0


def _written(path: Path) -> dict | None:
    """Return what a whole image of a bank was written from, or None without one."""
    try:
        found = json.loads((path / "zarr.json").read_text(encoding="utf-8"))
        return found["attributes"]["morphobricks"]["image_bank"]
    except (FileNotFoundError, KeyError, TypeError, ValueError):
        return None


def _clear(path: Path) -> None:
    """Remove an image of a bank; a folder the bank did not write is refused."""
    if path.exists():
        if path.suffix != _PARTIAL and _written(path) is None:
            raise ValueError(f"{path} is not an image of the image bank; move it elsewhere.")
        shutil.rmtree(path)


def _layout(axes: str, shape: tuple[int, ...], sizes: Mapping, names: tuple = ()) -> CopyLayout:
    """Return the layout of a store with the run's pixel sizes; Y and X come last."""
    order = [*(axis for axis in axes if axis not in "YX"), *"YX"]
    lengths = tuple(shape[axes.index(axis)] for axis in order)
    known = (sizes.get(axis, RecordedSize(axis)) for axis in order if axis != "C")
    known = (size if size.unit in OME_UNITS else RecordedSize(size.role) for size in known)
    return CopyLayout("".join(order), lengths, tuple(known), channel_names=names)


def _write_image(inputs: RunInputs, item: dict, bank: Path, memory_limit: int) -> None:
    """Write one image and its masks under a working name, then give it its own."""
    target = bank / item["image"]
    partial = target.with_name(target.name + _PARTIAL)
    _clear(partial)
    entry = inputs._checked(item["source_relative_path"])
    sizes, dtype = entry.sizes_by_role(), np.dtype(inputs.manifest.dtype)
    used = [(role, n) for role, n in zip(entry.roles, entry.shape, strict=True) if role]
    axes, shape = zip(*used, strict=True)
    layout = _layout("".join(axes), shape, sizes, tuple(item["channels"]))
    source = inputs.experiment_root / entry.relative_path
    array = start_bank_image(partial, layout, dtype)
    write_planes(array, source, layout, entry.mapping, dtype, memory_limit)
    for name in item["masks"]:
        _write_mask(inputs, item, name, partial, memory_limit, sizes)
    inputs._checked(entry.relative_path)  # unchanged while it was copied
    finish_bank_image(partial, layout, dtype, sorted(item["masks"]), {"image_bank": item})
    _clear(target)
    partial.rename(target)


def _write_mask(
    inputs: RunInputs, item: dict, name: str, target: Path, memory_limit: int, sizes: Mapping
) -> None:
    """Write one mask as it is stored; true/false as 0 and 1, which a label image needs."""
    image = item["source_relative_path"]
    mask, folder = inputs._recorded_mask(image, name, None, None, unchecked=True)
    layout = _layout(mask.axes, mask.shape, sizes)
    dtype = np.dtype(mask.dtype).newbyteorder("=")
    stored = np.dtype(np.uint8) if dtype.kind == "b" else dtype
    array = start_bank_labels(target, name, layout, stored)
    with open_mask(mask, folder, inputs.experiment_root) as opened:
        for position in np.ndindex(*layout.shape[:-2]):
            where = {"Z": 0, "T": 0} | dict(zip(layout.axes, position, strict=False))
            pixels = opened.read(where, memory_limit)
            check_labels(pixels, f"the mask {mask.path}")
            with array.plane(position) as plane:
                plane.write(0, 0, pixels.astype(array.dtype, copy=False))
    array.close()
    inputs._recorded_mask(image, name, None, None, unchecked=True)  # still unchanged


def _objects(item: dict, bank: Path, memory_limit: int) -> list[pa.Table]:
    """Return the objects of one image, read from its labels in the bank."""
    tables = []
    for name, mask in item["masks"].items():
        planes = [range(mask["shape"][mask["axes"].index(a)]) if a in mask["axes"] else (0,)
                  for a in "TZ"]  # fmt: skip
        for t in planes[0]:
            for z in planes[1]:
                found = object_places(bank_plane(bank, item, name, t, z, memory_limit))
                count = found.label.size
                same = {key: item[key] for key in IDENTITY} | {"mask_type": name, "t": t, "z": z}
                columns = {key: [value] * count for key, value in same.items()} | found._asdict()
                tables.append(pa.table(columns, schema=OBJECT_SCHEMA))
    return tables


__all__ = ["bank_refusal", "bank_text", "planned_bank", "with_bank", "write_bank"]
