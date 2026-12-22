"""The inspection outputs of ``tissue-mask`` (Spec ADR 0015 I1, I2; roadmap B3).

``RunInputs.he_tissue_mask(..., inspection=...)`` writes, with each mask it publishes, what
the run read and made, through the shared writer (:class:`.inspection_output.InspectionWriter`,
contract §23, §24), with the ``inspection`` setting (``"thumbnails"`` by default, ``"none"``,
``"full"``):

- **The inventory** (:func:`declaration`, I1a): ``input``, the RGB plane as read, one picture
  per channel (``colour_scale`` ``"measured"``, limits 0 and 255); ``tissue``, the mask (the kept
  pixels, a boolean region) drawn over each input channel; and, once an image, the two stain
  maps and what the mask leaves out (:mod:`.he_tissue_shown`). None is declared ``full``: the
  full-resolution region is the mask file itself, and the stain maps are not written at full
  resolution, so ``"full"`` writes the same pictures as ``"thumbnails"``. ``"none"`` renders and
  writes nothing.
- **Where.** ``<masks folder>/<output mask ID>/inspection/<image key>/``: ADR 0015 I1's
  ``<output>/inspection/<image key>/``, where ``<output>`` is what this command writes, the
  mask-type folder (never the run folder, which a generated mask leaves unchanged: IC5). One
  ``inspection/`` with one ``inspection.json`` holds the pictures of every image of the mask ID
  (:func:`folder_of`): ``<image key>/input.<channel>.png``, ``<image key>/tissue.<channel>.png``.
  Mask discovery skips it (``inspection/`` directly in a type folder, holding
  ``inspection.json``), so the masks step never reads it.
- **From what the run measured** (I1): the whole-plane route reduces the plane and the mask it
  holds; the tiled route reduces each channel's row bands as its source passes read them, and
  the mask by windows of the file it wrote and checked, before publication. Both give the same
  bytes (the reduction is the same for any block-aligned windows, contract §23).
- **Publication, image by image.** An image's pictures are written under a hidden temporary name
  in the masks folder (skipped by discovery) and checked (IC1) before its mask is published, then
  moved into ``inspection/`` once the mask is (:mod:`.inspection_append`); a failure before that
  removes them. The folder therefore holds the images written so far, in any order and over any
  number of runs. A mask that is reused keeps the inspection it was written with (owner answer 3;
  :func:`kept_note` says so when another is asked).
- **Whose folder.** Pictures are added only to an ``inspection/`` that is exactly what
  ``tissue-mask``'s ``inspection.json`` in it names; anything else is refused before any read and
  never removed (:func:`check_ready`).
"""

from __future__ import annotations

import functools
import os
import secrets
import shutil
from collections.abc import Callable, Iterable, Iterator, Mapping
from dataclasses import dataclass
from pathlib import Path
from typing import TYPE_CHECKING, Any, TypeVar

import numpy as np

from .entry_declaration import EntryDeclaration, read_declaration
from .he_tissue_rule import component_names
from .he_tissue_shown import (
    EOSIN,
    EXCLUDED,
    GREEN,
    HEMATOXYLIN,
    SHOWN,
    Sums,
    plane_shown,
    shown_pictures,
)
from .inspection_append import HeldFolder, check_room, drop_pending, put_image, read_folder
from .inspection_inventory import (
    FILE,
    MODES,
    NONE,
    SETTING_DECLARATION,
    SETTING_KEY,
    THUMBNAILS,
    expected_files,
)
from .inspection_output import ImageKey, InspectionError, InspectionWriter
from .inspection_reduce import Reduced, reduce_array, reduce_windows, thumbnail_grid
from .inspection_render import MEASURED
from .mask_lineage import INSPECTION_FOLDER, TEMP_SUFFIX, staging_prefix

if TYPE_CHECKING:
    from .he_tissue_mask import TissueMaskPreview
    from .he_tissue_reuse import BatchChecks
    from .run_inputs import Fov, RunInputs

BRICK = "tissue-mask"
"""The ``brick`` of ``inspection.json``: preprocessing's ``tissue-mask`` producer."""
LIMITS = (0.0, 255.0)
"""The input's channels are drawn as measured: 8-bit values, 0 black, 255 white."""
INVENTORY = {
    "input": {"kind": "input", "channels": {"from_folder": "channel_ids"}},
    "tissue": {"kind": "region", "channels": {"from_folder": "channel_ids"}},
    **SHOWN,
}
"""What ``tissue-mask`` shows, in the shared inventory grammar (contract §24)."""
_T = TypeVar("_T")


@functools.cache
def declaration() -> EntryDeclaration:
    """Return ``tissue-mask``'s declaration: the ``inspection`` setting and its inventory."""
    setting = {
        **SETTING_DECLARATION,
        "help": "the pictures written with each tissue mask",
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
    """Return the inspection folder of a mask's type folder, relative to the masks folder."""
    return f"{relative.split('/', 1)[0]}/{INSPECTION_FOLDER}"


def pictures_of(found: Fov, relative: str) -> str:
    """Return the folder of one image's pictures, relative to the masks folder."""
    return f"{folder_of(relative)}/{ImageKey(found.key).path}"


def check_ready(
    run: RunInputs,
    found: Fov,
    relative: str,
    mode: str,
    *,
    new: bool,
    checks: BatchChecks | None = None,
) -> None:
    """Refuse, before any pixel is read, an inspection that cannot be written for this mask.

    What a stopped call left in the inspection folder is removed first
    (:func:`.inspection_append.drop_pending`), for a reused mask too. A batch of images
    (``checks``) reads the folder once.

    Raises
    ------
    ValueError
        An image key the writer cannot name (contract §24); or, for a mask not yet written: an
        image in a folder named ``inspection``, whose masks would be in the inspection folder;
        an inspection folder that is not exactly what ``tissue-mask`` wrote, or was written with
        another ``inspection``; or, for this image, anything but exactly the pictures
        ``tissue-mask`` writes for it (they are replaced once the mask is published again, and
        refused with ``"none"``: they would stay beside a mask they do not show). Nothing else
        is ever removed.
    """
    folder = run.masks_root / folder_of(relative)
    if mode == NONE:
        _check_none(folder, found, relative, new=new, checks=checks)
        return
    try:
        key = ImageKey(found.key)
    except InspectionError as exc:
        raise ValueError(
            f"{found.relative_path}: its inspection pictures cannot be named ({exc}). Write the "
            'mask with inspection = "none" (--inspection none), or rename the folders or image.'
        ) from None
    if not new:
        _settled(folder, checks)
        return
    if _inside(relative):
        raise ValueError(
            f"{found.relative_path} is in a folder named {INSPECTION_FOLDER}, where tissue-mask "
            f"puts its pictures ({folder_of(relative)}). Write the masks of this mask ID with "
            'inspection = "none" (--inspection none), or rename the folder.'
        )
    try:
        check_room(_held(folder, checks), folder, key, mode, _pictures_names(found))
    except InspectionError as exc:
        raise ValueError(
            f"{folder_of(relative)} is already in the masks folder and is not exactly an "
            f"inspection folder tissue-mask wrote, with room for {found.relative_path}: {exc}. "
            "Nothing in it is overwritten. Move it away, write the mask with the inspection it "
            "was written with or none, or write it under another output mask ID."
        ) from None


def _held(folder: Path, checks: BatchChecks | None) -> HeldFolder | None:
    """Return what the inspection folder holds, without what a stopped call left in it."""
    return drop_pending(folder, BRICK) if checks is None else checks.inspection(folder, BRICK)


def _settled(folder: Path, checks: BatchChecks | None) -> None:
    """Remove what a stopped call left in the folder, for a call that adds nothing to it.

    A folder that is not exactly ``tissue-mask``'s is left as it is: such a call needs nothing
    of it, so it is refused only to a call that adds pictures.
    """
    try:
        _held(folder, checks)
    except InspectionError:
        return


def _inside(relative: str) -> bool:
    """Return True when a mask's path goes through its type's inspection folder."""
    parts = relative.split("/")
    return len(parts) > 2 and parts[1].casefold() == INSPECTION_FOLDER


def _check_none(
    folder: Path, found: Fov, relative: str, *, new: bool, checks: BatchChecks | None
) -> None:
    """Refuse a new mask written with ``"none"`` that the inspection folder would hide or belie."""
    if not new:
        _settled(folder, checks)
        return
    if _inside(relative) and (folder / FILE).is_file():
        raise ValueError(
            f"{found.relative_path} is in a folder named {INSPECTION_FOLDER}, and "
            f"{folder_of(relative)} holds tissue-mask's pictures: the mask would not be found "
            "there. Write it under another output mask ID, or rename the folder."
        )
    _settled(folder, checks)
    if _pictured(folder, found):  # in a folder that is not exactly tissue-mask's too
        raise ValueError(
            f"{pictures_of(found, relative)} holds the pictures of an earlier mask of "
            f'{found.relative_path}, and inspection = "none" writes no new ones. Remove that '
            "folder, or write the mask with the inspection it was written with."
        )


def _pictures_names(found: Fov) -> frozenset[str]:
    """Return the pictures tissue-mask writes for ``found``, relative to the inspection folder."""
    key = ImageKey(found.key).path
    return frozenset(
        f"{key}/{name}"
        for name in expected_files(
            declaration().inspection, THUMBNAILS, {}, found.channel_ids, lambda _source: ()
        )
    )


@dataclass(frozen=True)
class Pictures:
    """What one run measured, reduced for its thumbnails: each channel as read, and the mask.

    ``shown`` holds the sums of what the rule saw and left out (:mod:`.he_tissue_shown`).
    """

    channels: tuple[Reduced, ...]
    mask: Reduced
    shown: Sums


def whole_plane_pictures(computed: TissueMaskPreview) -> Pictures:
    """Return the pictures of a plane and a mask held whole (the whole-plane route)."""
    return Pictures(
        reduce_array(computed.rgb, axes="CYX"),
        reduce_array(computed.components.keep)[0],
        plane_shown(computed.rgb, computed.E, computed.H, computed.components),
    )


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
    run: RunInputs, found: Fov, line: Mapping[str, Any], mode: str, pictures: Callable[[], Pictures]
) -> Path | None:
    """Write and check (IC1) a mask's inspection folder under a hidden temporary name.

    ``line`` is the lineage record the mask is published with, its digests known: each picture's
    ``source`` is taken from it (:func:`sources`). ``pictures`` is called only when something is
    written. Returns the temporary folder, or None with ``"none"``; on any failure it is removed.
    """
    if mode == NONE:
        return None
    prefix = staging_prefix(line["output"]["path"])
    staged = run.masks_root / f"{prefix}{secrets.token_hex(8)}{TEMP_SUFFIX}"
    os.mkdir(staged)  # hidden: discovery skips it; the umask's mode, as the masks folder's files
    try:
        writer = InspectionWriter(staged, declaration(), {SETTING_KEY: mode}, inputs=run)
        _write(writer, found, line, pictures())
    except BaseException:
        shutil.rmtree(staged, ignore_errors=True)
        raise
    return staged


def sources(line: Mapping[str, Any]) -> dict[str, dict[str, object]]:
    """Return the ``source`` of each item's pictures, from the mask's lineage line.

    The digests say which pixels they show: a reused mask's pictures are its own only when their
    sources are those of its line (:func:`kept_note`).
    """
    source, output, rule = line["source"], line["output"], line["rule"]
    image = {
        "image": source["image"],
        "plane": {"t": 0, "z": 0},
        "image_sha256": source["content_sha256"],
    }
    mask = {
        "mask": output["mask_id"],
        "path": output["path"],
        "rule": f"{rule['id']}_v{rule['version']}",
        "mask_sha256": output["content_sha256"],
    }
    stain = {**image, "rule": mask["rule"]}
    excluded = {**mask, **image, "channel_index": GREEN, "regions": list(component_names(rule))}
    return {
        "input": image,
        "tissue": {**mask, **image},
        HEMATOXYLIN: stain,
        EOSIN: stain,
        EXCLUDED: excluded,
    }


def _write(
    writer: InspectionWriter, found: Fov, line: Mapping[str, Any], pictures: Pictures
) -> None:
    """Write the pictures with a legend, then each channel's, then ``inspection.json``."""
    key, source = ImageKey(found.key), sources(line)
    for item, render in shown_pictures(pictures.shown, line["rule"]).items():
        writer.keyed(key, item, render, source=source[item])  # first: each frees its sums
    for channel, reduced in zip(found.channel_ids, pictures.channels, strict=True):
        writer.channel(key, "input", reduced, source=source["input"], colour_scale=MEASURED,
                       limits=LIMITS, channel=channel)  # fmt: skip
        writer.overlay(key, "tissue", reduced, [pictures.mask], source=source["tissue"],
                       colour_scale=MEASURED, limits=LIMITS, channel=channel)  # fmt: skip
    writer.finish([key])


def published(
    run: RunInputs,
    found: Fov,
    relative: str,
    staged: list[Path | None],
    publish: Callable[[], _T],
    checks: BatchChecks | None = None,
) -> _T:
    """Publish the mask with ``publish``, then its staged pictures in the inspection folder.

    ``staged`` holds the folder :func:`stage` wrote, before ``publish`` or while it runs (the
    tiled route stages it once the mask is written). A failure before the mask is published
    removes it (nothing is left). A batch of images (``checks``) keeps what the folder then holds.

    Raises
    ------
    OSError
        When the pictures cannot be put in place once the mask is published: the mask stays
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
            held = None if checks is None else checks.inspection(target, BRICK)
            held = put_image(folder, target, BRICK, ImageKey(found.key), held)
        except (OSError, InspectionError) as exc:
            raise OSError(
                f"{relative} was published, but its pictures could not be put in "
                f"{folder_of(relative)} ({exc}); they are left at {folder}."
            ) from exc
        if checks is not None:
            checks.held = held
    return result


def kept_note(
    run: RunInputs,
    found: Fov,
    line: Mapping[str, Any],
    requested: str,
    checks: BatchChecks | None = None,
) -> str | None:
    """Return what a reused mask says of its pictures, None when they are those asked for.

    The mask keeps the inspection it was written with (owner answer 3 of ADR 0015). ``line`` is
    its lineage record: pictures that are not of this mask (its publication stopped before they
    replaced an earlier mask's) are said to be so, whatever was asked.
    """
    relative = line["output"]["path"]
    folder = run.masks_root / folder_of(relative)
    if not _pictured(folder, found):  # "none", or pictures removed or never put in place: unknown
        if requested == NONE:
            return None
        return (
            f"{relative} is reused as it is and has no inspection pictures in "
            f'{folder_of(relative)} (written with inspection = "none", or its pictures were '
            f'removed or never put in place); for inspection = "{requested}", write the mask '
            "under another output mask ID."
        )
    where = pictures_of(found, relative)
    try:
        held = read_folder(folder, BRICK) if checks is None else _held(folder, checks)
    except InspectionError as exc:
        return (
            f"{relative} is reused as it is. {where} holds pictures, but whether they are of this "
            f"mask cannot be checked: {folder_of(relative)} is not exactly an inspection folder "
            f"tissue-mask wrote ({exc})."
        )
    expected = sources(line)
    if any(
        entry["source"] != expected.get(entry["item"])
        for name, entry in held.record["files"].items()
        if name in held.images.get(ImageKey(found.key).path, ())
    ):
        return (
            f"{relative} is reused as it is, but the pictures in {where} are of an earlier mask, "
            "not of this one (it was published, and its pictures were not put in place). Remove "
            "that folder; for pictures of this mask, write it under another output mask ID."
        )
    kept = held.record["inspection"]
    if kept == requested:
        return None
    return (
        f'{relative} was written with inspection = "{kept}" and is reused as it is; for '
        f'inspection = "{requested}", write the mask under another output mask ID.'
    )


def _pictured(folder: Path, found: Fov) -> bool:
    """Return True when a picture of the image is in the folder, whoever the folder is."""
    try:
        return any(os.path.lexists(folder / name) for name in _pictures_names(found))
    except InspectionError:  # an image whose pictures cannot be named has none
        return False
