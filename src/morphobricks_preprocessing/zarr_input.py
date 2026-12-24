"""Open OME-Zarr images (OME-NGFF 0.4 and 0.5) given as input.

An OME-Zarr image is a folder whose name ends in ``.zarr`` (usually
``.ome.zarr``). It is found by folder discovery like a TIFF file and analysed
the same way: only the full-resolution level 0 of a single image is read, one
2D plane at a time (``docs/advanced/contract.md`` §1 and §2).

The axes come from the image's OME-NGFF metadata, translated into the same
one-letter codes ``tifffile`` uses: ``T`` for a time axis, ``C`` for a channel
axis, and ``Z``, ``Y`` and ``X`` for space axes of those names. Any other axis
becomes ``Q`` (no known role), so it is never guessed.

A store that holds several images (several ``multiscales`` entries, a
``bioformats2raw`` folder with more than one series, a plate or a well with
several fields) is described by its first image and reports how many images it
holds, so that the preflight can block it like a multi-series TIFF.

The physical size of a pixel along each axis, with its unit, comes from the
OME-NGFF scale of level 0 (:attr:`NgffImage.physical_sizes`).

The label images of an image (segmentations in its OME-NGFF ``labels`` group,
such as ``cells`` or ``nuclei``) can be listed with :func:`ngff_label_names`
and opened with :func:`open_ngff_labels`, for later bricks that use them as
masks; this brick does not analyse them.

Needs the ``zarr`` extra. OME-NGFF 0.4 (Zarr format 2) can be read with zarr 2.18
or 3.x; OME-NGFF 0.5 (Zarr format 3) needs zarr 3, which needs Python 3.11 or newer.
"""

from __future__ import annotations

import asyncio
import math
import os
import threading
from collections.abc import Coroutine, Iterable, Mapping
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass, replace
from pathlib import Path
from typing import Any, TypeVar

import numpy as np

from .physical_sizes import PhysicalSizes, ngff_physical_sizes
from .window_memory import zarr_batch
from .zarr_damage import COPY_AGAIN, metadata_problem, reading_pixels

ZARR_SUFFIX = ".zarr"
_Node = TypeVar("_Node")


class ZarrUnavailableError(ImportError):
    """Raised when OME-Zarr is needed but the ``zarr`` package is not installed."""


class NgffError(ValueError):
    """Raised when a folder is not an OME-Zarr image this brick can read."""


def read_channel_names(raw: Iterable[Any]) -> tuple[tuple[str | None, ...], bool]:
    """Return channel names as read from metadata, and whether any was trimmed.

    Leading and trailing whitespace is removed from every name, for every image (TIFF,
    OME-Zarr, and this brick's own copies), so ``"DAPI "`` and ``"DAPI"`` are one name.
    Whitespace inside a name is kept: names are otherwise compared exactly. A name that
    is empty, only whitespace or not text is unnamed (None). The names are empty when
    none is given. The flag is recorded in the run manifest (``channel_names_trimmed``).
    """
    names: list[str | None] = []
    trimmed = False
    for value in raw:
        if not isinstance(value, str):
            names.append(None)
            continue
        name = value.strip()
        trimmed = trimmed or name != value
        names.append(name or None)
    return (tuple(names) if any(names) else ()), trimmed


def raw_channel_names(raw: Iterable[Any]) -> tuple[str | None, ...]:
    """Return channel names exactly as the header gives them, untrimmed (Spec experiment-v1 §4.3).

    The counterpart of :func:`read_channel_names` for the record of what the header said: a
    name that is text is kept as read, with its outer whitespace (``" DAPI"`` stays), and one
    that is not text is None. Empty when no channel has a text name. Nothing is trimmed,
    normalized or compared here: the description's header evidence is compared exactly, after
    NFC of both sides, by the checks that read this record.
    """
    names = tuple(value if isinstance(value, str) else None for value in raw)
    return names if any(name is not None for name in names) else ()


def is_zarr_name(name: str) -> bool:
    """Return True if a folder name marks a Zarr store (``.zarr``, any case)."""
    return name.lower().endswith(ZARR_SUFFIX)


def is_zarr_store(path: str | os.PathLike) -> bool:
    """Return True if ``path`` is a folder named like a Zarr store."""
    path = Path(path)
    return is_zarr_name(path.name) and path.is_dir()


def zarr_available() -> bool:
    """Return True if the ``zarr`` package can be imported."""
    try:
        _zarr()
    except ZarrUnavailableError:
        return False
    return True


def canonical_dtype(dtype: np.dtype) -> np.dtype:
    """Return the standard NumPy dtype with the same name, e.g. ``int64`` for ``longlong``.

    On Linux and macOS, NumPy has two 64-bit integer types (``long`` and ``long
    long``) that compare equal but are different classes; tifffile may return
    either, and zarr 3 only recognises the standard one.
    """
    return np.dtype(np.dtype(dtype).name)


@dataclass(frozen=True)
class NgffImage:
    """The full-resolution array of the first image in an OME-Zarr store.

    Attributes
    ----------
    array
        The level-0 zarr array (not read).
    axes
        One letter per dimension, as ``tifffile`` would label it (e.g. ``"TCZYX"``).
    version
        The OME-NGFF version from the metadata, or ``""`` if it is not stated.
    image_count
        Number of images in the store; more than one blocks processing.
    channel_names
        Channel labels from the ``omero`` metadata, without leading or trailing
        whitespace (:func:`read_channel_names`); empty when not given.
    channel_names_trimmed
        True when leading or trailing whitespace was removed from a label.
    raw_channel_names
        The labels exactly as read, untrimmed (:func:`raw_channel_names`); empty when not given.
    dataset_path
        Path of the level-0 array inside the store, e.g. ``"0"`` or ``"0/0"``.
    physical_sizes
        Level-0 size of one step along X, Y, Z and T with each axis's unit, from
        the OME-NGFF ``coordinateTransformations`` scale and axis units
        (:func:`.physical_sizes.ngff_physical_sizes`), in the form
        :func:`.physical_sizes.read_physical_sizes` gives for TIFF files; None
        where the metadata does not give them. A calibration given but malformed
        is never dropped silently: its sizes are None and
        :attr:`.PhysicalSizes.invalid` says what is wrong (issue #94).
    """

    array: Any
    axes: str
    version: str
    image_count: int
    channel_names: tuple[str | None, ...] = ()
    dataset_path: str = ""
    channel_names_trimmed: bool = False
    physical_sizes: PhysicalSizes = PhysicalSizes()
    raw_channel_names: tuple[str | None, ...] = ()

    @property
    def shape(self) -> tuple[int, ...]:
        """Shape of the level-0 array."""
        return tuple(int(n) for n in self.array.shape)

    @property
    def dtype(self) -> np.dtype:
        """Pixel type of the level-0 array, in native byte order."""
        return canonical_dtype(np.dtype(self.array.dtype).newbyteorder("="))

    @property
    def chunks(self) -> tuple[int, ...]:
        """Chunk shape of the level-0 array: the unit that is decoded at once."""
        return tuple(int(n) for n in self.array.chunks)


def open_ngff(path: str | os.PathLike) -> NgffImage:
    """Open the first image of an OME-Zarr store without reading its pixels.

    Raises
    ------
    ZarrUnavailableError
        If the ``zarr`` package is not installed.
    NgffError
        If the folder cannot be opened or has no usable OME-NGFF metadata.
    """
    prefix, group, meta, image_count = _image_group(path)
    return _level0(group, meta, prefix, image_count)


def ngff_level(path: str | os.PathLike, level: int) -> object | None:
    """Return the array of pyramid level ``level`` of the first image (not read), or None.

    None when the image has fewer levels. Raises as :func:`open_ngff`.
    """
    _, group, meta, _ = _image_group(path)
    datasets = ((meta.get("multiscales") or [{}])[0] or {}).get("datasets") or []
    if level >= len(datasets):
        return None
    return _child(group, str(datasets[level]["path"]), f"the level-{level} array")


def ngff_label_names(path: str | os.PathLike) -> tuple[str, ...]:
    """Return the names of the label images of the first image in an OME-Zarr store.

    They are listed in the ``labels`` group next to the image (OME-NGFF 0.4 and
    0.5), for example ``("cells", "nuclei")``. Empty when the image has no
    ``labels`` group.

    Raises
    ------
    ZarrUnavailableError
        If the ``zarr`` package is not installed.
    NgffError
        If the store cannot be opened or its ``labels`` metadata is malformed.
    """
    _, group, _, _ = _image_group(path)
    labels = _labels_group(group)
    if labels is None:
        return ()
    names = _ome_attrs(labels).get("labels")
    if not isinstance(names, list) or not all(isinstance(name, str) for name in names):
        raise NgffError("its labels group does not list its label images")
    return tuple(names)


def open_ngff_labels(path: str | os.PathLike, name: str | None = None) -> NgffImage:
    """Open level 0 of a label image of an OME-Zarr store without reading its pixels.

    Parameters
    ----------
    path
        The OME-Zarr image.
    name
        The label image, one of :func:`ngff_label_names`. May be None when the
        image has exactly one.

    Returns
    -------
    NgffImage
        The label image's level-0 array and axes; ``dataset_path`` is its path
        inside the store, e.g. ``"labels/cells/0"``.

    Raises
    ------
    ZarrUnavailableError
        If the ``zarr`` package is not installed.
    NgffError
        If the image has no label images, ``name`` is not one of them, or
        ``name`` is None and there are several.
    """
    prefix, group, _, _ = _image_group(path)
    names = ngff_label_names(path)
    if not names:
        raise NgffError("it has no label images (no labels group)")
    if name is None:
        if len(names) > 1:
            raise NgffError(f"it has several label images ({', '.join(names)}); choose one by name")
        name = names[0]
    if name not in names:
        raise NgffError(f"it has no label image {name!r}; its label images are {', '.join(names)}")
    labels = _labels_group(group)
    label_group = _child(labels, name, f"the label image {name!r} listed in its metadata")
    return _level0(label_group, _ome_attrs(label_group), f"{prefix}labels/{name}/", 1)


def _image_group(path: str | os.PathLike) -> tuple[str, Any, dict, int]:
    """Open a store and descend to its first image: ``(prefix, group, meta, image_count)``."""
    zarr = _zarr()
    path = Path(path)
    if (path / "zarr.json").exists() and _zarr_major() < 3:
        raise NgffError(
            "it is stored in Zarr format 3 (OME-NGFF 0.5), which needs zarr 3 "
            "(Python 3.11 or newer)"
        )
    try:
        group = zarr.open_group(str(path), mode="r")
    except Exception as exc:  # zarr raises many types for damaged or foreign folders
        said = metadata_problem("it cannot be opened as a Zarr group", exc)
        raise NgffError(said) from exc

    prefix = ""
    meta = _ome_attrs(group)
    image_count = 1
    if "plate" in meta:
        wells = meta["plate"].get("wells") or []
        if not wells:
            raise NgffError("the plate has no wells")
        prefix, group, meta, fields = _descend(group, wells[0]["path"])
        image_count = max(2, len(wells) * max(fields, 1))
    if "well" in meta:
        images = meta["well"].get("images") or []
        if not images:
            raise NgffError("the well has no images")
        sub, group, meta, _ = _descend(group, images[0]["path"])
        prefix = f"{prefix}{sub}"
        image_count = max(image_count, len(images))
    if "bioformats2raw.layout" in meta:
        series = sorted((k for k in group.group_keys() if k.isdigit()), key=int)
        if not series:
            raise NgffError("the bioformats2raw folder contains no image")
        sub, group, meta, _ = _descend(group, series[0])
        prefix = f"{prefix}{sub}"
        image_count = max(image_count, len(series))
    return prefix, group, meta, image_count


def _level0(group, meta: dict, prefix: str, image_count: int) -> NgffImage:  # noqa: ANN001
    """Describe level 0 of the multiscales image in ``group``."""
    multiscales = meta.get("multiscales")
    if not multiscales:
        raise NgffError("it has no OME-NGFF multiscales metadata")
    image_count = max(image_count, len(multiscales))
    first = multiscales[0]
    datasets = first.get("datasets") or []
    if not datasets:
        raise NgffError("its multiscales metadata lists no datasets")
    dataset_path = str(datasets[0]["path"])
    array = _child(group, dataset_path, f"the level-0 array {dataset_path!r}")
    if not hasattr(array, "shape"):  # zarr takes an empty .zarray for a group's
        said = f"the metadata of the level-0 array {dataset_path!r} gives no array"
        raise NgffError(f"{said}; {COPY_AGAIN}")
    version = str(meta.get("version") or first.get("version") or "")
    axes = ngff_axes(first.get("axes"), version)
    if len(axes) != len(array.shape):
        raise NgffError(f"its metadata names {len(axes)} axes but the array has {len(array.shape)}")
    omero = meta.get("omero") if isinstance(meta.get("omero"), dict) else {}
    raw_labels = [
        channel.get("label") if isinstance(channel, dict) else None
        for channel in omero.get("channels") or []
    ]
    for index, label in enumerate(raw_labels):
        # A label that is not text is malformed metadata: refuse rather than read the
        # channel as unnamed, which would hide it from the channel-name check (#37).
        if label is not None and not isinstance(label, str):
            raise NgffError(f"the label of channel {index} in its omero metadata is not text")
    labels, trimmed = read_channel_names(raw_labels)
    return NgffImage(
        array=array,
        axes=axes,
        version=version,
        image_count=image_count,
        channel_names=labels,
        channel_names_trimmed=trimmed,
        raw_channel_names=raw_channel_names(raw_labels),
        dataset_path=f"{prefix}{dataset_path}",
        physical_sizes=ngff_physical_sizes(first, axes),
    )


def _labels_group(group):  # noqa: ANN001, ANN202
    """Return the ``labels`` group next to an image, None without; an array there: NgffError."""
    try:
        labels = group["labels"]
    except KeyError:
        return None
    except Exception as exc:
        said = metadata_problem("the metadata of its labels group cannot be read", exc)
        raise NgffError(said) from exc
    if not hasattr(labels, "group_keys"):
        raise NgffError('"labels" is an array, not a group: its label images cannot be listed')
    return labels


def ngff_axes(axes: Any, version: str = "") -> str:  # noqa: ANN401
    """Translate OME-NGFF axis metadata into one-letter codes.

    ``axes`` is the ``multiscales[0]["axes"]`` entry: a list of objects with
    ``name`` and ``type`` (OME-NGFF 0.4 and 0.5) or of names (0.3). ``version``
    is the version the metadata state, read before the axes. Nothing is guessed
    (issue #73; owner decision, 2 November 2026): OME-NGFF 0.1 and 0.2 stores
    (:data:`REFUSED_VERSIONS`), whose metadata never name the axes, are refused,
    whatever they contain; OME-NGFF 0.3 to 0.5 require the axes, and a store that
    states another version or none does not say what its axes are: a store
    without axes is refused in every case.

    Raises
    ------
    NgffError
        If the version is 0.1 or 0.2, or the axes are not given, or are not a list.
    """
    if version in REFUSED_VERSIONS:
        raise NgffError(
            f"it is an OME-NGFF {version} store, whose metadata do not name its axes, so "
            "they are not guessed; re-save it as OME-NGFF 0.4 or later"
        )
    if not axes:
        raise NgffError(_no_axes_problem(version))
    if not isinstance(axes, list):
        raise NgffError("its axes metadata is not a list of axes")
    letters = []
    for axis in axes:
        name, kind = (
            (axis.get("name"), axis.get("type")) if isinstance(axis, dict) else (axis, None)
        )
        name = str(name or "").lower()
        kind = str(kind or "").lower()
        if kind == "time" or (not kind and name == "t"):
            letters.append("T")
        elif kind == "channel" or (not kind and name == "c"):
            letters.append("C")
        elif kind in ("space", "") and name in ("z", "y", "x"):
            letters.append(name.upper())
        else:
            letters.append("Q")
    return "".join(letters)


REFUSED_VERSIONS = ("0.1", "0.2")
"""The OME-NGFF versions that are refused: their metadata never name the axes (their
specification fixes them as ``t, c, z, y, x``), and no axis order is ever assumed (owner
decision, 2 November 2026)."""

AXES_REQUIRED_VERSIONS = ("0.3", "0.4", "0.5")
"""The OME-NGFF versions whose specification requires the multiscales ``axes`` field."""


def _no_axes_problem(version: str) -> str:
    """Return why a store whose metadata name no axes is refused, by the version it states."""
    if version in AXES_REQUIRED_VERSIONS:
        return (
            f"its OME-NGFF {version} multiscales metadata has no axes, which that version "
            "requires; add the axes (name and type of each dimension) to its metadata"
        )
    stated = f"states OME-NGFF version {version!r}" if version else "states no OME-NGFF version"
    return (
        f"it does not name its axes and {stated}, so what its axes are is not known; add "
        "the axes (name and type of each dimension) to its metadata"
    )


def read_selection(array: Any, selection: tuple) -> np.ndarray:  # noqa: ANN401
    """Read part of a zarr array as a NumPy array in native byte order.

    A zarr 3 array is read with threads of its own that have all ended when this returns
    (:func:`_read_with_own_threads`), so no buffer of the read outlives it (#354). The values
    are zarr's: the same coroutine reads the same chunks through the same codecs. zarr 2 reads
    in the calling thread. ``selection`` holds whole numbers and slices only: zarr's fancy and
    orthogonal selections are refused by zarr 3's ``getitem``. A large plane is read a few chunks
    at a time into the result (:func:`_batches`).

    Raises
    ------
    ZarrReadError
        If a part of the selection is damaged or cannot be read; its text says what to do.
    """
    with reading_pixels(array, selection):
        batches = _batches(array, selection)
        if len(batches) > 1:
            shape = [s.stop for s in batches[-1][0]]
            out = np.empty(shape, canonical_dtype(np.dtype(array.dtype).newbyteorder("=")))
            for where, part in batches:
                out[where] = read_stored(array, part)
            return out
        data = np.asarray(read_stored(array, selection))
    return data.astype(canonical_dtype(data.dtype.newbyteorder("=")), copy=False)


def _batches(array: Any, selection: tuple) -> list[tuple[tuple, tuple]]:  # noqa: ANN401
    """Split the read of a plane into boxes of whole chunks: where each goes, what it selects.

    A box holds at most :func:`.window_memory.zarr_batch` chunks: rows of chunks across the
    plane, or part of one row. Anything but a plane (two slices of step 1) is one box.
    """
    axes = [d for d, chosen in enumerate(selection) if isinstance(chosen, slice)]
    if len(axes) != 2 or any(selection[d].step not in (None, 1) for d in axes):
        return [((), selection)]
    (y0, y1), (x0, x1) = (selection[d].indices(array.shape[d])[:2] for d in axes)
    rows, cols = (array.chunks[d] for d in axes)
    down, across = -(-y1 // rows) - y0 // rows, -(-x1 // cols) - x0 // cols
    size = math.prod(array.chunks) * np.dtype(array.dtype).itemsize
    held = zarr_batch(down * across, size)
    if held >= down * across:
        return [((), selection)]
    boxes = []
    for a, b in _pieces(y0, y1, max(1, held // across) * rows, rows):
        for c, d in _pieces(x0, x1, min(held, across) * cols, cols):
            part = list(selection)
            part[axes[0]], part[axes[1]] = slice(a, b), slice(c, d)
            boxes.append(((slice(a - y0, b - y0), slice(c - x0, d - x0)), tuple(part)))
    return boxes


def _pieces(start: int, stop: int, size: int, chunk: int) -> list[tuple[int, int]]:
    """Cut ``start .. stop`` every ``size`` pixels, counted from the first chunk's own start."""
    edges = range(start // chunk * chunk, stop, size)
    return [(max(edge, start), min(edge + size, stop)) for edge in edges]


def read_stored(array: object, selection: tuple) -> object:
    """Return what zarr gives for a selection, in the stored byte order (:func:`read_selection`)."""
    if _zarr_major() >= 3:
        return _read_with_own_threads(array.async_array.getitem(selection))
    return array[selection]


def without_coalescing(image: NgffImage) -> NgffImage:
    """Return ``image`` with an array whose reads fetch only the chunks they decode (#569).

    Recent zarr 3 releases merge the byte ranges of a shard's chunks that lie within the array's
    ``sharding_coalesce_max_gap_bytes`` of each other (1 MiB by default) into one fetch. A
    read of part of a shard then holds the stored bytes of the chunks between those it decodes
    (with Morton order, most of a band's row of shards), which no estimate from the header
    bounds. With a gap of 0 only ranges that touch are merged: the same chunks are fetched and
    decoded, so the values are the same. Arrays whose zarr has no such setting (zarr 2, older
    zarr 3) are returned unchanged.
    """
    config = getattr(getattr(image.array, "async_array", None), "config", None)
    if not hasattr(config, "sharding_coalesce_max_gap_bytes"):
        return image
    gapless = image.array.with_config({"sharding_coalesce_max_gap_bytes": 0})
    return replace(image, array=gapless)


def _run_on_own_loop(coroutine: Coroutine[object, object, object]) -> object:
    """Run ``coroutine`` on a new event loop of this thread with a pool of its own; end both.

    The pool has as many workers as zarr's own (its ``threading.max_workers``, or Python's
    default), and its threads are joined before this returns.
    """
    workers = _zarr().config.get("threading.max_workers", None)
    pool = ThreadPoolExecutor(max_workers=workers, thread_name_prefix="morphobricks-zarr-read")
    loop = asyncio.new_event_loop()
    try:
        loop.set_default_executor(pool)
        return loop.run_until_complete(coroutine)
    finally:
        _end_tasks(loop)
        loop.close()
        pool.shutdown(wait=True)


def _end_tasks(loop: asyncio.AbstractEventLoop) -> None:
    """End the tasks a failed read leaves behind (the other chunks'), as ``asyncio.run`` does.

    Without it, Python prints "Task was destroyed but it is pending!" for each of them.
    """
    left = asyncio.all_tasks(loop)
    for task in left:
        task.cancel()
    if left:
        loop.run_until_complete(asyncio.gather(*left, return_exceptions=True))


def _read_with_own_threads(coroutine: Coroutine[object, object, object]) -> object:
    """Run a zarr 3 read coroutine so that every thread it used has ended when it returns (#354).

    ``Array.__getitem__`` runs the read on zarr's event-loop thread, and the store's reads and
    the codecs' decodes in a pool of worker threads shared by every read
    (``asyncio.to_thread``). A worker still refers to the call it ran (its arguments and its
    result: a chunk's compressed bytes, its decoded bytes) after the awaiting coroutine has
    gone on, until the worker thread is scheduled again. When the CPU is busy a worker can be held
    there while the reads go on, so buffers of a read that has returned are still alive while
    the next one decodes; how many depends on the scheduler and the pool's size, so no
    estimate made before a read bounds them. Here the read runs on a private event loop in
    this thread with a private pool, and the pool's threads are joined before the result is
    returned: while the read runs, every buffer alive belongs to its own chunks; once it
    returns, none is. Chunks are still fetched and decoded concurrently, as zarr does (up to
    its ``async.concurrency``). In a thread whose own event loop is running (a notebook), the
    private loop runs in a new thread, joined before the result is returned.
    """
    try:
        asyncio.get_running_loop()
    except RuntimeError:
        return _run_on_own_loop(coroutine)
    done: list[object] = []
    failed: list[BaseException] = []

    def run() -> None:
        try:
            done.append(_run_on_own_loop(coroutine))
        except BaseException as exc:  # noqa: BLE001  (re-raised in the calling thread)
            failed.append(exc)

    thread = threading.Thread(target=run, name="morphobricks-zarr-read")
    thread.start()
    thread.join()
    if failed:
        raise failed[0]
    return done[0]


# zarr 2 / 3 ---------------------------------------------------------------------------


def _zarr():  # noqa: ANN202
    try:
        import zarr
    except ImportError as exc:
        raise ZarrUnavailableError(
            "OME-Zarr needs the zarr package. Install it with: "
            'pip install "morphobricks-preprocessing[zarr]"'
        ) from exc
    return zarr


def _zarr_major() -> int:
    return int(_zarr().__version__.split(".")[0])


def _child(group: Mapping[str, _Node], path: str, what: str) -> _Node:
    """Return the array or group at ``path``; ``what`` names it in the refusals."""
    try:
        return group[path]
    except KeyError as exc:
        raise NgffError(f"{what} is missing, or its metadata is incomplete") from exc
    except Exception as exc:  # damaged metadata: zarr raises many types, none naming a file
        raise NgffError(metadata_problem(f"the metadata of {what} cannot be read", exc)) from exc


def _ome_attrs(group) -> dict:  # noqa: ANN001
    """Return the OME metadata of a group (nested under ``"ome"`` in OME-NGFF 0.5).

    Raises
    ------
    NgffError
        If they cannot be read: zarr 2 reads a group's attributes only here.
    """
    try:
        attrs = dict(group.attrs)
    except Exception as exc:  # damaged metadata: zarr raises many types, none naming a file
        where = f" of {group.path!r}" if getattr(group, "path", "") else ""
        said = metadata_problem(f"the metadata{where} cannot be read", exc)
        raise NgffError(said) from exc
    ome = attrs.get("ome")
    return dict(ome) if isinstance(ome, dict) else attrs


def _descend(group, path: str):  # noqa: ANN001, ANN202
    child = _child(group, path, f"the image {path!r} listed in its metadata")
    meta = _ome_attrs(child)
    fields = len((meta.get("well") or {}).get("images") or [])
    return f"{path}/", child, meta, fields
