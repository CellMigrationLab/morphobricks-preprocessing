"""The imaging units of an experiment as the channel screen shows them (headers only).

One :class:`.channel_labels.UnitLayout` per unit: the first image of the unit by sorted path is its
representative, the channel count comes from the axis roles the user confirmed (a colour image
has three samples), and the raw header names are read exactly as the header holds them. No pixel
is read here and nothing is inferred from the image content.
"""

from __future__ import annotations

from collections.abc import Collection, Iterable

from .axes import AxisReview
from .channel_labels import UnitLayout
from .discovery import DiscoveryResult
from .draft_answers import UnitKey
from .metadata import MetadataReport, TiffMetadata, header_channel_count
from .rgb_override import OVERRIDE_SAMPLES, lifted


def channel_count(meta: TiffMetadata, review: AxisReview) -> int | None:
    """Return the channels of one image under the confirmed roles; None when they do not fit.

    A colour (RGB) image has its three samples; otherwise the length of the ``C`` role, and one
    channel when the file has no ``C`` axis.
    """
    mapping = review.file_mappings.get(meta.relative_path)
    if mapping is None or meta.relative_path in review.axis_error_files:
        return None
    if meta.rgb_samples:
        return header_channel_count(meta)
    index = mapping.index_of("C")
    return 1 if index is None else int(meta.shape[index])


def slot_count(metadata: MetadataReport, review: AxisReview) -> int:
    """Return the largest channel count of any non-colour image (0 if none)."""
    counts = [
        channel_count(f, review) or 0 for f in metadata.files if f.readable and not f.rgb_samples
    ]
    return max(counts, default=0)


def header_names(metadata: MetadataReport) -> list[str]:
    """Return every raw channel name any readable image's header gives, once each, in order."""
    names = (n for f in metadata.files if f.readable for n in f.raw_channel_names if n)
    return list(dict.fromkeys(names))


def unit_images(
    discovery: DiscoveryResult, excluded: Collection[str]
) -> dict[UnitKey, tuple[str, ...]]:
    """Return the images to analyse of every unit, sorted by path."""
    found: dict[UnitKey, list[str]] = {}
    for leaf in discovery.leaves:
        key = (leaf.condition, leaf.biological_repeat, leaf.technical_repeat)
        found.setdefault(key, []).extend(i for i in leaf.images if i not in excluded)
    return {key: tuple(sorted(images)) for key, images in found.items() if images}


def unit_layouts(
    keys: Iterable[UnitKey],
    discovery: DiscoveryResult,
    excluded: Collection[str],
    metadata: MetadataReport,
    review: AxisReview,
) -> tuple[UnitLayout, ...]:
    """Return one layout per unit key, from the unit's first image by sorted path.

    A unit whose first image cannot be read, or does not fit the confirmed roles, is returned
    with a ``problem`` and no channels: the next image is **not** used instead. A unit whose
    other images do not all have the first one's header signature is ``uniform`` False, so the
    tag grid never puts it in a block with other units on its first image alone; one whose
    other images do not all have the first one's channel count is ``counts_agree`` False.
    """
    images = unit_images(discovery, excluded)
    headers = {f.relative_path: f for f in metadata.files}
    out = []
    for key in sorted(keys):
        found = images.get(key, ())
        if not found:
            out.append(UnitLayout(key, None, problem="the unit has no image to analyse"))
            continue
        first = found[0]
        meta = headers.get(first)
        count = channel_count(meta, review) if meta is not None and meta.readable else None
        if count is None:
            out.append(
                UnitLayout(
                    key,
                    first,
                    problem=f"{first} cannot be read or does not fit the confirmed axis roles",
                    images=len(found),
                )
            )
            continue
        signature = (count, tuple(meta.raw_channel_names), meta.rgb_samples)
        others = [_signature(headers.get(i), review) for i in found[1:]]
        uniform = all(other == signature for other in others)
        agree = all(other is not None and other[0] == count for other in others)
        three = three_samples(headers.get(i) for i in found)
        out.append(UnitLayout(key, first, *signature, "", len(found), uniform, agree, three))
    return tuple(out)


def three_samples(metas: Iterable[TiffMetadata | None]) -> bool:
    """Return whether the RGB header override would lift a unit's images (Spec RH1).

    True when some readable image has a TIFF header that does not say colour and every such
    image stores exactly three interleaved samples per pixel; unreadable images are left out
    (the run refuses them on their own). Headers only, no pixel.
    """
    lifts = [m for m in metas if m is not None and m.readable and lifted(m)]
    return bool(lifts) and all(m.interleaved_samples == OVERRIDE_SAMPLES for m in lifts)


def unit_channel_counts(layouts: Iterable[UnitLayout]) -> dict[UnitKey, int]:
    """Return the channel count of every unit whose images all have it, by unit key.

    A unit that cannot be tagged, or whose images disagree in channel count (or one of whose
    images has none known), is left out: its count is unknown
    (``unit_channel_count_unknown``), never the first image's.
    """
    return {u.key: u.channels for u in layouts if u.usable and u.counts_agree}


def _signature(meta: TiffMetadata | None, review: AxisReview) -> tuple | None:
    """Return an image's header signature (count, raw names, colour); None when unreadable."""
    if meta is None or not meta.readable:
        return None
    count = channel_count(meta, review)
    return None if count is None else (count, tuple(meta.raw_channel_names), meta.rgb_samples)


def draft_unit_layouts(draft: object, pre: object, review: AxisReview) -> tuple[UnitLayout, ...]:
    """Return the layout of every unit of a draft, read from a folder check through the roles.

    The units are the draft's rows; ``pre`` is the folder check (:class:`.run.Preflight`).
    The notebook's *Channels* screen and Python's strict description both take their units'
    channel counts from here (:func:`unit_channel_counts`).
    """
    keys = [(r.condition, r.biological_repeat, r.technical_repeat) for r in draft.unit_rows()]
    return unit_layouts(keys, pre.discovery, pre.excluded, pre.metadata, review)


__all__ = [
    "channel_count",
    "draft_unit_layouts",
    "header_names",
    "slot_count",
    "three_samples",
    "unit_channel_counts",
    "unit_images",
    "unit_layouts",
]
