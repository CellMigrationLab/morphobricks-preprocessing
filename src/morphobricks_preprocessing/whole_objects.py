"""Count the objects of every mask plane and those the image border cuts (contract §15.1).

The mask scan (:mod:`.mask_scan`) calls it on the planes or bands it already holds: no pixel is
read for it. An object is one nonzero label of one plane, however small and in however many
pieces; it is **cut** when one of its pixels is on the image border (the one border rule,
:mod:`.border_rule`), and **whole** otherwise. Nothing is judged here, and nothing is written to
``mask_relationships.json``: the counts are for the report page (:mod:`.report_page_objects`).
In a Z-stack an object goes through several planes: :class:`VolumeLabels` counts its label once, and
whether it is on the first or the last slice, where the stack may cut it.

Pure: arrays in, counts out.
"""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass

import numpy as np

from .border_rule import border_labels

__all__ = [
    "B_IN_SET",
    "BorderLabels",
    "ImageObjects",
    "ImagePartners",
    "PlaneObjects",
    "VolumeLabels",
    "image_objects",
    "image_partners",
]

B_IN_SET = 96
"""Bytes of one whole number in a ``set``, at most: the number and its place in the table."""


@dataclass(frozen=True)
class PlaneObjects:
    """The objects of one plane of a mask, and how many of them the image border cuts."""

    objects: int
    cut: int

    @property
    def whole(self) -> int:
        """The objects no pixel of which is on the border."""
        return self.objects - self.cut


@dataclass(frozen=True)
class ImageObjects:
    """The objects of one image's mask of one type: one entry per time point.

    ``planes`` is None for a mask with depth slices: an object goes through several of them,
    so a count per slice would not be a count of objects. ``volume`` is then the number of
    different labels in the whole stack, one entry per time point; empty without depth.
    ``ends`` are those ``(on the first slice, on the last, on either)``, one per time point.
    """

    image: str
    mask_type: str
    planes: tuple[PlaneObjects, ...] | None
    volume: tuple[int, ...] = ()
    ends: tuple[tuple[int, int, int], ...] = ()


@dataclass(frozen=True)
class ImagePartners:
    """How many objects of one mask type (the parent) of one image hold none of another.

    Summed over the image's planes, as the pair's evidence is over all images.
    """

    image: str
    child: str
    parent: str
    parents: int
    alone: int


class VolumeLabels:
    """The different labels of each mask in each time point of one Z-stack, plane by plane."""

    def __init__(self, times: int) -> None:
        self._times, self._planes = times, 0
        self._found: dict[str, list[np.ndarray]] = {}
        self._first: dict[str, list[np.ndarray]] = {}
        self._last: dict[str, list[np.ndarray]] = {}

    def add(self, labels: Mapping[str, np.ndarray]) -> None:
        """Add the next plane's labels per mask; the time points of a depth follow each other."""
        t = self._planes % self._times
        for name, found in labels.items():
            seen = self._found.setdefault(name, [np.zeros(0, np.int64)] * self._times)
            seen[t] = np.union1d(seen[t], found)
            if self._planes < self._times:
                self._first.setdefault(name, []).append(found)
            self._last.setdefault(name, [found] * self._times)[t] = found
        self._planes += 1

    def counts(self) -> dict[str, tuple[int, ...]]:
        """Return each mask's number of different labels, one per time point."""
        return {name: tuple(s.size for s in seen) for name, seen in self._found.items()}

    def ends(self, name: str) -> tuple[tuple[int, int, int], ...]:
        """Return a mask's labels on the first slice, on the last and on either, by time point."""
        return tuple(
            (first.size, last.size, np.union1d(first, last).size)
            for first, last in zip(self._first[name], self._last[name], strict=True)
        )


class BorderLabels:
    """The labels on the border of one plane, fed by full-width bands from top to bottom.

    The same labels as :func:`.border_rule.border_labels` of the whole plane: that rule is asked
    about the lines of each band that are on the plane's border, nothing else.
    """

    def __init__(self) -> None:
        self._found: set[int] = set()
        self._last: frozenset[int] | None = None

    def add(self, band: np.ndarray) -> None:
        """Add the next band: its two sides, and its first row when it is the plane's first."""
        if band.size == 0:
            return
        if self._last is None:
            self._found |= border_labels(band[:1])
        self._found |= border_labels(band[:, [0, -1]])
        self._last = border_labels(band[-1:])  # the plane's last row, unless a band follows

    def count(self) -> int:
        """Return how many labels are on the border of the plane added."""
        return len(self._found | (self._last or frozenset()))

    @property
    def nbytes(self) -> int:
        """About the bytes the labels hold (a label in a set, :data:`B_IN_SET`)."""
        return B_IN_SET * (len(self._found) + len(self._last or ()))


def image_objects(
    image: str, planes: list[Mapping[str, PlaneObjects]], volume: VolumeLabels | None = None
) -> list[ImageObjects]:
    """Return one image's counts per mask type: of its planes in order, or of its Z-stack."""
    if volume is not None:
        return [
            ImageObjects(image, n, None, found, volume.ends(n))
            for n, found in volume.counts().items()
        ]
    names = planes[0] if planes else {}
    return [ImageObjects(image, n, tuple(p[n] for p in planes)) for n in names]


def image_partners(
    image: str, planes: list[Mapping[tuple[str, str], Mapping[str, int]]]
) -> list[ImagePartners]:
    """Return one image's objects without a partner, per pair, from the counts of its planes."""
    return [
        ImagePartners(
            image,
            *pair,
            sum(p[pair]["parents"] for p in planes),
            sum(p[pair]["parents_with_0_children"] for p in planes),
        )
        for pair in (planes[0] if planes else {})
    ]
