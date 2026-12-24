"""The command line's ``tissue-mask``: the opt-in H&E tissue mask helper (Spec ADR 0005 BM15).

``tissue-mask --output FOLDER --to NEW_ID`` writes, for every image of the run in ``--output``
whose unit is declared ``rgb`` (or only the ``--image`` paths given, repeatable), its H&E tissue
mask as the new ``binary`` region mask ``NEW_ID`` (``RunInputs.he_tissue_mask``, rule
``he_tissue_v3`` by default, provisional; ``--route`` auto by default: the whole image at once when
it fits the memory budget, else by tiles, the same mask either way, and the route printed per
image): empty space left out (``he_tissue_v2`` and ``he_tissue_v1``: nuclei and red blood cells
too), sizes in pixels. The outputs go to the
run's masks folder, each with its line of ``mask_lineage.jsonl``; the image is never changed and
nothing is overwritten. A same call again is a no-op, unless a code identity is unverified: such a
mask is written but never reused, so a retry is refused. The command prints what it wrote, the kept
share, and the next steps (declare the mask ``binary``, run preprocessing and the masks step again,
use it as a region: ``region_mask`` in the next brick's settings). A run with no masks folder gets
one first (``<experiment>_masks`` beside the experiment, or ``--masks FOLDER``), recorded as ``run
--masks`` records it (:mod:`.tissue_masks_folder`), said in one line. It stops at the first refusal
(exit status 1), naming it; the images written before it stay written. Without scikit-image it
names the extra to install and writes nothing (exit status 1).
"""

from __future__ import annotations

import argparse

from .cli_run_options import parse_size, parse_threads
from .dataset_tissue import (
    AUTO,
    DEFAULT_MEMORY_LIMIT,
    DEFAULT_RULE,
    INSPECTION_MODES,
    MASKS_FOLDER_RECORDED,
    NO_RGB,
    ROUTES,
    THUMBNAILS,
    RouteChoice,
    TissueMasks,
    TissueMasksRefused,
    fitted_words,
    generate_tissue_masks,
)
from .printed_commands import by_hand_text, quote_word
from .run_inputs import RunInputs
from .run_inputs_tissue import NOT_REUSED, provisional_note, tissue_next_steps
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
        help="create a binary H&E tissue mask for each 8-bit RGB image of a preprocessing run "
        "(provisional rule; needs the he-mask extra)",
        description="""\
Create a binary region mask for each selected 8-bit RGB H&E image in a
completed preprocessing run. A provisional fixed rule aims to keep every
kind of tissue and to leave out empty glass; it kept 98.7 % of the tissue
outlined on the cores used for development. (For fibre measurements,
--rule he_tissue_v2 also leaves out nuclei and red blood cells.) Inspect the
masks before you use them.

The step is optional: without it, no tissue mask is used, and you can use a mask
of your own instead.

Requires:
  8-bit RGB images (three colour channels), one depth plane and one time point
  the he-mask installation extra""",
        epilog="""\
Example:
  morphobricks-preprocessing tissue-mask \\
      --output he_MorphoBricks_Preprocessing --to HETissue

Inspect the generated masks, then declare them as binary. The command prints
the next commands to run.""",
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    tissue.add_argument(
        "--output",
        metavar="FOLDER",
        required=True,
        help="the preprocessing output folder containing morphobricks.toml",
    )
    tissue.add_argument(
        "--to",
        metavar="NEW_ID",
        required=True,
        help="new, unused mask identifier, for example HETissue; declare it as binary after "
        "checking the generated masks",
    )
    tissue.add_argument(
        "--image",
        action="append",
        default=[],
        metavar="PATH",
        help="create masks only for this image, relative to the experiment folder "
        "(repeatable). By default, every RGB image; other images do not receive this mask",
    )
    tissue.add_argument(
        "--masks",
        metavar="FOLDER",
        help="only when the run has no masks folder: the new, empty masks folder to create "
        "and record (default: <experiment>_masks beside the experiment folder)",
    )
    tissue.add_argument(
        "--rule",
        default=DEFAULT_RULE,
        help=f"the fixed rule (default {DEFAULT_RULE}: every kind of tissue, only empty space "
        "meant to be left out; "
        "he_tissue_v2: the tissue between the nuclei, for fibre measurements; he_tissue_v1: "
        "he_tissue_v2 with the white fixed at 255; all provisional)",
    )
    return _with_route(tissue)


def _with_route(tissue: argparse.ArgumentParser) -> argparse.ArgumentParser:
    """Add ``--route``, ``--memory-limit``, ``--workers`` (TM10) and ``--inspection``; return it."""
    tissue.add_argument(
        "--route",
        default=AUTO,
        choices=(AUTO, *ROUTES),
        help="how each mask is computed; both routes write the same mask. auto (default): the "
        "whole image at once when it fits the memory budget (1 GiB), else by tiles (whole "
        "slides); whole_plane or tiled to choose one. Neither switches by itself after a "
        "refusal",
    )
    tissue.add_argument(
        "--memory-limit",
        type=parse_size,
        default=DEFAULT_MEMORY_LIMIT,
        metavar="SIZE",
        help="working-memory budget of each mask, e.g. 4GiB (default: 1GiB); auto computes an "
        "image at once only when it fits, and a route over it is refused",
    )
    tissue.add_argument(
        "--workers",
        type=parse_threads,
        default=1,
        metavar="N",
        help="threads computing the tiles of the tiled route (default 1). Each needs about "
        "700 MiB more; fewer are used, and the command says so, when --memory-limit does not "
        "hold them all. Does not change the masks",
    )
    tissue.add_argument(
        "--inspection",
        default=THUMBNAILS,
        choices=INSPECTION_MODES,
        help="the pictures written for each mask, in <mask ID>/inspection: thumbnails "
        "(default), nine small pictures an image (usually 3 to 6 MB): each colour channel as "
        "read, the mask over it, the two stain maps and what the mask leaves out; none for the "
        "mask only; full writes the same nine pictures (the mask is the full-resolution region; "
        "no full-resolution stain map is written). A mask already "
        "written keeps its pictures. Does not change the masks",
    )
    return tissue


_OWN_WORDS = {
    NO_RGB: (
        "No images in this preprocessing run are declared RGB; tissue-mask requires RGB "
        "H&E images. Nothing was written."
    ),
    MASKS_FOLDER_RECORDED: (
        "--masks creates a masks folder for a run without one; this run records "
        "{masks}, where the tissue masks go. Nothing was written."
    ),
}
"""The command's words for the refusals that name an option."""


def tissue_mask_command(args: argparse.Namespace) -> int:
    """Write the tissue mask of each image (:func:`.generate_tissue_masks`); print the outcome.

    The masks folder line and the rule's note come before the first image, and each image's
    line as soon as its mask is written (before the next image is read), as before the Python
    API shared this loop.
    """
    shown: list[int] = []  # the image lines printed; [] until the opening lines are

    def show(so_far: TissueMasks) -> None:
        if not shown:
            _opening(args, so_far)
            shown.append(0)
        for index in range(shown[0], len(so_far.written)):
            print(_image_line(so_far.images[index], so_far.written[index]), flush=True)
        shown[0] = len(so_far.written)

    try:
        made = generate_tissue_masks(
            args.output,
            mask_id=args.to,
            rule=args.rule,
            images=tuple(args.image) or None,
            masks_folder=args.masks,
            route=RouteChoice(args.route, args.memory_limit, args.workers, args.inspection),
            before_each=show,
        )
    except TissueMasksRefused as exc:
        text = _OWN_WORDS.get(exc.code, str(exc))
        print(text.format(masks=_recorded_masks(args.output)) if "{masks}" in text else text)
        return 1
    except ValueError as exc:  # the run cannot be opened (RunInputsError, ManifestFormatError)
        print(f"The run cannot be used: {exc}")
        return 1
    show(made)  # the last image's line (the opening lines, if no image was reached)
    if made.failed is not None:
        print(made.failed[1])
        if made.created_masks_folder is not None:
            print(f"The registered masks folder {made.masks_folder} remains in place.")
        if 0 < len(made.written) < len(made.images):
            print(
                f"The masks of {plural(len(made.written), 'earlier image')} remain available. "
                "Complete the required masks before declaring this mask type."
            )
        return 1
    print()
    ids = sorted({r.mask_id for r in made.written})
    commands = _commands(args.output, ids, made.masks_folder)
    print(
        tissue_next_steps(ids, made.masks_folder, commands)
        + by_hand_text(args.output, str(made.masks_folder), *ids)
    )
    return 0


def _opening(args: argparse.Namespace, made: TissueMasks) -> None:
    """Print the masks folder created (if any) and the rule's note, before any image line."""
    if made.created_masks_folder is not None:
        print(
            f"Masks folder created and registered: {made.masks_folder}. The preprocessing run "
            "now records this folder."
        )
    print(provisional_note(args.rule))


def _image_line(image: str, result: object) -> str:
    """Return one image's line: where its mask is and the share of the image it keeps."""
    state = "saved" if result.published else "already saved"
    kept = 100 * result.fractions["kept"]
    line = f"{image}: mask {state} to {result.path}; retained area: {kept:.1f} % of the image"
    if kept == 0:
        line += " (empty region: no tissue pixels retained; inspect this image)"
    route = result.execution.get("route")
    if route is not None:
        route = route.replace("_", "-")
        line += (
            f"; computed on the {route} route"
            if result.published
            else f"; reused; checked on the {route} route"
        )
    if "workers" in result.execution:
        line += f" {fitted_words(result.execution)}"
    line += _pictures(result)
    line = line if result.reusable else f"{line}; {NOT_REUSED}"
    return "\n".join([line, *(f"  Warning: {text}" for text in result.warnings)])


def _pictures(result: object) -> str:
    """Return what an image's line says of the inspection pictures of its mask."""
    if result.inspection is not None:
        return f"; pictures in {result.inspection}"
    return "" if result.inspection_note is None else f". {result.inspection_note}"


def _recorded_masks(output: str) -> object:
    """Return the masks folder the run in ``output`` records (for a refusal's words)."""
    return RunInputs.open(output).masks_root


def _commands(output: str, ids: list[str], masks_root: object) -> list[str]:
    """Return the commands that declare the masks binary and check them (run, then masks)."""
    types = " ".join(f"--type {quote_word(i)}=binary" for i in ids)
    target = f"--output {quote_word(output)}"
    return [
        f"morphobricks-preprocessing declare-masks {target} {types} "
        f"--masks {quote_word(str(masks_root))}",
        f"morphobricks-preprocessing run {target}",
        f"morphobricks-preprocessing masks {target}",
    ]
