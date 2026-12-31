"""Look for images that are there twice (:mod:`..image_twice`), and record what was found.

Two steps, on single planes only:

- **the same pixels in another file**: images with the same histogram in every channel, from the
  table's rows, are read to be sure, and only those. One turned or mirrored has the same histogram;
- **the same field in two images**, from the small copies and bright spots the run kept of each
  (:mod:`..small_copy`).

The result is a field of the run's report. Images taken over from the earlier run have no small
copy: they keep the pairs that run found among them, and are not compared with the new images.
"""

from __future__ import annotations

import hashlib
import logging
from collections.abc import Iterable, Mapping, Sequence

import numpy as np
from morphobricks_normalization.records import PlaneRecord

from ..image_groups import single_images
from ..image_points import reduction
from ..image_twice import (
    FIELD,
    NOT_READ,
    SAME_FIELD,
    SAME_PIXELS,
    SAME_VALUES,
    VERSION,
    Alike,
    Copies,
    pair_data,
    same_fields,
    same_pixels,
    same_values,
)
from ..manifest import FileEntry, RunSettings
from ..physical_sizes import pixel_size_groups
from ..planes import PlaneReadError, iter_xyc_planes
from .light_step import light_image
from .state import RunState
from .steps import Rows

logger = logging.getLogger(__name__)


def twice_step(run: RunState, rows: Rows, settings: RunSettings) -> dict:
    """Return what a completed run's report says of images that are there twice."""
    apart = single_images(rows.entries.values(), run.inputs.image_type)
    entries = {path: entry for path, entry in rows.entries.items() if path not in apart}
    pairs, copies = _pixel_pairs(run, _value_keys(rows.records, entries), settings, rows)
    sizes = _size_groups(entries.values())
    images = [
        Copies(
            light_image(entry, "", rows.light.get(path)),
            {name: copy.spots for name, copy in rows.light.get(path, {}).items()},
            sizes.get(path, -1),
        )
        for path, entry in entries.items()
        if path not in copies  # the image it is a copy of is compared for both
    ]
    alike, reasons = same_fields(images, rows.workers)
    planes = {one.image.path: one.image.size for one in images}
    pairs += [pair_data(pair, SAME_FIELD, pixels=reduction(planes[pair.first])) for pair in alike]
    pairs += _kept(run.earlier.get(FIELD), {p for p, why in reasons.items() if why == NOT_READ})
    return {
        FIELD: {"version": VERSION, "pairs": pairs, "not_compared": dict(sorted(reasons.items()))}
    }


def _size_groups(entries: Iterable[FileEntry]) -> dict[str, int]:
    """Return a number for the images of one pixel size, where it is known."""
    known = {}
    for entry in entries:
        size = {s.role: s.micrometers() for s in entry.pixel_sizes}
        known[entry.relative_path] = (size.get("X"), size.get("Y"))
    groups = enumerate(pixel_size_groups(known))
    return {path: number for number, group in groups for path in group}


def _value_keys(records: Iterable[PlaneRecord], images: Mapping) -> dict[str, tuple | None]:
    """Return what is equal for two images with the same histogram in every channel.

    None for an image that holds one single value in every channel: empty images are no copies.
    """
    keys: dict[str, tuple | None] = {}
    for record in records:
        if record.source_relative_path not in images:
            continue
        found = []
        for channel, h in sorted(zip(record.channels, record.histograms, strict=True)):
            counts = hashlib.sha256(np.ascontiguousarray(h.counts).data).hexdigest()
            found.append((channel, h.pixel_min, h.pixel_max, counts))
        flat = all(low == high for _, low, high, _ in found)
        keys[record.source_relative_path] = None if flat else tuple(found)
    return keys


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


def _kept(earlier: Mapping | None, unread: set[str]) -> Sequence[dict]:
    """Return the pairs of one field that the earlier run found among images not read again."""
    if not isinstance(earlier, Mapping) or earlier.get("version") != VERSION:
        return []
    pairs = earlier.get("pairs", [])
    return [p for p in pairs if p["found"] == SAME_FIELD and unread.issuperset(p["images"])]


__all__ = ["twice_step"]
