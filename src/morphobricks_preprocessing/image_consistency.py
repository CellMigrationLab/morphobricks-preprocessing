"""The pixel-type and dimension-arrangement checks of a set of image headers.

These are the folder check's ``mixed_dtypes`` and ``inconsistent_dimensions`` (or
``missing_axes``) errors. :func:`.metadata.check_metadata` applies them to every image of the
experiment (the folder check); the run applies them per image type of the description
(:mod:`.unit_consistency`). The checks themselves are the same in both.
"""

from __future__ import annotations

from collections.abc import Sequence
from typing import TYPE_CHECKING

from .mask_names import MASKS_OUTSIDE
from .size_checks import CONVERT_KEEPS_ORDER, breakdown
from .validation import ValidationIssue, error

if TYPE_CHECKING:
    from .metadata import TiffMetadata


def dtype_issues(files: Sequence[TiffMetadata]) -> list[ValidationIssue]:
    """Report images of more than one pixel type (``mixed_dtypes``).

    Parameters
    ----------
    files
        The readable image headers to compare.

    Returns
    -------
    list of ValidationIssue
        The error ``mixed_dtypes`` naming the files not of the most common type, or nothing.
    """
    if len({f.dtype for f in files}) < 2:
        return []
    summary, minority = breakdown({f.relative_path: f.dtype.name for f in files}, str)
    return [
        error(
            "mixed_dtypes",
            f"The images use different pixel types: {summary}. One experiment must "
            "use a single pixel type so that its histograms can be combined. The "
            "files listed are those not of the most common type.",
            minority,
            "Process each pixel type as a separate experiment, or convert the images "
            "to one pixel type.",
        )
    ]


def _is_subsequence(short: str, long: str) -> bool:
    remaining = iter(long)
    return all(char in remaining for char in short)


ARRANGED_DIFFERENTLY = "inconsistent_dimensions"
"""TIFF images of which no one arrangement holds the others: no one ``--axes`` fits them."""


def arrangement_issues(files: Sequence[TiffMetadata]) -> list[ValidationIssue]:
    """Report images whose dimensions are arranged differently.

    Parameters
    ----------
    files
        The readable TIFF headers to compare.

    Returns
    -------
    list of ValidationIssue
        ``missing_axes`` when the only difference is one dimension that ``tifffile`` drops
        (a single channel or z-slice), else ``inconsistent_dimensions``; nothing when every
        image has the same arrangement.
    """
    arrangements = {f.axes for f in files}
    if len(arrangements) < 2:
        return []
    summary, minority = breakdown({f.relative_path: f.axes for f in files}, str)
    longest = max(arrangements, key=len)
    if all(_is_subsequence(axes, longest) for axes in arrangements) and (
        sum(len(axes) == len(longest) for axes in arrangements) == 1
    ):
        # The common case: one channel or one z-slice, which tifffile drops.
        return [
            error(
                "missing_axes",
                f"Some images lack dimensions that the others have: {summary}. "
                "Processing is blocked until it is confirmed how the missing "
                "dimensions should be read.",
                minority,
                "If the missing dimensions simply have one plane in these files (for "
                "example a single channel), confirm this during axis review (on the "
                "command line: --missing-as-singleton). Otherwise export "
                "the images again with the same dimensions." + MASKS_OUTSIDE,
            )
        ]
    return [
        error(
            ARRANGED_DIFFERENTLY,
            f"The images have their dimensions arranged differently: {summary}. One "
            "axis mapping cannot describe all of them.",
            minority,
            CONVERT_KEEPS_ORDER,
        )
    ]


def channel_name_issues(files: Sequence[TiffMetadata]) -> list[ValidationIssue]:
    """Report channels named differently at the same position (``channel_names_differ``).

    Parameters
    ----------
    files
        The readable image headers to compare.

    Returns
    -------
    list of ValidationIssue
        The error naming the files not of the most common name at a position, or nothing.
    """
    named = [f for f in files if f.channel_names]
    if len(named) < 2:
        return []
    differing: list[str] = []
    descriptions: list[str] = []
    for index in range(max(len(f.channel_names) for f in named)):
        at_index = [f for f in named if index < len(f.channel_names) and f.channel_names[index]]
        names = {f.channel_names[index] for f in at_index}
        if len(names) > 1:
            # Names are compared exactly. When they differ only in whitespace, quote them
            # and say so: the difference would otherwise be invisible in the message.
            only_spaces = len({" ".join(name.split()) for name in names}) == 1
            summary, minority = breakdown(
                {f.relative_path: f.channel_names[index] for f in at_index},
                (lambda name: f'"{name}"') if only_spaces else str,
            )
            note = " (the names differ only in spaces or other whitespace)" if only_spaces else ""
            descriptions.append(f"channel {index}: {summary}{note}")
            differing.extend(minority)
    if not differing:
        return []
    # An error (issue #37): channels are matched by number, so a different stain at the
    # same number would be pooled and scaled as one channel.
    return [
        error(
            "channel_names_differ",
            "The images name their channels differently at the same channel position ("
            + "; ".join(descriptions)
            + "). Channels are matched by their number, so different stains would be pooled "
            "as one channel.",
            sorted(set(differing)),
            "Check the channel order of these images. Export them again with the same channel "
            "order and names, or exclude the images whose channels differ.",
        )
    ]
