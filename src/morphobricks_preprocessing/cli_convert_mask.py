"""The command line's ``convert-mask``: the explicit mask conversion helpers (Spec ADR 0005 BM12).

``convert-mask --output FOLDER --mask ID --to-instances NEW_ID`` writes, for every image of the
run in ``--output`` with a file of the ``binary`` mask ``ID``, its 8-connected objects as a new
``instances`` mask (``RunInputs.binary_to_instances``); ``--to-classes PREFIX`` writes one
``binary`` mask ``PREFIX_class<value>`` per class value of a 2-D class image declared
``parent_labels`` or ``instances`` (``RunInputs.classes_to_binary``); ``--to-cores NEW_ID``
numbers the separate pieces of a tissue mask (``RunInputs.tissue_to_cores``). ``--image``
(repeatable) converts only the images named. The outputs go to the run's masks folder, each
with its line of ``mask_lineage.jsonl``; the source is never changed and nothing is
overwritten. A same call again is a no-op. The command prints what it wrote and the next steps:
declare each output in the description, then run preprocessing and the masks step again. It
stops at the first refusal (exit status 1), naming it; the images converted before it stay
converted.
"""

from __future__ import annotations

import argparse

from .cli_run_options import parse_size
from .dataset_mask_convert import MaskConversion, MasksNotConverted, convert_masks, refusal_naming
from .mask_conversion import MaskConversionResult, conversion_next_steps
from .validation import plural


def add_convert_mask_parser(commands: argparse._SubParsersAction) -> argparse.ArgumentParser:
    """Add the ``convert-mask`` command and its options; return its parser.

    Parameters
    ----------
    commands
        The command line's subcommands.

    Returns
    -------
    argparse.ArgumentParser
        The ``convert-mask`` command's parser.
    """
    convert = commands.add_parser(
        "convert-mask",
        help="write new mask files from a checked mask: a binary mask's objects, or one binary "
        "mask per class of a class image (the source is only read)",
    )
    convert.add_argument(
        "--output", metavar="FOLDER", required=True, help="the output folder of the run"
    )
    convert.add_argument(
        "--mask", metavar="ID", required=True, help="the mask ID of the source, as declared"
    )
    target = convert.add_mutually_exclusive_group(required=True)
    target.add_argument(
        "--to-instances",
        metavar="NEW_ID",
        help="write the 8-connected objects of a binary mask as the instances mask NEW_ID",
    )
    target.add_argument(
        "--to-classes",
        metavar="PREFIX",
        help="write one binary mask PREFIX_class<value> per class value of a class image",
    )
    target.add_argument(
        "--to-cores",
        metavar="NEW_ID",
        help="number the separate pieces of a tissue mask as the instances mask NEW_ID ("
        "needs a pixel size; please check the number of cores)",
    )
    convert.add_argument(
        "--smallest-core-mm2",
        type=float,
        metavar="AREA",
        help="with --to-cores: the smallest area of a core in mm²; smaller pieces get no number "
        "(default: 0.05)",
    )
    convert.add_argument(
        "--image",
        action="append",
        default=[],
        metavar="PATH",
        help="convert only this image, relative to the experiment folder (repeatable; default: "
        "every image with a file of the mask)",
    )
    convert.add_argument(
        "--memory-limit",
        type=parse_size,
        metavar="SIZE",
        help="the most memory a conversion may use, e.g. 4GiB. A mask is converted whole; one that "
        "needs more is refused before it is read (default: only a mask that keeps its depth slices "
        "or time points together is limited, to 1GiB). With --to-cores the mask is read in parts "
        "within this limit (default: 1GiB)",
    )
    return convert


def _cores_option(args: argparse.Namespace) -> str | tuple[str, float] | None:
    """Return ``--to-cores``, with ``--smallest-core-mm2`` where it is given."""
    if args.smallest_core_mm2 is None:
        return args.to_cores
    return args.to_cores, args.smallest_core_mm2


def convert_mask_command(args: argparse.Namespace) -> int:
    """Convert the mask of each image (:func:`.convert_masks`); print each line as it is done."""
    if args.smallest_core_mm2 is not None and args.to_cores is None:
        print("--smallest-core-mm2 needs --to-cores. Nothing was written.")
        return 1
    shown = [0]  # the image lines printed

    def show(so_far: MaskConversion) -> None:
        for result in so_far.written[shown[0] :]:
            print(_result_line(result), flush=True)
        shown[0] = len(so_far.written)

    try:
        made = convert_masks(
            args.output,
            args.mask,
            to_instances=args.to_instances,
            to_classes=args.to_classes,
            to_cores=_cores_option(args),
            images=tuple(args.image) or None,
            before_each=show,
            memory_limit=args.memory_limit,
        )
    except MasksNotConverted as exc:
        print(f"{exc} {exc.action}")
        return 1
    except ValueError as exc:  # the run cannot be opened (RunInputsError, ManifestFormatError)
        print(f"The run cannot be used: {exc}")
        return 1
    show(made)
    if made.failed is not None:
        image, why = made.failed
        print(f"{image}: not converted. {refusal_naming(why, '--memory-limit')}")
        if made.written:
            print(f"{plural(len(made.written), 'image')} before it stay converted.")
        return 1
    print()
    print(conversion_next_steps(list(made.written), made.masks_folder))
    return 0


def _result_line(result: MaskConversionResult) -> str:
    """Return one image's outputs, or that it holds no class."""
    if not result.outputs:
        return f"{result.image}: {result.note}, nothing written"
    parts = [
        f"{output.path} ({'written' if output.published else 'already written'})"
        for output in result.outputs
    ]
    return f"{result.image}: " + ", ".join(parts) + (f": {result.note}" if result.note else "")
