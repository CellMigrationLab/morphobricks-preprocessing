"""Describe every mask type and how the masks relate to each other (contract §15).

The contract is ``docs/advanced/contract.md``. The optional mask step: it reads the masks found by
:func:`.masks.find_masks`, one image at a time, and summarises each mask type and every ordered
pair of types over the whole experiment, with the evidence (counts) behind each conclusion:

- **Kind of mask:** ``instances`` (each label is one object, in at most two pieces: a median
  over all objects), ``grouped`` (each label is spread over more than two pieces, as in a
  per-cell mask of mitochondria whose pixels carry their cell's label), ``one_value`` (every
  image's mask has a single foreground value: a binary mask or one object, which only the user
  can tell apart) or ``empty``.
- **Relationship of a child type to a parent type:**

  - ``same_objects``: one-to-one matches at intersection over union >= 0.5 for at least 90% of
    the objects of both types (two segmentations of the same objects). The matches are a
    maximum matching (:func:`one_to_one_matches`): each object is matched at most once, so
    two children covering halves of one parent count as one match, not two;
  - ``grouped_by``: the child is ``grouped``, at least 99% of its pixels carry the label of the
    parent object under them, and it is inside as below;
  - ``inside``: at least 90% of the child objects have at least half of their pixels in one
    parent object, which is larger than the child for at least 90% of them;
  - ``none`` otherwise.

  Several children per parent are counted (parents with 0, 1, 2 and 3 or more children), as
  are children outside every parent and children split between parents. A child whose
  largest overlap is shared exactly by two or more parents has no parent, whatever the
  label numbers: when that share would make it inside, it is counted as
  ``ambiguous_parent``, not ``inside`` (owner, 3 November 2026, plan §12 question 74).
- **Hierarchy:** the direct parents of each type: a parent is left out when it is the parent
  of another parent (nucleoli inside nuclei inside cells: the nucleoli's direct parent is the
  nuclei). A type may have several direct parents (cells inside an organoid and inside a
  region of the slide).

The numbers above are the default thresholds (:data:`DEFAULT_THRESHOLDS`); each can be changed
(``scan_masks(..., thresholds=...)``, or the ``masks`` command's options), and the values used
are written in the report.

Nothing is decided for the user: the report is a suggestion with its evidence; the user names
the masks and confirms or corrects the relationships. Pieces are counted 8-connected
(:data:`.masks.binary.STRUCTURE`, the labeller's own structure, imported: Spec ADR 0005 BM1).

Masks with depth slices or time points (``Z``/``T`` in :attr:`.masks.MaskFile.axes`) are
scanned one plane at a time, each plane counted like an image of its own: objects are never
matched across planes, and the masks of one image must have the same planes.
"""

from __future__ import annotations

import json
import logging
import os
from collections.abc import Callable, Iterator, Mapping, Sequence
from dataclasses import dataclass, field
from itertools import combinations, permutations
from pathlib import Path
from types import MappingProxyType

import numpy as np

from ._io import write_text_atomic
from .border_rule import border_labels
from .manifest import package_versions
from .mask_binding import MaskChangedError as MaskChangedError  # raised by the scan
from .mask_binding import check_scanned, refuse_unbound, scan_fingerprints
from .mask_pairs import PAIR_COUNTS, counts_both_ways, label_overlaps, overlap_counts
from .mask_pairs import one_to_one_matches as one_to_one_matches  # moved there
from .mask_pieces import piece_counts as piece_counts  # moved there (issue #69)
from .mask_scan_windows import WHOLE_PLANE, ImageReads, PlaneSums, plan_reads, windowed_masks
from .masks import MaskFile, MaskInventory, check_labels, read_mask
from .planes import DEFAULT_MEMORY_LIMIT
from .whole_objects import (
    ImageObjects,
    ImagePartners,
    PlaneObjects,
    VolumeLabels,
    image_objects,
    image_partners,
)

logger = logging.getLogger(__name__)

MASK_REPORT_FILENAME = "mask_relationships.json"
"""Name of the report written to the output folder."""

MASK_REPORT_VERSION = "4"
"""Version of the report's format: 2 since the one-to-one matches are a matching (issue #67),
3 since ties give no parent (``ambiguous_parent``), 4 since pieces are 8-connected."""

INSIDE_PIXEL_SHARE = 0.5
INSIDE_OBJECT_SHARE = 0.9
PARENT_LARGER_SHARE = 0.9
SAME_OBJECTS_IOU = 0.5
SAME_OBJECTS_SHARE = 0.9
GROUPED_LABEL_SHARE = 0.99
GROUPED_MEDIAN_PIECES = 2.0
"""The default threshold of each relationship (contract §15.1); :data:`DEFAULT_THRESHOLDS`
collects them. The ones G6 can tell apart are registered in ``tools/gates_register.toml``
(ADR 0014 G3, G6)."""

DEFAULT_THRESHOLDS = MappingProxyType(
    {
        "inside_pixel_share": INSIDE_PIXEL_SHARE,
        "inside_object_share": INSIDE_OBJECT_SHARE,
        "parent_larger_share": PARENT_LARGER_SHARE,
        "same_objects_iou": SAME_OBJECTS_IOU,
        "same_objects_share": SAME_OBJECTS_SHARE,
        "grouped_label_share": GROUPED_LABEL_SHARE,
        "grouped_median_pieces": GROUPED_MEDIAN_PIECES,
    }
)
"""Default thresholds of the kinds and relationships (contract §15.1); each may be changed
(:func:`mask_thresholds`), and the values used are written in every report."""

_SHARES = frozenset(DEFAULT_THRESHOLDS) - {"grouped_median_pieces"}


@dataclass(frozen=True)
class MaskTypeSummary:
    """One mask type over the experiment.

    Attributes
    ----------
    name
        The mask type.
    kind
        ``instances``, ``grouped``, ``one_value`` or ``empty`` (module docstring).
    images
        Images with a mask of this type.
    objects
        Distinct labels, summed over the images (and over the planes of masks with depth
        slices or time points: a label present in 5 time points counts 5 times).
    median_pieces_per_label
        Median number of 8-connected pieces per label over all objects; 0 when empty.
    """

    name: str
    kind: str
    images: int
    objects: int
    median_pieces_per_label: float


@dataclass(frozen=True)
class PairRelation:
    """How one mask type (the child) sits relative to another (the parent).

    Attributes
    ----------
    child, parent
        The two mask types.
    relation
        ``inside``, ``grouped_by``, ``same_objects`` or ``none`` (module docstring).
    direct
        True for a relationship kept in the hierarchy (not implied by another parent).
    evidence
        The counts behind the relation, summed over the images with both masks.
    """

    child: str
    parent: str
    relation: str
    direct: bool
    evidence: Mapping[str, int]


@dataclass(frozen=True)
class MaskReport:
    """The kinds of the mask types and their relationships, with the evidence.

    Attributes
    ----------
    images
        Images scanned (those with at least one mask).
    types
        One summary per mask type, by name.
    pairs
        Every ordered pair of types seen together in at least one image, sorted.
    thresholds
        The thresholds the kinds and relations were decided with.
    objects, partners
        Per image and mask type, the objects and those the image border cuts; per pair of
        types, those without a partner (:mod:`.whole_objects`). Not in :meth:`to_dict`.
    """

    images: int
    types: Mapping[str, MaskTypeSummary] = field(default_factory=lambda: MappingProxyType({}))
    pairs: tuple[PairRelation, ...] = ()
    thresholds: Mapping[str, float] = field(default_factory=lambda: DEFAULT_THRESHOLDS)
    objects: tuple[ImageObjects, ...] = ()
    partners: tuple[ImagePartners, ...] = ()

    @property
    def relationships(self) -> tuple[PairRelation, ...]:
        """The pairs with a relation other than ``none``."""
        return tuple(pair for pair in self.pairs if pair.relation != "none")

    @property
    def hierarchy(self) -> Mapping[str, tuple[str, ...]]:
        """Each mask type's direct parents (empty for a type without a parent)."""
        parents = {name: [] for name in self.types}
        for pair in self.pairs:
            if pair.direct:
                parents[pair.child].append(pair.parent)
        return MappingProxyType({name: tuple(sorted(found)) for name, found in parents.items()})

    @property
    def hierarchy_cycles(self) -> tuple[tuple[str, ...], ...]:
        """The groups of mask types whose direct parents form a cycle (issue #105).

        Pairwise evidence from different images can make A inside B, B inside C and C
        inside A: no parent-child hierarchy can then be inferred for them. Each group is
        sorted, and the groups too; empty when the hierarchy has no cycle.
        """
        return hierarchy_cycles(self.hierarchy)

    @property
    def same_objects(self) -> tuple[tuple[str, str], ...]:
        """Pairs of types that segment the same objects, each pair once."""
        found = {
            tuple(sorted((pair.child, pair.parent)))
            for pair in self.pairs
            if pair.relation == "same_objects"
        }
        return tuple(sorted(found))

    def to_dict(self) -> dict:
        """Return the report as JSON-compatible data (contract §15)."""
        return {
            "report_version": MASK_REPORT_VERSION,
            "thresholds": dict(self.thresholds),
            "images": self.images,
            "masks": {
                name: {
                    "kind": summary.kind,
                    "images": summary.images,
                    "objects": summary.objects,
                    "median_pieces_per_label": summary.median_pieces_per_label,
                }
                for name, summary in sorted(self.types.items())
            },
            "hierarchy": {name: list(parents) for name, parents in self.hierarchy.items()},
            "same_objects": [list(pair) for pair in self.same_objects],
            "relationships": [_pair_dict(pair) for pair in self.relationships],
            "pairs": [_pair_dict(pair) for pair in self.pairs],
            "versions": package_versions(),
        }


def hierarchy_cycles(hierarchy: Mapping[str, Sequence[str]]) -> tuple[tuple[str, ...], ...]:
    """Return the groups of names whose parents form a cycle, in ``{child: parents}``.

    A group is a strongly connected set of two or more names, or one name that is its own
    parent. Each group is sorted, and the groups too; empty for an acyclic hierarchy.
    """
    names = {*hierarchy, *(parent for parents in hierarchy.values() for parent in parents)}
    reach = {name: _ancestors(hierarchy, name) for name in names}
    groups = {
        tuple(sorted(other for other in found if name in reach[other]))
        for name, found in reach.items()
        if name in found
    }
    return tuple(sorted(groups))


def _ancestors(hierarchy: Mapping[str, Sequence[str]], name: str) -> set[str]:
    """Return the names reached from ``name`` through one or more parent links."""
    found: set[str] = set()
    todo = list(hierarchy.get(name, ()))
    while todo:
        parent = todo.pop()
        if parent not in found:
            found.add(parent)
            todo.extend(hierarchy.get(parent, ()))
    return found


def mask_thresholds(changes: Mapping[str, float] | None = None) -> Mapping[str, float]:
    """Return the default thresholds with some replaced, after checking them.

    Parameters
    ----------
    changes
        New values by name (:data:`DEFAULT_THRESHOLDS`); the others keep their default.

    Raises
    ------
    ValueError
        For an unknown name, a share or intersection over union outside (0, 1], or a median
        number of pieces below 1.
    """
    thresholds = dict(DEFAULT_THRESHOLDS)
    for name, value in (changes or {}).items():
        if name not in thresholds:
            known = ", ".join(DEFAULT_THRESHOLDS)
            raise ValueError(f"Unknown mask threshold {name!r}; the thresholds are {known}.")
        value = float(value)
        if name in _SHARES and not 0 < value <= 1:
            raise ValueError(f"The mask threshold {name} must be above 0 and at most 1.")
        if name not in _SHARES and not value >= 1:
            raise ValueError(f"The mask threshold {name} must be at least 1.")
        thresholds[name] = value
    return MappingProxyType(thresholds)


def pair_counts(
    child: np.ndarray, parent: np.ndarray, *, thresholds: Mapping[str, float] | None = None
) -> dict[str, int]:
    """Return the counts relating the objects of one mask (child) to another (parent).

    Both are 2D label images of one position; label 0 is background. ``thresholds`` changes
    the default ``inside_pixel_share`` and ``same_objects_iou`` (:func:`mask_thresholds`).
    Each child's parent is the parent sharing most of its pixels; a child for which two or
    more parents share that many has none (:func:`.mask_pairs.best_parents`), so no count
    depends on the label numbers. Each child is counted once in ``inside``,
    ``ambiguous_parent`` (tied, with a share that would make it inside),
    ``split_between_parents`` or ``outside_parents``.

    Raises
    ------
    ValueError
        If either mask holds a label outside 0 to 2,147,483,647, or pixels that are not
        whole numbers (:func:`.masks.check_labels`).
    """
    limits = mask_thresholds(thresholds)
    check_labels(child, "the child mask")
    check_labels(parent, "the parent mask")
    return overlap_counts(*label_overlaps(child, parent), limits)


def scan_masks(
    inventory: MaskInventory,
    experiment_root: str | os.PathLike,
    *,
    progress: Callable[[int, int, str], None] | None = None,
    thresholds: Mapping[str, float] | None = None,
    verify_content: bool = False,
    memory_limit: int | None = None,
) -> MaskReport:
    """Read every image's masks and describe the mask types and their relationships.

    Each image's masks are bound to their fingerprints while they are read (issue #165):
    every mask is fingerprinted before its first plane is read and again after its last, and
    must have the fingerprint taken with its header (``bind=True``,
    :attr:`.masks.MaskFile.bound`) both times; with ``verify_content`` also the same content
    SHA-256. No report is returned from masks of mixed versions.

    Parameters
    ----------
    inventory
        The masks found by :func:`.masks.find_masks` with ``bind=True``, without errors.
    experiment_root
        The experiment folder (for OME-Zarr label images).
    progress
        Called as ``progress(done, total, image)`` before each image is read.
    thresholds
        Thresholds to change from their defaults, by name (:func:`mask_thresholds`).
    verify_content
        Also compare each mask's content SHA-256 before and after it is read.
    memory_limit
        The working-memory limit in bytes of each plane's reads and scan: each image's masks
        are read whole when their plan fits it, else by row bands with the same results
        (:mod:`.mask_scan_windows`). The pieces per label kept across planes and images for
        the summary are not bounded by it (contract §15.1). None reads every plane whole,
        unplanned; a mask that keeps many planes together is still refused over 1 GiB
        (:func:`.masks.read_mask`).

    Returns
    -------
    MaskReport

    Raises
    ------
    MaskUnboundError
        A ``ValueError`` (``mask_header_unbound``, issue #480): unbound headers, before reads.
    MaskChangedError
        A ``ValueError`` (``mask_changed_during_scan``): for masks that changed or went
        missing before or while their image's planes were read.
    MaskStepMemoryRefused
        A ``ValueError`` (``mask_step_memory``): an image's masks cannot be read within
        ``memory_limit`` (before any read, or when their labels' sums outgrow it).
    ValueError
        For an invalid threshold, before any mask is read; for an image whose masks have
        different depth slices or time points; for a mask that cannot be read as the planes
        its header gave, or holds a label outside 0 to 2,147,483,647 (:func:`.masks.read_mask`);
        for a mask plane of no pixels (``mask_without_pixels``).
    """
    limits = mask_thresholds(thresholds)
    root = Path(experiment_root).resolve()
    images = inventory.images
    refuse_unbound(m for image in images for m in inventory.for_image(image).values())
    plans = None if memory_limit is None else plan_reads(inventory, root, memory_limit)
    pieces: dict[str, list[np.ndarray]] = {name: [] for name in inventory.types}
    single: dict[str, list[bool]] = {name: [] for name in inventory.types}
    seen: dict[str, int] = dict.fromkeys(inventory.types, 0)
    totals: dict[tuple[str, str], dict[str, int]] = {}
    objects: list[ImageObjects] = []
    partners: list[ImagePartners] = []
    for done, image in enumerate(images):
        if progress is not None:
            progress(done, len(images), image)
        found_masks = inventory.for_image(image)
        planes = {tuple(m.planes.items()) for m in found_masks.values()}
        if len(planes) != 1:
            raise ValueError(
                f"the masks of {image} have different depth slices or time points "
                "(mask_planes_differ)"
            )
        counts_of = dict(next(iter(planes)))
        before = scan_fingerprints(found_masks.values(), inventory.folder, root, verify_content)
        for name in found_masks:
            seen[name] += 1
        counted: list[Mapping[str, PlaneObjects]] = []
        paired: list[Mapping[tuple[str, str], Mapping[str, int]]] = []
        volume = VolumeLabels(counts_of["T"]) if counts_of["Z"] > 1 else None
        plan = None if plans is None else plans[image]
        for plane in _image_planes(inventory, root, image, plan, limits):
            _add_plane(plane, pieces, single, totals)
            counted.append(plane.objects)
            paired.append(plane.pairs)
            if volume is not None:
                volume.add({name: labels for name, (labels, _) in plane.pieces.items()})
        check_scanned(found_masks.values(), inventory.folder, root, before, verify_content)
        objects += image_objects(image, counted, volume)
        partners += image_partners(image, paired)
    if progress is not None:
        progress(len(images), len(images), "")
    types = {
        name: _summary(name, seen[name], pieces[name], single[name], limits)
        for name in inventory.types
    }
    return MaskReport(
        images=len(images),
        types=MappingProxyType(types),
        pairs=_relations(types, totals, limits),
        thresholds=limits,
        objects=tuple(objects),
        partners=tuple(partners),
    )


def write_mask_report(report: MaskReport, path: str | os.PathLike) -> Path:
    """Write the report as UTF-8 JSON (two-space indent, LF), atomically; return the path."""
    text = json.dumps(report.to_dict(), indent=2, ensure_ascii=False) + "\n"
    return write_text_atomic(path, text, parents=True)


def _image_planes(
    inventory: MaskInventory,
    root: Path,
    image: str,
    plan: ImageReads | None,
    limits: Mapping[str, float],
) -> Iterator[PlaneSums]:
    """Yield the sums of every plane of one image's masks, read whole or by bands as planned.

    Each plane is scanned as if it were an image: objects are never matched across planes.
    """
    found, folder = inventory.for_image(image), inventory.folder
    counts = next(iter(found.values())).planes
    places = [(z, t) for z in range(counts["Z"]) for t in range(counts["T"])]
    if plan is not None and plan.route != WHOLE_PLANE:  # the same sums, band by band (B5)
        with windowed_masks(image, found, folder, root, plan) as opened:
            for z, t in places:
                yield opened.plane(z, t, limits)
        return
    limit = DEFAULT_MEMORY_LIMIT if plan is None else plan.memory_limit
    for z, t in places:
        masks = {
            name: read_mask(
                mask,
                folder,
                root,
                z=z if "Z" in mask.axes else None,
                t=t if "T" in mask.axes else None,
                memory_limit=limit,
            )
            for name, mask in found.items()
        }
        _refuse_no_pixels(masks, found)
        plane = _scan_plane(masks, limits)
        del masks  # freed before the next plane is read
        yield plane


def _refuse_no_pixels(masks: Mapping[str, np.ndarray], found: Mapping[str, MaskFile]) -> None:
    """Refuse a mask plane of no pixels: it has no labels, so it would pass as a plane of one."""
    for name, pixels in masks.items():
        if pixels.size == 0:
            raise ValueError(
                f"the mask {found[name].path} has no pixels (shape {pixels.shape}); save the "
                "mask with the image's height and width (mask_without_pixels)"
            )


def _scan_plane(masks: Mapping[str, np.ndarray], limits: Mapping[str, float]) -> PlaneSums:
    """Return the pieces of every mask of one plane read whole, and the counts of every pair."""
    found = {name: piece_counts(pixels) for name, pixels in masks.items()}
    counts = {}
    for one, other in combinations(masks, 2):
        there, back = counts_both_ways(masks[one], masks[other], limits)
        counts[(one, other)], counts[(other, one)] = there, back
    pairs = {pair: counts[pair] for pair in permutations(masks, 2)}
    objects = {n: PlaneObjects(found[n][0].size, len(border_labels(masks[n]))) for n in masks}
    return PlaneSums(found, pairs, objects)


def _add_plane(
    plane: PlaneSums,
    pieces: dict[str, list[np.ndarray]],
    single: dict[str, list[bool]],
    totals: dict[tuple[str, str], dict[str, int]],
) -> None:
    """Add one plane's pieces of every mask, and counts of every pair, to the totals."""
    for name, (labels, counts) in plane.pieces.items():
        pieces[name].append(counts)
        single[name].append(labels.size <= 1)
    for pair, found in plane.pairs.items():
        total = totals.setdefault(pair, dict.fromkeys(PAIR_COUNTS, 0))
        for key, value in found.items():
            total[key] += value


def _summary(
    name: str,
    images: int,
    pieces: list[np.ndarray],
    single: list[bool],
    limits: Mapping[str, float],
) -> MaskTypeSummary:
    """Return a mask type's summary from its pieces per label in every image plane."""
    every = np.concatenate(pieces) if pieces else np.zeros(0, dtype=np.int64)
    median = float(np.median(every)) if every.size else 0.0
    if every.size == 0:
        kind = "empty"
    elif all(single):
        kind = "one_value"
    elif median > limits["grouped_median_pieces"]:
        kind = "grouped"
    else:
        kind = "instances"
    return MaskTypeSummary(name, kind, images, int(every.size), median)


def _relation(
    child: MaskTypeSummary, counts: Mapping[str, int], limits: Mapping[str, float]
) -> str:
    """Return the relation of a child type to a parent type from their counts."""
    children, parents = counts["children"], counts["parents"]
    if not children or not parents:
        return "none"
    share = limits["same_objects_share"]
    if (
        counts["children_matched_one_to_one"] >= share * children
        and counts["parents_matched_one_to_one"] >= share * parents
    ):
        return "same_objects"
    inside = counts["inside"] >= limits["inside_object_share"] * children
    if (
        child.kind == "grouped"
        and inside
        and counts["child_pixels_with_parent_label"]
        >= limits["grouped_label_share"] * counts["child_pixels"]
    ):
        return "grouped_by"
    larger = counts["inside_parent_larger"] >= limits["parent_larger_share"] * counts["inside"]
    return "inside" if inside and larger else "none"


def _relations(
    types: Mapping[str, MaskTypeSummary],
    totals: Mapping[tuple[str, str], Mapping[str, int]],
    limits: Mapping[str, float],
) -> tuple[PairRelation, ...]:
    """Return every pair's relation, marking the direct ones (module docstring)."""
    found = {pair: _relation(types[pair[0]], counts, limits) for pair, counts in totals.items()}
    nested = {pair for pair, relation in found.items() if relation in ("inside", "grouped_by")}
    # Cycles first (a reduction can remove every edge of one): edges inside a strongly
    # connected set stay direct, and the reduction runs only between the sets.
    up = {n: [p for c, p in nested if c == n] for n in types}
    reach = {n: _ancestors(up, n) for n in types}
    group = {n: frozenset({n, *(o for o in reach[n] if n in reach[o])}) for n in types}
    links = {(group[c], group[p]) for c, p in nested if group[c] != group[p]}
    pairs = []
    for (child, parent), relation in sorted(found.items()):
        low, high = group[child], group[parent]
        others = {a: [h for b, h in links - {(low, high)} if b == a] for a, _ in links}
        direct = (child, parent) in nested and (low == high or high not in _ancestors(others, low))
        evidence = MappingProxyType(dict(totals[(child, parent)]))
        pairs.append(PairRelation(child, parent, relation, direct, evidence))
    return tuple(pairs)


def _pair_dict(pair: PairRelation) -> dict:
    return {
        "child": pair.child,
        "parent": pair.parent,
        "relation": pair.relation,
        "direct": pair.direct,
        "evidence": dict(pair.evidence),
    }
