"""What an interface needs to ask about Z-stacks before a run: found, cost, and the next tool.

One place for the notebook's card (:mod:`.notebook_z_stacks`); no pixel is read. The cost is
:mod:`.volume_estimate`'s arithmetic from the headers the folder check bound, and a next tool is
checked as the run checks it (:func:`.consumer_check.first_check`).
"""

from __future__ import annotations

from collections.abc import Iterable, Mapping
from pathlib import Path

from .axes import AxisReview
from .axis_review import depth_slices
from .consumer_check import first_check, run_state
from .consumer_discovery import discover
from .consumer_request import ConsumerRequest
from .fingerprint import current_fingerprint
from .planes import DEFAULT_MEMORY_LIMIT, PlaneReadError, plane_layout
from .projection import COPY_FOLDER_PREFIX, METHODS
from .projection_issues import PROJECTED_WITH_STACKS
from .projection_plan import not_projectable
from .run.check_step import with_copies_refusal
from .run.preflight import Preflight, fit_calibration
from .validation import ValidationIssue, agree, plural
from .volume_estimate import HASH_PASSES, estimate_lines, estimate_volumes

TIFF_ONLY = "Making 2-D copies needs TIFF images"


def why_no_copies(root: Path, paths: Iterable[str]) -> str | None:
    """Return why 2-D copies of these images cannot be made, or None when they can."""
    stores = not_projectable(root, paths)
    if not stores:
        return None
    found = f"{plural(len(stores), 'image')} here {agree(stores, 'is', 'are')}"
    return f"{TIFF_ONLY}, and {found} OME-Zarr"


def copy_folders(output: Path) -> dict[str, Path]:
    """Return where the projected copies of each method go: in the output folder, by method."""
    return {method: output / f"{COPY_FOLDER_PREFIX}{method}" for method in METHODS}


def stack_depths(pre: Preflight, review: AxisReview) -> dict[str, int]:
    """Return the depth slices of each image that has several, under its own roles."""
    found = depth_slices(pre.metadata.files, review.file_mappings)
    return {path: slices for path, slices in found.items() if slices > 1}


def common_slices(pre: Preflight, review: AxisReview) -> int:
    """Return the depth slices every image has (the fewest); 1 without a Z-stack."""
    return min(depth_slices(pre.metadata.files, review.file_mappings).values(), default=1)


def found_words(depths: Mapping[str, int], images: int) -> str:
    """Return what was found: ``4 Z-stacks of 5 to 9 Z planes, and 2 plane images``."""
    few, many = min(depths.values()), max(depths.values())
    planes = f"{few}" if few == many else f"{few} to {many}"
    flat = images - len(depths)
    rest = f", and {plural(flat, 'plane image')}" if flat else ""
    return f"{plural(len(depths), 'Z-stack')} of {planes} Z planes{rest}"


def reading_cost(
    pre: Preflight,
    review: AxisReview,
    paths: Iterable[str],
    memory_limit: int | None,
    *,
    verify_content: bool,
) -> tuple[list[str], str]:
    """Return what reading the Z-stacks will take, one line each, and what is left out.

    ``verify_content``: the run also hashes each file (:data:`.volume_estimate.HASH_PASSES`).
    An image whose stored parts cannot be read is left out: the run names it.
    """
    stacks, left = [], 0
    for path in paths:
        mapping, file = review.file_mappings[path], Path(pre.discovery.root) / path
        bound = pre.header_fingerprints.get(path) or current_fingerprint(file)
        try:
            layout = plane_layout(file, mapping, memory_limit=memory_limit, measure=False)
        except PlaneReadError:
            layout = None
        if layout is None or bound is None:
            left += 1
            continue
        stacks.append((layout, mapping, bound.size))
    found = estimate_volumes(stacks, hash_passes=HASH_PASSES if verify_content else 0)
    lines = [] if found is None else estimate_lines(found)
    return lines, f"{plural(left, 'Z-stack')} could not be estimated." if left else ""


def cost_text(
    pre: Preflight,
    review: AxisReview,
    memory_limit: int = DEFAULT_MEMORY_LIMIT,
    verify_content: bool | None = None,
) -> str:
    """Return what reading the kept Z-stacks will take, as the command line prints it (#824).

    The notebook's estimate (:func:`reading_cost`). ``verify_content`` None: the default, True.
    Empty without a Z-stack.
    """
    depths = stack_depths(pre, review)
    verify = verify_content is not False
    lines, left = reading_cost(pre, review, depths, memory_limit, verify_content=verify)
    said = [f"  - {line}" for line in lines] + ([left] if left else [])
    head = "What reading the Z-stacks will take (from the file headers; no image was read):"
    return "\n".join([head, *said]) if said else ""


def next_tools() -> list[tuple[str, str]]:
    """Return ``(name shown, ID)`` of the installed tools that say what images they take."""
    found = discover(())
    return [(found.consumers[name].manifest.display_name, name) for name in found.available]


def tool_refusals(
    tool: str, pre: Preflight, review: AxisReview, image_type: str | None
) -> tuple[ValidationIssue, ...]:
    """Return why ``tool`` refuses these images, as the run would say it; empty when it fits."""
    state = run_state(fit_calibration(pre, review)[0], review, image_type)
    issues = first_check(ConsumerRequest(tool), state).issues
    return tuple(issue for issue in issues if issue.is_error)


__all__ = ["PROJECTED_WITH_STACKS", "common_slices", "copy_folders", "cost_text",
           "found_words", "next_tools", "reading_cost", "stack_depths", "tool_refusals",
           "why_no_copies", "with_copies_refusal"]  # fmt: skip
