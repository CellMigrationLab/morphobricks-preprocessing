"""The report page's pictures: verified, reduced planes with mask outlines (design section 7).

:func:`read_pictures` reads the planned :class:`.report_page_model.Shot` in order, with the
package's own readers (:func:`.preview.read_plane`, :func:`.windows.read_window`,
:func:`.masks.window.read_mask_window`) and the run's recorded axis roles, while the fixed
limits last. The image's fingerprint (and each mask's) is compared with the recorded one before
and after its reads, and under ``verify_content`` the image's content digest too: a changed,
unreadable or unverifiable image is not shown, and the page says why. A picture that cannot be
made is never a validation error.
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import replace
from pathlib import Path

import numpy as np

from .axes import AxisMapping
from .content_memo import ContentMemo
from .fingerprint import Fingerprint
from .manifest_files import FileEntry
from .mask_binding import mask_fingerprint
from .masks import MaskFile, MaskInventory
from .masks.window import read_mask_window
from .planes import plane_layout
from .preview import read_plane
from .preview_render import (
    HIGH_PERCENTILE,
    LOW_PERCENTILE,
    as_colour,
    colour_composite,
    display_panel,
    outline,
    png_bytes,
)
from .report_page_model import PageInputs, Picture, Shot, scrub
from .source_content import current_content
from .windows import read_window

MAX_READS = 96
"""Reads at most: channel planes, masks, and each content check of an image."""
SIDE = 320
"""Pixels on the long side of a picture at most."""
CENTRE_SIDE = 960
"""Source pixels on each side of the middle of a plane shown at most."""
MAX_PNG = 120_000
"""Bytes of one picture's PNG at most."""
MAX_TOTAL_PNG = 1_200_000
"""Bytes of all the pictures' PNGs at most (the notebook embeds pages of at most 4 MB)."""
OUTLINES = ((255, 210, 60), (90, 220, 255))
"""The outline colours of the first and second mask (yellow and light blue)."""
OUTSIDE = (10, 60, 110)
"""The blue laid over what is outside a region (a binary mask)."""
_LEVELS = np.uint8(0xF8)  # 32 grey levels: enough to look at, in about half of the bytes
LEFT_OUT = "it is over the page's limits for pictures"


class _Refused(ValueError):
    """Why one picture is not shown, in words for the page."""


def _mapping(entry: FileEntry) -> AxisMapping:
    """Return the image's roles as the run recorded them."""
    return AxisMapping(entry.axes, tuple(entry.roles or ()), entry.singleton_roles)


def _cost(shot: Shot, verify: bool) -> int:
    """Return the reads a shot makes."""
    return len(shot.channels) + len(shot.masks) + (2 if verify else 0)


class _Reader:
    """Reads shots of one generation."""

    def __init__(
        self, inputs: PageInputs, root: Path, masks: MaskInventory | None, verify: bool
    ) -> None:
        self.entries = {e.relative_path: e for e in inputs.manifest.files}
        self.root, self.masks = root, masks
        self.verify, self.memory_limit = verify, inputs.manifest.settings.memory_limit
        files = () if masks is None else masks.files
        self.mask_files = {(m.image, m.path): m for m in files}
        recorded = (inputs.manifest.masks or {}).get("files", [])
        self.recorded_masks = {
            (f["image"], f["path"]): Fingerprint.recorded(f) for f in recorded if f.get("image")
        }

    def planes(self, shot: Shot) -> tuple[list[np.ndarray], list[np.ndarray], str]:
        """Return a shot's reduced channel planes, its masks' labels on them, and the plane."""
        entry = self.entries[shot.path]
        path, recorded = self.root / entry.relative_path, Fingerprint.recorded(entry)
        memo = ContentMemo()
        self._same(entry, path, recorded, memo, "changed since the run read it")
        mapping = _mapping(entry)
        shape = plane_layout(path, mapping).shape
        depth = mapping.index_of("Z")
        z = None if depth is None else shape[depth] // 2
        t = 0 if mapping.index_of("T") is not None else None
        height, width = (shape[mapping.index_of(a)] for a in "YX")
        ids = list(entry.channel_ids)
        wanted = [ids.index(c) for c in shot.channels]
        if shot.centre:
            side = min(CENTRE_SIDE, max(min(height, width) // 2, min(SIDE, height, width)))
            y, x = (height - side) // 2, (width - side) // 2
            bounds = (y, y + side, x, x + side)
            stack = read_window(
                path, mapping, bounds=bounds, channels=wanted, z=z, t=t,
                memory_limit=self.memory_limit,
            )  # fmt: skip
            step = -(-side // SIDE)
            planes = [p[::step, ::step].copy() for p in stack]
        else:
            bounds, planes, step = (0, height, 0, width), [], 1
            for c in wanted:
                channel = c if mapping.index_of("C") is not None else None
                found = read_plane(
                    path, mapping, max_side=SIDE, z=z, c=channel, t=t,
                    memory_limit=self.memory_limit,
                )  # fmt: skip
                planes.append(found.pixels)
                step = found.step
        labels = [self._labels(shot, m.path, bounds, (z, t), step) for m in shot.masks]
        self._same(entry, path, recorded, memo, "changed while it was read")
        where = [f"{axis} {i}" for axis, i in (("Z", z), ("T", t)) if i is not None]
        return planes, labels, ", ".join(where)

    def _same(
        self, entry: FileEntry, path: Path, recorded: Fingerprint, memo: ContentMemo, why: str
    ) -> None:
        """Refuse an image that is not the one the run recorded."""
        if Fingerprint.of(path) != recorded:
            raise _Refused(f"it {why}")
        if self.verify and current_content(path, memo) != entry.content_sha256:
            raise _Refused(f"its content {why}")

    def _labels(
        self,
        shot: Shot,
        path: str,
        bounds: tuple[int, int, int, int],
        where: tuple[int | None, int | None],
        step: int,
    ) -> np.ndarray:
        """Return one mask's labels on the picture's own pixels (never interpolated)."""
        mask: MaskFile | None = self.mask_files.get((shot.path, path))
        if mask is None or self.masks is None:
            raise _Refused("its mask is not among the masks the run recorded")
        folder, recorded = self.masks.folder, self.recorded_masks.get((shot.path, path))
        if recorded is None or mask.bound != recorded:
            raise _Refused("its mask is not the one the run recorded")
        if mask_fingerprint(mask, folder, self.root) != recorded:
            raise _Refused("its mask changed since the run read it")
        z, t = (i if axis in mask.axes else None for axis, i in zip("ZT", where, strict=True))
        labels = read_mask_window(
            mask, folder, self.root, bounds=bounds, z=z, t=t, memory_limit=self.memory_limit
        )
        if mask_fingerprint(mask, folder, self.root) != recorded:
            raise _Refused("its mask changed while it was read")
        return labels[::step, ::step].copy()  # not a view, which would keep the whole plane


def _limits(planes: Sequence[np.ndarray]) -> tuple[float, float] | None:
    """Return the grey range several planes share; None when none has finite values."""
    ends = []
    for plane in planes:
        values = plane[np.isfinite(plane)] if plane.dtype.kind == "f" else plane
        if values.size:
            ends.append(np.percentile(values, [LOW_PERCENTILE, HIGH_PERCENTILE]))
    if not ends:
        return None
    return float(min(e[0] for e in ends)), float(max(e[1] for e in ends))


def _drawn(
    shot: Shot,
    planes: Sequence[np.ndarray],
    labels: Sequence[np.ndarray],
    limits: tuple[float, float] | None,
) -> Picture:
    """Return the picture with its masks, the grey range it was drawn with and its notes."""
    panels = [display_panel(p, limits) for p in planes]
    panel = colour_composite(panels) if len(panels) == 3 else panels[0]
    pixels = panel.pixels & _LEVELS
    if labels:
        pixels = as_colour(pixels).copy()
        drawn = list(zip(shot.masks, labels, strict=True))
        for mask, found in drawn:
            if mask.region:
                outside = found == 0
                pixels[outside] = pixels[outside] // 2 + np.array(OUTSIDE, np.uint8)
        for mask, found in drawn:
            if not mask.region:
                pixels[outline(found)] = OUTLINES[mask.colour]
    return Picture(shot, png_bytes(pixels), panel.low, panel.high, note=panel.note)


def _picture(
    shot: Shot, read: tuple[list, list, str], limits: tuple[float, float] | None
) -> Picture:
    """Return one shot's picture, at half its side when its PNG is over the limit."""
    planes, labels, plane = read
    made = _drawn(shot, planes, labels, limits)
    if len(made.png or b"") > MAX_PNG:
        halves = ([p[::2, ::2] for p in planes], [p[::2, ::2] for p in labels])
        made = _drawn(shot, *halves, limits)
        made = replace(made, note="; ".join(n for n in ("shown at half size", made.note) if n))
    if len(made.png or b"") > MAX_PNG:
        return Picture(shot, reason="its picture is over the size limit")
    return replace(made, plane=plane)


def read_pictures(
    inputs: PageInputs,
    shots: Sequence[Shot],
    root: Path,
    masks: MaskInventory | None,
    roots: Sequence[str] = (),
    *,
    verify: bool = False,
) -> Mapping[str, Picture]:
    """Return each shot's picture by key, within the fixed limits and in the shots' order.

    ``root`` is the experiment folder, ``masks`` the inventory whose masks are outlined (with
    the fingerprints bound to their headers). ``verify`` checks each image's content digest
    before and after its reads (the run itself does so last, for every image).
    ``roots`` are scrubbed from any reason.
    """
    reader = _Reader(inputs, Path(root), masks, verify)
    pictures: dict[str, Picture] = {}
    read: dict[str, tuple[list, list, str]] = {}
    spent = 0
    for shot in shots:
        cost = _cost(shot, reader.verify)
        if spent + cost > MAX_READS:
            pictures[shot.key] = Picture(shot, reason=LEFT_OUT)
            continue
        spent += cost
        try:
            read[shot.key] = reader.planes(shot)
        except _Refused as exc:
            pictures[shot.key] = Picture(shot, reason=str(exc))
        except Exception as exc:  # noqa: BLE001 (any reader's error refuses one picture)
            pictures[shot.key] = Picture(shot, reason=scrub(f"not readable: {exc}", roots))
    total = 0
    for shot in shots:
        if shot.key not in read:
            continue
        together = [
            p
            for s in shots
            if shot.group and s.group == shot.group and s.key in read
            for p in read[s.key][0]
        ]
        try:
            made = _picture(shot, read[shot.key], _limits(together) if together else None)
        except ValueError as exc:
            made = Picture(shot, reason=scrub(f"not drawn: {exc}", roots))
        if made.png is not None and total + len(made.png) > MAX_TOTAL_PNG:
            made = replace(made, png=None, reason=LEFT_OUT)
        total += len(made.png or b"")
        pictures[shot.key] = made
    return {s.key: pictures[s.key] for s in shots}


__all__ = ["MAX_READS", "MAX_TOTAL_PNG", "OUTLINES", "SIDE", "read_pictures"]
