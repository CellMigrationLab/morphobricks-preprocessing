"""The command line's ``declare-masks``: declare masks added after preprocessing (#587).

``declare-masks --output FOLDER --type TYPE=REPRESENTATION[:ID] ...`` declares each mask type in
the output folder's published ``morphobricks.toml`` (:func:`.mask_declare.declare_masks`), so
that ``run --masks`` accepts the masks folder: ``instances`` (each object has its own number),
``binary`` (foreground / background) or ``parent_labels`` (each non-zero value one group). There
is no default: the command never guesses what a mask is. The ID is the mask type's folder name
unless ``:ID`` is given (needed when the folder name is not a valid mask ID). ``--masks`` also
checks each mask type against the masks folder. The command prints what it declared and the two
commands that follow (``run``, then ``masks``): with ``--masks`` they name that folder; without
it they name none, because OME-Zarr label images are found without a masks folder (other masks are
always in a separate masks folder), and say when to add one. The experiment folder is
named only when no run of the output folder records it. ``--ignore TYPE`` (repeatable; owner,
4 December 2026) lists a mask type or OME-Zarr label image the runs do not use in
``ignored_masks.toml`` (:mod:`.ignored_masks`): ``check`` and ``run`` skip it instead of
refusing it as undeclared. ``--change-type`` changes the representation of a type declared
before, on purpose; without it that is refused, and the command to paste is printed. Exit status 1
for a refusal, with nothing written, else 0 (also when every mask type was declared as asked
already).
"""

from __future__ import annotations

import argparse
from collections.abc import Sequence
from pathlib import Path

from .dataset_masks import (
    MasksNotRegistered,
    missing_type_text,
    not_binary,
    not_whole_numbers,
    register_masks,
)
from .description_rules import REPRESENTATIONS
from .ignored_masks import IGNORED_FILENAME
from .mask_declare import DeclaredMasks, MaskDeclaration
from .printed_commands import by_hand_lines, option_text, quote_word
from .run.reuse import experiment_beside, older_run_issues, recorded_experiment_root

NO_MASKS_FOLDER = (
    "OME-Zarr label images are discovered automatically. External TIFF masks must be stored "
    "in a separate masks folder: add --masks FOLDER to both commands, unless an earlier "
    "preprocessing run already recorded it."
)

CHANGED = (
    "Results made with the old mask type are not used any more: run both commands below again "
    "before you use the masks in an analysis."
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
        help="declare mask types (existing masks, or masks added later) in the published "
        "description, so preprocessing accepts them",
        description="""\
Declare each mask type before running preprocessing with those masks: right
after publishing the experiment description, or later for masks added to an
existing preprocessing run. Then run preprocessing, and check the mask pixels
with the masks command.

Mask representations:
  instances      one positive label per object (for example a Cellpose mask)
  binary         foreground and background (a region)
  parent_labels  one label per group of objects""",
        epilog="""\
Examples:
  morphobricks-preprocessing declare-masks \\
      --output my_experiment_MorphoBricks_Preprocessing \\
      --masks my_masks --type Cells=instances
  morphobricks-preprocessing declare-masks \\
      --output my_experiment_MorphoBricks_Preprocessing \\
      --masks my_masks --type cp_masks=instances:Cells

The second declares masks named like image_01_cp_masks.tif (the mask type as a
file-name ending) with the mask ID Cells. Do not declare and ignore the same
mask type.""",
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    declare.add_argument(
        "--output",
        metavar="FOLDER",
        required=True,
        help="the preprocessing output folder containing morphobricks.toml",
    )
    declare.add_argument(
        "--type",
        dest="types",
        action="append",
        default=[],
        metavar="TYPE=REPRESENTATION[:ID]",
        help="mask type and representation: instances (one positive label per object), "
        "binary (foreground and background) or parent_labels (one label per group of "
        "objects); optionally a different mask ID after a colon. Example: Cells=instances "
        f"(representations: {', '.join(REPRESENTATIONS)}; repeatable)",
    )
    declare.add_argument(
        "--ignore",
        action="append",
        default=[],
        metavar="TYPE",
        help="skip a mask type you do not want to analyse: give its exact folder name, "
        "file-name ending or OME-Zarr label name (repeatable). A declared type cannot be "
        "ignored; declaring an ignored type with --type uses it again",
    )
    declare.add_argument(
        "--masks",
        metavar="FOLDER",
        help="external masks folder, used to check the mask-type names; the mask pixels are "
        "checked later by the masks command",
    )
    return _with_change_type(declare)


def _with_change_type(declare: argparse.ArgumentParser) -> argparse.ArgumentParser:
    """Add ``--change-type``, which corrects a declared representation; return the parser."""
    declare.add_argument(
        "--change-type",
        action="store_true",
        help="correct the representation of a mask type that is already declared: give the "
        "right one with --type. Results made with the old one are not used any more; run "
        "preprocessing and the masks command again",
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
    """Declare the mask types and the ignored ones (:func:`.register_masks`); print the outcome."""
    if not args.types and not args.ignore:
        print("Give at least one --type TYPE=REPRESENTATION or --ignore TYPE. Nothing was written.")
        return 1
    try:
        declarations = [parse_type(text) for text in args.types]
    except ValueError as exc:
        return _refused(exc, "Nothing was written.")
    try:
        done = register_masks(
            args.output,
            declarations,
            masks_folder=args.masks,
            ignore=args.ignore,
            change_type=args.change_type,
        )
    except MasksNotRegistered as exc:
        if exc.stage == "declare":
            return _not_declared(args, exc.cause)
        if exc.declared is not None and exc.declared.publication is not None:
            saved = (
                f"Mask declarations saved to {exc.declared.publication.path}: "
                f"{', '.join(exc.declared.written)}. The ignore list was not updated. The saved "
                "declarations remain in place."
            )
        else:
            saved = "No mask declaration changed. The ignore list was not updated."
        return _refused(exc.cause, saved, ignore=True)
    declared = done.declared
    if declared is not None and declared.publication is None:
        print("Every mask type is declared as asked already; nothing was written.")
    elif declared is not None:
        _print_declared(declared)
    if done.ignore_changed:
        listed = ", ".join(done.ignored) if done.ignored else "none (the file was removed)"
        print(f"Mask types the runs skip ({IGNORED_FILENAME}): {listed}.")
    elif args.ignore:
        print(
            f"Already skipped ({IGNORED_FILENAME}): {', '.join(done.ignored)}; nothing was written."
        )
    for line in (
        *_warnings(args.output, args.masks, declarations),
        *next_commands(args.output, args.masks),
    ):
        print(line)
    return 0


def _not_declared(args: argparse.Namespace, cause: Exception) -> int:
    """Print the refusal, and the ``--change-type`` command where it helps; return exit status 1."""
    _refused(cause, "Nothing was written.")
    if getattr(cause, "changeable", False):
        print("To change it, use this command:")
        print("\n".join(change_type_lines(args.output, args.masks, args.types, args.ignore)))
    return 1


def _print_declared(declared: DeclaredMasks) -> None:
    """Print the mask IDs a publication added, and those whose representation it changed."""
    if declared.added:
        print(f"Declared in {declared.publication.path}: {', '.join(declared.added)}.")
    for key, old, new in declared.changed:
        print(f"Changed in {declared.publication.path}: {key} was {old} and is now {new}.")
    if declared.changed:
        print(CHANGED)


def _warnings(output: str, masks: str | None, declarations: list[MaskDeclaration]) -> list[str]:
    """Return a line for an old run nothing is taken from, and for each type ``run`` refuses (#863).

    A type is refused when its first mask does not hold whole numbers, and by the mask check when a
    mask declared ``binary`` holds several values.
    """
    old = [f"Warning: {issue.message} {issue.action}" for issue in older_run_issues(Path(output))]
    if masks is None:
        return old
    whole = [
        f"Warning: {name} is stored as {dtype}, not as whole numbers, and preprocessing refuses "
        "such masks. Save the masks of this type again as integers first."
        for name, dtype in not_whole_numbers(masks, [d.source_type for d in declarations])
    ]
    several = []
    binary = {d.source_type: d for d in declarations if d.representation == "binary"}
    for kind, name, values in not_binary(masks, binary):
        given = f":{binary[kind].mask_id}" if binary[kind].mask_id is not None else ""
        several += [
            f"Warning: {name} holds the values {values}, but a binary mask holds 0 and one other "
            "value, so the mask check will refuse it. If each object has its own number, correct "
            "the mask type before you run preprocessing:",
            *change_type_lines(output, masks, [f"{kind}=instances{given}"]),
        ]
    absent = [
        f"Warning: {text} Check the name of the mask type (a label image inside OME-Zarr images "
        "needs no folder)."
        for text in (missing_type_text(masks, d.source_type) for d in declarations)
        if text is not None
    ]
    return [*old, *absent, *whole, *several]


def change_type_lines(
    output: str, masks: str | None, types: Sequence[str], ignore: Sequence[str] = ()
) -> list[str]:
    """Return the command that declares ``types`` (``TYPE=REPRESENTATION``) on purpose."""
    words = ["morphobricks-preprocessing declare-masks", option_text("--output", output)]
    words += [option_text("--masks", masks)] if masks is not None else []
    words += [option_text("--type", text) for text in types]
    words += [option_text("--ignore", name) for name in ignore]
    return [f"  {' '.join(words)} --change-type", *by_hand_lines(output, masks or "", *types)]


def _refused(exc: Exception, written: str, *, ignore: bool = False) -> int:
    """Print a refusal with its codes and what was (not) written; return exit status 1."""
    codes = f" ({', '.join(exc.codes)})" if getattr(exc, "codes", ()) else ""
    print(f"{'Mask settings not updated' if ignore else 'Not declared'}{codes}: {exc}")
    print(written[0].upper() + written[1:])
    return 1


def next_commands(output: str, masks: str | None) -> list[str]:
    """Return the lines naming the commands that follow a declaration.

    ``masks`` is the masks folder given, or None: the masks may then be OME-Zarr label images
    or a masks folder the run already records, which ``run`` finds without ``--masks``, so no
    placeholder folder is named. The experiment folder is left out when a run of the output folder
    records it, and named when it is the one beside its default output folder; else the command
    says ``EXPERIMENT``, and the text to replace it.
    """
    recorded, _ = recorded_experiment_root(Path(output).resolve())
    beside = None if recorded is not None else experiment_beside(Path(output))
    named = "EXPERIMENT " if beside is None else f"{quote_word(str(beside))} "
    target = ("" if recorded is not None else named) + f"--output {quote_word(output)}"
    if masks is not None:
        option = f" --masks {quote_word(masks)}"
        lines = ["Next, run preprocessing with the masks folder, then check the masks:"]
    else:
        option = ""
        lines = ["Next, run preprocessing again, then check the masks:"]
    if recorded is None and beside is None:
        lines.append(
            "These commands do not work as they are: first replace EXPERIMENT with the folder "
            "containing your original images."
        )
    lines += [
        f"  morphobricks-preprocessing run {target}{option}",
        f"  morphobricks-preprocessing masks {target}{option}",
    ]
    lines += by_hand_lines(
        str(beside or ""), output, masks or ""
    )  # review bw B3: never in a command
    return lines if masks is not None else [*lines, NO_MASKS_FOLDER]
