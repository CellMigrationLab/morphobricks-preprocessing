"""The Z-stacks' orientation pictures on the report page (design ``html-report.md`` section 7a).

The run makes them in its one read of every plane (:mod:`.volume_pictures`) and gives them to
its page here (:func:`run_pictures`), within the page's own limits
(:mod:`.report_page_pictures`): one Z-stack per condition first, then the others by path, each
with all its pictures or none. The more pictures there are, the smaller each may be
(:func:`_share`); one over its size is reduced again, for display only.

The mask step writes the page again without a run. Reading every plane again for a picture is
not worth it, and the pictures are in no output file but the page: :func:`kept_pictures` takes
them from the page being replaced, only when it names the same run manifest and each PNG has
the SHA-256 the page lists. One drawn with a mask file that was refused, or that is no longer
the file the run recorded, is not kept. Pure: bytes and text in, no file is read.
"""

from __future__ import annotations

import base64
import binascii
import hashlib
import json
import math
import re
from collections.abc import Iterable, Mapping
from dataclasses import replace
from typing import Protocol

import numpy as np

from .inspection_reduce import Grid, reduce_on
from .inspection_render import OVERLAY_PALETTE
from .manifest_files import FileEntry
from .manifest_volume import VOLUME
from .plane_copies import copies_data, copies_of
from .preview_render import png_bytes, png_pixels
from .report_kit import MANIFEST_META
from .report_page_model import (
    REFUSED,
    DrawnMask,
    MaskPage,
    PageInputs,
    Picture,
    Shot,
    StackPicture,
    StackPictures,
    scrub,
)
from .report_page_size import pixel_micrometres
from .volume_pictures import MIDDLE, NEAREST_MASK

LEAST_PNG = 20_000
"""Bytes one picture keeps when room is shared by every Z-stack: smaller, it shows little."""
LEAST_FIRST_PNG = 6_000
"""The same for one Z-stack of each condition, so that no condition goes without for its size."""
LEFT_OUT = "not shown: over the page's limits for pictures"
GONE = (
    "The pictures of the Z-stacks were made during the run, and the page that held them is not in "
    "the output folder any more. Run preprocessing again to see them."
)
MASK_CHANGED = "it was drawn with a mask file that was refused, or changed since the run"
SMALLER = "Shown smaller, at {} × {} pixels, to keep the page small."
TITLES = {"plane": "One plane", "maximum": "Maximum projection"}
ISLAND = "stack-picture-data"
"""The element of the page that lists its Z-stack pictures, for :func:`kept_pictures`."""
_VERSION = 1


class RunVolume(Protocol):
    """What the run keeps of one Z-stack (:class:`.run.volume_staging.StagedVolume`)."""

    evidence: dict
    pictures: tuple
    pictures_left_out: str | None


def _order(files: Iterable[FileEntry]) -> list[FileEntry]:
    """Return the Z-stacks: the first of each condition, then the others, by path."""
    stacks = sorted((f for f in files if f.image_kind == VOLUME), key=lambda f: f.relative_path)
    first = {}
    for entry in stacks:
        first.setdefault(entry.labels[0], entry)
    leading = [first[condition] for condition in sorted(first)]
    return leading + [f for f in stacks if f not in leading]


def timeless(label: str) -> str:
    """Return the caption of a picture without its time point: of an image that has only one.

    Such an image can be a later time point of a recording saved as one file for each.
    """
    return label.replace(", first time point", "").replace(" at the first time point", "")


def _share(ordered: list[FileEntry], first: int, found: Mapping, room: int) -> int:
    """Return the bytes one picture may take, so that as many Z-stacks as possible have theirs.

    An equal share of ``room`` for every picture, but no less than :data:`LEAST_PNG`; and never
    so much that the ``first`` Z-stacks (one per condition) do not all fit.
    """
    counts = [len(v.pictures) if (v := found.get(f.relative_path)) else 0 for f in ordered]
    everyone, leading = max(1, sum(counts)), max(1, sum(counts[:first]))
    fair = max(room // everyone, min(LEAST_PNG, room // leading))
    return max(fair, LEAST_FIRST_PNG)


def run_pictures(
    inputs: PageInputs, found: Mapping[str, RunVolume], limits: tuple[int, int]
) -> PageInputs:
    """Return ``inputs`` with the pictures the run made of its Z-stacks.

    ``limits`` are the bytes of one picture and of all the page's pictures at most.
    """
    each, total = limits
    room = total - sum(len(p.png or b"") for p in inputs.pictures.values())
    paths = _mask_paths(inputs)
    listed: list[StackPicture] = []
    pictures, left_out, parts, copies = dict(inputs.pictures), {}, {}, {}
    ordered = _order(inputs.manifest.files)
    each = min(each, _share(ordered, len({f.labels[0] for f in ordered}), found, room))
    for number, entry in enumerate(ordered):
        path, volume = entry.relative_path, found.get(entry.relative_path)
        if volume is not None and (chunks := volume.evidence.get("chunks")):
            parts[path] = _stored(chunks)
        if volume is not None and (alike := copies_of(volume.evidence.get("copies", ()))):
            copies[path] = {entry.channel_ids[c.channel]: c for c in alike}
        if volume is None or not volume.pictures:
            why = None if volume is None else volume.pictures_left_out
            left_out[path] = scrub(why or "not shown", inputs.roots)
            continue
        made = []
        for item in volume.pictures:
            png, note = fitted(item.png, each)
            channel = entry.channel_ids[item.channel]
            masks = _drawn(volume.evidence, item, path, paths)
            text = item.label if entry.t_count > 1 else timeless(item.label)
            label = scrub(" ".join(filter(None, (text, note))), inputs.roots)
            key = f"stack-{number}-{item.channel}-{item.kind}"
            shown = (TITLES[item.kind], label, masks, item.limits)
            made.append((StackPicture(key, path, channel, *shown), png))
        size = sum(len(png) for _, png in made)
        if size > room:
            left_out[path] = LEFT_OUT
            continue
        room -= size
        for item, png in made:
            listed.append(item)
            pictures[item.key] = _picture(item, png, _across(entry))
    stacks = StackPictures(tuple(listed), left_out, parts, copies=copies if ordered else None)
    return replace(inputs, pictures=pictures, stacks=stacks)


def _stored(chunks: Mapping) -> str:
    """Return how many parts of an OME-Zarr image are stored, in words."""
    expected, present = chunks["expected"], chunks["present"]
    if present >= expected:
        return f"all {expected:,}"
    fill = chunks["fill_value"]
    return f"{present:,} of {expected:,}; the {expected - present:,} others read as {fill}"


def _mask_paths(inputs: PageInputs) -> dict[tuple[str, str], str]:
    """Return ``{(image, mask type): mask path}`` of the masks the run recorded."""
    files = (inputs.manifest.masks or {}).get("files", [])
    return {(f["image"], f["type"]): f["path"] for f in files if f.get("image")}


def _drawn(evidence: Mapping, item: object, path: str, paths: Mapping) -> tuple[DrawnMask, ...]:
    """Return the masks drawn on a picture: only on the plane shown, never on the maximum."""
    choice = evidence.get("choice") or {}
    ids = choice.get("mask_ids", ())
    outlined = choice.get("reason") in (MIDDLE, NEAREST_MASK) and len(ids) <= len(OVERLAY_PALETTE)
    if item.kind != "plane" or not outlined:
        return ()
    return tuple(
        DrawnMask(mask, paths.get((path, mask), ""), False, i) for i, mask in enumerate(ids)
    )


def _across(entry: FileEntry) -> float | None:
    """Return the micrometres a whole plane's width shows; None without a pixel size."""
    size = pixel_micrometres(entry)
    if size is None or entry.shape is None or entry.roles is None:
        return None
    return size[1] * entry.shape[entry.roles.index("X")]


def _picture(
    item: StackPicture, png: bytes | None, across: float | None, reason: str = ""
) -> Picture:
    """Return a listed picture as the page shows any other."""
    shot = Shot(item.key, item.path, (item.channel,), item.path)  # the label names the masks
    low, high = item.limits or (None, None)
    return Picture(shot, png, low, high, reason=reason, note=item.label, across=across)


def fitted(png: bytes, limit: int) -> tuple[bytes, str]:
    """Return a picture of at most ``limit`` bytes, reduced again when over, and what to say.

    Blocks of the 8-bit picture are averaged: for display only, as the picture itself is.
    """
    pixels, made, factor = png_pixels(png), png, 1
    height, width = pixels.shape[:2]
    while len(made) > limit and factor < max(height, width):
        factor = max(factor + 1, math.ceil(factor * math.sqrt(len(made) / limit)))
        grid = Grid((height, width), factor, (-(-height // factor), -(-width // factor)))
        axes = None if pixels.ndim == 2 else "YXC"
        window = [((0, height, 0, width), pixels)]
        shown = [r.values.round().astype("uint8") for r in reduce_on(grid, window, axes=axes)]
        made = png_bytes(shown[0] if pixels.ndim == 2 else np.stack(shown, axis=-1))
    if factor == 1:
        return png, ""
    return made, SMALLER.format(-(-width // factor), -(-height // factor))


# Kept by the mask step ----------------------------------------------------------------------


def picture_data(stacks: StackPictures, pictures: Mapping[str, Picture]) -> dict:
    """Return the list of the pictures a page holds, as JSON data."""
    listed = []
    for item in stacks.pictures:
        shown = pictures.get(item.key)
        png = None if shown is None else shown.png
        listed.append(
            {
                "key": item.key,
                "path": item.path,
                "channel": item.channel,
                "title": item.title,
                "label": item.label,
                "masks": [[m.mask_id, m.path, m.colour] for m in item.masks],
                "limits": item.limits,
                "sha256": None if png is None else hashlib.sha256(png).hexdigest(),
                "reason": "" if shown is None else shown.reason,
            }
        )
    return {
        "version": _VERSION,
        "pictures": listed,
        "left_out": dict(stacks.left_out),
        "parts": dict(stacks.parts),
        "note": stacks.note,
        "copies": None
        if stacks.copies is None
        else {
            p: [[n, *copies_data([c])] for n, c in of.items()] for p, of in stacks.copies.items()
        },
    }


def kept_pictures(inputs: PageInputs, page: str | None) -> PageInputs:
    """Return ``inputs`` with the Z-stacks' pictures of ``page``, the one being replaced.

    Without a page of the same run manifest that lists them, none is shown and the page says why.
    """
    if not any(f.image_kind == VOLUME for f in inputs.manifest.files):
        return inputs
    try:
        listed, told, found = _read_page(page, inputs.manifest_sha256)
    except (ValueError, KeyError, TypeError):
        return replace(inputs, stacks=StackPictures(note=GONE))
    refused = _unusable(inputs.masks)
    pictures = dict(inputs.pictures)
    across = {f.relative_path: _across(f) for f in inputs.manifest.files}
    for item, sha256, reason in listed:
        png = found.get(sha256)
        if png is not None and any((item.path, m.path) in refused for m in item.masks):
            png, reason = None, MASK_CHANGED
        reason = "" if png is not None else reason or "it was not kept"
        pictures[item.key] = _picture(item, png, across.get(item.path), reason)
    stacks = StackPictures(tuple(item for item, _, _ in listed), *told)
    return replace(inputs, pictures=pictures, stacks=stacks)


def _unusable(masks: MaskPage) -> set[tuple[str, str]]:
    """Return ``(image, mask path)`` of the files refused or no longer the run's."""
    return {(f.image, f.path) for f in masks.files if f.state == REFUSED or f.changed}


def _read_page(page: str | None, sha256: str) -> tuple[list, tuple, dict]:
    """Return a page's pictures as listed, and its PNGs by SHA-256; ValueError for any other."""
    if page is None or f'<meta name="{MANIFEST_META}" content="{sha256}">' not in page:
        raise ValueError("not a page of this run")
    listed = re.search(rf'<script type="application/json" id="{ISLAND}">(.*?)</script>', page, re.S)
    if listed is None:
        raise ValueError("the page lists no picture of a Z-stack")
    data = json.loads(listed[1])
    if data["version"] != _VERSION:
        raise ValueError("listed by another version")
    pictures = [
        (
            StackPicture(
                p["key"],
                p["path"],
                p["channel"],
                p["title"],
                p["label"],
                tuple(DrawnMask(mask, path, False, colour) for mask, path, colour in p["masks"]),
                tuple(p["limits"]) if p.get("limits") else None,  # a page of v0.11.3 has none
            ),
            p["sha256"],
            p["reason"],
        )
        for p in data["pictures"]
    ]
    told = (dict(data["left_out"]), dict(data["parts"]), str(data["note"]))
    if (copies := data.get("copies")) is not None:  # a page of v0.12.0a1 has none
        told += ({p: {n: copies_of([c])[0] for n, c in of} for p, of in copies.items()},)
    return pictures, told, _pngs(page)


def _pngs(page: str) -> dict[str, bytes]:
    """Return every picture inside a page by its SHA-256."""
    found = {}
    for text in re.findall(r'src="data:image/png;base64,([A-Za-z0-9+/=]+)"', page):
        try:
            png = base64.b64decode(text, validate=True)
        except (binascii.Error, ValueError):
            continue
        found[hashlib.sha256(png).hexdigest()] = png
    return found


__all__ = ["GONE", "LEFT_OUT", "ISLAND", "MASK_CHANGED", "fitted", "kept_pictures", "picture_data",
           "run_pictures"]  # fmt: skip
