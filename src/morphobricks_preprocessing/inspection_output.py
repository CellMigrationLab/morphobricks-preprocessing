"""Write and check a brick's ``inspection/`` folder and ``inspection.json`` (Spec ADR 0015 I1, I2).

The one writer every brick's orchestration calls (ADR 0015 I1c, ADR 0014 S8) with the arrays its
run measured, reduced by :mod:`.inspection_render` (never re-read or recomputed for display):

- **Where.** The brick names the folder (``<staging>/inspection``, or MorphoFeature's
  ``<run>/inspection/<provider>``). In it, one folder per image key
  (:func:`.inspection_inventory.key_path`: the four FOV key parts, then ``t<t>``, ``z<z>`` when
  the brick measures planes) holds ``<item>[.<channel>].png``; with ``"full"``, also
  ``full/<item>[.<channel>].ome.tif``. ``inspection.json`` is at the folder's root.
- **What.** Exactly the brick's declared inventory for its settings (I1a): a picture that is
  not declared, whose ``when`` does not hold, or of a channel not expected is refused when it
  is given; :meth:`InspectionWriter.finish` refuses a missing one (:func:`check_inspection`,
  ADR 0015 IC1).
- **``inspection.json``** (canonical JSON: sorted keys, compact, UTF-8, one final LF):
  ``inspection_version`` (1), ``brick``, ``inspection`` (the mode) and ``files``: for each file
  (path relative to the folder) its ``image_key`` (``fov``, ``t``, ``z``), ``item``, ``kind``,
  ``channel``, ``source`` (the brick's: the image or mask ID and plane), ``transform``
  (``name`` and the values of the ``settings`` it depends on) and the rendering facts
  (:meth:`.inspection_render.Thumbnail.record`: ``colour_scale`` and its ``limits``, ...).
- **``"none"``** writes nothing: no folder, no ``inspection.json``, and nothing is rendered.
- **Deterministic.** Equal inputs and settings write byte-identical files (IC2): PNGs as
  :mod:`.inspection_render` fixes them; a full-resolution file is deflate-compressed OME-TIFF
  with a name-based UUID, a fixed ``Creator`` and ``Software`` and no time. A file is never
  overwritten nor written through a link, and no folder of it may be a link.
"""

from __future__ import annotations

import errno
import json
import os
import struct
from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass
from functools import partial
from pathlib import Path
from uuid import UUID, uuid5

import numpy as np
import tifffile

from .entry_declaration import EntryDeclaration
from .entry_record import canonical_json
from .inspection_inventory import (
    CLASSES,
    FILE,
    FULL,
    FULL_FOLDER,
    FULL_SUFFIX,
    INPUT,
    MODES,
    NONE,
    REGION,
    SETTING_KEY,
    THUMBNAIL_SUFFIX,
    TRANSFORM,
    InventoryError,
    expected_files,
    file_name,
    holds,
    item_channels,
    key_path,
)
from .inspection_render import (
    MAX_SIDE,
    Reduced,
    ReducedClasses,
    Thumbnail,
    render_channel,
    render_classes,
    render_overlay,
)

INSPECTION_VERSION = 1
"""The version of ``inspection.json``."""
UUID_NAMESPACE = UUID("6d6f7270-686f-4269-6e73-706563743031")
"""The namespace of a full-resolution file's OME-XML UUID (a name-based UUID of its path)."""
TIFF_CREATOR = "morphobricks_preprocessing inspection"
"""The OME-XML ``Creator`` and TIFF ``Software`` of a full-resolution file: fixed, never a version,
so another install of the same code writes the same bytes."""
TIFF_DEFLATE_LEVEL = 6
"""The deflate level of a full-resolution file (as ``ZLIB_LEVEL`` for the PNGs)."""
_PNG_SIGNATURE = b"\x89PNG\r\n\x1a\n"


class InspectionError(ValueError):
    """A picture the brick's inventory does not expect, or an inspection folder that is not it."""


@dataclass(frozen=True)
class ImageKey:
    """One image key of a run: the FOV key, and the T and Z index when the brick measures planes."""

    fov: tuple[str, str, str, str]
    t: int | None = None
    z: int | None = None

    def __post_init__(self) -> None:
        object.__setattr__(self, "fov", tuple(self.fov))
        try:
            key_path(self.fov, self.t, self.z)
        except InventoryError as exc:
            raise InspectionError(str(exc)) from exc

    @property
    def path(self) -> str:
        """The image key's folder, relative to the inspection folder."""
        return key_path(self.fov, self.t, self.z)

    def record(self) -> dict[str, object]:
        """Return the key as ``inspection.json`` names it."""
        return {"fov": list(self.fov), "t": self.t, "z": self.z}


def _values_of(settings: object) -> dict[str, object]:
    """Return the run's setting values from ``EntrySettings`` or a mapping of them."""
    return dict(settings if isinstance(settings, Mapping) else settings.values)


def _mode(declaration: EntryDeclaration, values: Mapping[str, object]) -> str:
    """Return the run's ``inspection`` value, refusing a brick that declares no inventory."""
    if not declaration.inspection or SETTING_KEY not in declaration.settings:
        raise InspectionError(
            f"{declaration.brick} declares no inspection inventory (ADR 0015 I1a)"
        )
    mode = values.get(SETTING_KEY)
    if not isinstance(mode, str) or mode not in MODES:
        raise InspectionError(f"{SETTING_KEY} is one of {MODES}, not {mode!r}")
    return mode


def _folder_values(inputs: object | None) -> Callable[[str], tuple]:
    """Return the ``from_folder`` reader of ``when`` (no folder: every source empty)."""
    from .entry_settings import folder_values

    def found(source: str) -> tuple:
        return () if inputs is None else folder_values(inputs, source)

    return found


def _channels_of(inputs: object | None) -> Callable[[ImageKey], tuple[str, ...]]:
    """Return each image key's own channel IDs (none without a folder)."""
    by_key = (
        {} if inputs is None else {tuple(f.key): tuple(f.channel_ids or ()) for f in inputs.fovs()}
    )
    return lambda key: by_key.get(key.fov, ())


def expected_inventory(
    declaration: EntryDeclaration,
    values: Mapping[str, object],
    image_keys: Sequence[ImageKey],
    inputs: object | None = None,
) -> dict[str, tuple[ImageKey, str, str | None]]:
    """Return every file an inspection folder must hold but ``inspection.json`` (ADR 0015 I1a).

    Paths are relative to the folder, mapped to their image key, item and channel; ``"none"``
    gives none. ``values`` are the run's settings (``EntrySettings.values``); ``inputs`` the
    opened run, for ``when`` on a folder source and the images' own channel IDs.
    """
    mode = _mode(declaration, values)
    folder, channels = _folder_values(inputs), _channels_of(inputs)
    found: dict[str, tuple[ImageKey, str, str | None]] = {}
    try:
        for key in image_keys:
            files = expected_files(declaration.inspection, mode, values, channels(key), folder)
            for name, (item, channel) in files.items():
                found[f"{key.path}/{name}"] = (key, item, channel)
    except InventoryError as exc:
        raise InspectionError(str(exc)) from exc
    return dict(sorted(found.items()))


def _plain(value: object, what: str) -> object:
    """Return ``value`` as JSON data, refusing what JSON cannot hold exactly."""
    try:
        return json.loads(json.dumps(value, allow_nan=False, sort_keys=True))
    except (TypeError, ValueError) as exc:
        raise InspectionError(f"{what} is not plain JSON data: {exc}") from exc


def _new_name(path: Path) -> Path:
    """Return ``path``, refusing a name that exists, a dangling link too.

    An exclusive open refuses it on POSIX; Windows creates the target of a dangling link.
    """
    if os.path.lexists(path):
        raise FileExistsError(errno.EEXIST, "File exists", str(path))
    return path


class InspectionWriter:
    """Writes one output's inspection folder from what its run measured (ADR 0015 I1).

    Parameters
    ----------
    folder
        The inspection folder to write (``<staging>/inspection``); created on the first
        picture, never with ``"none"``.
    declaration
        The brick's (:func:`.entry_declaration.read_declaration`), with its inventory.
    settings
        The run's settings (``EntrySettings`` or its ``values``), holding ``common.inspection``.
    inputs
        The opened run (``RunInputs``), for ``when`` on a folder source and each image's
        channel IDs.
    image_format
        ``"tiff"`` or ``"ome-zarr"``: the run's images. ``"full"`` on an OME-Zarr run is refused
        here (its OME-Zarr writer is not implemented yet), before any picture.

    Raises
    ------
    InspectionError
        For a brick without inventory, or ``"full"`` on an OME-Zarr run.
    """

    def __init__(
        self,
        folder: str | os.PathLike,
        declaration: EntryDeclaration,
        settings: object,
        *,
        inputs: object | None = None,
        image_format: str = "tiff",
    ) -> None:
        values = _values_of(settings)
        self.mode = _mode(declaration, values)
        if image_format not in ("tiff", "ome-zarr"):
            raise InspectionError(f"image_format is 'tiff' or 'ome-zarr', not {image_format!r}")
        if self.mode == FULL and image_format == "ome-zarr":
            raise InspectionError(
                'inspection = "full" on an OME-Zarr run writes OME-Zarr (ADR 0015 I2), which is '
                'not implemented yet: use "thumbnails". Nothing was written.'
            )
        self.folder = Path(folder)
        self._declaration, self._values, self._inputs = declaration, values, inputs
        self._folder_values, self._channels = _folder_values(inputs), _channels_of(inputs)
        self._files: dict[str, dict[str, object]] = {}

    @property
    def enabled(self) -> bool:
        """Whether this run writes inspection outputs (``inspection`` is not ``"none"``)."""
        return self.mode != NONE

    def _expect(self, key: ImageKey, item: str, kinds: tuple[str, ...], channel: str | None) -> str:
        """Return the picture's file name, refusing one the inventory does not expect."""
        declared = self._declaration.inspection.get(item)
        if declared is None or declared.kind not in kinds:
            raise InspectionError(
                f"{self._declaration.brick} declares no inspection picture {item!r} of kind "
                f"{' or '.join(kinds)}"
            )
        if not holds(declared.when, self._values, self._folder_values):
            raise InspectionError(f"inspection picture {item!r} is not written with these settings")
        try:
            expected = item_channels(declared, self._values, self._channels(key))
        except InventoryError as exc:
            raise InspectionError(str(exc)) from exc
        if channel not in expected:
            raise InspectionError(
                f"inspection picture {item!r} of {key.path}: channel {channel!r} is not one of "
                f"{list(expected)}"
            )
        return file_name(item, channel, "")

    def _entry(self, key: ImageKey, item: str, channel: str | None, source: object) -> dict:
        """Return the identifying part of a file's ``inspection.json`` entry."""
        if not isinstance(source, Mapping) or not ({"image", "mask"} & set(source)):
            raise InspectionError(
                f"inspection picture {item!r}: source names the image or mask it shows "
                "({'image': ...} or {'mask': ...}, with its plane)"
            )
        declared = self._declaration.inspection[item]
        settings = {name: self._values.get(name) for name in declared.settings}
        return {
            "image_key": key.record(),
            "item": item,
            "kind": declared.kind,
            "channel": channel,
            "source": _plain(source, f"inspection picture {item!r}: source"),
            "transform": {"name": item, "settings": _plain(settings, "settings")},
        }

    def _folder(self, relative: str) -> Path:
        """Create the folders of ``relative`` inside the inspection folder, refusing a link.

        The inspection folder and each folder under it must be a real folder (never a link,
        never a file): a link would write outside the output.
        """
        current = self.folder
        for part in ("", *relative.split("/")[:-1]):
            current = current / part if part else current
            if current.is_symlink():
                raise InspectionError(f"{current} is a link: an inspection folder is never one")
            if current.exists() and not current.is_dir():
                raise InspectionError(f"{current} is not a folder")
            current.mkdir(parents=not part, exist_ok=True)
        return current

    def _write(
        self, relative: str, data: bytes | None, entry: dict, array: np.ndarray | None = None
    ) -> None:
        """Write one new file (never over another, nor through a link) and keep its entry."""
        if relative in self._files:
            raise InspectionError(f"inspection file {relative} was given twice")
        path = _new_name(self._folder(relative) / relative.rsplit("/", 1)[-1])
        with open(path, "xb") as handle:  # refuses any existing name, a dangling link too
            if array is None:
                handle.write(data)
            else:
                uuid = uuid5(UUID_NAMESPACE, relative)
                tifffile.imwrite(
                    handle, array, ome=True, photometric="minisblack", software=TIFF_CREATOR,
                    compression="zlib", compressionargs={"level": TIFF_DEFLATE_LEVEL},
                    metadata={"axes": "YX", "UUID": f"urn:uuid:{uuid}", "Creator": TIFF_CREATOR},
                )  # fmt: skip
        self._files[relative] = entry

    def _thumbnail(
        self,
        key: ImageKey,
        item: str,
        kinds: tuple[str, ...],
        channel: str | None,
        source: Mapping,
        render: Callable[[], Thumbnail],
    ) -> Thumbnail | None:
        """Render and write one thumbnail when the run writes inspection outputs."""
        if not self.enabled:
            return None
        name = self._expect(key, item, kinds, channel)
        entry = self._entry(key, item, channel, source)
        thumbnail = render()
        self._write(
            f"{key.path}/{name}{THUMBNAIL_SUFFIX}", thumbnail.png, {**entry, **thumbnail.record()}
        )
        return thumbnail

    def channel(
        self, key: ImageKey, item: str, reduced: Reduced, *, source: Mapping,
        colour_scale: str, limits: tuple[float, float] | None = None, channel: str | None = None,
    ) -> Thumbnail | None:  # fmt: skip
        """Write the thumbnail of an input or transformed channel (:func:`render_channel`).

        Returns the thumbnail, or None with ``"none"`` (nothing rendered).
        """
        render = partial(render_channel, reduced, colour_scale, limits)
        return self._thumbnail(key, item, (INPUT, TRANSFORM), channel, source, render)

    def overlay(
        self, key: ImageKey, item: str, reduced: Reduced, regions: Sequence[Reduced], *,
        source: Mapping, colour_scale: str, limits: tuple[float, float] | None = None,
        channel: str | None = None,
    ) -> Thumbnail | None:  # fmt: skip
        """Write a region item: its regions over the input channel (:func:`render_overlay`)."""
        render = partial(render_overlay, reduced, regions, colour_scale, limits)
        return self._thumbnail(key, item, (REGION,), channel, source, render)

    def classes(
        self, key: ImageKey, item: str, reduced: ReducedClasses, *, source: Mapping,
        channel: str | None = None,
    ) -> Thumbnail | None:  # fmt: skip
        """Write a class image's thumbnail (:func:`render_classes`)."""
        render = partial(render_classes, reduced)
        return self._thumbnail(key, item, (CLASSES,), channel, source, render)

    def keyed(
        self, key: ImageKey, item: str, render: Callable[[], Thumbnail], *, source: Mapping
    ) -> Thumbnail | None:
        """Write a transform or region drawn with its legend (:mod:`.inspection_key`).

        ``render`` is called only when the run writes inspection outputs.
        """
        return self._thumbnail(key, item, (TRANSFORM, REGION), None, source, render)

    def full(
        self, key: ImageKey, item: str, array: np.ndarray, *, source: Mapping,
        channel: str | None = None,
    ) -> str | None:  # fmt: skip
        """Write an item's full-resolution file with ``"full"`` (deflate OME-TIFF, ``YX``).

        The pixels are the measured ones, never cast (a boolean region is written as ``uint8``
        0 and 1). Returns the file's path in the folder, or None unless ``"full"``.

        Raises
        ------
        InspectionError
            For an item not declared ``full``, or an array that is not 2-D numbers.
        """
        if self.mode != FULL:
            return None
        name = self._expect(key, item, (TRANSFORM, REGION, CLASSES), channel)
        if not self._declaration.inspection[item].full:
            raise InspectionError(f"inspection picture {item!r} is not declared full")
        array = np.asarray(array)
        if array.ndim != 2 or array.dtype.kind not in "biuf":
            raise InspectionError(f"a full-resolution {item!r} is a 2-D array of numbers")
        if array.dtype.kind == "b":
            array = array.astype(np.uint8)
        relative = f"{key.path}/{FULL_FOLDER}/{name}{FULL_SUFFIX}"
        facts = {"colour_scale": "measured", "limits": None, "size": list(array.shape)}
        entry = {**self._entry(key, item, channel, source), **facts, "dtype": array.dtype.str}
        self._write(
            relative, None, {**entry, "format": "ome-tiff", "compression": "deflate"}, array
        )
        return relative

    def record(self) -> dict[str, object]:
        """Return the ``inspection.json`` of the files written so far."""
        return {
            "inspection_version": INSPECTION_VERSION,
            "brick": self._declaration.brick,
            "inspection": self.mode,
            "files": dict(sorted(self._files.items())),
        }

    def finish(self, image_keys: Sequence[ImageKey]) -> tuple[str, ...]:
        """Write ``inspection.json`` and check the folder against the inventory (IC1).

        ``image_keys`` are the run's measured image keys (a failed image left out). Returns the
        files written, relative to the folder, ``inspection.json`` included; none with
        ``"none"``.

        Raises
        ------
        InspectionError
            For a picture of the inventory not written (:func:`check_inspection`).
        """
        if not self.enabled:
            return ()
        path = _new_name(self._folder(FILE) / FILE)
        with open(path, "x", encoding="utf-8", newline="\n") as handle:
            handle.write(canonical_json(self.record()) + "\n")
        check_inspection(self.folder, self._declaration, self._values, image_keys, self._inputs)
        return (*sorted(self._files), FILE)


def png_size(path: str | os.PathLike) -> tuple[int, int]:
    """Return a PNG's ``(height, width)`` from its IHDR chunk."""
    with open(path, "rb") as handle:
        head = handle.read(24)
    if len(head) < 24 or head[:8] != _PNG_SIGNATURE or head[12:16] != b"IHDR":
        raise InspectionError(f"{path} is not a PNG")
    width, height = struct.unpack(">II", head[16:24])
    return height, width


def folder_entries(folder: Path) -> tuple[set[str], set[str]]:
    """Return every file and every folder under ``folder``, relative, with ``/``.

    Raises
    ------
    InspectionError
        For a link (to a file or a folder), or anything that is neither a file nor a folder.
    """
    if folder.is_symlink():
        raise InspectionError(f"{folder} is a link: an inspection folder is never one")
    files: set[str] = set()
    folders: set[str] = set()
    for current, names, found in os.walk(folder, followlinks=False):
        for name in (*names, *found):
            path = Path(current) / name
            relative = path.relative_to(folder).as_posix()
            if path.is_symlink():
                raise InspectionError(f"{relative} is a link: an inspection folder holds none")
            if name in names:
                folders.add(relative)
            elif path.is_file():
                files.add(relative)
            else:
                raise InspectionError(f"{relative} is not a regular file")
    return files, folders


def parent_folders(names: set[str]) -> set[str]:
    """Return every folder the relative paths ``names`` lie in."""
    return {"/".join(n.split("/")[:i]) for n in names for i in range(1, n.count("/") + 1)}


def check_inspection(
    folder: str | os.PathLike,
    declaration: EntryDeclaration,
    settings: object,
    image_keys: Sequence[ImageKey],
    inputs: object | None = None,
    *,
    outputs: Mapping[str, str] | None = None,
    prefix: str = "inspection/",
) -> None:
    """Check an inspection folder against the brick's declared inventory (ADR 0015 IC1).

    With ``"none"`` the folder must not exist. Otherwise its files are exactly the expected
    inventory (:func:`expected_inventory`) and ``inspection.json``, nothing missing and nothing
    extra, its folders exactly those the files lie in, and no link in it; ``inspection.json``
    names each with ``source``, ``transform`` and ``colour_scale``;
    every thumbnail is at most ``MAX_SIDE`` pixels a side; and, when the record's ``outputs``
    are given, each file is listed there under ``prefix``.

    Raises
    ------
    InspectionError
        Naming the first files missing or extra, or the first entry at fault.
    """
    root = Path(folder)
    values = _values_of(settings)
    expected = expected_inventory(declaration, values, image_keys, inputs)
    if _mode(declaration, values) == NONE:
        if os.path.lexists(root):
            raise InspectionError(f'{root} exists, but inspection = "none" writes nothing')
        return
    written, folders = folder_entries(root) if os.path.lexists(root) else (set(), set())
    missing = sorted({*expected, FILE} - written)
    extra = sorted((written - {*expected, FILE}) | (folders - parent_folders(set(expected))))
    if missing or extra:
        raise InspectionError(
            f"{root} is not the declared inventory: missing {missing[:5]}, extra {extra[:5]}"
        )
    files = json.loads((root / FILE).read_text(encoding="utf-8"))["files"]
    if sorted(files) != sorted(expected):
        raise InspectionError(f"{FILE} does not name exactly the files of {root}")
    for name, entry in files.items():
        if not all(entry.get(field) for field in ("source", "transform", "colour_scale")):
            raise InspectionError(f"{FILE}: {name} has no source, transform or colour_scale")
        if name.endswith(THUMBNAIL_SUFFIX) and max(png_size(root / name)) > MAX_SIDE:
            raise InspectionError(f"{name} is over {MAX_SIDE} pixels a side")
    if outputs is not None:
        unlisted = sorted(f"{prefix}{n}" for n in written if f"{prefix}{n}" not in outputs)
        if unlisted:
            raise InspectionError(f"the record's outputs do not list {unlisted[:5]}")


def reuse_note(recorded: Mapping[str, object], requested: str) -> str | None:
    """Return what a reused output says when it was written with another ``inspection``.

    ``recorded`` is the reused output's ``settings`` part. Inspection is auxiliary (ADR 0015,
    owner answer 3): the output is reused and keeps the inspection it was written with.
    """
    entry = recorded.get(SETTING_KEY)
    kept = entry.get("value") if isinstance(entry, Mapping) else None
    if kept is None or kept == requested:
        return None
    return (
        f'This output was written with inspection = "{kept}" and is reused as it is; '
        f'for inspection = "{requested}", give another --output.'
    )


__all__ = [
    "INSPECTION_VERSION",
    "ImageKey",
    "InspectionError",
    "InspectionWriter",
    "check_inspection",
    "expected_inventory",
    "folder_entries",
    "parent_folders",
    "png_size",
    "reuse_note",
]
