"""What the mask scan keeps of one image: the sums its relationships are made of (issue #164).

The whole experiment's report (:mod:`.mask_scan`) is made from one :class:`ImageSums` per image
and nothing else, so an image whose sums were kept by an earlier scan
(:mod:`.run.mask_records`) gives the same report as one read again. Every value is a whole
number or a name: nothing is rounded when the sums are written.

Pure: counts in, counts out.
"""

from __future__ import annotations

from collections.abc import Iterable, Mapping
from dataclasses import dataclass
from typing import Protocol

import numpy as np

from .mask_scan_windows import PlaneSums
from .whole_objects import (
    ImageObjects,
    ImagePartners,
    PlaneObjects,
    VolumeLabels,
    image_objects,
    image_partners,
)

SUMS_VERSION = "2"
"""The version of what :meth:`ImageSums.to_dict` holds and how it is counted.

2: with the objects on the first and the last slice of a Z-stack."""


@dataclass(frozen=True)
class ImageSums:
    """One image's masks, counted over all its planes.

    Attributes
    ----------
    pieces
        By mask type, ``{pieces: how many objects have that many}``.
    one_value
        By mask type, True when no plane holds two different labels.
    pairs
        By ``(child, parent)``, the counts of :data:`.mask_pairs.PAIR_COUNTS`.
    objects, partners
        The image's objects per type, and those without a partner per pair
        (:mod:`.whole_objects`).
    """

    pieces: Mapping[str, Mapping[int, int]]
    one_value: Mapping[str, bool]
    pairs: Mapping[tuple[str, str], Mapping[str, int]]
    objects: tuple[ImageObjects, ...]
    partners: tuple[ImagePartners, ...]

    def to_dict(self) -> dict:
        """Return the sums as JSON data, for :meth:`from_dict`."""
        return {
            "pieces": {n: [[p, c] for p, c in found.items()] for n, found in self.pieces.items()},
            "one_value": dict(self.one_value),
            "pairs": [[*pair, dict(counts)] for pair, counts in self.pairs.items()],
            "objects": [
                [
                    o.mask_type,
                    None if o.planes is None else [[p.objects, p.cut] for p in o.planes],
                    list(o.volume),
                    [list(e) for e in o.ends],
                ]
                for o in self.objects
            ],
            "partners": [[p.child, p.parent, p.parents, p.alone] for p in self.partners],
        }

    @classmethod
    def from_dict(cls, image: str, data: Mapping) -> ImageSums:
        """Return ``image``'s sums from :meth:`to_dict`'s data."""
        objects = tuple(
            ImageObjects(
                image,
                name,
                None if planes is None else tuple(PlaneObjects(*p) for p in planes),
                tuple(volume),
                tuple(tuple(e) for e in ends),
            )
            for name, planes, volume, ends in data["objects"]
        )
        return cls(
            {n: {p: c for p, c in found} for n, found in data["pieces"].items()},
            dict(data["one_value"]),
            {(child, parent): dict(counts) for child, parent, counts in data["pairs"]},
            objects,
            tuple(ImagePartners(image, *found) for found in data["partners"]),
        )


class KeptSums(Protocol):
    """Where a scan finds the sums of images an earlier one read, and keeps its own."""

    def find(self, image: str, masks: Mapping[str, tuple]) -> ImageSums | None:
        """Return the image's sums when its ``masks`` are those read; None: read them."""

    def keep(self, image: str, masks: Mapping[str, tuple], sums: ImageSums) -> None:
        """Keep the sums of an image just read, whose masks did not change meanwhile."""


def sum_planes(image: str, planes: Iterable[PlaneSums], sizes: Mapping[str, int]) -> ImageSums:
    """Return one image's sums from those of its planes.

    Parameters
    ----------
    image
        The image.
    planes
        Its planes' sums, the time points of a depth slice following each other.
    sizes
        How many ``Z`` slices and ``T`` time points its masks have.
    """
    pieces: dict[str, list[np.ndarray]] = {}
    one_value: dict[str, bool] = {}
    pairs: dict[tuple[str, str], dict[str, int]] = {}
    counted, paired = [], []
    volume = VolumeLabels(sizes["T"]) if sizes["Z"] > 1 else None
    for plane in planes:
        for name, (labels, counts) in plane.pieces.items():
            pieces.setdefault(name, []).append(counts)
            one_value[name] = one_value.get(name, True) and labels.size <= 1
        for pair, found in plane.pairs.items():
            total = pairs.setdefault(pair, dict.fromkeys(found, 0))
            for key, value in found.items():
                total[key] += int(value)
        counted.append(plane.objects)
        paired.append(plane.pairs)
        if volume is not None:
            volume.add({name: labels for name, (labels, _) in plane.pieces.items()})
    return ImageSums(
        {name: _tally(found) for name, found in pieces.items()},
        one_value,
        pairs,
        tuple(image_objects(image, counted, volume)),
        tuple(image_partners(image, paired)),
    )


def _tally(pieces: list[np.ndarray]) -> dict[int, int]:
    """Return ``{pieces: objects}`` from the pieces of every object of an image's planes."""
    values, counts = np.unique(np.concatenate(pieces), return_counts=True)
    return dict(zip(values.tolist(), counts.tolist(), strict=True))
