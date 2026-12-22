"""What the folder check says about the images the user leaves out (``--exclude``)."""

from __future__ import annotations

from typing import TYPE_CHECKING

from ..validation import ValidationIssue, error, plural, warning

if TYPE_CHECKING:
    from ..discovery import DiscoveryResult

CHECK_SPELLING = "Check the spelling of the paths; they are relative to the experiment folder."
FOLDER_EXCLUDED = (
    "Give the path of each image to leave out, relative to the experiment folder: only single "
    "images can be excluded, and a folder excludes nothing."
)


def exclusion_issues(
    discovery: DiscoveryResult, excluded: tuple[str, ...]
) -> list[ValidationIssue]:
    """Report the images left out, the paths that match no image, and an empty experiment."""
    issues: list[ValidationIssue] = []
    found = [path for path in excluded if path in discovery.images]
    unknown = [path for path in excluded if path not in discovery.images]
    if found:
        issues.append(
            warning(
                "excluded_images",
                f"{plural(len(found), 'image')} {'is' if len(found) == 1 else 'are'} excluded "
                "as requested and will not be analysed. Their rows from earlier runs are "
                "removed.",
                found,
                "Remove them from the exclusion list to analyse them again.",
            )
        )
    if unknown:
        folders = tuple(f"{path}/" for path in unknown)
        folder = "." in unknown or any(i.startswith(folders) for i in discovery.images)
        issues.append(
            warning(
                "excluded_path_not_found",
                f"{plural(len(unknown), 'excluded path')} {'does' if len(unknown) == 1 else 'do'} "
                "not match any analysed image of the experiment.",
                unknown,
                FOLDER_EXCLUDED if folder else CHECK_SPELLING,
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
