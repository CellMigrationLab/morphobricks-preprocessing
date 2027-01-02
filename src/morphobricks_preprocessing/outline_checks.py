"""Which images have few whole outlines, and which outlines have no partner: the one calculation.

The report page (:mod:`.report_page_objects`, :mod:`.report_page_outlines`) and the messages given
while images are acquired (:mod:`.live_checks`) both use it:

- :func:`whole_outlines` counts the outlines of each declared mask per image. A whole one is not cut
  by the image border. An image has few (:attr:`Counts.few`) with fewer than :data:`FEW`, where the
  middle image has as many or more;
- :func:`alone_pairs` finds the pairs of masks, such as cells and nuclei, of which many outlines
  hold none of the other.

An outline is one label of a mask file. Pure: the mask step's counts, no file is read.
"""

from __future__ import annotations

from collections.abc import Collection, Mapping, Sequence
from dataclasses import dataclass
from statistics import median

from ._report_text import texts
from .mask_scan import MaskReport
from .mask_text import counted_per_plane
from .whole_objects import ImagePartners

say = texts("outline_checks")

Declared = Sequence[tuple[str, str, str]]
"""Each declared mask: its ID, its mask type (as the mask step names it) and its representation."""
FEW = 10
"""Fewer whole objects than this in an image are few, where the typical image has this many."""
ALONE_FOLD = 2.0
"""Outlines without a partner are named in an image just registered when their share is this many
times that of the other images (:mod:`.live_checks`)."""
DEPTH = say("depth")
_NOT_COUNTED = {
    "binary": say("binary"),
    "parent_labels": say("grouped"),
}
"""Why the objects of a mask are not counted, by its declared representation."""
_SEVERAL = ("2_children", "3_or_more_children")


@dataclass(frozen=True)
class Counts:
    """One mask's objects and whole objects, by image path.

    ``in_time``: some image has several time points; ``empty``: the images without a whole
    object in any of them; ``cut``: the outlines the image border cuts, over all images and time
    points.
    """

    name: str
    objects: dict[str, float]
    whole: dict[str, float]
    in_time: bool
    empty: frozenset[str]
    cut: int = 0

    @property
    def typical(self) -> float:
        """The middle value of whole objects over the images."""
        return median(self.whole.values())

    @property
    def few(self) -> list[str]:
        """The images with few whole objects; none when that is usual, or no plane was counted."""
        if not self.whole or self.typical < FEW:
            return []
        return [path for path, n in self.whole.items() if n < FEW]

    @property
    def cut_few(self) -> list[str]:
        """Of the images with few whole objects, those with enough of them, the cut included."""
        return [path for path in self.few if self.objects[path] >= FEW]

    @property
    def uncut(self) -> bool:
        """True when there are outlines and the image border cuts none, at any time point."""
        return any(self.objects.values()) and not self.cut

    @property
    def cut_share(self) -> float | None:
        """The share of objects the border cuts in the typical image that has an object."""
        shares = [1 - self.whole[p] / n for p, n in self.objects.items() if n]
        return median(shares) if shares else None


def whole_outlines(
    report: MaskReport | None, declared: Declared, images: Collection[str]
) -> tuple[list[Counts], list[tuple[str, str]]]:
    """Return the counts of each declared mask, and ``(mask, why)`` of those not counted.

    Only the masks of ``images`` are counted; nothing without a ``report``.
    """
    counted, not_counted = [], []
    if report is None:
        return counted, not_counted
    for name, source, representation in declared:
        mine = [o for o in report.objects if o.mask_type == source and o.image in images]
        why = _NOT_COUNTED.get(representation, "")
        if not why and not mine:
            why = say("no_mask_read")
        if not why and any(o.planes is None for o in mine):
            why = DEPTH
        if why:
            not_counted.append((name, why))
            continue
        # A time-lapse: the middle value of its time points, objects are not followed in time.
        objects = {o.image: median(p.objects for p in o.planes) for o in mine}
        whole = {o.image: median(p.whole for p in o.planes) for o in mine}
        in_time = any(len(o.planes) > 1 for o in mine)
        empty = frozenset(o.image for o in mine if not any(p.whole for p in o.planes))
        cut = sum(p.cut for o in mine for p in o.planes)
        counted.append(Counts(name, objects, whole, in_time, empty, cut))
    return counted, not_counted


def alone_share(counts: Sequence[ImagePartners]) -> tuple[int, int, float]:
    """Return the outlines without a partner, all of them, and the share."""
    alone, every = sum(c.alone for c in counts), sum(c.parents for c in counts)
    return alone, every, alone / every if every else 0.0


@dataclass(frozen=True)
class AlonePair:
    """A pair of masks with many outlines without a partner: the mask IDs and the counts."""

    outer: str
    inner: str
    counts: Sequence[ImagePartners]
    shares: Mapping[str, tuple[int, int, float]]

    @property
    def worst(self) -> list[ImagePartners]:
        """The images with an outline without a partner, the largest share first."""
        found = sorted(self.counts, key=lambda p: (-p.alone / p.parents, -p.alone, p.image))
        return [p for p in found if p.alone]


def alone_pairs(
    report: MaskReport | None, declared: Declared, groups: Mapping[str, str], limit: float
) -> list[AlonePair]:
    """Return the pairs of masks with many outlines without a partner in some group.

    ``groups`` is the group of each image counted: its condition for the report page, the image
    itself while images are acquired. Many is a share of ``limit`` or more of a group's outlines.

    Only for a pair whose outlines usually hold one of the other, as a cell holds one nucleus:
    a nucleus can hold no or several nucleoli. Not for masks with depth slices, whose objects are
    counted in each slice.
    """
    if report is None:
        return []
    ids = {source: mask_id for mask_id, source, _ in declared}
    deep, found = counted_per_plane(report), []
    for pair in report.relationships:
        if pair.relation != "inside" or not pair.direct or {pair.child, pair.parent} & set(deep):
            continue
        one = pair.evidence["parents_with_1_child"]
        more = sum(pair.evidence[f"parents_with_{n}"] for n in _SEVERAL)
        mine = [p for p in report.partners
                if (p.child, p.parent) == (pair.child, pair.parent) and p.image in groups
                and p.parents]  # fmt: skip
        by_group: dict[str, list[ImagePartners]] = {}
        for p in mine:
            by_group.setdefault(groups[p.image], []).append(p)
        shares = {c: alone_share(counts) for c, counts in sorted(by_group.items())}
        if one >= more and any(share >= limit for *_, share in shares.values()):
            names = ids.get(pair.parent, pair.parent), ids.get(pair.child, pair.child)
            found.append(AlonePair(*names, mine, shares))
    return found


__all__ = [
    "DEPTH",
    "FEW",
    "AlonePair",
    "Counts",
    "Declared",
    "alone_pairs",
    "alone_share",
    "whole_outlines",
]
