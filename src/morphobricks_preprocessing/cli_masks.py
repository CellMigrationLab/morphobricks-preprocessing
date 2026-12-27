"""The command line's ``masks``: its options and what it prints (moved from :mod:`.cli`).

``masks`` is the optional mask step: it pairs every image with its masks (``--masks``, and
the label images of OME-Zarr images), reads them, and writes ``mask_relationships.json``
with each mask type and the relationships between them (contract §15). Like ``run``, it
takes every input it is not given from the run in the output folder (design v0.4 §1): the
experiment folder (``experiment_not_recorded`` without one), the masks folder, the mask
axes and the exclusions; a value given that differs is used and named. The pairing, the
scan and the write are :mod:`.run.mask_step`'s, shared with the notebook: the output
folder's lock is held from before the first mask is read to the write, so a locked folder
is refused before any mask is read. A mask that changes after its header is read or while it
is read refuses the step (``mask_changed_during_scan``, issue #165); ``--verify-content``
also compares each mask's content SHA-256.
"""

from __future__ import annotations

import argparse

from .cli_declare_masks import change_type_lines
from .cli_run import print_pictures
from .cli_run_options import parse_size
from .dataset_masks import UNUSABLE, check_mask_step, no_masks_text
from .mask_scan import DEFAULT_THRESHOLDS, mask_thresholds
from .mask_text import mask_report_summary, mask_summary
from .report import format_issues
from .run.mask_step import MaskStep, MaskStepResult, older_run_issues, prepare_mask_step
from .validation import has_errors

MASK_CONTRADICTS = "R_MASK_CONTRADICTS_REPRESENTATION"
USABLE = "The checked masks can now be used in the next MorphoBricks analysis."

THRESHOLD_HELP = {
    "inside_pixel_share": "share of a child's pixels in one parent for it to be inside",
    "inside_object_share": "share of the children inside for a mask to be inside another",
    "parent_larger_share": "share of the inside children whose parent is larger",
    "same_objects_iou": "minimum overlap of two objects, divided by their combined area, for "
    "them to count as a match",
    "same_objects_share": "share of the objects of both masks matched for the same objects",
    "grouped_label_share": "share of a grouped mask's pixels carrying the parent's label",
    "grouped_median_pieces": "median pieces per label above which a mask is grouped",
}


def add_masks_arguments(masks: argparse.ArgumentParser) -> None:
    """Add the options of ``masks`` after the shared ones.

    Parameters
    ----------
    masks
        The ``masks`` command's parser.
    """
    masks.add_argument(
        "--no-exclude",
        action="store_true",
        help="clear the exclusions of the earlier run for this scan (not with --exclude)",
    )
    masks.add_argument("--log", metavar="FILE", help="write technical details to this file")
    masks.add_argument(
        "--memory-limit",
        type=parse_size,
        metavar="SIZE",
        help="working-memory limit of the mask reads, e.g. 2GiB; masks over it are read by row "
        "bands (default: 1GiB)",
    )
    masks.add_argument(
        "--verify-content",
        action=argparse.BooleanOptionalAction,
        help="also compare each mask's content SHA-256 before and after it is read (reads "
        "each mask whole twice more; default: as in the earlier run, else no)",
    )
    limits = masks.add_argument_group(
        "relationship thresholds",
        "optional thresholds for identifying mask relationships; fractions range from 0 to 1 "
        "(0.8 means 80 percent)",
    )
    for name, text in THRESHOLD_HELP.items():
        limits.add_argument(
            "--" + name.replace("_", "-"),
            dest=name,
            type=float,
            metavar="X",
            help=f"{text} (default {DEFAULT_THRESHOLDS[name]:g})",
        )


def masks_command(args: argparse.Namespace) -> int:
    """Scan the masks and write ``mask_relationships.json``, holding the folder's lock."""
    changes = {name: getattr(args, name) for name in THRESHOLD_HELP}
    try:
        thresholds = mask_thresholds({k: v for k, v in changes.items() if v is not None})
    except ValueError as exc:
        print(exc)
        return 1
    step = prepare_mask_step(
        args.experiment,
        args.output,
        exclude=() if args.no_exclude else (tuple(args.exclude) or None),
        masks_folder=args.masks,
        mask_axes=args.mask_axes or None,
        verify_content=args.verify_content,
        memory_limit=args.memory_limit,
    )
    if step.refusal is not None:
        print(format_issues([step.refusal]))
        return 1
    print(mask_summary(step.masks))
    for change in step.changes:
        print(f"Changed {change.name}: {change.recorded} -> {change.given} ({change.effect})")
    if step.issues:
        print()
        print(format_issues(step.issues))
    if has_errors(step.issues):
        return 1
    if not step.masks.types:
        print(no_masks_text(step))
        return 1

    def progress(done: int, total: int, path: str) -> None:
        if path:
            print(f"[{done + 1}/{total}] {path}", flush=True)

    print()
    checked = check_mask_step(
        step, thresholds=thresholds, progress=progress, checking=print_pictures
    )
    result = checked.result
    if result is None:  # changed while read, or pixels that cannot be used: nothing written
        (issue,) = checked.failure_issues
        # the unusable masks keep the command's own words (no issue frame), as before
        print(issue.message if issue.code == UNUSABLE else format_issues([issue]))
        return 1
    if result.refusal is not None:  # refused before any mask is read
        print(format_issues([result.refusal]))
        return 1
    if result.report is None:  # the description is gone or unreadable: nothing read (#418)
        print(format_issues(result.issues))
        return 1
    return _report(result, step)


def _wrong_type_lines(result: MaskStepResult, step: MaskStep) -> list[str]:
    """Return the command that corrects each mask type declared binary whose masks are not."""
    refused = {p for i in result.issues if i.code == MASK_CONTRADICTS for p in i.paths}
    types = sorted({mask.mask_type for mask in step.masks.files if mask.path in refused})
    if not types:
        return []
    folder = None if step.masks.folder is None else str(step.masks.folder)
    lines = ["", "If each object in these masks has its own number, correct the mask type:"]
    lines += change_type_lines(str(step.output_folder), folder, [f"{t}=instances" for t in types])
    return [*lines, "Then run preprocessing again, and repeat the mask check."]


def _report(result: MaskStepResult, step: MaskStep) -> int:
    """Print the mask report, its issues and the closing line; return the exit status."""
    if result.reused_text:
        print(result.reused_text)
    print()
    print(mask_report_summary(result.report))
    if result.issues:
        print()
        print(format_issues(result.issues))
    for line in _wrong_type_lines(result, step):
        print(line)
    print()
    if result.path is None:  # another masks folder than the run's (#863)
        print(
            "Mask check completed, but nothing was saved: these are not the masks the run "
            "recorded. Run preprocessing with this masks folder (--masks), then repeat the mask "
            "check; the masks can then be used in the next MorphoBricks analysis."
        )
        return 1 if has_errors(result.issues) else 0
    if has_errors(result.issues):
        print(
            f"Mask check failed. A report was saved to {result.path}, but some masks did not "
            "pass validation. Correct the errors above and repeat the mask check before using "
            "those masks."
        )
        return 1
    old = older_run_issues(result.path.parent)  # no analysis opens such a run
    print(
        f"Mask check completed. Relationships saved to {result.path}. "
        + ("Run preprocessing again before you use the masks in an analysis." if old else USABLE)
    )
    return 0
