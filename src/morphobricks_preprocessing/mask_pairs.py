"""How the objects of two masks of one plane overlap: best parents and one-to-one matches.

Pure helpers of :func:`.mask_scan.pair_counts` (``docs/advanced/contract.md`` §15.1), moved from
:mod:`.mask_scan`: the sizes and overlaps of the labels of two whole planes
(:func:`label_overlaps`), the counts of a pair from them (:func:`overlap_counts`, which the
whole-plane and the windowed mask step both call, roadmap B5) in both directions
(:func:`counts_both_ways`, issue #69), each child's parent with the largest overlap, a tie giving
none (:func:`best_parents`, plan §12 question 74), and the maximum matching of ``same_objects``
(:func:`one_to_one_matches`, issue #67). Every count they give is independent of the label
numbering. No files are read or written.
"""

from __future__ import annotations

from collections.abc import Mapping

import numpy as np
from scipy.sparse import csr_matrix
from scipy.sparse.csgraph import maximum_bipartite_matching

from .masks.binary import STRUCTURE

__all__ = [
    "PAIR_COUNTS",
    "PIECE_STRUCTURE",
    "best_parents",
    "counts_both_ways",
    "label_overlaps",
    "match_counts",
    "one_to_one_matches",
    "overlap_counts",
]

PAIR_COUNTS = (
    "children",
    "parents",
    "inside",
    "ambiguous_parent",
    "inside_parent_larger",
    "split_between_parents",
    "outside_parents",
    "parents_with_0_children",
    "parents_with_1_child",
    "parents_with_2_children",
    "parents_with_3_or_more_children",
    "child_pixels",
    "child_pixels_with_parent_label",
    "children_matched_one_to_one",
    "parents_matched_one_to_one",
    "children_not_matched",
    "parents_not_matched",
    "children_over_iou_with_several_parents",
    "parents_over_iou_with_several_children",
)
"""The evidence of a pair of mask types, in the report's order (contract §15.1)."""

PIECE_STRUCTURE = STRUCTURE
"""The connectivity of the mask step's pieces (:func:`.mask_scan.piece_counts`): 8-connected,
the labeller's own structure imported from :mod:`.masks.binary` (Spec ADR 0005 BM1, BM6), not
restated. Two pixels of one label touching only at a corner are one piece."""


def best_parents(
    kid: np.ndarray, host: np.ndarray, shared: np.ndarray
) -> tuple[np.ndarray, np.ndarray, np.ndarray, np.ndarray]:
    """Return each child's parent sharing most of its pixels, and whether that is a tie.

    A child whose largest overlap is shared exactly by two or more parents has no parent:
    it is tied, and the parent returned for it is the first of them and must not be used
    (owner, 3 November 2026, plan §12 question 74). Before, the parent with the lower
    label index was taken, so ``inside`` and ``parents_with_N_children`` depended on the
    label numbering. Every other child has one parent that does not depend on it.

    Parameters
    ----------
    kid, host, shared
        Each overlapping (child, parent) pair as indices, sorted by child, and its number of
        shared pixels; each pair at most once.

    Returns
    -------
    tuple of numpy.ndarray
        Per child with an overlap, in order: the child, its parent, the pixels they share,
        and True when two or more parents share that many.
    """
    new_child = np.r_[True, kid[1:] != kid[:-1]]
    starts = np.flatnonzero(new_child)
    child_of = np.cumsum(new_child) - 1
    most = np.maximum.reduceat(shared, starts)
    top = np.flatnonzero(shared == most[child_of])  # every pair with its child's largest
    ties = np.bincount(child_of[top], minlength=starts.size) > 1
    first = top[np.r_[True, child_of[top][1:] != child_of[top][:-1]]]
    return kid[starts], host[first], most, ties


def one_to_one_matches(kid: np.ndarray, host: np.ndarray, children: int, parents: int) -> int:
    """Return the number of one-to-one matches: a maximum matching of the eligible pairs.

    Each child and each parent is matched at most once, and the number of matches is the
    largest possible (Hopcroft-Karp, :func:`scipy.sparse.csgraph.maximum_bipartite_matching`).
    That number does not depend on which of several equally good matchings is found, so
    the counts are deterministic. Above an intersection over union of 0.5 an object can
    overlap only one partner that much, and every eligible pair is matched; at 0.5 or below,
    two children covering one parent are one match, not two (issue #67).

    Parameters
    ----------
    kid, host
        The child and parent of each eligible pair (intersection over union at least the
        threshold), as indices below ``children`` and ``parents``; each pair at most once.
    children, parents
        Numbers of child and parent objects.

    Returns
    -------
    int
    """
    if kid.size == 0:
        return 0
    graph = csr_matrix((np.ones(kid.size, dtype=np.int8), (kid, host)), shape=(children, parents))
    partner = maximum_bipartite_matching(graph, perm_type="column")
    return int(np.count_nonzero(partner >= 0))


def match_counts(kid: np.ndarray, host: np.ndarray, children: int, parents: int) -> dict:
    """Return the matched, unmatched and several-partner counts of the eligible pairs.

    Parameters
    ----------
    kid, host
        The child and parent of each eligible pair, as in :func:`one_to_one_matches`.
    children, parents
        Numbers of child and parent objects.

    Returns
    -------
    dict
        The six one-to-one counts of the evidence (contract §15.1), by name.
    """
    matched = one_to_one_matches(kid, host, children, parents)
    return {
        "children_matched_one_to_one": matched,
        "parents_matched_one_to_one": matched,
        "children_not_matched": children - matched,
        "parents_not_matched": parents - matched,
        "children_over_iou_with_several_parents": int(
            np.count_nonzero(np.bincount(kid, minlength=children) > 1)
        ),
        "parents_over_iou_with_several_children": int(
            np.count_nonzero(np.bincount(host, minlength=parents) > 1)
        ),
    }


def label_overlaps(child: np.ndarray, parent: np.ndarray) -> tuple:
    """Return the sizes of both masks' labels, their overlaps and the pixels of equal label.

    The first arguments of :func:`overlap_counts`; the overlaps are sorted by the
    child's label, then the parent's.
    """
    on = child != 0
    child_labels, child_of = np.unique(child[on], return_inverse=True)
    parent_labels, parent_sizes = np.unique(parent[parent != 0], return_counts=True)
    child_sizes = np.bincount(child_of, minlength=child_labels.size)
    under = parent[on]
    with_label = int(np.count_nonzero(child[on] == under))
    covered = under != 0
    slots = parent_labels.size
    pairs, shared = np.unique(
        child_of[covered] * slots + np.searchsorted(parent_labels, under[covered]),
        return_counts=True,
    )
    kid, host = (pairs // slots, pairs % slots) if slots else (pairs, pairs)
    return child_sizes, parent_sizes, (kid, host, shared), with_label


def counts_both_ways(
    one: np.ndarray, other: np.ndarray, limits: Mapping[str, float]
) -> tuple[dict[str, int], dict[str, int]]:
    """Return the counts of ``one`` in ``other`` and of ``other`` in ``one``, from one overlap.

    Both are planes of checked labels. The arrays of the first direction are freed before the
    second is counted: the memory plan of the mask step counts on it.
    """
    sizes, other_sizes, (kid, host, shared), same = label_overlaps(one, other)
    there = overlap_counts(sizes, other_sizes, (kid, host, shared), same, limits)
    order = np.lexsort((kid, host))  # by the other mask's label, then this one's
    kid, host, shared = kid[order], host[order], shared[order]
    del order
    return there, overlap_counts(other_sizes, sizes, (host, kid, shared), same, limits)


def overlap_counts(
    child_sizes: np.ndarray,
    parent_sizes: np.ndarray,
    overlaps: tuple[np.ndarray, np.ndarray, np.ndarray],
    with_label: int,
    limits: Mapping[str, float],
) -> dict[str, int]:
    """Return :func:`.mask_scan.pair_counts` from the sizes and overlaps of one plane's labels.

    Parameters
    ----------
    child_sizes, parent_sizes
        The pixels of every nonzero child and parent label, in label order.
    overlaps
        ``(kid, host, shared)``: each overlapping (child, parent) pair as indices into the
        sizes, sorted by child then parent, each pair once, and the pixels it shares.
    with_label
        The child pixels whose parent pixel carries the same (nonzero) label.
    limits
        The thresholds (:func:`.mask_scan.mask_thresholds`): ``same_objects_iou`` and
        ``inside_pixel_share`` are used.

    Returns
    -------
    dict
        The counts of :data:`PAIR_COUNTS`, by name.
    """
    counts = dict.fromkeys(PAIR_COUNTS, 0)
    counts["children"], counts["parents"] = child_sizes.size, parent_sizes.size
    counts["children_not_matched"] = child_sizes.size  # until matched below
    counts["parents_not_matched"] = parent_sizes.size
    if child_sizes.size == 0:
        counts["parents_with_0_children"] = parent_sizes.size
        return counts
    kid, host, shared = overlaps
    counts["child_pixels"] = int(child_sizes.sum())
    counts["child_pixels_with_parent_label"] = with_label
    slots = parent_sizes.size
    if kid.size == 0:  # no child pixel lies on a parent
        counts["outside_parents"] = child_sizes.size
        counts["parents_with_0_children"] = slots
        return counts
    union = child_sizes[kid] + parent_sizes[host] - shared
    eligible = shared / union >= limits["same_objects_iou"]
    counts.update(match_counts(kid[eligible], host[eligible], child_sizes.size, slots))
    best_kid, best_host, best_shared, tied = best_parents(kid, host, shared)
    reaches = best_shared / child_sizes[best_kid] >= limits["inside_pixel_share"]
    inside, ambiguous = reaches & ~tied, reaches & tied
    counts["inside"] = int(inside.sum())
    counts["ambiguous_parent"] = int(ambiguous.sum())
    counts["inside_parent_larger"] = int(
        np.count_nonzero(parent_sizes[best_host[inside]] > child_sizes[best_kid[inside]])
    )
    counts["split_between_parents"] = int(np.count_nonzero(~reaches))
    counts["outside_parents"] = child_sizes.size - best_kid.size
    per_parent = np.bincount(best_host[inside], minlength=slots)
    counts["parents_with_0_children"] = int(np.count_nonzero(per_parent == 0))
    counts["parents_with_1_child"] = int(np.count_nonzero(per_parent == 1))
    counts["parents_with_2_children"] = int(np.count_nonzero(per_parent == 2))
    counts["parents_with_3_or_more_children"] = int(np.count_nonzero(per_parent >= 3))
    return counts
