"""The inspection outputs of ``tissue-mask`` (Spec ADR 0015 I1, I2; roadmap B3).

``RunInputs.he_tissue_mask(..., inspection=...)`` writes, beside each mask it publishes, what
the run read and made, through the shared writer (:class:`.inspection_output.InspectionWriter`,
contract §23, §24), with the ``inspection`` setting (``"thumbnails"`` by default, ``"none"``,
``"full"``):

- **The inventory** (:func:`declaration`, I1a): ``input``, the RGB plane as read, one picture
  per channel (``colour_scale`` ``"measured"``, limits 0 and 255); ``tissue``, the mask (the kept
  pixels, a boolean region) drawn over each input channel. Neither is declared ``full``: the
  full-resolution region is the mask file itself, so ``"full"`` writes the same pictures as
  ``"thumbnails"``. ``"none"`` renders and writes nothing.
- **Where.** ``<masks folder>/<output mask ID>/<the image's folders>/<position ID>.inspection/``,
  beside the mask ``<position ID>.tif``: one inspection folder per mask, since masks of one ID are
  written image by image (a retry adds the images not yet written). Inside it, the writer's
  layout: ``inspection.json`` and ``<image key>/input.<channel>.png``,
  ``<image key>/tissue.<channel>.png``. Mask discovery skips such a folder (one holding
  ``inspection.json`` whose name ends ``.inspection``), so the masks step never reads it.
- **From what the run measured** (I1): the whole-plane route reduces the plane and the mask it
  holds; the tiled route reduces each channel's row bands as its source passes read them, and
  the mask by windows of the file it wrote and checked, before publication. Both give the same
  bytes (the reduction is the same for any block-aligned windows, contract §23).
- **Publication.** The folder is written under a hidden temporary name in the masks folder
  (skipped by discovery) and checked (IC1) before the mask is published, then renamed into place
  once the mask is; a failure before that removes it. A mask that is reused keeps the
  inspection it was written with (owner answer 3; :func:`kept_note` says so when another is
  asked).
"""

from __future__ import annotations

import functools
import json
import os
import secrets
import shutil
from collections.abc import Callable, Iterable, Iterator
from dataclasses import dataclass
from pathlib import Path
from typing import TYPE_CHECKING, TypeVar

import numpy as np

from .entry_declaration import EntryDeclaration, read_declaration
from .inspection_inventory import (
    FILE,
    MODES,
    NONE,
    SETTING_DECLARATION,
    SETTING_KEY,
)
from .inspection_output import ImageKey, InspectionError, InspectionWriter
from .inspection_reduce import Reduced, reduce_array, reduce_windows, thumbnail_grid
from .inspection_render import MEASURED
from .mask_lineage import INSPECTION_SUFFIX, TEMP_SUFFIX, staging_prefix

if TYPE_CHECKING:
    from .run_inputs import Fov, RunInputs

BRICK = "tissue-mask"
"""The ``brick`` of ``inspection.json``: preprocessing's ``tissue-mask`` producer."""
SUFFIX = INSPECTION_SUFFIX
"""The ending of a mask's inspection folder, beside the mask (``<position ID>.inspection``)."""
LIMITS = (0.0, 255.0)
"""The input's channels are drawn as measured: 8-bit values, 0 black, 255 white."""
INVENTORY = {
    "input": {"kind": "input", "channels": {"from_folder": "channel_ids"}},
    "tissue": {"kind": "region", "channels": {"from_folder": "channel_ids"}},
}
"""What ``tissue-mask`` shows, in the shared inventory grammar (contract §24)."""
_T = TypeVar("_T")


@functools.cache
def declaration() -> EntryDeclaration:
    """Return ``tissue-mask``'s declaration: the ``inspection`` setting and its inventory."""
    setting = {
        **SETTING_DECLARATION,
        "help": "the pictures written beside each tissue mask",
        "unit": "",
    }
    return read_declaration(BRICK, {"common": {}}, {SETTING_KEY: setting, "inspection": INVENTORY})


def check_mode(mode: object) -> str:
    """Return the ``inspection`` value, refusing one that is not of :data:`MODES`.

    Raises
    ------
    ValueError
        Naming the three values.
    """
    if not isinstance(mode, str) or mode not in MODES:
        raise ValueError(f"inspection is one of {', '.join(MODES)}, not {mode!r}")
    return mode


def folder_of(relative: str) -> str:
    """Return a mask's inspection folder, relative to the masks folder."""
    return relative.rsplit(".", 1)[0] + SUFFIX


def check_ready(run: RunInputs, found: Fov, relative: str, mode: str, *, new: bool) -> None:
    """Refuse, before any pixel is read, an inspection that cannot be written for this mask.

    Raises
    ------
    ValueError
        An image key the writer cannot name (contract §24), or, for a mask not yet written,
        anything but a leftover inspection folder where its inspection folder goes. A leftover
        (:func:`_leftover`: exactly the pictures ``tissue-mask`` writes for this image and its
        ``inspection.json``) is replaced once the mask is published again; nothing else is ever
        removed.
    """
    if mode == NONE:
        return
    try:
        ImageKey(found.key)
    except InspectionError as exc:
        raise ValueError(
            f"{found.relative_path}: its inspection pictures cannot be named ({exc}). Write the "
            'mask with inspection = "none" (--inspection none), or rename the folders or image.'
        ) from None
    target = run.masks_root / folder_of(relative)
    if new and os.path.lexists(target) and not _leftover(target, _entries_of(found)):
        raise ValueError(
            f"{folder_of(relative)} is already in the masks folder and is not exactly an "
            "inspection folder tissue-mask wrote (its pictures and inspection.json, nothing "
            "else); it is never overwritten. Move it away, or write the mask under another "
            "output mask ID."
        )


def _entries_of(found: Fov) -> frozenset[str]:
    """Return every file and folder of the inspection folder tissue-mask writes for ``found``."""
    key = ImageKey(found.key).path
    names = {f"{key}/{item}.{channel}.png" for item in INVENTORY for channel in found.channel_ids}
    parts = key.split("/")
    folders = {"/".join(parts[: n + 1]) for n in range(len(parts))}
    return frozenset({FILE, *names, *folders})


def _entries(folder: Path) -> frozenset[str] | None:
    """Return the relative paths of everything in ``folder``, None if any is a link."""
    found = set()
    for path in folder.rglob("*"):
        if path.is_symlink() or not (path.is_file() or path.is_dir()):
            return None
        found.add(path.relative_to(folder).as_posix())
    return frozenset(found)


def _leftover(target: Path, expected: frozenset[str] | None) -> bool:
    """Return True for a real folder holding exactly ``expected`` with tissue-mask's record."""
    record = target / FILE
    if target.is_symlink() or not target.is_dir() or record.is_symlink() or not record.is_file():
        return False
    if expected is None or _entries(target) != expected:
        return False
    try:
        return json.loads(record.read_text("utf-8")).get("brick") == BRICK
    except (OSError, ValueError, AttributeError):
        return False


@dataclass(frozen=True)
class Pictures:
    """What one run measured, reduced for its thumbnails: each channel as read, and the mask."""

    channels: tuple[Reduced, ...]
    mask: Reduced


def whole_plane_pictures(pixels: np.ndarray, keep: np.ndarray) -> Pictures:
    """Return the pictures of a plane and a mask held whole (the whole-plane route)."""
    return Pictures(reduce_array(pixels, axes="CYX"), reduce_array(keep.astype(bool))[0])


def aligned_bands(
    shape: tuple[int, int], bands: Iterable[tuple[int, np.ndarray]]
) -> Iterator[tuple[tuple[int, int, int, int], np.ndarray]]:
    """Regroup full-width row bands ``(y0, rows)`` into windows the thumbnail grid accepts.

    A window ends on a multiple of the grid's factor, or at the plane's last row, so that no
    block is split (contract §23); at most one band and one factor of rows are held.
    """
    factor = thumbnail_grid(shape).factor
    height, width = shape
    held: list[np.ndarray] = []
    start = count = 0
    for _y0, band in bands:
        held.append(band)
        count += band.shape[0]
        end = start + count
        cut = end if end == height else end // factor * factor
        if cut > start:
            joined = np.concatenate(held) if len(held) > 1 else held[0]
            yield (start, cut, 0, width), joined[: cut - start]
            held = [joined[cut - start :]] if end > cut else []
            start, count = cut, end - cut


def reduced_channel(shape: tuple[int, int], bands: Iterable[tuple[int, np.ndarray]]) -> Reduced:
    """Reduce one channel from its row bands, consuming them in order (the tiled route)."""
    return reduce_windows(shape, aligned_bands(shape, bands))[0]


def stage(
    run: RunInputs,
    found: Fov,
    relative: str,
    rule: str,
    mode: str,
    pictures: Callable[[], Pictures],
) -> Path | None:
    """Write and check (IC1) a mask's inspection folder under a hidden temporary name.

    ``pictures`` is called only when something is written. Returns the temporary folder, or
    None with ``"none"``; on any failure it is removed.
    """
    if mode == NONE:
        return None
    name = f"{staging_prefix(relative)}{secrets.token_hex(8)}{TEMP_SUFFIX}"
    staged = run.masks_root / name
    os.mkdir(staged)  # hidden: discovery skips it; the umask's mode, as the masks folder's files
    try:
        _write(InspectionWriter(staged, declaration(), {SETTING_KEY: mode}, inputs=run), found,
               relative, rule, pictures())  # fmt: skip
    except BaseException:
        shutil.rmtree(staged, ignore_errors=True)
        raise
    return staged


def _write(
    writer: InspectionWriter, found: Fov, relative: str, rule: str, pictures: Pictures
) -> None:
    """Write the ``input`` and ``tissue`` pictures of each channel, then ``inspection.json``."""
    key = ImageKey(found.key)
    image = {"image": found.relative_path, "plane": {"t": 0, "z": 0}}
    mask = {"mask": relative.split("/", 1)[0], "path": relative, "rule": rule, **image}
    for channel, reduced in zip(found.channel_ids, pictures.channels, strict=True):
        writer.channel(key, "input", reduced, source=image, colour_scale=MEASURED,
                       limits=LIMITS, channel=channel)  # fmt: skip
        writer.overlay(key, "tissue", reduced, [pictures.mask], source=mask,
                       colour_scale=MEASURED, limits=LIMITS, channel=channel)  # fmt: skip
    writer.finish([key])


def published(
    run: RunInputs, relative: str, staged: list[Path | None], publish: Callable[[], _T]
) -> _T:
    """Publish the mask with ``publish``, then its staged inspection folder beside it.

    ``staged`` holds the folder :func:`stage` wrote, before ``publish`` or while it runs (the
    tiled route stages it once the mask is written). A failure before the mask is published
    removes it (nothing is left).

    Raises
    ------
    OSError
        When the folder cannot be renamed into place once the mask is published: the mask stays
        published (its retry is a no-op), and the message names the folder left behind.
    """
    try:
        result = publish()
    except BaseException:
        for folder in staged:
            if folder is not None:
                shutil.rmtree(folder, ignore_errors=True)
        raise
    for folder in staged:
        if folder is None:
            continue
        target = run.masks_root / folder_of(relative)
        try:
            if os.path.lexists(target):
                if not _leftover(target, _entries(folder)):
                    raise FileExistsError(f"{target} appeared meanwhile")
                shutil.rmtree(target)  # the pictures of a mask no longer there (check_ready)
            os.rename(folder, target)
        except OSError as exc:
            raise OSError(
                f"{relative} was published, but its inspection folder could not be put beside it "
                f"({exc}); it is left at {folder}."
            ) from exc
    return result


def kept_note(run: RunInputs, relative: str, requested: str) -> str | None:
    """Return what a reused mask says when it was written with another ``inspection``.

    The mask keeps the inspection it was written with (owner answer 3 of ADR 0015).
    """
    record = run.masks_root / folder_of(relative) / FILE
    if not record.is_file():  # "none", or pictures removed or never put in place: unknown
        if requested == NONE:
            return None
        return (
            f"{relative} is reused as it is and has no inspection folder beside it (written "
            'with inspection = "none", or its pictures were removed or never put in place); '
            f'for inspection = "{requested}", write the mask under another output mask ID.'
        )
    kept = json.loads(record.read_text("utf-8"))["inspection"]
    if kept == requested:
        return None
    return (
        f'{relative} was written with inspection = "{kept}" and is reused as it is; for '
        f'inspection = "{requested}", write the mask under another output mask ID.'
    )
