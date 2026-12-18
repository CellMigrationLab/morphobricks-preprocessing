"""The inspection writer every brick's orchestration calls (Spec ADR 0015 I1, I1a, I2).

A brick's one orchestration renders what its run measured with :mod:`.inspection_render` and
hands the thumbnails here, one image key at a time (:func:`write_image_key`). This module checks
them against the brick's declared inventory (:mod:`.inspection_inventory`) **before writing
anything**, then writes them under ``<inspection root>/<image key>/`` with ``inspection.json``
beside them. The inspection root is ``<output>/inspection`` (:func:`inspection_root`); a
MorphoFeature run passes ``<run>/inspection/<provider>`` (ADR 0015 answer 7). The files are
then in the record's ``outputs`` with their SHA-256 like any other file of the output
(:func:`.entry_record.output_files`), and outside the identity: ``inspection`` is declared
``affects_values: false`` (ADR 0007 RE7, amended 6 December 2026).

- **Nothing missing, nothing extra.** The files of an image key are exactly
  :func:`.inspection_inventory.expected_files` for the run's settings and the image key's
  channels: a missing or an undeclared thumbnail is refused (:class:`InspectionError`) and
  nothing of that image key is written.
- **Never overwritten.** An image key's folder that exists is refused.
- **``inspection.json``** (sorted keys, UTF-8, LF, one-space indent, final newline): the
  ``inspection_version``, the ``image_key``, the ``inspection`` value and, for each file, its
  ``transform`` (the brick's name for it, its ``kind`` and the ``settings`` it depends on, with
  their values), its ``source`` (the image or mask ID and plane, as the brick gives it), its
  ``channel`` and the rendering facts of :meth:`.inspection_render.Thumbnail.record`
  (``colour_scale`` and its ``limits`` first).
- **``"full"``** (IC4): each declared ``full`` transform is also written at full resolution as
  a deflate-compressed OME-TIFF (``full/<name>.ome.tif``), the array as measured (a boolean
  region as ``uint8`` 0 and 1); its entry has ``colour_scale`` ``"measured"`` with no limits
  (no colour mapping is applied), and its ``axes``, ``shape``, ``dtype`` and
  ``content_sha256``. The file is byte-deterministic: no time or host, its OME ``UUID``
  derived from its name and pixels. An OME-Zarr run's full-resolution files (OME-Zarr) are not
  written by this module: they are refused (:data:`OME_ZARR`).
- **``"none"``** writes nothing, and no thumbnail may be given.

Contract §24 states these rules for other bricks.

:func:`check_inspection` is the IC1 check of a written output; :func:`inspection_kept` says
what a reused output keeps (ADR 0015 "Reuse").
"""

from __future__ import annotations

import hashlib
import json
import os
import uuid
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from pathlib import Path

import numpy as np
import tifffile

from ._io import file_sha256
from .inspection_inventory import (
    FOLDER,
    FULL,
    FULL_FOLDER,
    FULL_SUFFIX,
    MODES,
    NONE,
    PNG_SUFFIX,
    RECORD_FILENAME,
    SETTING_KEY,
    THUMBNAILS,
    ImageKey,
    InspectionInventory,
    InventoryError,
    InventoryRow,
    check_mode,
    expected_files,
)
from .inspection_render import MAX_SIDE, MEASURED, ZLIB_LEVEL, Thumbnail
from .mask_lineage import content_sha256

INSPECTION_VERSION = 1
"""The version of ``inspection.json`` this module writes and reads."""
OME_TIFF, OME_ZARR = "ome-tiff", "ome-zarr"
CONTAINERS = (OME_TIFF, OME_ZARR)
"""The run's image container, which ADR 0015 I2 follows for ``"full"`` files."""
_PNG_SIGNATURE = b"\x89PNG\r\n\x1a\n"

__all__ = [
    "CONTAINERS",
    "FOLDER",
    "FULL",
    "INSPECTION_VERSION",
    "MODES",
    "NONE",
    "OME_TIFF",
    "OME_ZARR",
    "RECORD_FILENAME",
    "SETTING_KEY",
    "THUMBNAILS",
    "FullImage",
    "ImageKey",
    "InspectionError",
    "InspectionInventory",
    "InspectionItem",
    "InventoryError",
    "InventoryRow",
    "check_inspection",
    "expected_files",
    "inspection_kept",
    "inspection_root",
    "write_image_key",
]


class InspectionError(ValueError):
    """Inspection files refused as given (nothing of the image key was written), or found wrong."""


@dataclass(frozen=True)
class FullImage:
    """A full-resolution array as measured, for ``inspection = "full"``: 2-D, axes ``YX``."""

    array: np.ndarray


@dataclass(frozen=True)
class InspectionItem:
    """One thumbnail a brick's run rendered, for one image key.

    Attributes
    ----------
    name
        The declared transform's name (a row of the inventory).
    thumbnail
        What :mod:`.inspection_render` returned for it.
    source
        What it shows, as a JSON object naming the ``image`` or the ``mask_id`` (and the plane,
        the channel, as the brick knows them).
    channel
        The channel ID, for a ``per_channel`` row; None otherwise.
    full
        The array as measured, for a ``full`` row under ``inspection = "full"``; None otherwise.
    """

    name: str
    thumbnail: Thumbnail
    source: Mapping[str, object]
    channel: str | None = None
    full: FullImage | None = None

    def file_name(self, suffix: str) -> str:
        """Return the file's name with ``suffix`` (``.png`` or ``.ome.tif``)."""
        stem = self.name if self.channel is None else f"{self.name}.{self.channel}"
        return stem + suffix


def inspection_root(output: str | os.PathLike) -> Path:
    """Return the inspection folder of a brick's output: ``<output>/inspection``."""
    return Path(output) / FOLDER


def _plain(value: object, what: str) -> object:
    """Return ``value`` as plain JSON (sorted keys), refusing NaN, infinity and other types."""
    try:
        return json.loads(json.dumps(value, sort_keys=True, allow_nan=False))
    except (TypeError, ValueError) as exc:
        raise InspectionError(f"{what} is not plain JSON ({exc})") from None


def _kind_problem(kind: str, thumbnail: Thumbnail) -> bool:
    """Return True when a thumbnail is not of the declared ``kind``."""
    if kind == "classes":
        return thumbnail.classes is None
    if kind == "overlay":
        return thumbnail.classes is not None or thumbnail.regions == 0
    return thumbnail.classes is not None or thumbnail.regions != 0


def _checked_items(
    items: Sequence[InspectionItem],
    inventory: InspectionInventory,
    values: Mapping[str, object],
    channels: Sequence[str],
    mode: str,
) -> list[InspectionItem]:
    """Return the items, each checked against its declared row (no file touched)."""
    for item in items:
        row = inventory.rows.get(item.name)
        if row is None or not row.applies(values):
            raise InspectionError(
                f"{item.name} is not a transform the brick declares for these settings"
            )
        if (item.channel is not None) != row.per_channel or (
            item.channel is not None and item.channel not in channels
        ):
            raise InspectionError(
                f"{item.name}: per channel {row.per_channel}, given channel {item.channel!r}"
            )
        if not isinstance(item.thumbnail, Thumbnail) or _kind_problem(row.kind, item.thumbnail):
            raise InspectionError(f"{item.name}: not a {row.kind} thumbnail")
        if max(item.thumbnail.grid.shape) > MAX_SIDE:
            raise InspectionError(f"{item.name}: longer than {MAX_SIDE} pixels")
        if (item.full is not None) != (mode == FULL and row.full):
            wanted = "is" if mode == FULL and row.full else "is not"
            raise InspectionError(f"{item.name}: a full-resolution array {wanted} written here")
        source = item.source
        if not isinstance(source, Mapping) or not ({"image", "mask_id"} & set(source)):
            raise InspectionError(f"{item.name}: source names the image or the mask_id it shows")
    return list(items)


def _planned(
    items: Sequence[InspectionItem],
    inventory: InspectionInventory,
    values: Mapping[str, object],
    channels: Sequence[str],
    mode: str,
) -> dict[str, InspectionItem]:
    """Return ``{file name: item}``, refusing anything but the expected files."""
    planned: dict[str, InspectionItem] = {}
    for item in _checked_items(items, inventory, values, channels, mode):
        names = [item.file_name(PNG_SUFFIX)]
        if item.full is not None:
            names.append(f"{FULL_FOLDER}/{item.file_name(FULL_SUFFIX)}")
        for name in names:
            if name in planned:
                raise InspectionError(f"{name} is given twice")
            planned[name] = item
    try:
        expected = set(expected_files(inventory, values, channels, mode)) - {RECORD_FILENAME}
    except InventoryError as exc:
        raise InspectionError(str(exc)) from exc
    missing, extra = sorted(expected - set(planned)), sorted(set(planned) - expected)
    if missing or extra:
        raise InspectionError(
            f"the inspection files are not the declared inventory: missing {missing}, "
            f"not declared {extra}; nothing was written"
        )
    return planned


def _entry(
    item: InspectionItem, inventory: InspectionInventory, values: Mapping[str, object]
) -> dict[str, object]:
    """Return a thumbnail's ``inspection.json`` entry."""
    row = inventory.rows[item.name]
    transform = {
        "name": row.name,
        "kind": row.kind,
        "settings": {key: values.get(key) for key in row.settings},
    }
    entry = {
        "transform": transform,
        "source": item.source,
        "channel": item.channel,
        **item.thumbnail.record(),
    }
    return dict(_plain(entry, f"{item.name}'s record"))


def _full_pixels(item: InspectionItem) -> np.ndarray:
    """Return a full-resolution array as written: 2-D, a boolean region as ``uint8``."""
    array = np.asarray(item.full.array)
    if array.ndim != 2 or array.dtype.kind not in "biuf":
        raise InspectionError(f"{item.name}: a full-resolution array is 2-D YX numbers")
    if array.dtype.kind == "f" and not np.isfinite(array).all():
        raise InspectionError(f"{item.name}: a full-resolution array holds NaN or infinity")
    return array.astype(np.uint8) if array.dtype == bool else array


def write_full(path: Path, name: str, pixels: np.ndarray) -> str:
    """Write one deflate-compressed OME-TIFF, byte-deterministic; return its pixels' digest."""
    digest = content_sha256(pixels, axes="YX")
    seed = hashlib.sha256(f"{name}\n{digest}".encode()).hexdigest()
    identifier = uuid.UUID(hex=seed[:32], version=4)
    tifffile.imwrite(
        path,
        pixels,
        ome=True,
        photometric="minisblack",
        compression="zlib",
        compressionargs={"level": ZLIB_LEVEL},
        metadata={"axes": "YX", "UUID": f"urn:uuid:{identifier}"},
    )
    return digest


def _full_entry(
    item: InspectionItem,
    pixels: np.ndarray,
    digest: str,
    inventory: InspectionInventory,
    values: Mapping[str, object],
) -> dict[str, object]:
    """Return a full-resolution file's ``inspection.json`` entry."""
    row = inventory.rows[item.name]
    entry = {
        "transform": {
            "name": row.name,
            "kind": row.kind,
            "settings": {key: values.get(key) for key in row.settings},
        },
        "source": item.source,
        "channel": item.channel,
        "colour_scale": MEASURED,
        "limits": None,
        "axes": "YX",
        "shape": [int(n) for n in pixels.shape],
        "dtype": pixels.dtype.newbyteorder("<").str,
        "content_sha256": digest,
    }
    return dict(_plain(entry, f"{item.name}'s full record"))


def record_text(record: Mapping[str, object]) -> str:
    """Return ``inspection.json``'s text: sorted keys, UTF-8, one-space indent, final newline."""
    return json.dumps(record, sort_keys=True, ensure_ascii=False, indent=1) + "\n"


def write_image_key(
    root: str | os.PathLike,
    key: ImageKey,
    items: Sequence[InspectionItem],
    *,
    inventory: InspectionInventory,
    values: Mapping[str, object],
    channels: Sequence[str],
    container: str = OME_TIFF,
) -> dict[str, str]:
    """Write one image key's inspection files and ``inspection.json``; return them with SHA-256.

    Parameters
    ----------
    root
        The inspection root (:func:`inspection_root` of the staging output).
    key
        The image key.
    items
        Every thumbnail the run rendered for it (empty with ``inspection = "none"``).
    inventory
        The brick's declared inventory (``EntryDeclaration.inspection``).
    values
        The run's settings (``EntrySettings.values``): ``common.inspection`` gives the mode.
    channels
        The image key's channel IDs, in the run's order.
    container
        The run's images, ``"ome-tiff"`` or ``"ome-zarr"`` (the ``"full"`` files follow it).

    Returns
    -------
    dict
        ``{path relative to root with "/": SHA-256}``; empty with ``"none"``.

    Raises
    ------
    InspectionError
        Before anything is written: a mode, file or record not as declared, an image key's
        folder that exists, or ``"full"`` files of an OME-Zarr run (not written here).
    """
    mode = check_mode(values.get(SETTING_KEY))
    if container not in CONTAINERS:
        raise InspectionError(f"container is one of {CONTAINERS}, not {container!r}")
    if mode == NONE:
        if items:
            raise InspectionError('inspection = "none" writes no thumbnail; none may be given')
        return {}
    planned = _planned(items, inventory, values, channels, mode)
    if container == OME_ZARR and any(name.startswith(f"{FULL_FOLDER}/") for name in planned):
        raise InspectionError(
            'inspection = "full" of an OME-Zarr run writes OME-Zarr, which this preprocessing '
            'does not write yet; nothing was written. Use inspection = "thumbnails".'
        )
    folder = Path(root) / key.folder
    if folder.exists():
        raise InspectionError(f"{folder} exists; inspection files are never overwritten")
    folder.mkdir(parents=True)
    files: dict[str, object] = {}
    for name, item in sorted(planned.items()):
        path = folder / name
        if name.endswith(PNG_SUFFIX):
            path.write_bytes(item.thumbnail.png)
            files[name] = _entry(item, inventory, values)
            continue
        path.parent.mkdir(exist_ok=True)
        pixels = _full_pixels(item)
        digest = write_full(path, name, pixels)
        files[name] = _full_entry(item, pixels, digest, inventory, values)
    record = {
        "inspection_version": INSPECTION_VERSION,
        "image_key": key.record(),
        "inspection": mode,
        "files": files,
    }
    (folder / RECORD_FILENAME).write_text(record_text(record), encoding="utf-8", newline="\n")
    return {
        f"{key.folder}/{name}": file_sha256(folder / name) for name in (*planned, RECORD_FILENAME)
    }


def _png_size(path: Path) -> tuple[int, int] | None:
    """Return a PNG's (height, width) from its IHDR, or None for a file that is not a PNG."""
    head = path.read_bytes()[:24]
    if len(head) < 24 or not head.startswith(_PNG_SIGNATURE) or head[12:16] != b"IHDR":
        return None
    return int.from_bytes(head[20:24], "big"), int.from_bytes(head[16:20], "big")


def _key_problems(
    folder: Path, wanted: Sequence[str], outputs: Mapping[str, str] | None, prefix: str
) -> list[str]:
    """Return the IC1 problems of one image key's folder."""
    found = sorted(
        path.relative_to(folder).as_posix() for path in folder.rglob("*") if path.is_file()
    )
    problems = []
    if found != sorted(wanted):
        missing = sorted(set(wanted) - set(found))
        extra = sorted(set(found) - set(wanted))
        problems.append(f"{folder}: missing {missing}, not declared {extra}")
    record_path = folder / RECORD_FILENAME
    try:
        record = json.loads(record_path.read_text(encoding="utf-8"))
        named = record["files"]
    except (OSError, ValueError, KeyError, TypeError) as exc:
        return [*problems, f"{record_path} cannot be read ({exc})"]
    for name in sorted(set(wanted) - {RECORD_FILENAME}):
        entry = named.get(name) if isinstance(named, dict) else None
        if not isinstance(entry, dict) or not {"source", "transform", "colour_scale"} <= set(entry):
            problems.append(f"{folder / name}: not named in inspection.json with its record")
        if name.endswith(PNG_SUFFIX) and (folder / name).is_file():
            size = _png_size(folder / name)
            if size is None or max(size) > MAX_SIDE:
                problems.append(f"{folder / name}: not a PNG of at most {MAX_SIDE} pixels a side")
    if outputs is not None:
        for name in wanted:
            listed = outputs.get(f"{prefix}{name}")
            if (folder / name).is_file() and listed != file_sha256(folder / name):
                problems.append(f"{folder / name}: not in the record's outputs with its SHA-256")
    return problems


def check_inspection(
    root: str | os.PathLike,
    *,
    inventory: InspectionInventory,
    values: Mapping[str, object],
    keys: Mapping[ImageKey, Sequence[str]],
    outputs: Mapping[str, str] | None = None,
    outputs_prefix: str = f"{FOLDER}/",
) -> list[str]:
    """Return the IC1 problems of a written inspection folder (empty when it is as declared).

    One folder per image key, each holding exactly the declared files for the settings (I1a);
    every file named in ``inspection.json`` with ``source``, ``transform`` and
    ``colour_scale``; every thumbnail a PNG of at most :data:`MAX_SIDE` pixels a side; and,
    when the record's ``outputs`` are given, every file in them with its SHA-256 (keys
    ``outputs_prefix`` + the path below ``root``). With ``"none"``, ``root`` must not exist.
    """
    root = Path(root)
    mode = check_mode(values.get(SETTING_KEY))
    if mode == NONE:
        return [f"{root} exists, and inspection is none"] if root.exists() else []
    problems: list[str] = []
    folders = {key.folder for key in keys}
    for key, channels in keys.items():
        wanted = expected_files(inventory, values, channels, mode)
        folder = root / key.folder
        if not folder.is_dir():
            problems.append(f"{folder}: no folder for this image key")
            continue
        problems += _key_problems(folder, wanted, outputs, f"{outputs_prefix}{key.folder}/")
    if root.is_dir():
        for path in sorted(root.rglob("*")):
            relative = path.relative_to(root).as_posix()
            if path.is_file() and not any(relative.startswith(f"{f}/") for f in folders):
                problems.append(f"{path}: not in the folder of an image key")
    return problems


def inspection_kept(record: Mapping[str, object], requested: object) -> str | None:
    """Return what a reused output says when it was written with another ``inspection``.

    An output is reused whatever ``inspection`` asks (the files are auxiliary, ADR 0015): it
    keeps the inspection it was written with, and the run says so. ``record`` is the reused
    output's record; ``requested`` the value this run asked for. None when they are equal.
    """
    kept = record.get("settings", {}).get(SETTING_KEY, {}).get("value")
    if kept == requested:
        return None
    return (
        f"The output was reused: it keeps the inspection it was written with "
        f"(inspection = {json.dumps(kept)}), not the inspection = {json.dumps(requested)} "
        "asked for. Give another --output to write a new one."
    )
