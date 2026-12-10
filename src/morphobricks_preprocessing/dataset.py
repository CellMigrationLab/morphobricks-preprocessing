"""Dataset consistency: the balance of an experiment and how alike its images are.

The folder check (pass 1) gathers every consistency warning in one place
(``docs/advanced/contract.md`` §11, normalization plan N37). The image headers are
compared in :mod:`.metadata` (pixel types, axes, sizes, channel and plane
counts, channel names, pixel sizes); this module looks at the folders: how many images each
condition and biological repeat has, and whether every biological repeat is
found in every condition. Biological repeats are matched across conditions by
their repeat group, by default their folder name. Warnings never block
processing. Nothing here reads pixels or image headers.
"""

from __future__ import annotations

import statistics
from collections.abc import Iterable, Mapping
from dataclasses import dataclass, field, replace
from types import MappingProxyType

from morphobricks_normalization.records import SINGLE

from .discovery import ROOT, DiscoveryResult
from .validation import ValidationIssue, plural, warning

CONSISTENCY_CODES = (
    "mixed_dtypes",
    "inconsistent_dimensions",
    "missing_axes",
    "inconsistent_mapping",
    "different_sizes",
    "different_channel_counts",
    "different_plane_counts",
    "channel_names_differ",
    "different_pixel_sizes",
    "missing_pixel_size",
    "unsupported_pixel_size_unit",
    "invalid_physical_calibration",
    "partial_pixel_size",
    "non_square_pixels",
    "near_square_pixels",
    "unbalanced_images",
    "repeat_missing_conditions",
)
"""Codes of the issues shown together as the dataset consistency of an experiment."""

# A condition and biological repeat is unbalanced when its number of images is
# below UNBALANCED_IMAGES_LOW or above UNBALANCED_IMAGES_HIGH times the median of all
# of them (normalization plan N37).
UNBALANCED_IMAGES_LOW = 0.5
UNBALANCED_IMAGES_HIGH = 2.0


@dataclass(frozen=True)
class BiologicalRepeat:
    """One biological-repeat folder of a condition, with its technical repeats merged.

    Attributes
    ----------
    condition, biological_repeat
        Labels from the folder names (``single`` when the level is missing).
    folder
        The biological-repeat folder relative to the experiment root (the
        condition folder, or ``"."``, when the levels are missing).
    image_count
        Images to analyse in it, over all its technical repeats.
    technical_repeat_count
        Technical-repeat folders in it with images to analyse; 0 when its images are
        directly in the biological-repeat folder. A folder whose images are all excluded
        is not counted (issue #82), and neither is a technical-repeat folder named
        ``single``: it is the level's value ``single``, like a missing level (plan §12
        question 23).
    """

    condition: str
    biological_repeat: str
    folder: str
    image_count: int
    technical_repeat_count: int

    @property
    def key(self) -> tuple[str, str]:
        """``(condition, biological_repeat)``, the folder's labels."""
        return (self.condition, self.biological_repeat)


@dataclass(frozen=True)
class BalanceCell:
    """The images of one condition in one repeat group.

    Attributes
    ----------
    image_count
        Images, over all technical repeats (and all folders, if a repeat group
        holds more than one folder of the condition).
    technical_repeat_count
        Technical-repeat folders with images to analyse; 0 when the images are directly
        in the biological-repeat folder (as :class:`BiologicalRepeat`).
    folders
        The biological-repeat folders in the cell.
    unbalanced
        True when the image count is below half or above twice the median of
        all cells with images.
    """

    image_count: int
    technical_repeat_count: int
    folders: tuple[str, ...]
    unbalanced: bool = False


@dataclass(frozen=True)
class BalanceTable:
    """Images per condition (columns) and repeat group (rows).

    Attributes
    ----------
    conditions
        Condition labels, sorted.
    repeat_groups
        Repeat-group labels, sorted.
    cells
        ``{(repeat_group, condition): BalanceCell}``; a combination without
        images has no cell.
    median
        Median image count of the cells with images; None without images.
    excluded_images
        Images left out by the user, not counted.
    excluded_folders
        Leaf folders whose images are all excluded, sorted: not counted as technical
        (or biological) repeats.
    """

    conditions: tuple[str, ...] = ()
    repeat_groups: tuple[str, ...] = ()
    cells: Mapping[tuple[str, str], BalanceCell] = field(
        default_factory=lambda: MappingProxyType({})
    )
    median: float | None = None
    excluded_images: int = 0
    excluded_folders: tuple[str, ...] = ()

    def cell(self, repeat_group: str, condition: str) -> BalanceCell | None:
        """Return the cell of a repeat group in a condition, or None if it has no images."""
        return self.cells.get((repeat_group, condition))

    def missing_conditions(self, repeat_group: str) -> tuple[str, ...]:
        """Return the conditions in which a repeat group has no folder."""
        return tuple(c for c in self.conditions if (repeat_group, c) not in self.cells)

    def not_counted(self) -> str:
        """Say what the counts leave out: excluded images and folders; empty without any."""
        if not self.excluded_images:
            return ""
        text = f"Not counted: {plural(self.excluded_images, 'excluded image')}"
        if self.excluded_folders:
            text += (
                ", so these folders, whose images are all excluded, are not counted as "
                f"repeats: {', '.join(self.excluded_folders)}"
            )
        return text + "."


@dataclass(frozen=True)
class DatasetReport:
    """The balance of an experiment and the warnings about it.

    Attributes
    ----------
    repeats
        Every biological-repeat folder, sorted by condition and repeat.
    balance
        Images per condition and repeat group.
    issues
        ``unbalanced_images`` and ``repeat_missing_conditions`` warnings.
    """

    repeats: tuple[BiologicalRepeat, ...] = ()
    balance: BalanceTable = field(default_factory=BalanceTable)
    issues: tuple[ValidationIssue, ...] = ()


def biological_repeats(
    discovery: DiscoveryResult, excluded: Iterable[str] = ()
) -> list[BiologicalRepeat]:
    """List the biological-repeat folders of an experiment, technical repeats merged.

    Parameters
    ----------
    discovery
        The folder structure.
    excluded
        Images left out by the user; they are not counted.

    Returns
    -------
    list of BiologicalRepeat
        Sorted by condition, then biological repeat; folders without images
        to analyse are left out.
    """
    excluded = set(excluded)
    found: dict[tuple[str, str], list] = {}
    for leaf in discovery.leaves:
        entry = found.setdefault(
            (leaf.condition, leaf.biological_repeat), [_repeat_folder(leaf), 0, 0]
        )
        included = sum(image not in excluded for image in leaf.images)
        entry[1] += included
        # A technical-repeat folder whose images are all excluded is not analysed, so it
        # does not count (issue #82); a folder named single is the level's value (Q23).
        entry[2] += bool(included) and leaf.technical_repeat != SINGLE
    # A folder whose images are all excluded is not analysed, so it is not listed.
    return [
        BiologicalRepeat(condition, repeat, folder, images, technical)
        for (condition, repeat), (folder, images, technical) in sorted(found.items())
        if images
    ]


def default_repeat_groups(repeats: Iterable[BiologicalRepeat]) -> dict[tuple[str, str], str]:
    """Pair biological repeats with the same folder name across conditions.

    Returns
    -------
    dict
        ``{(condition, biological_repeat): repeat_group}``, where every repeat
        group is named after the folder.
    """
    return {repeat.key: repeat.biological_repeat for repeat in repeats}


def canonical_repeat(
    pairing: Mapping[tuple[str, str], str] | None, condition: str, folder: str
) -> str:
    """Return the canonical biological repeat of one condition's repeat folder.

    A folder in the saved pairing (``DraftAnswers.pairing``, keyed by condition and source
    repeat folder) joins the repeat it names; any other stays in the repeat named after its
    own folder. Callers that look up a folder's repeat in the saved pairing use this.
    """
    return (pairing or {}).get((condition, folder), folder)


def canonical_repeat_groups(
    keys: Iterable[tuple[str, str]], pairing: Mapping[tuple[str, str], str] | None = None
) -> dict[tuple[str, str], str]:
    """Return :func:`canonical_repeat` of each ``(condition, source repeat folder)``."""
    return {key: canonical_repeat(pairing, *key) for key in keys}


def balance_table(
    repeats: Iterable[BiologicalRepeat], repeat_groups: Mapping[tuple[str, str], str] | None = None
) -> BalanceTable:
    """Count images per condition and repeat group, and mark unbalanced cells.

    Parameters
    ----------
    repeats
        The biological-repeat folders (:func:`biological_repeats`).
    repeat_groups
        ``{(condition, biological_repeat): repeat_group}``; folders not in it,
        or every folder when None, form groups named after the folder.
    """
    repeats = list(repeats)
    groups = canonical_repeat_groups((r.key for r in repeats), repeat_groups)
    merged: dict[tuple[str, str], list] = {}
    for repeat in repeats:
        cell = merged.setdefault((groups[repeat.key], repeat.condition), [0, 0, []])
        cell[0] += repeat.image_count
        cell[1] += repeat.technical_repeat_count
        cell[2].append(repeat.folder)
    counts = [images for images, _, _ in merged.values() if images]
    median = statistics.median(counts) if counts else None
    cells = {
        key: BalanceCell(
            images,
            technical,
            tuple(folders),
            unbalanced=bool(images) and median is not None and _unbalanced(images, median),
        )
        for key, (images, technical, folders) in sorted(merged.items())
    }
    return BalanceTable(
        conditions=tuple(sorted({r.condition for r in repeats})),
        repeat_groups=tuple(sorted({group for group, _ in cells})),
        cells=MappingProxyType(cells),
        median=median,
    )


def check_dataset(
    discovery: DiscoveryResult,
    repeat_groups: Mapping[tuple[str, str], str] | None = None,
    *,
    excluded: Iterable[str] = (),
) -> DatasetReport:
    """Check the balance of an experiment from its folders.

    Parameters
    ----------
    discovery
        The folder structure.
    repeat_groups
        ``{(condition, biological_repeat): repeat_group}`` pairing biological
        repeats across conditions; by default repeats with the same folder name
        are one group.
    excluded
        Images left out by the user; they are not counted, nor are the folders whose
        images are all excluded (:meth:`BalanceTable.not_counted` says which).

    Returns
    -------
    DatasetReport
        With the warnings ``unbalanced_images`` (a condition and repeat group
        with fewer than half or more than twice the median number of images)
        and ``repeat_missing_conditions`` (a repeat group not found in every
        condition).
    """
    excluded = set(excluded)
    repeats = biological_repeats(discovery, excluded)
    leaves = [leaf for leaf in discovery.leaves if leaf.images]
    balance = replace(
        balance_table(repeats, repeat_groups),
        excluded_images=sum(image in excluded for leaf in leaves for image in leaf.images),
        excluded_folders=tuple(
            sorted(leaf.relative_path for leaf in leaves if excluded.issuperset(leaf.images))
        ),
    )
    issues = [*_unbalanced_issues(balance), *_missing_issues(balance)]
    return DatasetReport(tuple(repeats), balance, tuple(issues))


def _repeat_folder(leaf) -> str:  # noqa: ANN001
    if leaf.condition == SINGLE:
        return ROOT
    parts = leaf.relative_path.split("/")
    return "/".join(parts[: 1 if leaf.biological_repeat == SINGLE else 2])


def _unbalanced(images: int, median: float) -> bool:
    return images < UNBALANCED_IMAGES_LOW * median or images > UNBALANCED_IMAGES_HIGH * median


def _unbalanced_issues(balance: BalanceTable) -> list[ValidationIssue]:
    flagged = [(key, cell) for key, cell in balance.cells.items() if cell.unbalanced]
    if not flagged:
        return []
    described = "; ".join(
        f"{condition} / {group}: {plural(cell.image_count, 'image')}"
        for (group, condition), cell in flagged
    )
    return [
        warning(
            "unbalanced_images",
            "The number of images differs strongly between conditions and biological "
            f"repeats: the median is {plural(_whole(balance.median), 'image')}, but "
            f"{described}. Groups with more images weigh more when their pixels are "
            "pooled.",
            [folder for _, cell in flagged for folder in cell.folders],
            "No action needed if this is expected. Otherwise check whether images are "
            "missing, misplaced or duplicated in these folders.",
        )
    ]


def _missing_issues(balance: BalanceTable) -> list[ValidationIssue]:
    if len(balance.conditions) < 2:
        return []
    missing = {
        group: balance.missing_conditions(group)
        for group in balance.repeat_groups
        if balance.missing_conditions(group)
    }
    if not missing:
        return []
    described = "; ".join(
        f"{group} (not in {', '.join(conditions)})" for group, conditions in missing.items()
    )
    return [
        warning(
            "repeat_missing_conditions",
            f"{plural(len(missing), 'biological repeat')} "
            f"{'is' if len(missing) == 1 else 'are'} not found in every condition: "
            f"{described}. "
            f"{'It is' if len(missing) == 1 else 'They are'} still used, with the "
            "conditions that have them.",
            [
                folder
                for (group, _), cell in balance.cells.items()
                if group in missing
                for folder in cell.folders
            ],
            "No action needed if a repeat was not acquired for every condition. If the "
            "same repeat has a different folder name in another condition, pair the "
            "folders on the notebook's Replicates page and save the experiment description "
            "again (Check and save).",
        )
    ]


def _whole(value: float | None) -> int | float:
    return int(value) if value is not None and float(value).is_integer() else value or 0
