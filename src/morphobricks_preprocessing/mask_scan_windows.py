"""The windowed mask step: its route, its memory plan and its reads by row bands (roadmap B5).

The mask step (:func:`.run.mask_step.describe_masks`: the binary rule of Spec ADR 0005 BM11 and
the scan of contract §15.1) reads each image's masks one plane at a time. A whole-slide mask
does not fit in memory as a plane (a CMU-1 tissue mask is about 1.4 GiB, owner answer 7 of 13
December 2026), so each image's route is chosen **before any pixel is read**, from the masks'
headers and ``memory_limit`` only, and never changed after a refusal:

- **whole plane** when the whole-plane plan fits the limit (:func:`whole_plane_estimate`, which
  counts what one plane's read decodes from the storage, :func:`.masks.read.plane_read_pixels`):
  the planes are read whole and computed as before (the canonical computation);
- **windowed** otherwise: every plane is read in full-width bands of rows, top to bottom
  (:func:`.masks.window.open_mask_windows`, only the stored pieces a band covers are decoded),
  and every quantity is summed over the bands exactly (:mod:`.mask_stream`): the same values,
  the same issues and messages, the same report bytes. The bands' height is the largest whose
  plan, every mask of the image read at once, fits half the limit (:data:`BAND_SHARE`); the
  other half holds the running sums, which grow with the number of labels and are checked
  after every band. One row of a compressed TIFF mask's decoded strips or tiles is kept between
  bands when that fits too, so that each is decoded once (:func:`_best_bands`, #672).

A windowed image is refused with :class:`MaskStepMemoryRefused` (a ``ValueError``,
``mask_step_memory``), never read whole in its place: when its masks cannot be read by window
(their storage, :class:`.windows.WindowLayoutError`), when a band of one row does not fit, or
when the running sums outgrow the limit. A refusal before any read says so.

The limit bounds each plane's reads and working memory on either route, not the pieces per
label :mod:`.mask_scan` keeps across planes and images for its summary (contract §15.1).
"""

from __future__ import annotations

import math
from collections.abc import Iterator, Mapping
from contextlib import ExitStack, contextmanager
from dataclasses import dataclass, field
from pathlib import Path
from types import MappingProxyType

import numpy as np

from .mask_binding import scan_fingerprints
from .mask_pairs import overlap_counts
from .mask_stream import PAIR_SHIFT, LabelRange, PairStream, PieceStream, Tally, label_sizes
from .masks import LARGEST_LABEL, MaskFile, MaskInventory, check_labels
from .masks.layout import _yx
from .masks.parts import READ_FACTOR
from .masks.read import plane_read_pixels
from .masks.window import MaskWindows, open_mask_windows
from .planes import PlaneReadError, format_bytes
from .whole_objects import BorderLabels, PlaneObjects

WHOLE_PLANE, WINDOWED = "whole_plane", "windowed"
"""The two routes of an image's masks."""
B_PIXEL = 38
"""Peak bytes per pixel of the whole-plane scan of one plane, beyond its masks, whatever its
labels, plus :data:`B_PIXEL_ITEM` per byte of the widest pixel type (measured 29.0 for
``bool``, 33.8 ``uint8``, 34.7 16-bit, 38.0 32-bit and 50.0 64-bit labels;
``tools/benchmark_mask_step.py --stages``)."""
B_PIXEL_ITEM = 2
B_FIXED = 1 << 20
"""Bytes of the whole-plane scan whatever the plane's size: its own objects and the modules it
imports on first use (measured about 0.03 MiB, and 0.5 MiB on the first scan of a process)."""
B_PAIR = 48
"""Peak bytes per pair of labels sharing a pixel (child and parent), counted once for the
pair of masks with the most (measured about 43)."""
B_LABEL = 112
"""Peak bytes per label of each mask (measured up to 91 for a plane of distinct labels, whose
pieces are counted label by label)."""
B_BAND = 160
"""Peak bytes per pixel of one band's sums beyond its masks (measured 104 for a band of distinct
labels, one run per pixel; 12 to 69 for others; ``tools/benchmark_mask_step.py --stages``)."""
BAND_SHARE = 2
"""The bands' plan uses at most ``memory_limit // BAND_SHARE``; the rest holds the sums."""
SUMS_FACTOR = 3
"""The sums are counted this many times over: merging a band into them holds a sorted copy
(measured: about 48 bytes per label or pair of labels held in 16)."""
MASK_STEP_MEMORY = "mask_step_memory"
"""The code of a mask step refused because a mask cannot be read within the memory limit."""
_PAIR_LOW = (1 << PAIR_SHIFT) - 1


SAVE_FOR_WINDOWS = (
    ", or save the masks as tiled TIFF (uncompressed, deflate, LZW or LZMA) or OME-Zarr so they "
    "are read by window"
)
"""What helps besides memory when the masks' storage cannot be read in parts."""


class MaskStepMemoryRefused(ValueError):
    """An image's masks cannot be read within the memory limit; ``code`` names the refusal."""

    code = MASK_STEP_MEMORY

    def __init__(self, message: str, advice: str = "") -> None:
        super().__init__(message)
        self.action = f"Allow more memory{advice}."


@dataclass(frozen=True)
class ImageReads:
    """How an image's masks are read, decided from their headers before any pixel is read.

    ``rows`` is the bands' height of the windowed route (the plane's height on the whole-plane
    route); ``estimate`` the plan's peak in bytes; ``caches`` the decoded strips or tiles kept of
    each mask between bands, in bytes (:func:`_best_bands`; none for a mask it leaves out).
    """

    route: str
    rows: int
    estimate: int
    memory_limit: int
    caches: Mapping[str, int] = field(default_factory=dict)


def whole_plane_estimate(masks: Mapping[str, MaskFile], *, decoded: Mapping[str, int]) -> int:
    """Return the whole-plane scan's peak for one plane of these masks, from their headers.

    An upper bound from header and storage facts only, for one plane's reads and working memory
    (not the counts kept across planes and images, contract §15.1): :data:`B_FIXED`; every
    mask's plane, all held at once, and the largest read of one of them, :data:`READ_FACTOR`
    times the pixels its storage decodes for one plane (``decoded``, by mask name:
    :func:`.masks.read.plane_read_pixels`; a tile, a chunk or a TIFF series that holds
    many planes counts whole); :data:`B_PIXEL` (and :data:`B_PIXEL_ITEM` per byte of the widest
    pixel type) per pixel of the largest plane; :data:`B_LABEL` per label each mask can hold
    (:func:`label_bound`); and :data:`B_PAIR` per pair of labels the pair of masks with the most
    can share (at most one per pixel, and at most the product of their labels).
    """
    pixels, held, read, widest, labels = 0, 0, 0, 1, {}
    for name, mask in masks.items():
        height, width = _yx(mask.axes, mask.shape) if mask.axes else (0, 0)
        itemsize = np.dtype(mask.dtype).itemsize if mask.dtype is not None else 8
        pixels = max(pixels, height * width)
        widest = max(widest, itemsize)
        held += height * width * itemsize
        read = max(read, READ_FACTOR * max(decoded[name], height * width) * itemsize)
        labels[name] = label_bound(mask, height * width)
    pairs = max(
        (min(pixels, labels[a] * labels[b]) for a in labels for b in labels if a != b),
        default=0,
    )
    per_pixel = B_PIXEL + B_PIXEL_ITEM * widest
    found = pairs * B_PAIR + sum(labels.values()) * B_LABEL
    return B_FIXED + held + read + pixels * per_pixel + found


def label_bound(mask: MaskFile, pixels: int) -> int:
    """Return how many labels (values above 0) a plane of ``pixels`` of this mask can hold.

    At most one per pixel, and at most the positive values of its pixel type up to
    :data:`.masks.LARGEST_LABEL` (a negative value or a larger label is refused when the plane
    is read, before it is scanned): 1 for ``bool``, 255 for ``uint8``, 32,767 for ``int16``.
    """
    dtype = None if mask.dtype is None else np.dtype(mask.dtype)
    if dtype is None or dtype.kind not in "biu":
        return pixels
    if dtype.kind == "b":
        return min(pixels, 1)
    largest = 2 ** (8 * dtype.itemsize - (dtype.kind == "i")) - 1
    return min(pixels, largest, LARGEST_LABEL)


def refuse(
    image: str, why: str, *, read: bool = False, advice: str = SAVE_FOR_WINDOWS
) -> MaskStepMemoryRefused:
    """Return the refusal of an image's masks (``mask_step_memory``), with what helps."""
    done = "Nothing was written." if read else "No pixel was read and nothing was written."
    return MaskStepMemoryRefused(
        f"the masks of {image} cannot be read within the memory limit: {why}. {done} Allow "
        f"more memory (memory_limit, or --memory-limit){advice} ({MASK_STEP_MEMORY})",
        advice,
    )


def limit_text(needed: int) -> str:
    """Return a memory limit of at least ``needed`` bytes as ``--memory-limit`` takes it: 22MiB."""
    return f"{-(-needed // 2**20)}MiB"


def plan_image(
    image: str,
    masks: Mapping[str, MaskFile],
    folder: Path | None,
    root: Path,
    memory_limit: int,
) -> ImageReads:
    """Return how an image's masks are read (the module docstring), from their headers.

    Raises
    ------
    MaskStepMemoryRefused
        For a windowed image whose masks cannot be read by window, or whose band of one row
        does not fit half the limit.
    MaskChangedError
        For a mask gone or changed since its header was bound (:mod:`.mask_binding`), before
        its storage header is read again.
    """
    # a mask gone or changed since its header was bound is MaskChangedError, not a read error
    scan_fingerprints(masks.values(), folder, root, False)
    decoded = {name: plane_read_pixels(m, folder, root) for name, m in masks.items()}
    whole = whole_plane_estimate(masks, decoded=decoded)
    if whole <= memory_limit:
        return ImageReads(WHOLE_PLANE, 0, whole, memory_limit)
    return plan_bands(image, masks, folder, root, memory_limit, whole)


def plan_bands(
    image: str,
    masks: Mapping[str, MaskFile],
    folder: Path | None,
    root: Path,
    memory_limit: int,
    whole: float = math.inf,
) -> ImageReads:
    """Return the windowed route's plan, whatever the masks' size; ``whole`` as measured there.

    Raises
    ------
    MaskStepMemoryRefused
        As :func:`plan_image`.
    """
    with _opened(image, masks, folder, root, memory_limit) as windows:
        width = _width(image, masks)
        height = _yx(next(iter(masks.values())).axes, next(iter(masks.values())).shape)[0]
        budget = memory_limit // BAND_SHARE
        one = _band_estimate(windows, 1, width, {})
        if one > budget:
            needed = limit_text(min(whole, BAND_SHARE * one))
            raise refuse(
                image,
                f"a band of one row needs about {format_bytes(one)}, over half the "
                f"limit of {format_bytes(memory_limit)}",
                advice=f": at least {needed}, and more is faster. The masks are "
                "already read in parts; saving them in smaller tiles or chunks also helps",
            )
        rows, caches = _best_bands(windows, (height, width), budget)
        estimate = _band_estimate(windows, rows, width, caches)
        return ImageReads(WINDOWED, rows, estimate, memory_limit, caches)


def _band_estimate(
    windows: Mapping[str, MaskWindows], rows: int, width: int, caches: Mapping[str, int]
) -> int:
    """Return the peak of one band of ``rows`` rows of every mask, its reads and its sums."""
    band = (0, rows, 0, width)
    reads = (w.plan(band, cache_bytes=caches.get(n, 0)).memory_estimate for n, w in windows.items())
    return sum(reads) + rows * width * B_BAND


def _tallest(
    windows: Mapping[str, MaskWindows], size: tuple[int, int], budget: int, caches: Mapping
) -> int:
    """Return the rows of the tallest band whose plan fits ``budget``; 0 when not one row does."""
    low, high = 0, size[0]
    while low < high:
        middle = (low + high + 1) // 2
        fits = _band_estimate(windows, middle, size[1], caches) <= budget
        low, high = (middle, high) if fits else (low, middle - 1)
    return low


def _best_bands(
    windows: Mapping[str, MaskWindows], size: tuple[int, int], budget: int
) -> tuple[int, dict[str, int]]:
    """Return the bands' height and the decoded pieces kept between them, within ``budget``.

    A band shorter than a compressed TIFF mask's strips or tiles decodes each of them again for
    every band that crosses it (#672). One row of them kept per mask is enough to decode each
    once: that is taken whenever it leaves room for a band, however thin, since decoding costs
    more than more bands do. The bands never change a result, only how often a piece is decoded.
    """
    rows = _tallest(windows, size, budget, {})
    kept = {}
    for name, window in windows.items():
        unit, nbytes = window.piece_rows
        if unit and rows < size[0] and rows % unit:
            kept[name] = nbytes
    with_kept = _tallest(windows, size, budget, kept) if kept else 0
    return (with_kept, kept) if with_kept else (rows, {})


def plan_reads(inventory: MaskInventory, root: Path, memory_limit: int) -> dict[str, ImageReads]:
    """Return how every image's masks are read, refusing before any pixel is read."""
    return {
        image: plan_image(image, inventory.for_image(image), inventory.folder, root, memory_limit)
        for image in inventory.images
    }


def plan_file(mask: MaskFile, folder: Path | None, root: Path, memory_limit: int) -> ImageReads:
    """Return how one mask file is read on its own (the binary rule's reads)."""
    return plan_image(mask.image, {mask.mask_type: mask}, folder, root, memory_limit)


def _width(image: str, masks: Mapping[str, MaskFile]) -> int:
    """Return the masks' common width; refuse masks of one image with different planes."""
    sizes = {tuple(_yx(m.axes, m.shape)) for m in masks.values()}
    if len(sizes) != 1:
        raise ValueError(
            f"the masks of {image} do not have the same height and width ({sorted(sizes)}); "
            "save every mask with its image's height and width (mask_size_mismatch)"
        )
    return next(iter(sizes))[1]


@contextmanager
def _opened(
    image: str,
    masks: Mapping[str, MaskFile],
    folder: Path | None,
    root: Path,
    limit: int,
    caches: Mapping[str, int] = MappingProxyType({}),
) -> Iterator[dict[str, MaskWindows]]:
    """Open every mask of an image for window reads; refuse one that cannot be read so."""
    with ExitStack() as stack:
        try:
            windows = {}
            for name, mask in masks.items():
                memory = {"memory_limit": limit, "cache_bytes": caches.get(name, 0)}
                opened = open_mask_windows(mask, folder, root, **memory)
                windows[name] = stack.enter_context(opened)
        except PlaneReadError as exc:  # the storage cannot be read in parts (or not at all)
            raise refuse(image, f"its masks cannot be read by window ({exc})") from exc
        yield windows


@contextmanager
def windowed_masks(
    image: str, masks: Mapping[str, MaskFile], folder: Path | None, root: Path, plan: ImageReads
) -> Iterator[WindowedPlanes]:
    """Open an image's masks for :meth:`WindowedPlanes.plane`, held open for all its planes."""
    with _opened(image, masks, folder, root, plan.memory_limit, plan.caches) as windows:
        yield WindowedPlanes(image, masks, windows, plan)


@dataclass(frozen=True)
class PlaneSums:
    """One plane's sums: each mask's labels, pieces and cut objects, each ordered pair's counts."""

    pieces: Mapping[str, tuple[np.ndarray, np.ndarray]]
    pairs: Mapping[tuple[str, str], Mapping[str, int]]
    objects: Mapping[str, PlaneObjects]


@dataclass(frozen=True)
class WindowedPlanes:
    """An image's masks open for window reads, with the bands' plan."""

    image: str
    masks: Mapping[str, MaskFile]
    windows: Mapping[str, MaskWindows]
    plan: ImageReads

    def bands(self, z: int | None, t: int | None) -> Iterator[dict[str, np.ndarray]]:
        """Yield each band of the plane, every mask's, top to bottom (as stored, unchecked)."""
        first = next(iter(self.masks.values()))
        height, width = _yx(first.axes, first.shape)
        for y in range(0, height, self.plan.rows):
            bounds = (y, min(y + self.plan.rows, height), 0, width)
            yield {
                name: self.windows[name].read(
                    bounds, z=z if "Z" in m.axes else None, t=t if "T" in m.axes else None
                )
                for name, m in self.masks.items()
            }

    def values(
        self, name: str, z: int | None, t: int | None
    ) -> Iterator[tuple[np.dtype, np.ndarray]]:
        """Yield the stored pixel type and distinct values of each band of one mask's plane."""
        mask = self.masks[name]
        height, width = _yx(mask.axes, mask.shape)
        for y in range(0, height, self.plan.rows):
            band = self.windows[name].read(
                (y, min(y + self.plan.rows, height), 0, width),
                z=z if "Z" in mask.axes else None,
                t=t if "T" in mask.axes else None,
            )
            yield band.dtype, np.unique(band)

    def plane(self, z: int, t: int, limits: Mapping[str, float]) -> PlaneSums:
        """Return the sums of one plane, each equal to the whole-plane scan's (module docstring).

        Raises
        ------
        ValueError
            The label check of the first mask, in order, whose plane holds a value that is not
            a label: the message of :func:`.masks.check_labels` on the whole plane. Every band
            of every mask is read first, so a band that cannot be decoded is raised before an
            earlier mask's label check (the whole-plane route reads and checks mask by mask;
            contract §15.1 documents the difference).
        MaskStepMemoryRefused
            When the running sums outgrow the half of the limit kept for them.
        """
        names = tuple(self.masks)
        ranges = {name: LabelRange() for name in names}
        pieces = {name: PieceStream() for name in names}
        sizes = {name: Tally() for name in names}
        pairs = {(a, b): PairStream() for i, a in enumerate(names) for b in names[i + 1 :]}
        borders = {name: BorderLabels() for name in names}
        usable = True
        for band in self.bands(z, t):
            for name in names:
                ranges[name].add(band[name])
            usable = usable and all(r.valid() for r in ranges.values())
            if not usable:  # read on for the whole plane's smallest and largest values
                continue
            for name in names:
                pieces[name].add(band[name])
                sizes[name].add(*label_sizes(band[name]))
                borders[name].add(band[name])
            for (a, b), stream in pairs.items():
                stream.add(band[a], band[b])
            del band
            sums = (*pieces.values(), *sizes.values(), *pairs.values(), *borders.values())
            self._check_sums(sums)
        for name in names:
            check_labels(ranges[name].extremes(), f"the mask {self.masks[name].path}")
        counts = {name: pieces[name].counts() for name in names}
        objects = {n: PlaneObjects(counts[n][0].size, borders[n].count()) for n in names}
        return PlaneSums(counts, _pair_counts(names, sizes, pairs, limits), objects)

    def _check_sums(self, sums: tuple) -> None:
        """Refuse sums that outgrow the half of the limit the bands' plan leaves them."""
        held = SUMS_FACTOR * sum(s.nbytes for s in sums)
        room = self.plan.memory_limit - self.plan.estimate
        if held > room:
            raise refuse(
                self.image,
                f"the sums of its labels need {format_bytes(held)} beside bands of "
                f"{format_bytes(self.plan.estimate)} (a mask with very many labels)",
                read=True,
                advice="; saving the masks in another format does not help",
            )


def _pair_counts(
    names: tuple[str, ...],
    sizes: Mapping[str, Tally],
    pairs: Mapping[tuple[str, str], PairStream],
    limits: Mapping[str, float],
) -> dict[tuple[str, str], Mapping[str, int]]:
    """Return every ordered pair's counts from the plane's sums, in the whole scan's order."""
    found = {}
    for child in names:
        for parent in names:
            if child == parent:
                continue
            stream = pairs.get((child, parent)) or pairs[(parent, child)]
            keys, shared = stream.shared.keys, stream.shared.values
            high, low = keys >> PAIR_SHIFT, keys & _PAIR_LOW
            kid_labels, host_labels = (high, low) if (child, parent) in pairs else (low, high)
            kid = np.searchsorted(sizes[child].keys, kid_labels)
            host = np.searchsorted(sizes[parent].keys, host_labels)
            order = np.lexsort((host, kid))  # by child, then parent
            overlaps = (kid[order], host[order], shared[order])
            child_sizes, parent_sizes = sizes[child].values, sizes[parent].values
            found[(child, parent)] = overlap_counts(
                child_sizes, parent_sizes, overlaps, stream.same_label, limits
            )
    return found
