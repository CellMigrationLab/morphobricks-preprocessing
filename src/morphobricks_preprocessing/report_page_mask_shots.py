"""Which pictures show the masks, and in which channel (design ``html-report.md`` section 7).

Each mask is outlined on the channel it follows best over the run (:mod:`.mask_follow`), so
nuclei are drawn on the nuclear stain without knowing its name; a channel the description says the
mask was made from comes first. :func:`mask_shots` chooses the images: those in which a mask
follows nothing, one of each condition for every mask, the one each mask follows least, then more
per condition while the page has room. Pure and deterministic: :mod:`.report_page_pictures` reads
them.
"""

from __future__ import annotations

import math
from collections.abc import Collection, Iterator, Sequence
from dataclasses import dataclass, replace

import numpy as np

from .image_type import RGB
from .inspection_display import Mark
from .manifest_files import FileEntry
from .manifest_volume import VOLUME
from .mask_follow import FOLLOWS
from .preview_render import outline
from .report_page_model import CHECKED, NO_LONGER, NOT_CHECKED, DrawnMask, PageInputs, Shot

BINARY = "binary"
FIELDS = 12
"""Conditions shown with one image at most, on a page without masks."""
CONDITIONS = 24
"""Pictures with one image of each condition, over all masks, and conditions named, at most."""
EACH = 12
"""Conditions shown for one mask at most."""
SIDES = ((6, 512), (12, 384), (CONDITIONS, 256))
"""A picture's long side in pixels at most, by up to how many conditions there are to show."""
PICTURES = 8
"""Pictures of masks after the first image of each condition, at most in all."""
IN_COLOUR = 4
"""The same for colour images, whose pictures are about four times larger as files."""
ASTRAY = 4
"""Pictures of masks that follow no channel at most."""
PER_CONDITION = 3
"""Images of one condition shown per mask at most."""
OUTLINES = {"magenta": (255, 40, 255), "yellow": (255, 210, 60)}
"""The outline colours, by the place of a mask in its picture: the one place that says them.
They stay apart for a colour-blind reader, and show on a grey, merged or stained picture."""
COLOURS = tuple(OUTLINES)
"""Their names, for the texts."""
OUTSIDE = ((10, 60, 110), (0, 95, 20))
"""Laid over what is outside a region (a binary mask): blue on grey, green on a colour image."""
LINES_ACROSS = 200
"""The long side of a picture by the width of an outline: as thick in every picture."""


def _outline_of(mask: DrawnMask, labels: np.ndarray) -> tuple[tuple[int, int, int], int]:
    """Return the colour of a mask's outlines, and their width on a picture with these labels.

    Two pixels at least, then at most a quarter of the typical thickness of an object, so that small
    or thin ones are not hidden.
    """
    colour, width = (
        tuple(OUTLINES.values())[mask.colour],
        max(2, math.ceil(max(labels.shape) / LINES_ACROSS)),
    )
    if border := np.count_nonzero(outline(labels)):  # of a disc: its diameter; less if it is thin
        across = 4 * np.count_nonzero(labels) / border
        width = min(width, max(2, round(across / 4)))
    return colour, width


def mark_of(shot: Shot, mask: DrawnMask, labels: np.ndarray) -> Mark:
    """Return a mask as it is drawn: its outlines, or the tint outside a region."""
    if mask.region:
        stained = len(shot.channels) == 3 and not shot.merged
        return Mark(labels, OUTSIDE[stained], True)
    colour, width = _outline_of(mask, labels)
    return Mark(labels, colour, width=width)


_ORDER = {"instances": 0, BINARY: 1, "parent_labels": 2}

DECLARED, CONTRAST, COLOUR, UNKNOWN = "declared", "contrast", "colour", "unknown"
"""Why a mask is drawn on its channel: declared as its source, the strongest contrast, a colour
image, or not known (nothing could be compared)."""
TYPICAL, LEAST, NONE_FOLLOWED, DOUBTED = "", "least", "none", "doubted"
"""Why an image is shown: an example, the one the mask follows least, one it does not follow, or
one that another mask does not follow, so that this mask is in doubt too."""
IN_DOUBT = (NONE_FOLLOWED, DOUBTED)
"""Pictures of the card on masks that may not match, never examples."""


@dataclass(frozen=True)
class MaskShot:
    """One picture of a mask: whose, in which condition, and why this image."""

    mask_id: str
    condition: str
    why: str
    shot: Shot


def mask_files(inputs: PageInputs) -> dict[tuple[str, str], str]:
    """Return ``{(mask ID, image path): mask path}`` of the files that may be drawn.

    Never a refused file, nor one that is no longer what the run recorded.
    """
    return {
        (f.mask_id, f.image): f.path
        for f in inputs.masks.files
        if f.image
        and (f.state in (CHECKED, NOT_CHECKED) or (f.state == NO_LONGER and not f.changed))
    }


def drawn_masks(inputs: PageInputs) -> tuple[str, ...]:
    """Return the masks that may be drawn: instances first, then binary, then the others."""
    files = {mask for mask, _ in mask_files(inputs)}
    declared = [(m, kind) for m, _, kind in inputs.masks.declared if m in files]
    return tuple(m for m, kind in sorted(declared, key=lambda d: (_ORDER.get(d[1], 3), d[0])))


def mask_channel(inputs: PageInputs, mask_id: str, entry: FileEntry) -> tuple[tuple, str]:
    """Return the channels a mask is drawn on in an image, and why (:data:`DECLARED`, ...)."""
    ids = tuple(entry.channel_ids)
    if inputs.manifest.image_type == RGB and len(ids) == 3:
        return ids, COLOUR
    declared = inputs.description.masks if inputs.description is not None else {}
    sources = (declared[mask_id].source_channels or ()) if mask_id in declared else ()
    if among := [c for c in sources if c in ids]:
        return (inputs.follows.channel(mask_id, among) or among[0],), DECLARED
    found = _own_channel(inputs, mask_id, ids)
    return ((found,), CONTRAST) if found else (ids[:1], UNKNOWN)


def _own_channel(inputs: PageInputs, mask_id: str, ids: Sequence[str]) -> str | None:
    """Return the channel of an image a mask differs most in; None when nothing was compared.

    A mask that follows no channel clearly (:data:`.mask_follow.FOLLOWS`), as cells that fill the
    image, is not drawn on one that another mask does follow, when there is another: outlines of
    cells cannot be judged on a nuclear stain.
    """
    follows = inputs.follows
    order = [(c, value) for c, value in follows.channels(mask_id) if c in ids]
    if not order or order[0][1] >= FOLLOWS:
        return order[0][0] if order else None
    others = {
        follows.channels(m)[0] for m in drawn_masks(inputs) if m != mask_id and follows.channels(m)
    }
    taken = {channel for channel, value in others if value >= FOLLOWS}
    return next((c for c, _ in order if c not in taken), order[0][0])


def _planes(inputs: PageInputs) -> list[FileEntry]:
    """Return the plane images by path (Z-stacks have pictures of their own)."""
    planes = (e for e in inputs.manifest.files if e.image_kind != VOLUME)
    return sorted(planes, key=lambda e: e.relative_path)


def drawn_mask(inputs: PageInputs, mask_id: str, path: str, place: int = 0) -> DrawnMask:
    """Return a mask as it is drawn on one image: its file, kind and colour.

    ``place`` is that of the mask in its picture, which gives its colour (:data:`OUTLINES`).
    """
    kinds = {m: kind for m, _, kind in inputs.masks.declared}
    path, region = mask_files(inputs)[mask_id, path], kinds[mask_id] == BINARY
    return DrawnMask(mask_id, path, region, place % len(OUTLINES))


def follow_shots(inputs: PageInputs, within: int, side: int) -> list[Shot]:
    """Return one shot per plane image with a mask: every channel and every mask that is drawn.

    ``side`` is the long side of the reduced plane its masks are compared on, in pixels at most.
    """
    masks, files, shots = drawn_masks(inputs), mask_files(inputs), []
    for entry in _planes(inputs):
        path = entry.relative_path
        mine = tuple(DrawnMask(m, files[m, path], False) for m in masks if (m, path) in files)
        if mine:
            ids = tuple(entry.channel_ids)
            shots.append(Shot(path, path, ids, masks=mine, side=side, within=within))
    return shots


def in_doubt(inputs: PageInputs) -> dict[tuple[str, str], str]:
    """Return why each mask in doubt is, by ``(mask, image)``: it, or another one, matches nothing.

    When a mask follows no channel in an image, the image's other masks are in doubt too, except
    one that itself follows its channel there (:data:`.mask_follow.FOLLOWS`): it fits the image.
    """
    astray = inputs.follows.astray()
    found = {(a.mask_id, a.path): NONE_FOLLOWED for a in astray}
    paths, files = sorted({a.path for a in astray}), mask_files(inputs)
    for mask in drawn_masks(inputs):
        seen = {i.path: i.channels for i in inputs.follows.of(mask)}
        for path in paths:
            channel = inputs.follows.channel(mask, tuple(seen.get(path, ())))
            fits = channel is not None and abs(seen[path][channel].value) >= FOLLOWS
            if (mask, path) in files and not fits:
                found.setdefault((mask, path), DOUBTED)
    return found


def number_places(labels: np.ndarray) -> tuple[tuple[int, float, float], ...]:
    """Return ``(number, x, y)`` of each label drawn: its pixel nearest its middle, as shares."""
    rows, columns = np.nonzero(labels)
    numbers, found = labels[rows, columns], []
    for number in np.unique(numbers):
        y, x = (at[numbers == number] for at in (rows, columns))
        near = int(np.argmin((y - y.mean()) ** 2 + (x - x.mean()) ** 2))
        place = (x[near] + 0.5) / labels.shape[1], (y[near] + 0.5) / labels.shape[0]
        found.append((int(number), *map(float, place)))
    return tuple(found)


def _examples(
    inputs: PageInputs, named: set[str], doubtful: Collection[tuple[str, str]], order: Sequence[str]
) -> dict[str, dict[str, list[FileEntry]]]:
    """Return the images each mask may be shown on, by mask and condition, the best first.

    Never one in which the mask is ``doubtful`` (:func:`in_doubt`).
    Images the outlier check does not name first, then in the ``order`` given (else by path), and
    one of each repeat before a second.
    """
    files, at = mask_files(inputs), {path: i for i, path in enumerate(order)}

    def place(entry: FileEntry) -> tuple[bool, int, str]:
        path = entry.relative_path
        return path in named, at.get(path, len(at)), path

    found: dict[str, dict[str, list[FileEntry]]] = {}
    for mask in drawn_masks(inputs):
        repeats: dict[tuple[str, str], int] = {}
        ranks: dict[str, list[tuple]] = {}
        for entry in sorted(_planes(inputs), key=place):
            pair = (mask, entry.relative_path)
            if pair in files and pair not in doubtful:
                key = (entry.labels[0], entry.labels[1])
                named_last, *rest = place(entry)
                rank = (named_last, repeats.get(key, 0), *rest)
                repeats[key] = repeats.get(key, 0) + 1
                ranks.setdefault(entry.labels[0], []).append((rank, entry))
        found[mask] = {
            c: [e for _, e in sorted(those, key=lambda r: r[0])]
            for c, those in sorted(ranks.items())
        }
    return found


def shown_conditions(inputs: PageInputs) -> int:
    """Return for how many conditions each mask has a picture at most: a number that can be read."""
    return max(1, min(EACH, CONDITIONS // max(1, len(drawn_masks(inputs)))))


def _rounds(
    inputs: PageInputs, named: set[str], order: Sequence[str]
) -> Iterator[list[tuple[str, str, str]]]:
    """Yield the rounds of ``(mask, path, why)``, the most useful first.

    A mask in doubt in an image is no example there (:func:`in_doubt`).
    """
    doubtful, most = in_doubt(inputs), shown_conditions(inputs)
    yield [(mask, path, why) for (mask, path), why in doubtful.items()][:ASTRAY]
    examples = {
        mask: list(of.values())[:most]
        for mask, of in _examples(inputs, named, doubtful, order).items()
    }

    def nth(n: int) -> list[tuple[str, str, str]]:
        """Return example ``n`` of each condition: of every mask before the next condition."""
        return [
            (mask, of[i][n].relative_path, TYPICAL)
            for i in range(most)
            for mask, of in examples.items()
            if i < len(of) and n < len(of[i])
        ]

    yield nth(0)
    for mask in examples:
        fits = [i.path for i in inputs.follows.weakest(mask) if (mask, i.path) not in doubtful]
        if len(fits) > 1:
            yield [(mask, fits[0], LEAST)]
    for n in range(1, PER_CONDITION):
        yield nth(n)


def mask_shots(inputs: PageInputs, named: set[str], order: Sequence[str] = ()) -> list[MaskShot]:
    """Return the pictures of the masks, the most useful first.

    The first image of each condition shown always is; then a round (the least followed image of a
    mask, or one more image of every condition) is shown whole or not at all within
    :data:`PICTURES` (:data:`IN_COLOUR`) more.
    ``named`` are the images the outlier check names: examples avoid them. ``order`` are the images,
    the most representative first.
    """
    entries = {e.relative_path: e for e in inputs.manifest.files}
    chosen: dict[tuple[str, str], str] = {}
    if not drawn_masks(inputs):
        return []
    most = IN_COLOUR if inputs.manifest.image_type == RGB else PICTURES
    for index, wanted in enumerate(_rounds(inputs, named, order)):
        new = {(m, p): why for m, p, why in wanted if (m, p) not in chosen}
        if index < 2:
            chosen, most = chosen | new, most + len(new)
        elif len(chosen) + len(new) <= most:
            chosen |= new
    conditions = {entries[path].labels[0] for _, path in chosen}
    side = next((s for n, s in SIDES if len(conditions) <= n), SIDES[-1][1])
    found = []
    for (mask, path), why in chosen.items():
        drawn, (shown, _) = (
            drawn_mask(inputs, mask, path),
            mask_channel(inputs, mask, entries[path]),
        )
        shot = Shot(f"mask-{mask}-{path}", path, shown, "", (drawn,), not drawn.region, side=side)
        found.append(MaskShot(mask, entries[path].labels[0], why, shot))
    if inputs.manifest.image_type == RGB:  # a region on a stain: a closer look at its edge
        regions = [m for m in found if m.shot.masks[0].region]
        for m in sorted(regions, key=lambda m: m.why != LEAST)[:1]:
            close = replace(m.shot, key=f"{m.shot.key}-close", centre=True)
            found.append(replace(m, shot=close))
    return found


def edge_window(inside: np.ndarray, size: tuple[int, int]) -> tuple[int, int, bool] | None:
    """Return where to look closely at a region: ``(row, column, at its edge)`` of a window.

    ``inside`` is the region as a boolean plane, ``size`` the window's rows and columns. The
    window is the one nearest half full, so that it holds the region, its edge and what is
    outside; of equal ones the fuller, then the nearest to the middle. None without a region.
    """
    if not inside.any():
        return None
    high, wide = (min(n, of) for n, of in zip(size, inside.shape, strict=True))
    sums = np.pad(inside.astype(np.int64), ((1, 0), (1, 0))).cumsum(0).cumsum(1)
    full = sums[high:, wide:] - sums[:-high, wide:] - sums[high:, :-wide] + sums[:-high, :-wide]
    rows, columns = np.ogrid[: full.shape[0], : full.shape[1]]
    middle = (2 * rows - full.shape[0] + 1) ** 2 + (2 * columns - full.shape[1] + 1) ** 2
    order = np.lexsort((middle.ravel(), -full.ravel(), np.abs(2 * full - high * wide).ravel()))
    row, column = np.unravel_index(order[0], full.shape)
    return int(row), int(column), bool(0 < full[row, column] < high * wide)


def middle(height: int, width: int, high: int, wide: int) -> tuple[int, int, int, int]:
    """Return the bounds ``(y0, y1, x0, x1)`` of ``high`` × ``wide`` pixels in the middle."""
    y, x = (height - high) // 2, (width - wide) // 2
    return y, y + high, x, x + wide


def object_window(labels: np.ndarray, size: tuple[int, int]) -> tuple[int, int, bool] | None:
    """Return the ``(row, column, False)`` of a window of ``size`` around one whole object.

    None when the window in the middle of the plane holds a whole one already, or there is none.
    The object is the one nearest to the middle.
    """
    high, wide = (min(n, of) for n, of in zip(size, labels.shape, strict=True))
    top, left = ((of - n) // 2 for n, of in zip((high, wide), labels.shape, strict=True))
    seen = labels[top : top + high, left : left + wide]
    cut = np.concatenate((seen[0], seen[-1], seen[:, 0], seen[:, -1]))
    if np.setdiff1d(seen, np.append(cut, 0)).size or not labels.any():
        return None
    rows, columns = np.nonzero(labels)
    numbers, counts = np.unique(labels[rows, columns], return_counts=True)
    order = np.searchsorted(numbers, labels[rows, columns])
    y, x = (np.bincount(order, at) / counts for at in (rows, columns))
    near = np.argmin((y - labels.shape[0] / 2) ** 2 + (x - labels.shape[1] / 2) ** 2)
    row = min(max(0, round(y[near] - high / 2)), labels.shape[0] - high)
    column = min(max(0, round(x[near] - wide / 2)), labels.shape[1] - wide)
    return int(row), int(column), False


__all__ = [
    "COLOURS",
    "OUTLINES",
    "mark_of",
    "CONTRAST",
    "COLOUR",
    "DECLARED",
    "DOUBTED",
    "IN_DOUBT",
    "LEAST",
    "NONE_FOLLOWED",
    "MaskShot",
    "drawn_mask",
    "drawn_masks",
    "in_doubt",
    "edge_window",
    "follow_shots",
    "mask_channel",
    "mask_files",
    "mask_shots",
    "middle",
    "object_window",
    "shown_conditions",
]
