"""Read the image bank of a run: the raw pixels and the outlines of any window or object.

::

    bank = ImageBank.open("output")
    view = bank.read("ctrl/rep1/a.tif", ["DNA"], window=(0, 256, 0, 256))
    view = bank.read(("ctrl", "rep1", "rep1", "a"), ["DNA"], object=("cells", 12), margin=10)
    view.pixels, view.outlines["cells"], view.bounds

The pixels are those of :meth:`.run_inputs.RunInputs.read_window`, bit for bit; the originals are
not needed. Needs the ``zarr`` extra with zarr 3.
"""

from __future__ import annotations

import os
from collections.abc import Sequence
from dataclasses import dataclass
from functools import cached_property
from pathlib import Path

import numpy as np
import pyarrow as pa
import pyarrow.parquet as pq

from .axes import AxisMapping
from .image_bank_record import (
    BANK_RECORD,
    IDENTITY,
    OBJECTS_FILENAME,
    bank_items,
    read_bank_record,
)
from .masks import OME_ZARR, MaskFile, check_labels
from .masks.binary import label_binary
from .masks.read import read_mask_plane
from .masks.window import read_mask_window
from .planes import DEFAULT_MEMORY_LIMIT
from .run_inputs import _manifest
from .run_inputs_error import RunInputsError
from .run_inputs_request import BINARY
from .run_inputs_semantic import check_description
from .windows import read_window
from .zarr_input import open_ngff, open_ngff_labels
from .zarr_missing import count_missing

AGAIN = "Run preprocessing again with the image bank (image_bank = true)."


class ImageBankError(RunInputsError):
    """The run folder has no complete image bank of this run, or it lacks what was asked for."""


@dataclass(frozen=True)
class BankView:
    """A window of one plane read from the bank.

    Attributes
    ----------
    pixels
        ``(channels, height, width)``, the raw values in the image's own pixel type.
    outlines
        For each mask type, the ``(height, width)`` object numbers, 0 outside every object. A
        mask of true and false areas is numbered as :meth:`.run_inputs.RunInputs.read_objects`
        numbers it. Empty for an image without masks.
    bounds
        ``(y0, y1, x0, x1)``, the window in the plane, half-open.
    """

    pixels: np.ndarray
    outlines: dict[str, np.ndarray]
    bounds: tuple[int, int, int, int]


@dataclass(frozen=True)
class ImageBank:
    """The complete image bank of a run; open it with :meth:`open`."""

    folder: Path
    items: dict[str, dict]

    @classmethod
    def open(cls, output_folder: str | os.PathLike) -> ImageBank:
        """Open the bank that ``image_bank.json`` of a run's output folder names.

        Raises
        ------
        ImageBankError
            When there is no complete bank, or it was written from other images or masks than
            those of the run now in the folder.
        """
        output = Path(output_folder).resolve()
        record = read_bank_record(output)
        if record is None:
            raise ImageBankError(f"{output} has no complete image bank. {AGAIN}")
        manifest, _ = _manifest(output)
        masks = check_description(output, manifest).masks.values()
        if record["images"] != bank_items(
            manifest, {m.source_type: m.representation for m in masks}
        ):
            raise ImageBankError(
                f"The image bank of {output} was written from other images or masks than those of "
                f"its run ({BANK_RECORD}). {AGAIN}"
            )
        images = {item["source_relative_path"]: item for item in record["images"]}
        return cls(output / record["folder"], images)

    @cached_property
    def objects(self) -> pa.Table:
        """The table of objects: identity, mask type, ``t``, ``z``, number, centre and box."""
        return pq.read_table(self.folder / OBJECTS_FILENAME)

    def read(
        self,
        image: str | Sequence[str],
        channels: Sequence[str] | None = None,
        *,
        window: tuple[int, int, int, int] | None = None,
        object: tuple[str, int] | None = None,  # noqa: A002 (the word a user looks for)
        margin: int = 0,
        t: int = 0,
        z: int = 0,
        masks: Sequence[str] | None = None,
    ) -> BankView:
        """Read a window of one plane: its raw pixels and the outlines there.

        Parameters
        ----------
        image
            The image's path in the experiment, or its ``(condition, biological_repeat,
            technical_repeat, position_id)``, as in every table of MorphoBricks.
        channels
            Channel IDs in the order wanted; None: every channel.
        window
            ``(y0, y1, x0, x1)`` in pixels, half-open. None with ``object`` None: the whole plane.
        object
            ``(mask type, object number)``: the window is the object's box, ``margin`` pixels
            wider on each side and cut at the image border.
        t, z
            Time point and slice, from 0.
        masks
            The mask types whose outlines are wanted (fewer are faster); None: the object's own
            type with ``object``, else every type the image has.

        Raises
        ------
        ImageBankError
            For an image, channel, mask or object the bank does not have, or a damaged bank.
        """
        item = self._item(image)
        store = self.folder / item["image"]
        opened = open_ngff(store)
        _refuse_missing(opened.array, store)
        height, width = opened.shape[-2:]
        if masks is None:
            masks = tuple(item["masks"]) if object is None else object[:1]
        if object is not None:
            y0, y1, x0, x1 = self._box(item, *object, t, z)
            window = (max(y0 - margin, 0), min(y1 + margin, height),
                      max(x0 - margin, 0), min(x1 + margin, width))  # fmt: skip
        window = window or (0, height, 0, width)
        wanted = item["channels"] if channels is None else list(channels)
        for kind, asked, there in (
            ("channel", wanted, item["channels"]),
            ("mask", masks, item["masks"]),
        ):
            if unknown := sorted(set(asked) - set(there)):
                raise ImageBankError(
                    f"{item['source_relative_path']} has no {kind} {', '.join(unknown)}. In the "
                    f"bank: {', '.join(there) or 'none'}."
                )
        pixels = read_window(
            store,
            AxisMapping(opened.axes, opened.axes),
            bounds=window,
            channels=[item["channels"].index(name) for name in wanted],
            z=z if "Z" in opened.axes else None,
            t=t if "T" in opened.axes else None,
            memory_limit=DEFAULT_MEMORY_LIMIT,
        )
        outlines = {
            name: bank_plane(self.folder, item, name, t, z, DEFAULT_MEMORY_LIMIT, window)
            for name in masks
        }
        return BankView(pixels, outlines, tuple(window))

    def _item(self, image: str | Sequence[str]) -> dict:
        """Return the bank's line of an image."""
        if isinstance(image, str):
            found = self.items.get(image)
        else:
            key = tuple(image)
            lines = self.items.values()
            found = next((i for i in lines if tuple(i[k] for k in IDENTITY[:-1]) == key), None)
        if found is None:
            raise ImageBankError(f"The image bank has no image {image}.")
        return found

    @cached_property
    def _boxes(self) -> dict[tuple, tuple[int, int, int, int]]:
        names = ("source_relative_path", "mask_type", "label", "t", "z", "y0", "y1", "x0", "x1")
        rows = zip(*(self.objects[name].to_pylist() for name in names), strict=True)
        return {row[:5]: row[5:] for row in rows}

    def _box(self, item: dict, mask_type: str, label: int, t: int, z: int) -> tuple:
        """Return the box of an object from the table."""
        image = item["source_relative_path"]
        found = self._boxes.get((image, mask_type, int(label), t, z))
        if found is None:
            where = f"{image} (t {t}, z {z})"
            raise ImageBankError(f"The image bank has no object {label} of {mask_type} in {where}.")
        return found


def bank_plane(
    folder: Path,
    item: dict,
    mask_type: str,
    t: int,
    z: int,
    memory_limit: int,
    window: tuple[int, int, int, int] | None = None,
) -> np.ndarray:
    """Return the object numbers of one mask plane of the bank, or of a window of it."""
    mask, name = item["masks"][mask_type], f"{item['image']}/labels/{mask_type}"
    found = open_ngff_labels(folder / item["image"], mask_type)
    _refuse_missing(found.array, folder / name)
    stored = MaskFile(
        item["image"], mask_type, name, OME_ZARR, found.shape, found.dtype, found.axes
    )
    if mask["representation"] == BINARY:  # an object's number depends on the whole plane
        plane = read_mask_plane(stored, None, folder, z=z, t=t, memory_limit=memory_limit)
        labels = label_binary(plane, name=f"the mask {name}")
        return labels if window is None else labels[slice(*window[:2]), slice(*window[2:])].copy()
    if window is None:
        labels = read_mask_plane(stored, None, folder, z=z, t=t, memory_limit=memory_limit)
        check_labels(labels, f"the mask {name}")
        return labels
    return read_mask_window(
        stored, None, folder, bounds=window, z=z, t=t, memory_limit=memory_limit
    )


def _refuse_missing(array: object, path: Path) -> None:
    """Refuse a store with a lost file, which zarr would read as zeros."""
    count = count_missing(array)
    if count is not None and count.missing:
        raise ImageBankError(f"A part of {path} is missing. {AGAIN}")


__all__ = ["BankView", "ImageBank", "ImageBankError"]
