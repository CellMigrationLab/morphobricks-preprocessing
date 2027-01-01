"""The outlines in an image bank (contract §17).

An image bank is the folder of OME-Zarr images that ``convert --store ome-zarr`` writes before the
run (:mod:`.ome_zarr_copy`); the run reads it. A run given a masks folder first copies its masks
into the bank, each as a label image of its image, with the values they have
(:func:`copy_outlines`); from then on the bank alone is read. Each copy records the file it was
made from (:mod:`.masks.copied`), so a mask that changed is copied again. A copy is written under
a working name and listed last: one that was interrupted is never taken for a mask.

Labels are written only below a conversion record of this brick, never in the user's own images.
A mask that cannot be copied stays in use from its file, and a warning says why.
"""

from __future__ import annotations

import json
import logging
import math
import os
import shutil
from collections.abc import Callable, Iterable, Iterator, Mapping
from contextlib import contextmanager
from pathlib import Path

import numpy as np

from ._io import free_space, write_text_atomic
from .conversion_record import RECORD_FILENAME
from .copy_axes import OME_UNITS, CopyLayout
from .manifest_versions import CONTENT_KEY
from .mask_scan_windows import WHOLE_PLANE, plan_file, windowed_masks
from .masks import FOLDER, MaskFile, MaskInventory
from .masks.copied import copied_from
from .masks.read import open_mask
from .metadata import TiffMetadata
from .ome_zarr_copy import NGFF_VERSION, _lay_out, _node, can_write, ngff_order
from .plane_errors import PlaneReadError
from .plane_issues import format_bytes
from .recorded_sizes import header_sizes
from .run.lock import OutputLockedError, folder_lock
from .run.phases import BANK
from .source_content import current_content
from .validation import ValidationIssue, told

logger = logging.getLogger(__name__)
Progress = Callable[[str, int, int, str], None]


def is_bank(root: Path) -> bool:
    """Return whether a folder of images was written by this brick's conversion."""
    return (root / RECORD_FILENAME).is_file()


def space_text(files: Iterable[TiffMetadata], folder: Path) -> str:
    """Say how much room an image bank takes at most: its pixels before they are compressed."""
    need = sum(math.prod(f.shape) * np.dtype(f.dtype).itemsize for f in files if f.readable)
    free = free_space(folder)
    room = "" if free is None else f" ({format_bytes(free)} free there)"
    return f"It takes at most {format_bytes(need)}{room}."


def copy_outlines(
    masks: MaskInventory,
    images: Mapping[str, TiffMetadata],
    root: Path,
    memory_limit: int,
    checking: Progress | None = None,
) -> list[ValidationIssue] | None:
    """Copy the masks of the masks folder into the image bank ``root``; return the warnings.

    None when there is nothing to copy: no bank, or every mask is in it as its file is now.
    """
    wanted = [m for m in masks.files if m.source == FOLDER and images[m.image].is_ome_zarr]
    if not wanted or not is_bank(root) or not can_write():
        return None
    kept, replaced = {}, []
    try:
        with folder_lock(root):
            for done, mask in enumerate(wanted):
                if checking is not None:
                    checking(BANK, done, len(wanted), mask.path)
                try:
                    earlier = _copy(mask, masks.folder, root, images[mask.image], memory_limit)
                except (OSError, ValueError, PlaneReadError, MemoryError) as exc:
                    logger.debug("%s was not copied", mask.path, exc_info=True)
                    kept[mask.path] = str(exc) or "not enough free memory"
                else:
                    replaced += [mask.path] if earlier else []
    except OutputLockedError as exc:
        kept = {mask.path: str(exc) for mask in wanted}
    if checking is not None:
        checking(BANK, len(wanted), len(wanted), "")
    found = []
    if kept:
        reason = next(iter(kept.values()))
        found.append(told("bank_outlines_not_copied", kept, n=len(kept), reason=reason))
    if replaced:
        found.append(told("bank_outlines_replaced", replaced, n=len(replaced)))
    return found


def _copy(mask: MaskFile, folder: Path, root: Path, image: TiffMetadata, limit: int) -> bool:
    """Write one mask as a label image of its image; return whether it replaced another copy."""
    store = root / mask.image
    labels = store / "labels"
    if "ome" not in _attributes(store):
        raise ValueError("The image has an older form of OME-Zarr, which takes no new outlines.")
    target, partial = labels / mask.mask_type, labels / f".{mask.mask_type}.partial"
    earlier = target.exists()
    if earlier and copied_from(target) is None:
        raise ValueError("The image has outlines of this name that are not a copy.")
    if not labels.is_dir():
        kept = store.stat()
        labels.mkdir()
        # Adding outlines does not change the image, but its folder takes a new time, which its
        # fingerprint counts: the conversion record and every earlier run would call it changed.
        os.utime(store, ns=(kept.st_atime_ns, kept.st_mtime_ns))
    shutil.rmtree(partial, ignore_errors=True)
    try:
        _write(mask, folder, root, image, partial, limit)
        listed = _attributes(labels).get("ome", {}).get("labels", [])
        others = [name for name in listed if name != mask.mask_type]
        if earlier:
            _list(labels, others)
            shutil.rmtree(target)
        partial.rename(target)
    finally:
        shutil.rmtree(partial, ignore_errors=True)
    _list(labels, [*others, mask.mask_type])
    return earlier


def _write(
    mask: MaskFile, folder: Path, root: Path, image: TiffMetadata, target: Path, limit: int
) -> None:
    """Write a mask with the values of its file, and the record of that file."""
    axes, shape = ngff_order(mask.axes, mask.shape)
    sizes = {s.role: s for s in header_sizes(image.physical_sizes) if s.unit in OME_UNITS}
    layout = CopyLayout(axes, shape, tuple(s for role, s in sizes.items() if role in axes))
    array = _lay_out(target, layout, np.dtype(mask.dtype), None)
    with _opened(mask, folder, root, limit) as bands:
        for position in np.ndindex(*shape[:-2]):
            at = {"Z": 0, "T": 0, **dict(zip(axes, position, strict=False))}
            with array.plane(position) as plane:
                y = 0
                for pixels in bands(at):
                    plane.write(y, 0, pixels.astype(array.dtype, copy=False))
                    y += len(pixels)
    array.close()
    made = {**mask.bound.to_data(), CONTENT_KEY: current_content(folder / mask.path)}
    attributes = _attributes(target)
    attributes["ome"]["image-label"] = {}
    _node(target, "group", attributes={**attributes, "morphobricks": {"mask": made}})
    if type(mask.bound).of(folder / mask.path) != mask.bound:
        raise ValueError("The file changed while it was copied.")


@contextmanager
def _opened(mask: MaskFile, folder: Path, root: Path, limit: int) -> Iterator[Callable]:
    """Give the reader of a plane of a mask: its bands from the top, one when it fits ``limit``."""
    plan, name = plan_file(mask, folder, root, limit), mask.mask_type
    if plan.route == WHOLE_PLANE:
        with open_mask(mask, folder, root) as whole:
            yield lambda at: [whole.read(at, limit)]
    else:
        with windowed_masks(mask.image, {name: mask}, folder, root, plan) as parts:
            yield lambda at: (band[name] for band in parts.bands(at["Z"], at["T"]))


def _attributes(group: Path) -> dict:
    """Return the attributes of a Zarr 3 group, {} without one."""
    try:
        return json.loads((group / "zarr.json").read_text(encoding="utf-8")).get("attributes", {})
    except FileNotFoundError:
        return {}


def _list(labels: Path, names: list[str]) -> None:
    """Write which label images an image has, in one step."""
    ome = {"version": NGFF_VERSION, "labels": sorted(names)}
    node = {"zarr_format": 3, "node_type": "group", "attributes": {"ome": ome}}
    write_text_atomic(labels / "zarr.json", json.dumps(node, indent=1, sort_keys=True) + "\n")


__all__ = ["copy_outlines", "is_bank", "space_text"]
