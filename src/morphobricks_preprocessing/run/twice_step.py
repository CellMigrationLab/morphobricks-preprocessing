"""Look for images that are there twice (:mod:`..image_twice`), and record what was found.

Two steps, on single planes only:

- **the same pixels in another file**: images with the same histogram in every channel, from the
  table's rows, are read to be sure, and only those. One turned or mirrored has the same histogram;
- **the same field in two images**, from the small copies and bright spots the run kept of each
  (:mod:`..small_copy`).

The result is a field of the run's report, with the bright spots: a later run that takes images over
compares the new ones with them and reads none again. The pairs found among them are kept.
"""

from __future__ import annotations

import hashlib
import logging
from collections import Counter
from collections.abc import Iterable, Mapping, Set
from dataclasses import replace

import numpy as np
from morphobricks_normalization.records import PlaneRecord

from ..image_groups import single_images
from ..image_twice import (
    EMPTY,
    FEW_SPOTS,
    FIELD,
    IN_PLACE,
    NOT_READ,
    SAME_FIELD,
    SAME_PIXELS,
    SAME_VALUES,
    VERSION,
    Alike,
    Copies,
    Fields,
    pair_data,
    same_fields,
    same_pixels,
    same_values,
)
from ..manifest import RunSettings
from ..planes import PlaneReadError, iter_xyc_planes
from ..small_copy import SmallCopy, packed, unpacked
from .light_step import light_image
from .spot_stain import size_groups
from .state import RunState
from .steps import Rows

logger = logging.getLogger(__name__)


def twice_step(run: RunState, rows: Rows, settings: RunSettings) -> dict:
    """Return what a completed run's report says of images that are there twice."""
    summed = {path for path in rows.volumes if rows.light.get(path)}
    apart = single_images(rows.entries.values(), run.inputs.image_type, summed)
    entries = {path: entry for path, entry in rows.entries.items() if path not in apart}
    pairs, copies = _pixel_pairs(run, _value_keys(rows.records, entries), settings, rows)
    sizes = size_groups(entries.values())
    earlier = _Earlier(run.earlier, entries.keys() - rows.light.keys())
    kept = {path: rows.light.get(path) or earlier.spots.get(path, {}) for path in entries}
    images = [
        Copies(
            light_image(entry, "", rows.light.get(path)),
            {name: copy.spots for name, copy in kept[path].items()},
            sizes[path],
            max((copy.by for copy in kept[path].values()), default=1),
        )
        for path, entry in entries.items()
        if path not in copies  # the image it is a copy of is compared for both
    ]
    fields = same_fields(images, rows.workers, [p["images"] for p in earlier.pairs])
    alike, reasons = fields.pairs, fields.reasons
    pairs += [*earlier.pairs, *(pair_data(pair, SAME_FIELD) for pair in alike)]
    if earlier.known and not entries.keys() & rows.light.keys():  # no new image to compare with
        reasons = {path: why for path, why in reasons.items() if why != NOT_READ}
    named = {path for pair in pairs if pair["found"] == SAME_FIELD for path in pair["images"]}
    reasons |= {path: why for path, why in earlier.reasons.items() if path not in named}
    spots = {path: packed(found) for path, copy in kept.items() if (found := _spots_only(copy))}
    found = {"version": VERSION, "pairs": pairs, "not_compared": dict(sorted(reasons.items()))}
    # Without a new image the small copies are not at hand: what the earlier run says stays true.
    same = earlier.images == rows.entries.keys() and not entries.keys() & rows.light.keys()
    found |= earlier.looked if same and earlier.looked else _looked(fields)
    return {FIELD: {**found, "spots": dict(sorted(spots.items()))}}


def _looked(fields: Fields) -> dict:
    """Return how many pairs were compared, and the most alike one that is not named, as data.

    That one has the number of spots it ``needed``.
    """
    closest = None
    if fields.closest is not None:
        closest = pair_data(fields.closest, SAME_FIELD)
        closest["spots"]["needed"] = fields.closest.spots.least
    return {"compared": fields.compared, "closest": closest}


def _spots_only(copies: Mapping[str, SmallCopy]) -> dict[str, SmallCopy]:
    """Return the channels with spots of an image, without their tile means."""
    return {name: replace(copy, tiles=None) for name, copy in copies.items() if len(copy.spots)}


class _Earlier:
    """What the earlier run found of the images ``over``, which are taken over from it.

    Nothing where its report is not there, or is one of another version of the search.
    """

    def __init__(self, report: Mapping, over: Set[str]) -> None:
        found = _recorded(report)
        self.known = bool(found)
        self.looked = {key: found[key] for key in ("compared", "closest") if key in found}
        self.images = set(report.get("images") or ())
        self.spots = {p: unpacked(c) for p, c in found.get("spots", {}).items() if p in over}
        pairs = [pair for pair in found.get("pairs", []) if pair["found"] == SAME_FIELD]
        self.pairs = [pair for pair in pairs if over.issuperset(pair["images"])]
        why = found.get("not_compared", {})
        self.reasons = {p: w for p, w in why.items() if p in over and w in _OF_THE_IMAGE}


_OF_THE_IMAGE = frozenset({EMPTY, FEW_SPOTS, IN_PLACE})
"""The reasons that stay true of an image when others join it."""


def _recorded(report: Mapping) -> Mapping:
    """Return what the report of an earlier run says of this search, when it is the same one."""
    found = report.get(FIELD)
    return found if isinstance(found, Mapping) and found.get("version") == VERSION else {}


def earlier_stain(report: Mapping) -> str | None:
    """Return the channel in which the run of a report looked for bright spots; None without one."""
    number = Counter(name for of in _recorded(report).get("spots", {}).values() for name in of)
    return max(sorted(number), key=number.__getitem__, default=None)


def _value_keys(records: Iterable[PlaneRecord], images: Mapping) -> dict[str, tuple | None]:
    """Return what is equal for two images with the same histogram in every channel.

    None for an image that holds one single value in every channel: empty images are no copies.
    """
    keys: dict[str, tuple | None] = {}
    for record in records:
        if record.source_relative_path not in images:
            continue
        keys[record.source_relative_path] = value_key(record)
    return keys


def value_key(record: PlaneRecord) -> tuple | None:
    """Return what is equal for two planes with the same histograms; None for an empty plane."""
    found = []
    for channel, h in sorted(zip(record.channels, record.histograms, strict=True)):
        counts = hashlib.sha256(np.ascontiguousarray(h.counts).data).hexdigest()
        found.append((channel, h.pixel_min, h.pixel_max, counts))
    return None if all(low == high for _, low, high, _ in found) else tuple(found)


def _pixel_pairs(
    run: RunState, keys: Mapping[str, tuple | None], settings: RunSettings, rows: Rows
) -> tuple[list[dict], set[str]]:
    """Return the pairs with the same pixels, and the second image of each.

    Copies of a whole file are not read: the manifest already says so. Images whose pixels cannot
    be compared here (two are too large to hold, or no longer readable) are named as having the
    same values only.
    """
    pairs, copies = [], set()
    for same in same_values(keys):
        leaders: list[str] = []
        for path in same:
            content = rows.entries[path].content_sha256
            for leader in leaders:
                if content is not None and content == rows.entries[leader].content_sha256:
                    copies.add(path)
                    break
                how = _how_alike(run, leader, path, settings)
                if how is not None:
                    found = SAME_VALUES if how == SAME_VALUES else SAME_PIXELS
                    pairs.append(pair_data(Alike(leader, path, 1.0), found, how))
                    copies.add(path)
                    break
            else:
                leaders.append(path)
    return pairs, copies


def _how_alike(run: RunState, first: str, second: str, settings: RunSettings) -> str | None:
    """Read two images; return how the second is a copy of the first, None when it is not."""
    try:
        a, b = (_channels(run, path, settings) for path in (first, second))
    except PlaneReadError:
        logger.warning("Cannot read %s and %s again to compare them", first, second, exc_info=True)
        return SAME_VALUES
    return SAME_VALUES if a is None or b is None else same_pixels(a, b)


def _channels(run: RunState, path: str, settings: RunSettings) -> list[np.ndarray] | None:
    """Return every channel of a single plane; None when it is too large to be held whole."""
    found = []
    for plane in iter_xyc_planes(  # one plane, read while its file is open
        run.pre.discovery.root / path,
        run.checked.review.file_mappings[path],
        memory_limit=settings.memory_limit,
        bin_count=settings.bin_count,
        histogram_settings=settings.histogram,
    ):
        for c in range(plane.channel_count):
            channel = plane.channel(c)
            size = int(np.prod(channel.shape)) * channel.dtype.itemsize * plane.channel_count
            if channel.pixels is None or 2 * size > settings.memory_limit:
                return None
            found.append(channel.pixels)
    return found


__all__ = ["earlier_stain", "twice_step"]
