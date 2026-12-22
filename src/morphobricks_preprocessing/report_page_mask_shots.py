"""Which pictures show the masks, and in which channel (design ``html-report.md`` section 7).

Each mask is outlined on the channel it follows best over the run (:mod:`.mask_follow`), so
nuclei are drawn on the nuclear stain without knowing its name; a channel the description says the
mask was made from comes first. :func:`mask_shots` chooses the images: those in which a mask
follows nothing, one per condition, the one each mask follows least, then more per condition while
the page has room. Pure and deterministic: :mod:`.report_page_pictures` reads them.
"""

from __future__ import annotations

from collections.abc import Iterator
from dataclasses import dataclass, replace

from .image_type import RGB
from .manifest_files import FileEntry
from .manifest_volume import VOLUME
from .report_page_model import CHECKED, NO_LONGER, NOT_CHECKED, DrawnMask, PageInputs, Shot

BINARY = "binary"
FIELDS = 12
"""Conditions shown with one image at most."""
PICTURES = 8
"""Pictures of masks after the first image of each condition, at most in all."""
IN_COLOUR = 4
"""The same for colour images, whose pictures are about four times larger as files."""
ASTRAY = 4
"""Pictures of masks that follow no channel at most."""
PER_CONDITION = 3
"""Images of one condition shown per mask at most."""
COLOURS = ("yellow", "light blue", "pink", "green")
"""The outline colours by place (:data:`.report_page_pictures.OUTLINES`); the last one is that of
colour images, whose stains are often pink, blue or brown."""
_ORDER = {"instances": 0, BINARY: 1, "parent_labels": 2}

DECLARED, CONTRAST, COLOUR, UNKNOWN = "declared", "contrast", "colour", "unknown"
"""Why a mask is drawn on its channel: declared as its source, the strongest contrast, a colour
image, or not known (nothing could be compared)."""
TYPICAL, LEAST, NONE_FOLLOWED = "", "least", "none"
"""Why an image is shown: an example, the one the mask follows least, or one it does not follow."""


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
    found = inputs.follows.channel(mask_id, ids)
    return ((found,), CONTRAST) if found else (ids[:1], UNKNOWN)


def _planes(inputs: PageInputs) -> list[FileEntry]:
    """Return the plane images by path (Z-stacks have pictures of their own)."""
    planes = (e for e in inputs.manifest.files if e.image_kind != VOLUME)
    return sorted(planes, key=lambda e: e.relative_path)


def _drawn(inputs: PageInputs, mask_id: str, path: str) -> DrawnMask:
    """Return a mask as it is drawn on one image: its file, kind and colour."""
    masks = drawn_masks(inputs)
    kinds = {m: kind for m, _, kind in inputs.masks.declared}
    last = len(COLOURS) - 1
    place = last if inputs.manifest.image_type == RGB else masks.index(mask_id) % last
    return DrawnMask(mask_id, mask_files(inputs)[mask_id, path], kinds[mask_id] == BINARY, place)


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


def _examples(inputs: PageInputs, named: set[str]) -> dict[str, dict[str, list[FileEntry]]]:
    """Return the images each mask may be shown on, by mask and condition, the best first.

    Images the outlier check does not name first, and one of each repeat before a second.
    """
    files = mask_files(inputs)
    found: dict[str, dict[str, list[FileEntry]]] = {}
    for mask in drawn_masks(inputs):
        repeats: dict[tuple[str, str], int] = {}
        order: dict[str, list[tuple]] = {}
        for entry in sorted(_planes(inputs), key=lambda e: e.relative_path in named):
            if (mask, entry.relative_path) in files:
                key = (entry.labels[0], entry.labels[1])
                rank = (entry.relative_path in named, repeats.get(key, 0), entry.relative_path)
                repeats[key] = repeats.get(key, 0) + 1
                order.setdefault(entry.labels[0], []).append((rank, entry))
        found[mask] = {
            c: [e for _, e in sorted(those, key=lambda r: r[0])]
            for c, those in sorted(order.items())
        }
    return found


def _rounds(inputs: PageInputs, named: set[str]) -> Iterator[list[tuple[str, str, str]]]:
    """Yield the rounds of ``(mask, path, why)``, the most useful first."""
    astray = inputs.follows.astray()
    yield [(a.mask_id, a.path, NONE_FOLLOWED) for a in astray[:ASTRAY]]
    examples = _examples(inputs, named)
    kinds = {m: kind for m, _, kind in inputs.masks.declared}
    main = [m for m in examples if kinds[m] in ("instances", BINARY)][:2] or list(examples)[:1]

    wrong = {(a.mask_id, a.path) for a in astray}

    def least(mask: str) -> list[tuple[str, str, str]]:
        fits = [i.path for i in inputs.follows.weakest(mask) if (mask, i.path) not in wrong]
        return [(mask, fits[0], LEAST)] if len(fits) > 1 else []

    def nth(mask: str, n: int) -> list[tuple[str, str, str]]:
        """Return example ``n`` of each condition; the second mask starts at the second."""
        conditions, found = list(examples[mask].values())[:FIELDS], []
        for those in conditions:
            if n < len(those):
                place = (n + (mask in main[1:])) % len(those)
                found.append((mask, those[place].relative_path, TYPICAL))
        return found

    yield nth(main[0], 0)
    # Every other mask first: the main one is shown already, in each condition.
    yield [shown for m in examples if m != main[0] for shown in least(m)]
    yield least(main[0])
    for n in range(PER_CONDITION):
        for mask in main:
            yield nth(mask, n)
    for mask in examples:
        if mask not in main:
            yield [e for e in nth(mask, 0) if e[:2] not in wrong][:1]


def mask_shots(inputs: PageInputs, named: set[str]) -> list[MaskShot]:
    """Return the pictures of the masks, the most useful first.

    A round (one image of every condition, or the least followed image of every mask) is shown
    whole or not at all within :data:`PICTURES` (:data:`IN_COLOUR`); the first image of every
    condition always is.
    ``named`` are the images the outlier check names: examples avoid them.
    """
    entries = {e.relative_path: e for e in inputs.manifest.files}
    chosen: dict[tuple[str, str], str] = {}
    if not drawn_masks(inputs):
        return []
    most = IN_COLOUR if inputs.manifest.image_type == RGB else PICTURES
    for index, wanted in enumerate(_rounds(inputs, named)):
        new = {(m, p): why for m, p, why in wanted if (m, p) not in chosen}
        if index < 2 or len(chosen) + len(new) <= most:
            chosen |= new
    found = []
    for (mask, path), why in chosen.items():
        drawn, (shown, _) = (
            _drawn(inputs, mask, path),
            mask_channel(inputs, mask, entries[path]),
        )
        shot = Shot(f"mask-{len(found)}", path, shown, "", (drawn,), not drawn.region)
        found.append(MaskShot(mask, entries[path].labels[0], why, shot))
    if inputs.manifest.image_type == RGB:  # a region on a stain: its edges need a closer look
        regions = [m for m in found if m.shot.masks[0].region]
        for m in sorted(regions, key=lambda m: m.why != LEAST)[:1]:
            close = replace(m.shot, key=f"{m.shot.key}-close", centre=True)
            found.append(replace(m, shot=close))
    return found


__all__ = [
    "COLOURS",
    "CONTRAST",
    "COLOUR",
    "DECLARED",
    "LEAST",
    "NONE_FOLLOWED",
    "MaskShot",
    "drawn_masks",
    "follow_shots",
    "mask_channel",
    "mask_files",
    "mask_shots",
]
