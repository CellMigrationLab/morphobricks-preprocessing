"""The command line's ``convert``: named-axis copies of an experiment (design v0.4 §5).

``convert EXPERIMENT --to FOLDER --axes ROLES`` writes the copy tree with
:func:`.conversion.convert_experiment`: every image with an axis error or unnamed axes as
a named-axis OME-TIFF with the roles given in ``--axes`` (never taken from the headers),
every other image copied as it is, and the conversion record last. It prints what it
wrote and the next commands: ``check`` and ``run`` on the copy tree, with the output
folder of the runs on the originals (``--output``, by default the experiment's default
one). The command is offered for any experiment.

``--store ome-zarr`` writes every image that is read as an OME-Zarr copy instead (OME-NGFF 0.5,
``<position>.ome.zarr``, :mod:`.ome_zarr_copy`), exactly as
``convert_experiment(..., store="ome-zarr")`` and the notebook's *Work on an image
bank*; RGB colour TIFFs included (their three samples are the copy's channel axis; OME-NGFF
states no colour interpretation, so the published description's ``rgb`` is what ``check`` and
``run`` follow). Writing and reading the copies need the ``zarr`` extra.

``--project max|mean|sum`` (issue #176) writes every image as a recorded 2-D projection of
its Z-stack instead (no default method; ``--z-range START:STOP`` for the whole experiment).
The projected copies are a different source, so the next commands name a new output folder,
by default ``<--to folder>_MorphoBricks_Preprocessing``, a new lineage of descriptions;
``--output`` and ``--masks`` still say where the runs on the originals recorded their masks,
which are scanned (headers only) for 3-D masks (a warning: they are not carried to the copies)
and for masks that could not be looked at (these stop the projection).
"""

from __future__ import annotations

import argparse
import sys
from dataclasses import dataclass
from pathlib import Path

from .cli_next_steps import NO_AXES, SINGLE_PLANES, SPLIT
from .cli_run import mapping_option, parse_size, print_progress
from .conversion import ConversionResult, convert_experiment
from .conversion_record import RECORD_FILENAME
from .dataset_scan import CONDITION_FIRST, recorded_order
from .discovery import default_output_folder
from .ome_zarr_copy import OME_TIFF, OME_ZARR, STORES, space_text
from .planes import DEFAULT_MEMORY_LIMIT
from .printed_commands import axes_option, by_hand_lines, option_text, quote_word
from .projection import METHODS, Projection
from .report import format_issues
from .run import preflight
from .run.output_guard import recorded_masks_of
from .validation import plural


def add_convert_parser(commands: argparse._SubParsersAction) -> argparse.ArgumentParser:
    """Add the ``convert`` command and its options; return its parser.

    Parameters
    ----------
    commands
        The command line's subcommands.

    Returns
    -------
    argparse.ArgumentParser
        The ``convert`` command's parser.
    """
    convert = commands.add_parser(
        "convert",
        help="write image copies with corrected axis metadata, convert images to OME-Zarr, or "
        "project Z-stacks to 2-D; the original images are unchanged",
        description="""\
Write image copies in a new folder: with corrected axis metadata (OME-TIFF), as
OME-Zarr (--store ome-zarr), or as 2-D projections of Z-stacks (--project).
The original images are only read. The copies are an experiment of their own:
describe and publish it before you check and run preprocessing on it.""",
        epilog="""\
Examples (the axis orders are examples: give the stored order of your images;
an RGB TIFF stores its colours last, YXC):
  morphobricks-preprocessing convert my_experiment --to my_experiment_named --axes CYX
  morphobricks-preprocessing convert my_slides --to my_slides_zarr --axes CYX \\
      --store ome-zarr
  morphobricks-preprocessing convert my_experiment --to my_experiment_max \\
      --axes ZCYX --project max

convert does not check the axis order against the image: look at a copy.""",
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    convert.add_argument(
        "experiment",
        help="folder containing your original experiment images, organised by condition and repeat",
    )
    convert.add_argument(
        "--to",
        metavar="FOLDER",
        required=True,
        help="the folder for the copies: new or empty, outside the experiment (or the folder "
        "of an earlier conversion of this experiment, whose unchanged copies are kept)",
    )
    convert.add_argument(
        "--axes",
        metavar="ROLES",
        required=True,
        help="roles of the stored dimensions, in their stored order: Y and X are image height "
        "and width, C is channel, Z is depth, T is time, - an unused length-1 dimension; for "
        "example CYX (an RGB TIFF: YXC). The copies are written with these roles",
    )
    convert.add_argument(
        "--exclude",
        action="append",
        default=[],
        metavar="PATH",
        help="copy this image unchanged instead of converting it, relative to the experiment "
        "folder (repeatable). The next commands printed keep it excluded; give the same "
        "exclusion whenever you describe, check or run the copies",
    )
    convert.add_argument(
        "--missing-as-singleton",
        action="store_true",
        help="confirm that an image without a particular dimension has size 1 along it; "
        "it is not the choice to keep Z-stacks (run --keep-z-stacks)",
    )
    _add_folder_options(convert)
    _add_projection_options(convert)
    _add_store_options(convert)
    return convert


def _add_store_options(convert: argparse.ArgumentParser) -> None:
    """Add the memory, lock, store and log options of ``convert``."""
    convert.add_argument(
        "--memory-limit",
        type=parse_size,
        default=DEFAULT_MEMORY_LIMIT,
        metavar="SIZE",
        help="working-memory limit per plane, e.g. 2GiB (default: 1GiB)",
    )
    convert.add_argument(
        "--remove-stale-lock",
        action="store_true",
        help="remove the lock of an earlier conversion into --to that was stopped; give it "
        "only when you are sure no other conversion writes there",
    )
    convert.add_argument(
        "--store",
        choices=STORES,
        default=OME_TIFF,
        help="ome-tiff (default): correct the axis metadata where needed and copy the other "
        "images unchanged; ome-zarr: convert every selected image to OME-Zarr (OME-NGFF 0.5), "
        "RGB images included, compressed without loss. This folder is an image bank: the run puts "
        "your masks in it too. This needs the zarr extra with zarr 3",
    )
    convert.add_argument("--log", metavar="FILE", help="write technical details to this file")


def _add_folder_options(convert: argparse.ArgumentParser) -> None:
    """Add ``--output`` and ``--masks``: the folders of the runs on the originals."""
    convert.add_argument(
        "--output",
        metavar="FOLDER",
        help="preprocessing output folder of the original experiment (default: "
        "EXPERIMENT_MorphoBricks_Preprocessing); --to says where the copies go. Projected "
        "copies get a new output folder of their own",
    )
    convert.add_argument(
        "--masks",
        metavar="FOLDER",
        help="masks folder of the original experiment, used to check that the copies are not "
        "written inside it and that projection can proceed; masks are not converted "
        "(default: the one recorded in --output)",
    )


def _add_projection_options(convert: argparse.ArgumentParser) -> None:
    """Add ``--project`` and ``--z-range`` (issue #176) to the ``convert`` parser."""
    convert.add_argument(
        "--project",
        nargs="?",
        const="",
        type=_method,
        metavar="METHOD",
        help="project the Z slices of each selected image with max, mean or sum (no "
        "default); Z must be among the roles in --axes. The output has no Z dimension and is "
        "OME-TIFF by default, OME-Zarr with --store ome-zarr. A maximum keeps the pixel type; "
        "a 16-bit sum uses 32-bit values, a mean 64-bit floats. Masks are not projected: "
        "masks with depth slices give a warning and are not carried to the copies",
    )
    convert.add_argument(
        "--z-range",
        type=_z_range,
        metavar="START:STOP",
        help="with --project: the Z slices to project; 2:10 uses slices 2 to 9, counting the "
        "first slice as 0 (4:5 is slice 4 alone). Every selected image must contain that "
        "range. Default: all slices",
    )
    convert.add_argument(
        "--mask-axes",
        action="append",
        default=[],
        metavar="TYPE=ROLES",
        help="with --project: the axes of a mask type whose files do not name them, one role "
        "(Y, X, Z or T) per axis as stored, for example Cells=ZYX (repeatable). It only tells "
        "whether these masks have depth slices; masks are never projected",
    )


def _method(text: str) -> str:
    """Return a projection method, or refuse with the message that names the choices."""
    if text not in METHODS:
        raise argparse.ArgumentTypeError(
            "--project needs a method: max, mean or sum. There is no default: choose the one "
            "that fits your analysis."
        )
    return text


def _z_range(text: str) -> tuple[int, int]:
    """Return ``(start, stop)`` from ``START:STOP``, or refuse with what is expected."""
    first, _, last = text.partition(":")
    try:
        bounds = (int(first), int(last))
        Projection("max", bounds)
    except ValueError:
        raise argparse.ArgumentTypeError(
            f"--z-range needs START:STOP as whole numbers with 0 <= START < STOP (zero-based, "
            f"STOP excluded, for example 2:10), not {text!r}"
        ) from None
    return bounds


def convert_command(args: argparse.Namespace) -> int:
    """Write the copy tree with the command's options, print what was done; return the status."""
    if args.z_range is not None and args.project is None:
        print("--z-range needs --project: it chooses the slices to project.", file=sys.stderr)
        return 2
    if args.mask_axes and args.project is None:
        print("--mask-axes needs --project: masks are looked at only then.", file=sys.stderr)
        return 2
    # Copies keep their folders whatever the order, so it is not asked about here.
    pre = preflight(args.experiment, args.to, exclude=args.exclude, folder_order=CONDITION_FIRST)
    output, given, masks = originals_scope(args)
    order = _kept_order(args, output)
    mapping = order is not False and mapping_option(args, pre, None)
    if mapping is None or mapping is False:
        return 1
    if args.store == OME_ZARR and args.project is None:
        print(space_text(pre.metadata.files, Path(args.to)))
    result = convert_experiment(
        args.experiment,
        mapping,
        args.to,
        exclude=args.exclude,
        missing_as_singleton=args.missing_as_singleton,
        memory_limit=args.memory_limit,
        progress=print_progress,
        masks_folder=masks,
        mask_axes=args.mask_axes or None,
        projection=None if args.project is None else Projection(args.project, args.z_range),
        store=args.store,
    )
    if result.issues:
        print(format_issues(result.issues) + "\n")
    if args.masks is None and masks is not None and _masks_unverified(result):
        print(
            f"The masks folder {masks} was not given with --masks: it is the one the runs in "
            f"{output} recorded. If it has moved, give its current place with --masks.\n"
        )
    if result.projection is not None or args.store == OME_ZARR:  # an experiment of its own
        output, given = default_output_folder(Path(args.to).resolve()), True
    after = _NextOptions(tuple(args.exclude), args.missing_as_singleton, order)
    print(conversion_text(result, output, given=given, store=args.store, after=after))
    return 0 if result.written else 1


def _masks_unverified(result: ConversionResult) -> bool:
    """Return whether the masks to project could not be looked at (issue #563)."""
    return any(issue.code == "projection_masks_unverified" for issue in result.issues)


def _kept_order(args: argparse.Namespace, output: Path) -> str | None | bool:
    """Return the order of the folders the originals were described in; False, said, if damaged."""
    try:
        return recorded_order(args.experiment, output)
    except ValueError as problem:
        print(f"{problem}. Put the file back as it was. Nothing was written.", file=sys.stderr)
        return False


def originals_scope(args: argparse.Namespace) -> tuple[Path, bool, str | Path | None]:
    """Return the originals' output folder, whether ``--output`` gave it, and the masks folder.

    The masks folder is ``--masks``, else the one the run in that output folder recorded. The
    command and its ``--log`` check both use this, so the log is never opened in a folder the
    conversion reads (#537).
    """
    given = args.output is not None
    output = (
        Path(args.output).resolve()
        if given
        else default_output_folder(Path(args.experiment).resolve())
    )
    return output, given, args.masks or recorded_masks_of(output)


@dataclass(frozen=True)
class _NextOptions:
    """The options of a conversion the next commands on the copies keep (review P0.2, P1.18)."""

    exclude: tuple[str, ...] = ()
    missing_as_singleton: bool = False
    folder_order: str | None = None

    def arguments(self) -> str:
        """Return the options as command-line text, each path quoted for the shell."""
        words = [f" {option_text('--exclude', path)}" for path in self.exclude]
        return "".join(words) + (" --missing-as-singleton" if self.missing_as_singleton else "")


def _next_commands(result: ConversionResult, output: Path, after: _NextOptions) -> list[str]:
    """Return the describe, check and run lines for the copies (paths quoted), or why none.

    The roles and ``--missing-as-singleton`` are what the run takes for the copies as they are
    (:attr:`.conversion.ConversionResult.run_axes`), so each command works as it is printed. For
    Z-stacks only the ``run`` that keeps them is given; ``describe`` prints both choices.
    """
    dest, answer = result.destination, result.run_axes
    if result.suggested_axes is None:
        return [NO_AXES, format_issues(() if answer is None else answer.refused), SPLIT]
    missing = after.missing_as_singleton or answer.single_planes
    keep = _NextOptions(after.exclude, missing).arguments()
    folder, out = quote_word(str(dest)), quote_word(str(output))
    axes = axes_option(result.suggested_axes)
    order = f" --folder-order {after.folder_order}" if after.folder_order else ""
    lines = [
        *([SINGLE_PLANES] if answer.single_planes and not after.missing_as_singleton else []),
        f"  morphobricks-preprocessing describe {folder} --output {out}{keep}{order}",
        "Publish the description with describe --publish and your confirmed channel and "
        "design options (or in the notebook). Once it is published, run:",
    ]
    if result.has_z_stacks:
        lines[-1] = (
            "Publish the description with describe --publish and your confirmed channel and design "
            "options (or in the notebook). The copies are Z-stacks: describe then prints the next "
            "commands, to keep the 3-D stacks or to make 2-D copies."
        )
        kept = f"{keep} --keep-z-stacks"
        lines += [
            "To keep the 3-D stacks, run then:",
            f"  morphobricks-preprocessing run {folder} --output {out} {axes}{kept}",
        ]
    else:
        lines += [
            f"  morphobricks-preprocessing check {folder} --output {out}{keep}",
            f"  morphobricks-preprocessing run {folder} --output {out} {axes}{keep}",
        ]
    return [*lines, *by_hand_lines(str(dest), str(output), *after.exclude)]


def conversion_text(
    result: ConversionResult,
    output: Path,
    *,
    given: bool = True,
    store: str = OME_TIFF,
    after: _NextOptions | None = None,
) -> str:
    """Say what a conversion wrote and what to run next, in plain ASCII-safe words.

    Parameters
    ----------
    result
        What :func:`.conversion.convert_experiment` returned.
    output
        The output folder named in the next commands: of the runs on the originals, or the
        image bank's own.
    given
        False when ``output`` is the default one, not given with ``--output``: the text then
        says to give the folder of the runs on the originals if it is another one.
    store
        ``"ome-tiff"`` or ``"ome-zarr"``: the format the copies were written in.
    after
        The exclusions and ``--missing-as-singleton`` of the conversion, kept in the next
        commands (default: none).

    Returns
    -------
    str
    """
    after = after or _NextOptions()
    dest = result.destination
    fmt = "OME-Zarr" if store == OME_ZARR else "OME-TIFF"
    if not result.written:
        return f"No copies were written in {dest}: read the messages above."
    if result.projection is not None:
        return projection_text(result, output, store=store, after=after)
    # Cross-brick test F8: the next commands name the output folder of the user's runs,
    # given with --output; a default one may hold no run (the user then gives theirs).
    where = "" if given else f" (by default {output}; if your runs used another one, give it)"
    following = (
        "Next, describe and run the image bank as your experiment. Its results go into an output "
        "folder of its own:"
        if store == OME_ZARR
        else f"Next, preprocess the copies with the output folder of your runs on the originals"
        f"{where}. If it already holds a published description that matches these copies, "
        "keep using it and skip describe. Otherwise describe the copied experiment first:"
    )
    lines = [
        f"{'Image bank' if store == OME_ZARR else 'Named-axis copies'} in {dest}:",
        f"  written as {fmt} with your roles: {plural(len(result.converted), 'image')}",
        f"  copied as they are: {plural(len(result.copied), 'image')}",
        f"  already there and unchanged: {plural(len(result.reused), 'image')}",
        f"Conversion details saved to {dest / RECORD_FILENAME}.",
        "",
        following,
    ]
    lines += _next_commands(result, output, after)
    return "\n".join(lines)


def projection_text(
    result: ConversionResult,
    output: Path,
    *,
    store: str = OME_TIFF,
    after: _NextOptions | None = None,
) -> str:
    """Say what a projection wrote and what to run next (a new output folder, a new source).

    Parameters
    ----------
    result
        What :func:`.conversion.convert_experiment` returned for a projection.
    output
        The output folder for the runs on the projected copies: the projected tree is a
        different source, so its description starts a new lineage.
    store
        ``"ome-tiff"`` or ``"ome-zarr"``: the format the copies were written in.
    after
        The exclusions and ``--missing-as-singleton`` of the conversion, kept in the next
        commands (default: none).

    Returns
    -------
    str
    """
    after = after or _NextOptions()
    dest, projection = result.destination, result.projection
    bounds = projection.z_range
    slices = "all slices" if bounds is None else f"slices {bounds[0]}:{bounds[1]}"
    return "\n".join(
        [
            f"Projected copies in {dest}:",
            f"  {projection.method} projections of {slices}, written as 2-D "
            f"{'OME-Zarr' if store == OME_ZARR else 'OME-TIFF'}: "
            f"{plural(len(result.projected), 'image')}",
            f"  copied as they are (excluded): {plural(len(result.copied), 'image')}",
            f"  already there and unchanged: {plural(len(result.reused), 'image')}",
            "  The Z size is not written to the copies; the record keeps it, the slices used "
            "and the SHA-256 of every source.",
            f"Conversion details saved to {dest / RECORD_FILENAME}.",
            "",
            f"Projected images were saved in {dest}. Describe them as a new experiment before "
            f"running preprocessing, with a new output folder ({output}). Review the channel "
            "names, experimental design and pixel sizes. Masks are not projected: make 2-D "
            "masks for the projected images.",
            *_next_commands(result, output, after),
        ]
    )
