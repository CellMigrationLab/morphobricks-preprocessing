"""The report page's pictures: verified, reduced planes with mask outlines (design section 7).

:func:`read_pictures` reads the planned :class:`.report_page_model.Shot` in order, with the
package's own readers (:func:`.windows.read_window` and :func:`.masks.window.open_mask_windows`,
in bands, never the whole plane unless its file cannot be split) and the run's recorded axis
roles, while the fixed limits last. The shared rendering code (:mod:`.inspection_display`)
reduces and draws them. The image's fingerprint (and each mask's) is compared with the recorded
one before and after its reads, and under ``verify_content`` the image's content digest too: a
changed, unreadable or unverifiable image is not shown, and the page says why. A picture that
cannot be made is never a validation error.
"""

from __future__ import annotations

import math
from collections.abc import Callable, Mapping, Sequence
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass, replace
from functools import partial
from pathlib import Path
from typing import TYPE_CHECKING

import numpy as np

from ._report_text import texts
from .axes import AxisMapping
from .content_memo import ContentMemo
from .fingerprint import Fingerprint
from .inspection_display import (
    Mark,
    ShownChannel,
    box_grid,
    draw,
    read_labels_on,
    read_shown,
    shared_limits,
)
from .inspection_reduce import Grid
from .manifest_files import FileEntry
from .mask_binding import mask_fingerprint
from .mask_follow import LEAST, NONE, WITHIN, Follows, ImageFollow, ranked, separation
from .mask_record import recorded_roles
from .masks import FOLDER, MaskFile, MaskInventory
from .masks.labels import check_labels
from .masks.window import open_mask_windows
from .planes import plane_layout
from .report_page_mask_shots import edge_window, follow_shots, middle, number_places, object_window
from .report_page_model import LEFT_OUT, DrawnMask, PageInputs, Picture, Shot, scrub
from .report_page_room import stored
from .report_page_size import pixel_micrometres
from .report_page_whole import StackMaxima, plane_shown
from .source_content import current_content
from .window_reader import WindowReader, cache_plan
from .windows import Bounds, WindowLayoutError, read_window

say = texts("pictures")

if TYPE_CHECKING:
    from .run.mask_records import MaskRecords

MAX_READS = 240
"""Reads at most: channel planes, masks, and each content check of an image."""
FOLLOW_IMAGES = 2000
"""Images whose masks are compared with their channels at most; more: an even sample."""
FOLLOW_THREADS = 4
"""Images compared at the same time at most, each within its share of the memory limit."""
RUN_IMAGES = 24
"""The same on the page a run writes: enough to choose the channels. The mask step, the next one,
compares them all; both would read every image twice. It too chooses each mask's channel in an
even sample of this many images, and reads the others in the channels chosen only."""
FOLLOW_SIDE = 256
"""Pixels on the long side of the reduced plane compared at most: half the reading time of 512,
with the same images found (cells, mitochondria, nuclei of the public JUMP set)."""
SPARSE_SIDE = 512
"""The same for an image with a mask of few pixels at :data:`FOLLOW_SIDE`, such as nucleoli."""
CENTRE_SIDE = 960
"""Source pixels on each side of the middle of a plane shown at most."""
CENTRE_LEAST = 320
"""Source pixels on each side of that middle at least, when the plane has them."""
MAX_PNG = 320_000
"""Bytes of one picture's PNG at most."""
MAX_TOTAL_PNG = 8_000_000
"""Bytes of all the pictures' PNGs at most: over its own limit, the page stores them smaller
(:mod:`.report_page_room`)."""
OUTLINES = ((255, 210, 60), (90, 220, 255), (255, 140, 255), (0, 170, 60))
"""The outline colours (:data:`.report_page_mask_shots.COLOURS`): green for a colour image."""
OUTSIDE = ((10, 60, 110), (0, 95, 20))
"""Laid over what is outside a region (a binary mask): blue on grey, green on a colour image."""
CUT = (128, 20, 0)
"""Laid over the pixels that are cut off (:attr:`.report_page_model.Shot.cut`): orange."""
LEVELS = 31
"""Grey levels of a picture with outlines or colours over it."""
SAMPLED = 8
"""From this reduction on, an object 10 pixels wide can fall between the pixels sampled."""
MEMORY_BANDS = 6
"""Bands of memory that reducing one takes at most (:func:`.inspection_display.read_shown`)."""
BAND_BYTES = 64 * 2**20
"""Bytes of source pixels read at once at most (at least one row of a picture's blocks)."""


class _Refused(ValueError):
    """Why one picture is not shown, in words for the page."""


SEARCHED = 8  # an object is looked for in the middle of a plane, this many times the part shown


def _close(shot: Shot) -> bool:
    """Return True for a closer look at a region, whose mask says where."""
    return shot.centre and bool(shot.masks) and shot.masks[0].region


@dataclass(frozen=True)
class _Read:
    """What was read of one shot: its channels and its masks' labels, reduced, and captions."""

    channels: tuple[ShownChannel, ...]
    labels: list[np.ndarray]
    plane: str
    across: float | None = None


@dataclass(frozen=True)
class _Place:
    """Where a picture's pixels are: the channels of one plane, the part shown, its reduction."""

    channels: list[int]
    z: int | None
    t: int | None
    box: Bounds
    grid: Grid


def _part(shot: Shot, height: int, width: int) -> Bounds:
    """Return the part of a plane a shot shows, as bounds.

    The middle of an object picture is a little smaller when that saves a reduction: a 1,080 px
    plane is shown at 512 px (512 source pixels), not at 270 px (540 of them).
    """
    if shot.centre:
        side = min(CENTRE_SIDE, max(min(height, width) // 2, min(CENTRE_LEAST, height, width)))
        factor = -(-side // shot.side)
        if side < 0.75 * factor * shot.side and factor > 1:
            side = (factor - 1) * shot.side
        high, wide = side, side
    elif shot.within:
        high, wide = min(height, shot.within), min(width, shot.within)
    else:
        return 0, height, 0, width
    return middle(height, width, high, wide)


class _Reader:
    """Reads shots of one generation."""

    def __init__(
        self,
        inputs: PageInputs,
        root: Path,
        masks: MaskInventory | None,
        verify: bool,
        memo: ContentMemo | None = None,
        shots: Sequence[Shot] = (),
    ) -> None:
        self.entries = {e.relative_path: e for e in inputs.manifest.files}
        self.root, self.masks = root, masks
        self.verify, self.memory_limit = verify, inputs.manifest.settings.memory_limit
        self.maxima = StackMaxima(shots, self.memory_limit)
        self.memo = memo or ContentMemo()  # an unchanged image is hashed once, however often read
        files = () if masks is None else masks.files
        self.mask_files = {(m.image, m.path): m for m in files}
        recorded = inputs.manifest.masks or {}
        self.recorded_folder = recorded.get("folder") or None
        self.recorded_masks = {
            (f["image"], f["path"]): (Fingerprint.recorded(f), f)
            for f in recorded.get("files", [])
            if f.get("image")
        }

    def read(self, shot: Shot, least: int = 1, sparse: int | None = None) -> _Read:
        """Return a shot's channels and its masks' labels, reduced at least ``least`` times.

        ``sparse`` is the side used in place of the shot's when a mask has few pixels at that one.
        The masks are read first, once for both sides, so that the image is opened once.
        """
        entry = self.entries[shot.path]
        path, recorded = self.root / entry.relative_path, Fingerprint.recorded(entry)
        self._same(entry, path, recorded, say("changed"))
        mapping = entry.mapping
        layout = plane_layout(path, mapping)
        depth = mapping.index_of("Z")
        z = None if depth is None or shot.maximum else layout.shape[depth] // 2
        t = shot.t if mapping.index_of("T") is not None else None
        height, width = (layout.shape[mapping.index_of(a)] for a in "YX")
        ids = list(entry.channel_ids)
        wanted = [ids.index(c) for c in shot.channels]
        box, part = _part(shot, height, width), ""
        if shot.centre and shot.masks:
            near = SEARCHED * (box[1] - box[0]) if not _close(shot) else max(height, width)
            whole = middle(height, width, min(height, near), min(width, near))
            plane = _Place(wanted, z, t, whole, box_grid(whole, shot.side))
            if _close(shot) or box != whole:  # a picture of the whole image needs no search
                box, part = self._edge(shot, plane, box)
        sides = (shot.side,) if sparse is None else (shot.side, sparse)
        grids = [box_grid(box, side, least) for side in sides]
        place = _Place(wanted, z, t, box, grids[0])
        found = [self._labels(shot, m.path, place, grids) for m in shot.masks]
        few = any(0 < np.count_nonzero(on[0]) < LEAST for on in found)
        used = -1 if few else 0
        place, labels = replace(place, grid=grids[used]), [on[used] for on in found]
        if shot.maximum:
            channels = self.maxima.shown(shot, entry, path, layout, (box, place.grid))
        else:
            channels = self._channels(path, mapping, place, layout.dtype.itemsize)
        self._same(entry, path, recorded, say("changed_while_read"))
        where = [f"{n} {i + 1}" for n, i in (("slice", z), ("time point", t)) if i is not None]
        where = [say("maximum")] * shot.maximum + where + ([part] if part else [])
        size = pixel_micrometres(entry)
        across = None if size is None else size[1] * (box[3] - box[2])
        return _Read(channels, labels, ", ".join(where), across)

    def _edge(self, shot: Shot, plane: _Place, box: Bounds) -> tuple[Bounds, str]:
        """Return a part of ``box``'s size at an edge of the shot's region, or on an object."""
        (labels,) = self._labels(shot, shot.masks[0].path, plane, [plane.grid])
        size, factor = (box[1] - box[0], box[3] - box[2]), plane.grid.factor
        window = tuple(-(-n // factor) for n in size)
        found = edge_window(labels != 0, window) if _close(shot) else object_window(labels, window)
        if found is None:
            return box, say("middle") if _close(shot) else ""
        y0, y1, x0, x1 = plane.box
        y, x = (min(start + i * factor, end - n) for i, start, end, n in
                zip(found[:2], (y0, x0), (y1, x1), size, strict=True))  # fmt: skip
        return (y, y + size[0], x, x + size[1]), say("at_an_edge") if found[2] else ""

    def _rows(self, place: _Place, itemsize: int) -> int:
        """Return the rows of a band: BAND_BYTES at most, its work within the memory limit."""
        row = (place.box[3] - place.box[2]) * len(place.channels) * itemsize
        return max(1, min(BAND_BYTES, self.memory_limit // MEMORY_BANDS) // row)

    def _channels(
        self, path: Path, mapping: AxisMapping, place: _Place, itemsize: int
    ) -> tuple[ShownChannel, ...]:
        """Reduce the image's channels band by band, each stored piece decoded about once."""
        rows, box = self._rows(place, itemsize), place.box
        where = {"channels": place.channels, "z": place.z, "t": place.t}
        limit = self.memory_limit

        def plain(bounds: Bounds) -> np.ndarray:
            return read_window(path, mapping, bounds=bounds, memory_limit=limit, **where)

        try:
            if rows >= box[1] - box[0]:
                return read_shown(plain, box, place.grid, rows)
            size = (min(rows, box[1] - box[0]), box[3] - box[2])
            kept = cache_plan(
                path, mapping, window=size, margin=(0, 0), channels=place.channels
            )  # one row of stored pieces: those two bands share
            cache = kept.per_row * kept.piece_nbytes * kept.groups
            if not 0 < cache <= limit // 8:
                return read_shown(plain, box, place.grid, rows)
            with WindowReader(path, mapping, cache_bytes=cache, memory_limit=limit) as reader:
                return read_shown(
                    lambda b: reader.read_window(bounds=b, **where), box, place.grid, rows
                )
        except WindowLayoutError:  # pages that cannot be read in parts: whole, within the limit
            return self._whole(path, mapping, place)

    def _whole(self, path: Path, mapping: AxisMapping, place: _Place) -> tuple[ShownChannel, ...]:
        """Reduce channels read whole, one at a time."""
        found = []
        for c in place.channels:
            at = {"z": place.z, "c": c if mapping.index_of("C") is not None else None, "t": place.t}
            found += plane_shown(path, mapping, at, (place.box, place.grid), self.memory_limit)
        return tuple(found)

    def _same(self, entry: FileEntry, path: Path, recorded: Fingerprint, why: str) -> None:
        """Refuse an image that is not the one the run recorded."""
        if Fingerprint.of(path) != recorded:
            raise _Refused(f"it {why}")
        if self.verify and current_content(path, self.memo) != entry.content_sha256:
            raise _Refused(f"its content {why}")

    def unchanged(self, shot: Shot) -> bool:
        """Return True when a shot's image and masks can be read as the run recorded them."""
        entry = self.entries[shot.path]
        try:
            for mask in shot.masks:
                self._mask(shot, mask.path)
            self._same(entry, self.root / shot.path, Fingerprint.recorded(entry), "changed")
        except Exception:  # noqa: BLE001 (any error leaves the image out, as when it is read)
            return False
        return True

    def _mask(self, shot: Shot, path: str) -> tuple[MaskFile, Fingerprint]:
        """Return one mask of a shot and its fingerprint, refused unless the run recorded it."""
        mask: MaskFile | None = self.mask_files.get((shot.path, path))
        if mask is None or self.masks is None:
            raise _Refused("its mask is not among the masks the run recorded")
        folder = self.masks.folder
        recorded, entry = self.recorded_masks.get((shot.path, path), (None, {}))
        if recorded is None or mask.bound != recorded or not _same_record(mask, entry):
            raise _Refused("its mask is not the one the run recorded")
        if mask.source == FOLDER and not _same_folder(folder, self.recorded_folder):
            # Same relative path and fingerprint is no proof: a copy keeps both (ChatGPT fr F1).
            raise _Refused("its mask is in another masks folder than the one the run recorded")
        if mask_fingerprint(mask, folder, self.root) != recorded:
            raise _Refused("its mask changed since the run read it")
        return mask, recorded

    def _labels(
        self, shot: Shot, path: str, place: _Place, grids: Sequence[Grid]
    ) -> list[np.ndarray]:
        """Return one mask's labels on the pixels of each grid (never interpolated)."""
        (mask, recorded), folder = self._mask(shot, path), self.masks.folder
        z, t = (
            i if axis in mask.axes else None
            for axis, i in zip("ZT", (place.z, place.t), strict=True)
        )
        rows = self._rows(place, np.dtype(mask.dtype).itemsize)
        with open_mask_windows(mask, folder, self.root, memory_limit=self.memory_limit) as windows:

            def read(bounds: Bounds) -> np.ndarray:
                found = windows.read(bounds, z=z, t=t)
                check_labels(found, f"the mask {mask.path}")
                return found

            labels = read_labels_on(read, place.box, grids, rows)
        if mask_fingerprint(mask, folder, self.root) != recorded:
            raise _Refused("its mask changed while it was read")
        return labels


def _same_record(mask: MaskFile, entry: Mapping) -> bool:
    """Return True when the mask has the recorded entry's type, source and roles."""
    return (entry.get("type"), entry.get("source"), recorded_roles(entry)) == (
        mask.mask_type,
        mask.source,
        mask.axes,
    )


def _same_folder(folder: str | Path | None, recorded: str | None) -> bool:
    """Return True when the masks folder read, resolved, is the one the run recorded.

    The run records the folder resolved (:meth:`.masks.MaskInventory.to_manifest`), so the
    recorded path is taken as written: a link made there since does not lead elsewhere.
    """
    if folder is None or recorded is None:
        return False
    return Path(folder).resolve() == Path(recorded)


def _colour(mask: DrawnMask) -> tuple[int, int, int]:
    """Return a mask's colour: its outline's, or the tint outside a region."""
    if mask.region:
        return OUTSIDE[mask.colour == len(OUTLINES) - 1]
    return OUTLINES[mask.colour]


def _picture(shot: Shot, read: _Read, limits: tuple[float, float] | None) -> Picture:
    """Return one shot's picture as it was read, whatever the bytes of its PNG."""
    marks = [
        Mark(found, _colour(m), m.region) for m, found in zip(shot.masks, read.labels, strict=True)
    ]
    if shot.cut is not None:
        values = read.channels[0].reduced.values
        marks.append(Mark(values > 0 if shot.cut == 0 else values < shot.cut, CUT, True))
    faint = any(c.faint(limits) for c in read.channels)
    # What is drawn over a picture stays sharp: such a one is stored exactly, in fewer greys. A
    # faint one has few, all dark: every one is kept.
    levels = LEVELS if marks and not faint else 256
    made = draw(read.channels, limits, marks=marks, levels=levels, merged=shot.merged)
    sampled = shot.masks and read.channels[0].reduced.grid.factor >= SAMPLED
    notes = made.note, faint and say("dim"), sampled and say("small_objects")
    note = "; ".join(filter(None, notes))
    low, high = made.limits or (None, None)
    at = number_places(read.labels[0]) if shot.numbered else ()
    return Picture(
        shot,
        stored(made.pixels, exact=bool(marks) or faint),
        low,
        high,
        read.plane,
        "",
        note,
        read.across,
        at,
    )


def _fitted(
    again: Callable[[Shot, int], _Read],
    shot: Shot,
    read: _Read,
    limits: tuple[float, float] | None,
    room: int,
) -> Picture:
    """Return one shot's picture, read ``again`` at the next whole reduction that fits its limit.

    It is not read again when it would not fit the ``room`` left for all the pictures: a PNG
    shrinks by its number of pixels at most.
    """
    made, spare = _picture(shot, read, limits), 1.0
    if len(made.png) <= MAX_PNG:
        return made
    while len(made.png) > MAX_PNG:
        grid = read.channels[0].reduced.grid
        factor = math.ceil(grid.factor * math.sqrt(len(made.png) / MAX_PNG) * spare)
        factor, spare = max(factor, grid.factor + 1), 1.25
        if factor >= max(grid.source_shape):
            return Picture(shot, reason=say("over_size"))
        if len(made.png) * (grid.factor / factor) ** 2 > room:
            return Picture(shot, reason=LEFT_OUT)
        read = again(shot, factor)
        made = _picture(shot, read, limits)
    height, width = read.channels[0].reduced.grid.shape
    smaller = say("shown_smaller", width=width, height=height)
    return replace(made, note="; ".join(filter(None, (smaller, made.note))))


def _unread(
    shot: Shot, exc: Exception, roots: Sequence[str], what: str = say("not_readable")
) -> Picture:
    """Return why a shot that was not read, or not drawn, is not shown."""
    if isinstance(exc, _Refused):
        return Picture(shot, reason=str(exc))
    return Picture(shot, reason=scrub(f"{what}: {exc}", roots))


def read_follows(
    inputs: PageInputs,
    root: Path,
    masks: MaskInventory | None,
    *,
    verify: bool = False,
    progress: Callable[[int, int, str], None] | None = None,
    images: int = FOLLOW_IMAGES,
    memo: ContentMemo | None = None,
    kept: MaskRecords | None = None,
) -> Follows:
    """Return how each mask of the plane images stands out in each of their channels.

    Read as the pictures are (:func:`read_pictures`: the same reader, checks and reduction, the
    first time point), up to :data:`.mask_follow.WITHIN` pixels around the middle of the plane, in
    up to ``images`` images (:data:`FOLLOW_IMAGES`, :data:`RUN_IMAGES`): :data:`RUN_IMAGES` of them,
    evenly chosen, in every channel, the others in the channels their masks follow in those, and
    in every channel only where a mask does not follow its own. An image that cannot be read
    is not compared: its picture, or the mask step, says why. ``progress`` is called with each
    image as for the pictures; ``memo`` holds the page's content digests, ``kept`` earlier numbers.
    """
    shots = follow_shots(inputs, WITHIN, FOLLOW_SIDE)
    chosen = shots[:: max(1, -(-len(shots) // images))]
    sample = chosen[:: max(1, -(-len(chosen) // RUN_IMAGES))]
    seen = {shot.key for shot in sample}
    others = [shot for shot in chosen if shot.key not in seen]
    reader = _Reader(inputs, Path(root), masks, verify, memo)
    threads = min(FOLLOW_THREADS, reader.memory_limit // (MEMORY_BANDS * BAND_BYTES))
    found: dict[str, list[ImageFollow]] = {}
    with ThreadPoolExecutor(max(1, threads)) as pool:

        def compare(those: list[Shot], one: Callable[[Shot], list[ImageFollow]]) -> None:
            for shot, follows in zip(those, pool.map(one, those), strict=True):
                if progress is not None:
                    progress(len(found), len(chosen), shot.path)
                found[shot.path] = follows

        compare(sample, partial(_followed_once, reader, kept, None))
        known = Follows(tuple(f for those in found.values() for f in those))
        compare(others, partial(_followed_once, reader, kept, known))
    everything = tuple(f for shot in chosen for f in found[shot.path])  # whatever came first
    return Follows(everything, len(shots), sum(map(bool, found.values())))


def _followed_once(
    reader: _Reader, kept: MaskRecords | None, known: Follows | None, shot: Shot
) -> list[ImageFollow]:
    """Return what each mask of one image follows: ``kept``, or read now.

    Read in every channel, or in those ``known`` names when each mask has one there.
    """
    own = {m.mask_id: known.channel(m.mask_id, shot.channels) for m in shot.masks if known}
    own = {} if None in own.values() else own
    key = None if kept is None else kept.follow_key(reader, shot, own)
    if key is not None and (found := kept.find_follows(shot.path, key)):
        return found if reader.unchanged(shot) else []
    if (
        found := _followed_where_known(reader, own, shot) if own else _followed(reader, shot)
    ) and key:
        kept.add_follows(shot.path, key, found)
    return found


def _followed_where_known(reader: _Reader, own: Mapping[str, str], shot: Shot) -> list[ImageFollow]:
    """Return what each mask of one image follows, read in the channels ``own`` names.

    In every channel when a mask does not follow its own in this image: only then is the image
    opened a second time, for its other channels.
    """
    kept = replace(shot, channels=tuple(c for c in shot.channels if c in own.values()))
    try:
        read = reader.read(kept, sparse=SPARSE_SIDE)
        found = _compared(kept, read)
        weak = any(own[f.mask_id] not in f.channels or
                   abs(f.channels[own[f.mask_id]].value) < NONE for f in found)  # fmt: skip
        if not weak or kept.channels == shot.channels:
            return found
        others = tuple(c for c in shot.channels if c not in kept.channels)
        least = read.channels[0].reduced.grid.factor
        more = reader.read(replace(shot, channels=others, masks=(), side=SPARSE_SIDE), least)
    except Exception:  # noqa: BLE001 (any reader's error leaves one image out)
        return []
    both = replace(shot, channels=(*kept.channels, *others))
    return _compared(both, replace(read, channels=(*read.channels, *more.channels)))


def _followed(reader: _Reader, shot: Shot) -> list[ImageFollow]:
    """Return what each mask of one image follows; empty when it cannot be read or compared."""
    try:
        return _compared(shot, reader.read(shot, sparse=SPARSE_SIDE))
    except Exception:  # noqa: BLE001 (any reader's error leaves one image out)
        return []


def _compared(shot: Shot, read: _Read) -> list[ImageFollow]:
    """Return what each mask of one image follows, from its channels and labels as read."""
    values = {n: _defined(c) for n, c in zip(shot.channels, read.channels, strict=True)}
    ranks = {name: ranked(v) for name, v in values.items()}
    found = []
    for mask, labels in zip(shot.masks, read.labels, strict=True):
        inside = labels != 0
        channels = {
            name: s
            for name, v in values.items()
            if (s := separation(v, inside, ranks[name])) is not None
        }
        if channels:
            found.append(ImageFollow(mask.mask_id, shot.path, channels, float(inside.mean())))
    return found


def _defined(channel: ShownChannel) -> np.ndarray:
    """Return a channel's reduced values, NaN where a block holds a non-finite pixel."""
    values, defined = channel.reduced.values, channel.reduced.defined
    return values if defined is None else np.where(defined > 0, values, np.nan)


def read_pictures(
    inputs: PageInputs,
    shots: Sequence[Shot],
    root: Path,
    masks: MaskInventory | None,
    roots: Sequence[str] = (),
    *,
    verify: bool = False,
    progress: Callable[[int, int, str], None] | None = None,
    memo: ContentMemo | None = None,
) -> Mapping[str, Picture]:
    """Return each shot's picture by key, within the fixed limits and in the shots' order.

    ``root`` is the experiment folder, ``masks`` the inventory whose masks are outlined (with
    the fingerprints bound to their headers). ``verify`` checks each image's content digest
    before and after its reads (the run itself does so last, for every image).
    ``roots`` are scrubbed from any reason. ``progress`` is called as ``progress(done, total,
    path)`` before each picture is read, as the last one when it is read again, and once with
    an empty path at the end. A picture over its size is read again at a larger reduction,
    beyond :data:`MAX_READS`, while :data:`MAX_TOTAL_PNG` has room for it.
    """
    told = progress or (lambda *_: None)
    reader = _Reader(inputs, Path(root), masks, verify, memo, shots)
    pictures: dict[str, Picture] = {}
    read: dict[str, _Read] = {}
    spent = 0
    for done, shot in enumerate(reader.maxima.in_turn(shots)):
        told(done, len(shots), shot.path)
        reads = len(shot.channels) + len(shot.masks)
        cost = reads + bool(shot.centre and shot.masks) + (2 if reader.verify else 0)
        if spent + cost > MAX_READS:
            pictures[shot.key] = Picture(shot, reason=LEFT_OUT)
            continue
        spent += cost
        try:
            read[shot.key] = reader.read(shot)
        except Exception as exc:  # noqa: BLE001 (any reader's error refuses one picture)
            pictures[shot.key] = _unread(shot, exc, roots)

    def again(shot: Shot, least: int) -> _Read:
        told(len(shots) - 1, len(shots), shot.path)
        return reader.read(shot, least)

    total = 0
    for shot in shots:
        if shot.key not in read:
            continue
        group = [s for s in shots if shot.group and s.group == shot.group and s.key in read]
        leads = [s for s in group if s.lead] or group
        together = [c for s in leads for c in read[s.key].channels]
        try:
            made = _fitted(
                again, shot, read[shot.key], shared_limits(together), MAX_TOTAL_PNG - total
            )
        except Exception as exc:  # noqa: BLE001 (as above; a smaller one is read again)
            made = _unread(shot, exc, roots, say("not_drawn"))
        if made.png is not None and total + len(made.png) > MAX_TOTAL_PNG:
            made = replace(made, png=None, reason=LEFT_OUT)
        total += len(made.png or b"")
        pictures[shot.key] = made
    if shots:
        told(len(shots), len(shots), "")
    return {s.key: pictures[s.key] for s in shots}


__all__ = ["MAX_READS", "MAX_TOTAL_PNG", "OUTLINES", "read_follows", "read_pictures"]
