"""The command line's ``tissue-mask``: the opt-in H&E tissue mask helper (Spec ADR 0005 BM15).

``tissue-mask --output FOLDER --to NEW_ID`` writes, for every image of the run in ``--output`` whose
unit is declared ``rgb`` (or only the ``--image`` paths given, repeatable), its H&E tissue mask as
the new ``binary`` region mask ``NEW_ID`` (``RunInputs.he_tissue_mask``, rule ``he_tissue_v2`` by
default, provisional): nuclei, red blood cells and empty space left out, sizes in pixels. The
outputs go to the run's masks folder, each with its line of ``mask_lineage.jsonl``; the image is
never changed and nothing is overwritten. A same call again is a no-op, unless a code identity is
unverified: such a mask is written but never reused, so a retry is refused. The command prints what
it wrote, the kept share, and the next steps (declare the mask ``binary``, run preprocessing and the
masks step again, use it as a region: ``region_mask`` in the next brick's settings). A run with
no masks folder gets one first (``<experiment>_masks`` beside the experiment, or ``--masks
FOLDER``), recorded as ``run --masks`` records it (:mod:`.tissue_masks_folder`), said in one
line. It stops at the first refusal (exit status 1), naming it; the
images written before it stay written. Without scikit-image it names the extra to install and writes
nothing (exit status 1).
"""

from __future__ import annotations

import argparse
import shlex

from .he_tissue_mask import current_rule, resolved_fov
from .plane_errors import PlaneReadError
from .run_inputs import RunInputs
from .run_inputs_tissue import (
    HE_TISSUE_V2,
    NOT_REUSED,
    PROVISIONAL_NOTE,
    rgb_positions,
    tissue_next_steps,
)
from .tissue_masks_folder import MasksFolderRefused, create_masks_folder
from .validation import plural


def add_tissue_mask_parser(commands: argparse._SubParsersAction) -> argparse.ArgumentParser:
    """Add the ``tissue-mask`` command and its options; return its parser.

    Parameters
    ----------
    commands
        The command line's subcommands.

    Returns
    -------
    argparse.ArgumentParser
        The ``tissue-mask`` command's parser.
    """
    tissue = commands.add_parser(
        "tissue-mask",
        help="write an H&E tissue mask (nuclei, red blood cells and empty space left out) of "
        "each RGB image as a new binary region mask (needs the he-mask extra)",
    )
    tissue.add_argument(
        "--output", metavar="FOLDER", required=True, help="the output folder of the run"
    )
    tissue.add_argument(
        "--to",
        metavar="NEW_ID",
        required=True,
        help="the new mask ID; declare it binary afterwards",
    )
    tissue.add_argument(
        "--image",
        action="append",
        default=[],
        metavar="PATH",
        help="only this image, relative to the experiment folder (repeatable; default: every "
        "image of a unit declared rgb)",
    )
    tissue.add_argument(
        "--masks",
        metavar="FOLDER",
        help="only when the run has no masks folder: the new, empty masks folder to create "
        "and record (default: <experiment>_masks beside the experiment folder)",
    )
    tissue.add_argument(
        "--rule",
        default=HE_TISSUE_V2,
        help=f"the fixed rule (default {HE_TISSUE_V2}, the white estimated from each image; or "
        "he_tissue_v1, the white fixed at 255; both provisional)",
    )
    return tissue


def tissue_mask_command(args: argparse.Namespace) -> int:
    """Write the tissue mask of each image; print the outputs and the next steps."""
    try:
        run = RunInputs.open(args.output)
    except ValueError as exc:
        print(f"The run cannot be used: {exc}")
        return 1
    images = tuple(args.image) or rgb_positions(run)
    if not images:
        print("The run has no image of a unit declared rgb; nothing was written.")
        return 1
    if args.masks and run.masks_root is not None:
        print(
            f"--masks creates a masks folder for a run without one; this run records "
            f"{run.masks_root}, where the tissue masks go. Nothing was written."
        )
        return 1
    refused = _prerequisites(run, images, args.rule)
    if refused is not None:  # checked before a masks folder is created (review of v0.10.1)
        print(refused)
        return 1
    if run.masks_root is None:
        try:
            run = create_masks_folder(run, args.masks).run
        except MasksFolderRefused as exc:
            print(f"No tissue mask written. {exc}")
            return 1
        print(
            f"The run had no masks folder: created {run.masks_root} and recorded it, as "
            "run --masks does."
        )
    print(PROVISIONAL_NOTE)
    written = []
    for image in images:
        try:
            result = run.he_tissue_mask(image, output_mask_id=args.to, rule=args.rule)
        # Every refusal: RunInputsError, a missing extra, and a plane that cannot be read (#469).
        except (ValueError, ImportError, PlaneReadError, OSError) as exc:
            print(_refusal(image, exc))
            if written:
                print(f"{plural(len(written), 'image')} before it stay written.")
            return 1
        written.append(result)
        state = "written" if result.published else "already written"
        kept = 100 * result.fractions["kept"]
        line = f"{image}: {result.path} ({state}), kept {kept:.1f} %"
        if kept == 0:
            line += " (nothing kept: an empty region)"
        print(line if result.reusable else f"{line}; {NOT_REUSED}")
    print()
    ids = sorted({r.mask_id for r in written})
    print(tissue_next_steps(ids, run.masks_root, _commands(args.output, ids, run.masks_root)))
    return 0


def _prerequisites(run: RunInputs, images: tuple[str, ...], rule: str) -> str | None:
    """Return the first refusal of the rule, scikit-image or an image; None when all are met.

    Nothing is read or written: the images are checked from the run's records (declared rgb,
    8-bit, three channels, one plane), the rule and the ``he-mask`` extra by
    :func:`.he_tissue_mask.current_rule`.
    """
    try:
        current_rule(rule)
    except (TypeError, ValueError, ImportError) as exc:
        return f"No tissue mask written; nothing was created. {exc}"
    for image in images:
        try:
            resolved_fov(run, image)
        except ValueError as exc:  # RunInputsError included
            return _refusal(image, exc)
    return None


def _refusal(image: str, exc: Exception) -> str:
    """Return the refusal of one image, naming the image once (a message may name it already)."""
    text = str(exc).removeprefix(f"{image}: ")
    if image in text:
        return f"No tissue mask written. {text}"
    return f"{image}: no tissue mask written. {text}"


def _commands(output: str, ids: list[str], masks_root: object) -> list[str]:
    """Return the commands that declare the masks binary and check them (run, then masks)."""
    types = " ".join(f"--type {shlex.quote(i)}=binary" for i in ids)
    target = f"--output {shlex.quote(output)}"
    return [
        f"morphobricks-preprocessing declare-masks {target} {types} "
        f"--masks {shlex.quote(str(masks_root))}",
        f"morphobricks-preprocessing run {target}",
        f"morphobricks-preprocessing masks {target}",
    ]
