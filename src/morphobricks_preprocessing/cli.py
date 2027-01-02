"""Command-line interface: ``check``, ``run``, ``masks``, ``calibrate``, ``describe``, conversions.

Every run needs a published experiment description (``morphobricks.toml``) in its output
folder: ``check``, ``run`` and ``masks`` refuse a folder without one (``A_DESCRIPTION_REQUIRED``,
Spec ADR 0002 AR10), naming the fix (the notebook's describe steps; ``describe`` shows what is
still open). ``check`` runs the preflight (folders and image headers, no pixels) and prints
what will be analysed, the problems found and the suggested axis roles; it writes the
report (``discovery_report.json`` and ``.txt``) to the output folder.
``describe`` (:mod:`.cli_describe`) prints the draft experiment description in plain language;
it writes nothing and confirms nothing. ``convert`` is described below.
``run`` (:mod:`.cli_run`) processes the experiment with the axis roles given in ``--axes``,
or those of the earlier run in the same output folder; roles are never taken from metadata
without being stated. It writes the ``experiment_design.csv`` derived from the description.
The image type (fluorescence or RGB) is given with ``--image-type``, or the
suggestion from the image headers is used and printed. After writing, ``run``
prints the intensity checks of the table (warnings only; plots are drawn on the
report page, ``report.html``).
``masks`` is the optional mask step: it pairs every image with its masks (``--masks``, and the
label images of OME-Zarr images), reads them, and writes ``mask_relationships.json`` with each
mask type and the relationships between them (contract §15).
``calibrate`` (:mod:`.cli_calibrate`) shows or states the pixel sizes in the output folder's
``calibration.csv`` (design v0.4 §3). ``convert`` (:mod:`.cli_convert`) saves the images whose
axes are wrong or not named as named-axis OME-TIFF copies in a new folder (design v0.4 §5).
``convert-mask`` (:mod:`.cli_convert_mask`) writes new mask files from a checked mask of a run:
a binary mask's objects, or one binary mask per class of a class image (Spec ADR 0005 BM12).
``tissue-mask`` (:mod:`.cli_tissue_mask`) writes the opt-in H&E tissue mask of each RGB image as
a new binary region mask (Spec ADR 0005 BM15; the ``he-mask`` extra).
``declare-masks`` (:mod:`.cli_declare_masks`) declares mask types added after preprocessing in
the published description, so that ``run --masks`` accepts them (#587).
``settings`` (:mod:`.cli_settings`) writes the effective settings (the defaults, or a settings
file merged onto them) to a file or the standard output (Spec ADR 0011); it reads no experiment.
``example`` (:mod:`.cli_example`) writes the small example experiment the package holds.
All exit with status 1 when they report an error (an error blocks processing) and 0
otherwise; argparse exits with 2 on options it cannot read.
"""

from __future__ import annotations

import argparse
import functools
import logging
import sys
from collections.abc import Callable, Sequence
from pathlib import Path
from typing import Literal

from .cli_calibrate import add_calibrate_parser, calibrate_command, calibration_summary
from .cli_convert import add_convert_parser, convert_command, originals_scope
from .cli_convert_mask import add_convert_mask_parser, convert_mask_command
from .cli_declare_masks import add_declare_masks_parser, declare_masks_command
from .cli_describe import add_describe_parser, describe_command
from .cli_example import add_example_parser, example_command
from .cli_masks import add_masks_arguments, masks_command
from .cli_next_steps import cost_text, role_needed, role_steps, slices_lines
from .cli_run import (
    REUSED_MISSING,
    add_axes,
    add_keep_z_stacks,
    add_missing_as_singleton,
    add_run_arguments,
    axes_problem_text,
    description_refusal,
    parse_size,
    run_command,
    use_recorded_experiment,
)
from .cli_settings import add_settings_parser, settings_command
from .cli_tissue_mask import add_tissue_mask_parser, tissue_mask_command
from .dataset_check import AxisAnswer, DatasetCheck, validate_dataset
from .discovery import OutputFolderNeeded, default_output_folder
from .log_target import run_log_refusal
from .mask_text import mask_summary
from .masks import mask_axes_option
from .printed_commands import (
    axes_option,
    by_hand_text,
    option_text,
    placeholder_refusal,
    quote_word,
    stop_sentence,
)
from .report import (
    axis_check_summary,
    balance_summary,
    format_issues,
    label_tree,
    preflight_summary,
    without_pixel_size,
)
from .run import (
    OutputLockedError,
    remove_stale_lock,
)
from .run.preflight import Preflight

__all__ = ["build_parser", "main", "parse_size"]

_CHECK_DESCRIPTION = """\
Check a described experiment without measuring image pixels: the folders, the
image headers and any masks folder you give. Write a report and suggest the
image axis roles.

Requires: a published experiment description (describe --publish).
Like run, check reuses the --exclude, --masks and --mask-axes choices the
earlier run in the output folder recorded, unless you give them, and says so.
Give --axes as you will give it to run, and check judges those roles.
check does not perform every validation of the description that run performs."""

_CHECK_EXAMPLE = """\
Example:
  morphobricks-preprocessing check my_experiment

If the check passes, run preprocessing next (run)."""

_RUN_DESCRIPTION = """\
Process a described experiment: validate the description and the axis roles,
then compute one intensity histogram per channel of every image plane
(plane_histograms.parquet). A rerun reads only new or changed images (after
an upgrade, every image once) and reuses the recorded exclusions and masks folder.

Requires: a published experiment description (describe --publish)."""

_RUN_EXAMPLE = """\
Example:
  morphobricks-preprocessing run my_experiment

Then, if your analysis uses masks, check them (masks). Give the output folder
(my_experiment_MorphoBricks_Preprocessing) to the next MorphoBricks tool."""

_MASKS_DESCRIPTION = """\
Check the mask pixels of a preprocessing run against their declared
representation, and report how the mask types relate. Run it after run when
your analysis uses masks; skip it otherwise.

Requires: a preprocessing run whose masks are declared (declare-masks)."""

_MASKS_EXAMPLE = """\
Example:
  morphobricks-preprocessing masks --output my_experiment_MorphoBricks_Preprocessing"""


def build_parser() -> argparse.ArgumentParser:
    """Build the argument parser."""
    parser = argparse.ArgumentParser(
        prog="morphobricks-preprocessing",
        description="Per-plane intensity histograms for an experiment folder of TIFF and "
        "OME-Zarr images.",
    )
    commands = parser.add_subparsers(dest="command", required=True)

    check = commands.add_parser(
        "check",
        help="check a described experiment without measuring image pixels; write a report "
        "and suggest the image axis roles",
        description=_CHECK_DESCRIPTION,
        epilog=_CHECK_EXAMPLE,
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    _common(check)
    add_axes(check, "Give the roles you will give 'run'; default: those the headers suggest")
    add_missing_as_singleton(check)
    add_keep_z_stacks(check)

    run = commands.add_parser(
        "run",
        help="process a described experiment: compute or update the histogram table",
        description=_RUN_DESCRIPTION,
        epilog=_RUN_EXAMPLE,
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    _common(run, recorded=True)
    add_run_arguments(run)

    masks = commands.add_parser(
        "masks",
        help="check the mask pixels of a preprocessing run and how the mask types relate",
        description=_MASKS_DESCRIPTION,
        epilog=_MASKS_EXAMPLE,
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    _common(masks, recorded=True)
    add_masks_arguments(masks)
    _remove_stale_lock_option(add_calibrate_parser(commands))
    add_describe_parser(commands)
    add_convert_parser(commands)
    add_convert_mask_parser(commands)
    add_tissue_mask_parser(commands)
    add_declare_masks_parser(commands)
    add_settings_parser(commands)
    add_example_parser(commands)
    return parser


_STANDALONE = {
    "describe": describe_command,
    "convert-mask": convert_mask_command,
    "tissue-mask": tissue_mask_command,
    "declare-masks": declare_masks_command,
    "settings": settings_command,
    "example": example_command,
}
"""The commands that open what they need themselves (no log, lock or recorded experiment)."""


def _refusing_a_root(run: Callable[[Sequence[str] | None], int]) -> Callable[..., int]:
    """Print what stops a command as one sentence, not as a traceback.

    :class:`.OutputFolderNeeded` (a drive or root, no ``--output``), what
    :func:`.printed_commands.stop_sentence` names and Ctrl+C. Any other error is raised as it
    is.

    A command line still holding the placeholder ``<type the path by hand>`` of a printed
    Windows command is refused first, before anything is read or written (review cb, blocker
    B1: an ``--exclude`` placeholder only warned, and the excluded image was analysed).
    """

    @functools.wraps(run)
    def refusing(argv: Sequence[str] | None = None) -> int:
        refused = placeholder_refusal(sys.argv[1:] if argv is None else argv)
        if refused is not None:
            print(refused)
            return 1
        try:
            return run(argv)
        except OutputFolderNeeded as exc:
            print(f"{exc} ({exc.code})")
            return 1
        except (RuntimeError, FileNotFoundError) as exc:
            if (sentence := stop_sentence(exc)) is None:
                raise
            print(sentence)
            return 1
        except KeyboardInterrupt:
            print("Stopped before finishing: run the same command again.")
            return 130

    return refusing


@_refusing_a_root
def main(argv: Sequence[str] | None = None) -> int:
    """Run the command line; return the exit status."""
    _safe_output()
    parser = build_parser()
    args = parser.parse_args(argv)
    standalone = _STANDALONE.get(args.command)
    if standalone is not None:
        return standalone(args)
    if args.command == "calibrate":
        if args.remove_stale_lock and not _remove_stale_lock(args):
            return 1
        return calibrate_command(args)
    if getattr(args, "no_exclude", False) and args.exclude:
        parser.error("--exclude and --no-exclude cannot be given together")
    try:
        args.mask_axes = mask_axes_option(args.mask_axes)
    except ValueError as exc:
        print(exc)
        return 1
    if args.command in ("check", "run", "masks") and (args.output or args.experiment):
        # Every run is described: refused before anything is read (the recorded experiment)
        # or written (the log, the stale lock's removal).
        refusal = description_refusal(args)
        if refusal is not None:
            print(format_issues([refusal]))
            return 1
    if args.command in ("run", "masks") and not use_recorded_experiment(args):
        return 1
    # The log is opened only now, once the arguments are checked, and never inside the
    # experiment, the masks or the copies, or over an output file (issue #99).
    handler = _attach_log(args) if getattr(args, "log", None) else None
    if handler is False:
        return 1
    try:
        if args.command == "convert":
            return convert_command(args) if _remove_stale_lock(args) else 1
        if args.remove_stale_lock and not _remove_stale_lock(args):
            return 1
        return {"check": _check, "run": run_command, "masks": masks_command}[args.command](args)
    finally:
        if handler is not None:
            logging.getLogger("morphobricks_preprocessing").removeHandler(handler)
            handler.close()


def _common(parser: argparse.ArgumentParser, *, recorded: bool = False) -> None:
    """Add the experiment and the options every command shares.

    With ``recorded``, the experiment may be left out: ``run`` and ``masks`` then use the
    one the run in ``--output`` recorded (design v0.4 §1).
    """
    if recorded:
        parser.add_argument(
            "experiment",
            nargs="?",
            help="the experiment folder (default: the one the run in --output recorded)",
        )
    else:
        parser.add_argument(
            "experiment",
            help="folder containing your original experiment images, organised by condition "
            "and repeat",
        )
    parser.add_argument(
        "--output",
        metavar="FOLDER",
        help="folder containing the published experiment description and preprocessing "
        "results (default: EXPERIMENT_MorphoBricks_Preprocessing beside the images folder)",
    )
    parser.add_argument(
        "--exclude",
        action="append",
        default=[],
        metavar="PATH",
        help="image to leave out, relative to the experiment folder (repeatable)",
    )
    parser.add_argument(
        "--masks",
        metavar="FOLDER",
        help="external masks folder, separate from the experiment folder: one subfolder per "
        "mask type, or the mask type as an ending of each file name (image_01_cp_masks.tif); "
        "OME-Zarr label images are also found automatically",
    )
    _mask_axes_option(parser)
    _remove_stale_lock_option(parser)


def _remove_stale_lock_option(parser: argparse.ArgumentParser) -> None:
    """Add ``--remove-stale-lock``, which every command holding the folder's lock takes."""
    parser.add_argument(
        "--remove-stale-lock",
        action="store_true",
        help="remove the lock of an earlier run that was stopped or whose computer restarted; "
        "give it only when you are sure no other run uses the output folder, or the image bank "
        "(its lock is removed too)",
    )


def _mask_axes_option(parser: argparse.ArgumentParser) -> None:
    """Add ``--mask-axes TYPE=ROLES``, stated once per mask type (design v0.4 §3)."""
    parser.add_argument(
        "--mask-axes",
        action="append",
        default=[],
        metavar="TYPE=ROLES",
        help="the axes of a mask type, one role (Y, X, Z or T) per axis as stored, stated "
        "once per type: Cells=TYX for plain stacks of time points whose files do not name "
        "their axes; a 2D mask needs none, and Cells=YX (one 2D mask shared by every plane "
        "of its image) is refused: a mask has its image's time points (repeatable)",
    )


def _remove_stale_lock(args: argparse.Namespace) -> bool:
    """Remove the output folder's lock the user said is stale; False when it is not."""
    if not args.remove_stale_lock:
        return True
    if getattr(args, "to", None):  # 'convert' locks the folder of the copies
        output = Path(args.to).resolve()
    elif args.output:
        output = Path(args.output).resolve()
    elif getattr(args, "experiment", None):  # 'calibrate' may take only --output
        output = default_output_folder(Path(args.experiment).resolve())
    else:
        print("Give the experiment folder or --output to say whose lock to remove.")
        return False
    # A run also locks the image bank it copies masks into.
    bank = getattr(args, "experiment", None)
    said = []
    try:
        for holder in (remove_stale_lock(folder) for folder in (output, bank) if folder):
            said += [f"Removed the lock of {holder.describe()}."] if holder else []
    except OutputLockedError as exc:
        said.append(
            f"The lock was kept in {exc.path.parent}: {exc.holder.describe()} is still running."
        )
        return False
    finally:
        print("\n".join(said) or "No lock to remove.")
    return True


def _check(args: argparse.Namespace) -> int:
    """Print what the shared check found and the suggested roles (:func:`.validate_dataset`)."""
    found = validate_dataset(
        args.experiment,
        args.output,
        exclude=args.exclude or None,  # none given: the earlier run's, as 'run' takes them
        masks_folder=args.masks,
        mask_axes=args.mask_axes,
        missing_as_singleton=args.missing_as_singleton,
        keep_z_stacks=args.keep_z_stacks,
        axes=args.axes,
    )
    if found.preflight is not None and found.refusal is not None:  # with the words of 'run'
        single = bool(args.missing_as_singleton)
        print(axes_problem_text(found.refusal.code, found.preflight, args.axes, single))
        return 1
    if found.refusal is not None:  # every run is described: nothing is read or written
        print(format_issues([found.refusal]))
        return 1
    args.exclude = list(found.exclude)  # the run command printed last keeps what was checked
    args.masks = None if found.masks_folder is None else str(found.masks_folder)
    pre, review = found.preflight, found.axis_review
    if found.taken_over:
        print(
            "Checking with what the earlier run used, as the next run will: "
            f"{' and '.join(found.taken_over)}.",
            end="\n\n",
        )
    title = () if args.axes is None else ("Axis roles you gave:",)
    if found.run_axes is not None and found.run_axes.recorded:
        title = ("Axis roles, as confirmed for the earlier run (the next run uses them):",)
    role_open = bool(found.run_axes and found.run_axes.choices)
    print(preflight_summary(pre, *title, role_open=role_open))
    if pre.discovery.leaves:
        print()
        print(label_tree(pre.discovery))
    _print_found(pre)
    if pre.issues:
        print()
        print(format_issues(pre.issues))
    if found.description_issues:  # as 'run' refuses them, with its words
        print()
        print(format_issues(found.description_issues))
    if review is not None:
        _print_review(args, found)
        if found.keep_z_stacks and found.ok and (cost := cost_text(pre, review)):
            print(f"\n{cost}")
    if found.report_refusal is not None:
        print("\n" + format_issues([found.report_refusal]))
    roles = None if review is None else pre.suggested_mapping.roles_string
    missing = found.missing_as_singleton
    status = check_status(
        args,
        found.report,
        blocked=not found.ok,
        roles=roles,
        missing=missing,
        keep=found.keep_z_stacks,
        answer=found.run_axes,
    )
    print("\n" + status)
    return 0 if found.ok else 1  # every error printed exits with 1, as 'run' does


def _print_review(args: argparse.Namespace, found: DatasetCheck) -> None:
    """Print the review of the roles (given, the earlier run's or suggested), and the image type."""
    pre, review = found.preflight, found.axis_review
    # The suggested roles are the header's own, so they never contradict it. Roles given with
    # --axes can: the review then holds the errors 'run' gives.
    print()
    if "plain_stack_not_confirmed" not in {issue.code for issue in review.issues}:  # printed above
        print(axis_check_summary(review, given=args.axes is not None or found.run_axes.recorded))
    if found.missing_reused:
        print(REUSED_MISSING)
    if review.axis_check:
        print()
        print(format_issues(review.axis_check))
    if found.window_issues:
        print()
        print(format_issues(found.window_issues))
    print()
    if found.run_axes.choices:
        print(role_needed(found.run_axes))
        _print_image_type(found)
        return
    # Suggested only where an image lacks some of the axes and is read with one plane.
    lacking = any(f.singleton_roles for f in review.file_mappings.values())
    singleton = " --missing-as-singleton" if found.missing_as_singleton and lacking else ""
    suggested = args.axes is None and not found.run_axes.recorded
    option = "Suggested option" if suggested else "Option"
    print(
        f"{option} for 'run': {axes_option(pre.suggested_mapping.roles_string)}"
        f"{singleton} (axes in the files: {pre.suggested_mapping.axes})"
    )
    _print_image_type(found)


def _print_image_type(found: DatasetCheck) -> None:
    """Print the image type the headers suggest."""
    type_review = found.image_type
    print(
        f"Suggested image type: {type_review.suggested}, because {type_review.reason}. "
        "Confirm that it agrees with the published experiment description."
    )


HEADERS_ONLY = (
    "Only the headers were read: an image whose pixels are damaged is found when run reads it."
)


def check_status(
    args: argparse.Namespace,
    path: Path | None,
    *,
    blocked: bool,
    roles: str | None,
    missing: bool,
    keep: bool = False,
    answer: AxisAnswer | None = None,
) -> str:
    """Return the final line of ``check``: passed (with the run command) or failed (P1.8).

    The run command keeps the experiment, ``--output``, ``--exclude``, ``--masks`` and
    ``--mask-axes`` given to ``check``, and adds the suggested ``--axes``; paths are quoted.
    When ``answer`` holds roles to choose from, there is one command for each.
    """
    saved = f" Report saved to {path}." if path else ""
    if blocked:
        return f"Header check failed.{saved} Correct the errors above, then repeat the check."
    words = ["morphobricks-preprocessing run", quote_word(args.experiment)]
    if args.output:
        words.append(option_text("--output", args.output))
    words += [option_text("--exclude", item) for item in args.exclude]
    if args.masks:
        words.append(option_text("--masks", args.masks))
    stated = args.mask_axes or {}  # read by main into {type: roles}
    words += [option_text("--mask-axes", f"{kind}={value}") for kind, value in stated.items()]
    options = " --missing-as-singleton" if missing else ""
    options += " --keep-z-stacks" if keep else ""
    command = " ".join(words)
    if answer is not None and answer.choices:
        steps = "\n".join(role_steps(answer, command, options))
        text = f"Review the warnings above, then use the command that is right:\n{steps}"
    else:
        given = f" {axes_option(roles)}" if roles else ""
        text = (
            "Review the warnings and axis roles above, then run preprocessing:\n"
            f"  {command}{given}{options}"
        )
    return f"Header check passed.{saved} {HEADERS_ONLY}\n{text}" + by_hand_text(
        args.experiment,
        args.output or "",
        *args.exclude,
        args.masks or "",
        *(f"{kind}={value}" for kind, value in stated.items()),  # review cb B1
    )


def _print_found(pre: Preflight) -> None:
    """Print the masks, the balance of the design and the calibration the preflight found."""
    if pre.masks is not None:
        print(f"\n{mask_summary(pre.masks)}")
    if pre.dataset.balance.cells:
        print(f"\n{balance_summary(pre.dataset.balance)}")
    if pre.calibration.calibration is not None:
        print(f"\n{calibration_summary(pre.calibration.calibration)}")
    if missing := without_pixel_size(pre.calibration.sizes):
        print(f"\n{missing}")
    for line in slices_lines(pre.metadata.files):
        print(line)


def _log_refusal(args: argparse.Namespace) -> str | None:
    """Return why ``--log`` may not be written for this command, or None."""
    if args.command == "convert":  # the scope convert_command resolves (#537)
        output, _, masks = originals_scope(args)
        copies = {"folder of the copies": args.to}
        return run_log_refusal(args.log, args.experiment, output, masks, also=copies)
    experiment = Path(args.experiment).resolve()
    output = Path(args.output) if args.output else default_output_folder(experiment)
    return run_log_refusal(args.log, experiment, output, args.masks)


def _attach_log(args: argparse.Namespace) -> logging.Handler | Literal[False]:
    """Send the package's messages to ``--log``; False after printing why it is refused."""
    if (refusal := _log_refusal(args)) is not None:
        print(refusal)
        return False
    handler = logging.FileHandler(args.log, encoding="utf-8")
    handler.setLevel(logging.DEBUG)
    handler.setFormatter(logging.Formatter("%(asctime)s %(levelname)s %(name)s: %(message)s"))
    logger = logging.getLogger("morphobricks_preprocessing")
    logger.addHandler(handler)
    logger.setLevel(logging.DEBUG)
    return handler


def _safe_output() -> None:
    # Messages use characters such as "±"; consoles with a legacy code page would
    # otherwise stop with an encoding error instead of printing them approximately.
    for stream in (sys.stdout, sys.stderr):
        try:
            stream.reconfigure(errors="replace")
        except (AttributeError, ValueError):
            pass


if __name__ == "__main__":  # pragma: no cover
    sys.exit(main())
