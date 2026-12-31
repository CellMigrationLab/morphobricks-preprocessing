"""What the folder check says about the images the user leaves out (``--exclude``)."""

from __future__ import annotations

from typing import TYPE_CHECKING

from ..validation import ValidationIssue, error, told

if TYPE_CHECKING:
    from ..discovery import DiscoveryResult


def exclusion_issues(
    discovery: DiscoveryResult, excluded: tuple[str, ...]
) -> list[ValidationIssue]:
    """Report the images left out, the paths that match no image, and an empty experiment."""
    issues: list[ValidationIssue] = []
    found = [path for path in excluded if path in discovery.images]
    unknown = [path for path in excluded if path not in discovery.images]
    if found:
        issues.append(told("excluded_images", found, n=len(found)))
    if unknown:
        folders = tuple(f"{path}/" for path in unknown)
        folder = "." in unknown or any(i.startswith(folders) for i in discovery.images)
        issues.append(
            told(
                "excluded_path_not_found",
                unknown,
                text="excluded_folder" if folder else "",
                n=len(unknown),
            )
        )
    return [*issues, *nothing_left(discovery, excluded)]


def nothing_left(
    discovery: DiscoveryResult, excluded: tuple[str, ...]
) -> tuple[ValidationIssue, ...]:
    """Refuse an experiment whose every image is left out (``no_images``)."""
    if not discovery.images or set(discovery.images) - set(excluded):
        return ()
    issue = error(
        "no_images",
        "Every image of the experiment is excluded, so there is nothing to analyse.",
        ["."],
        "Remove images from the exclusion list.",
    )
    return (issue,)
