"""The command line's ``declare-masks``: declare masks added after preprocessing (#587).

``declare-masks --output FOLDER --type TYPE=REPRESENTATION[:ID] ...`` declares each mask type in
the output folder's published ``morphobricks.toml`` (:func:`.mask_declare.declare_masks`), so
that ``run --masks`` accepts the masks folder: ``instances`` (each object has its own number),
``binary`` (foreground / background) or ``parent_labels`` (each non-zero value one group). There
is no default: the command never guesses what a mask is. The ID is the mask type's folder name
unless ``:ID`` is given (needed when the folder name is not a valid mask ID). ``--masks`` also
checks each mask type against the masks folder. The command prints what it declared and the two
commands that follow (``run``, then ``masks``): with ``--masks`` they name that folder; without
it they name none, because OME-Zarr label images and ``<image>_<type>.tif`` masks beside the
images are found without a masks folder, and say when to add one. The experiment folder is
named only when no run of the output folder records it. ``--ignore TYPE`` (repeatable; owner,
4 December 2026) lists a mask type or OME-Zarr label image the runs do not use in
``ignored_masks.toml`` (:mod:`.ignored_masks`): ``check`` and ``run`` skip it instead of
refusing it as undeclared. Exit status 1 for a refusal, with nothing written, else 0 (also when
every mask type was declared as asked already).
"""

from __future__ import annotations

import argparse
import shlex
from pathlib import Path

from .description_rules import REPRESENTATIONS
from .ignored_masks import IGNORED_FILENAME
from .mask_declare import (
    MaskDeclaration,
    MaskDeclarationRefused,
    check_ignore,
    declare_masks,
    declared_types,
    ignore_masks,
)
from .run.lock import OutputLockedError
from .run.reuse import recorded_experiment_root

NO_MASKS_FOLDER = (
    "Add --masks FOLDER to both only when the masks are in a masks folder of their own: "
    "OME-Zarr label images, and masks named <image>_<type>.tif beside their images, are found "
    "without it."
)


def add_declare_masks_parser(commands: argparse._SubParsersAction) -> argparse.ArgumentParser:
    """Add the ``declare-masks`` command and its options; return its parser.

    Parameters
    ----------
    commands
        The command line's subcommands.

    Returns
    -------
    argparse.ArgumentParser
        The ``declare-masks`` command's parser.
    """
    declare = commands.add_parser(
        "declare-masks",
        help="declare mask types (added after preprocessing) in the published description, "
        "so run --masks accepts them",
    )
    declare.add_argument(
        "--output", metavar="FOLDER", required=True, help="the output folder of the run"
    )
    declare.add_argument(
        "--type",
        dest="types",
        action="append",
        default=[],
        metavar="TYPE=REPRESENTATION[:ID]",
        help=f"a mask type (its folder name) and what it is: {', '.join(REPRESENTATIONS)}; "
        "optionally its ID (default: the folder name). Repeatable",
    )
    declare.add_argument(
        "--ignore",
        action="append",
        default=[],
        metavar="TYPE",
        help="a mask type or OME-Zarr label image the runs do not use (repeatable): left out "
        "of check and run instead of refused as undeclared; listed in ignored_masks.toml "
        "beside morphobricks.toml and recorded by the run. Declaring a type with --type "
        "takes it off the list",
    )
    declare.add_argument(
        "--masks",
        metavar="FOLDER",
        help="the masks folder: each mask type is also checked against it",
    )
    return declare


def parse_type(text: str) -> MaskDeclaration:
    """Return the declaration of one ``--type TYPE=REPRESENTATION[:ID]``.

    Raises
    ------
    ValueError
        When ``text`` has no ``=``, or an empty type, representation or ID.
    """
    source_type, sep, rest = text.partition("=")
    representation, colon, mask_id = rest.partition(":")
    if not sep or not source_type or not representation or (colon and not mask_id):
        raise ValueError(
            f"--type {text!r}: write TYPE=REPRESENTATION or TYPE=REPRESENTATION:ID, for example "
            "--type Cells=instances"
        )
    return MaskDeclaration(source_type, representation, mask_id if colon else None)


def declare_masks_command(args: argparse.Namespace) -> int:
    """Declare the mask types and the ignored ones; print what changed and the next commands."""
    if not args.types and not args.ignore:
        print("Give at least one --type TYPE=REPRESENTATION or --ignore TYPE. Nothing was written.")
        return 1
    try:
        declarations = [parse_type(text) for text in args.types]
        if args.ignore:  # refused before anything is declared: both apply or neither
            declaring = {item.source_type for item in declarations}
            check_ignore(
                args.output, args.ignore, declared={*declared_types(args.output), *declaring}
            )
        done = (
            declare_masks(args.output, declarations, masks_folder=args.masks)
            if declarations
            else None
        )
    except (ValueError, MaskDeclarationRefused, OutputLockedError, OSError) as exc:
        return _refused(exc, "Nothing was written.")
    try:
        ignored, changed = ignore_masks(
            args.output, args.ignore, declared=declared_types(args.output)
        )
    except (ValueError, OutputLockedError, OSError) as exc:
        kept = "the --ignore list was not changed"
        return _refused(exc, f"{'The masks above were declared; ' if done else ''}{kept}.")
    if done is not None and done.publication is None:
        print("Every mask type is declared as asked already; nothing was written.")
    elif done is not None:
        print(f"Declared in {done.publication.path}: {', '.join(done.added)}.")
    if changed:
        listed = ", ".join(ignored) if ignored else "none (the file was removed)"
        print(f"Mask types the runs skip ({IGNORED_FILENAME}): {listed}.")
    elif args.ignore:
        print(f"Already skipped ({IGNORED_FILENAME}): {', '.join(ignored)}; nothing was written.")
    for line in next_commands(args.output, args.masks):
        print(line)
    return 0


def _refused(exc: Exception, written: str) -> int:
    """Print a refusal with its codes and what was (not) written; return exit status 1."""
    codes = f" ({', '.join(exc.codes)})" if getattr(exc, "codes", ()) else ""
    print(f"Not declared{codes}: {exc}")
    print(written[0].upper() + written[1:])
    return 1


def next_commands(output: str, masks: str | None) -> list[str]:
    """Return the lines naming the commands that follow a declaration.

    ``masks`` is the masks folder given, or None: the masks may then be OME-Zarr label images
    or masks beside the images, which ``run`` finds without ``--masks``, so no placeholder
    folder is named. The experiment folder is named (``EXPERIMENT``) unless a run of the
    output folder records it.
    """
    recorded, _ = recorded_experiment_root(Path(output).resolve())
    target = ("" if recorded is not None else "EXPERIMENT ") + f"--output {shlex.quote(output)}"
    if masks is not None:
        option = f" --masks {shlex.quote(masks)}"
        lines = ["Next, run preprocessing with the masks folder, then describe the masks:"]
    else:
        option = ""
        lines = ["Next, run preprocessing again, then describe the masks:"]
    lines += [
        f"  morphobricks-preprocessing run {target}{option}",
        f"  morphobricks-preprocessing masks {target}{option}",
    ]
    return lines if masks is not None else [*lines, NO_MASKS_FOLDER]
