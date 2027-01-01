"""The command line's ``run``: its options and what it prints (moved from :mod:`.cli`).

Every input left out is the earlier run's in the same output folder (design v0.4 §1):
``--axes`` is needed for the first run of plain stacks (not when every image names its
axes, design v0.4 §3) and for plain stacks that are new or changed;
``--no-masks`` drops the recorded masks folder, ``--no-exclude`` the recorded exclusions;
``--mode full`` recomputes every row; rows are reused only for the same content SHA-256 unless
``--no-verify-content`` opts out (:class:`.run.modes.RunMode`). Given only ``--output``, ``run``
uses the recorded experiment folder (``experiment_not_recorded`` without one).
``--lab-links FILE`` gives lab-tool links, recorded in the run manifest only (never taken over
by a later run), and ``--confirm-repeat-codes`` confirms their repeat codes (:mod:`.lab_links`).
``--settings FILE`` gives the run's settings; the options win over it, and the run request
(:func:`.run_request.resolve_run_request`, every route's) takes every key neither names from
the earlier run, else the default.
Every rule is the Python API's: ``run`` prints :func:`.dataset_run.plan_preprocessing` and runs
it with :func:`.dataset_run.preprocess_dataset`. :func:`parse_size` is in
:mod:`.cli_run_options` (re-exported here).
"""

from __future__ import annotations

import argparse
from pathlib import Path
from typing import Literal

from .axes import AxisMapping, reference_axes
from .channel_identity import channel_identity_text
from .cli_consumer import add_consumer_options, consumer_keywords
from .cli_next_steps import cost_text, role_choices_text, slices_lines
from .cli_run_options import SETTING_OPTIONS, add_report_limits, add_run_settings
from .cli_run_options import parse_size as parse_size
from .dataset_run import (
    AXES_NEEDED,
    NO_IMAGES,
    PreprocessingPlan,
    plan_preprocessing,
    preprocess_dataset,
    resolve_axes,
)
from .discovery import default_output_folder
from .image_bank import bank_text, planned_bank
from .image_type import (
    DESCRIBED_TYPE,
    GIVEN_TYPE,
    IMAGE_TYPES,
    RECORDED_TYPE,
    ImageTypeReview,
)
from .intensity import intensity_text
from .lab_links import INVALID, LabLinks, LabLinksError
from .lab_links_file import read_lab_links
from .manifest import RunManifest
from .printed_commands import axes_option, by_hand_lines, quote_word
from .report import (
    axis_check_summary,
    format_issues,
    mapping_summary,
    run_summary,
)
from .required_description import is_published, undescribed_issue
from .run import FULL, MODES, Preflight, RunResult
from .run.reuse import blocked_run_issues, newer_run_issues, recorded_experiment_root
from .run_request import (
    WORKER_KEYS,
    RunRequest,
    cap_text,
    given_settings,
    layered_workers,
    replaced_workers,
    resolve_run_request,
)
from .validation import ValidationIssue, error, plural

REUSED_MISSING = (
    "Images lacking some axes: read with one plane along them, as confirmed for the "
    "earlier run (give --no-missing-as-singleton to ask again)"
)
"""Said when ``check`` or ``run`` reuses the earlier run's ``--missing-as-singleton``."""


def description_refusal(args: argparse.Namespace) -> ValidationIssue | None:
    """Return ``A_DESCRIPTION_REQUIRED`` when the output folder holds no published description.

    ``check``, ``run`` and ``masks`` refuse such a folder before anything is read: every run
    needs a published ``morphobricks.toml`` (Spec ADR 0002 AR10). An experiment folder that does
    not exist is said instead (``experiment_not_found``). ``run`` also refuses a
    folder at ``run_manifest.json`` here (``run_manifest_not_a_file``: "Nothing was read or
    written") and an installed normalization that does not fit, before the log is opened or a
    stale lock removed (review pb M1); the plan and the Python run refuse it too. ``masks``
    refuses a run made by a newer preprocessing here (``RUN_FOLDER_VERSION``, Spec ADR 0007
    A14), before its recorded experiment is read from that run's manifest.
    """
    output = Path(args.output) if args.output else default_output_folder(Path(args.experiment))
    if not is_published(output):
        return undescribed_issue(args.experiment, output.resolve())
    check = {"run": blocked_run_issues, "masks": newer_run_issues}.get(args.command)
    blocked = check(output) if check else []
    return blocked[0] if blocked else None


def use_recorded_experiment(args: argparse.Namespace) -> bool:
    """Take the experiment folder the run in ``--output`` recorded, when none is given.

    Parameters
    ----------
    args
        The command's arguments; ``args.experiment`` is set to the recorded folder.

    Returns
    -------
    bool
        False, after printing ``experiment_not_recorded``, when none is given or recorded.
    """
    if args.experiment is not None:
        return True
    root, missing = recorded_experiment_root(args.output and Path(args.output).resolve())
    if missing is not None:
        print(format_issues([missing]))
        return False
    args.experiment = str(root)
    return True


def add_missing_as_singleton(parser: argparse.ArgumentParser) -> None:
    """Add ``--missing-as-singleton``, which ``check`` and ``run`` take alike (F10).

    Parameters
    ----------
    parser
        The ``check`` or ``run`` command's parser; :func:`missing_as_singleton` reads it.
    """
    parser.add_argument(
        "--missing-as-singleton",
        action=argparse.BooleanOptionalAction,
        help="confirm that an image without a particular dimension has size 1 along it "
        "(default: as in the earlier run, else no). This does not keep Z-stacks: see "
        "--keep-z-stacks",
    )


def add_keep_z_stacks(parser: argparse.ArgumentParser) -> None:
    """Add ``--keep-z-stacks``, which ``check`` and ``run`` take alike (Spec ADR 0010 VZ32).

    Parameters
    ----------
    parser
        The ``check`` or ``run`` command's parser.
    """
    parser.add_argument(
        "--keep-z-stacks",
        action=argparse.BooleanOptionalAction,
        help="keep images with several depth slices (Z) as 3-D volumes, for tools that analyse "
        "volumes: every run opens every plane to check it, and no histogram or quality metric is "
        "computed for them. Default: as in the earlier run; else Z-stacks stop the run until you "
        "choose this or make 2-D copies with 'convert --project'",
    )


def add_axes(parser: argparse.ArgumentParser, otherwise: str) -> None:
    """Add ``--axes``, which ``check`` and ``run`` take alike (issue #914).

    Parameters
    ----------
    parser
        The ``check`` or ``run`` command's parser.
    otherwise
        What the command does without it, the end of the help.
    """
    parser.add_argument(
        "--axes",
        metavar="ROLES",
        help="roles of the stored dimensions, in their stored order: Y and X are image height "
        "and width, C is channel, Z is depth, T is time, - an unused length-1 dimension (for "
        f"example CYX). {otherwise}",
    )


def add_run_arguments(run: argparse.ArgumentParser) -> None:
    """Add the options of ``run`` after the shared ones.

    Parameters
    ----------
    run
        The ``run`` command's parser.
    """
    _run_inputs(run)
    add_run_settings(run)
    add_report_limits(run)
    add_consumer_options(run)  # Spec ADR 0009: never taken from the earlier run
    run.add_argument("--log", metavar="FILE", help="write technical details to this file")


def _run_inputs(run: argparse.ArgumentParser) -> None:
    """Add the inputs of ``run``; each one left out is the earlier run's (design v0.4 §1)."""
    add_axes(
        run,
        "'check' prints the suggested value. Needed for the first run unless every image names "
        "its axes, and again for plain stacks that are new or changed",
    )
    run.add_argument(
        "--image-type",
        choices=IMAGE_TYPES,
        help="fluorescence (each channel a separate stain; the description calls it "
        "channels) or rgb (colour images with three channels); default: the type the "
        "published description declares for every image, else the earlier run's. The type "
        "the image headers suggest is shown, never applied. The published description is the "
        "record of what your channels are: correct it there, not with this option",
    )
    run.add_argument(
        "--no-masks",
        action="store_true",
        help="stop using the previously recorded external masks folder (does not delete mask "
        "files)",
    )
    run.add_argument(
        "--no-exclude",
        action="store_true",
        help="clear the exclusions of the earlier run: analyse every image again "
        "(not with --exclude)",
    )
    add_missing_as_singleton(run)
    add_keep_z_stacks(run)
    run.add_argument(
        "--lab-links",
        metavar="FILE",
        help="a JSON file of lab-tool links (repository_url, commit, experiment_path and "
        "optionally repeat_codes), recorded in the run manifest only: it changes no result. "
        "Not taken over from the earlier run: give it to each run it belongs to",
    )
    run.add_argument(
        "--confirm-repeat-codes",
        action="store_true",
        help="confirm that each repeat code of --lab-links names the biological repeat it is "
        "mapped to (the run prints the pairs); needed whenever the file has repeat_codes",
    )
    run.add_argument(
        "--mode",
        choices=MODES,
        help="restart (default): reuse the rows of unchanged images, except after an upgrade "
        "(then every image is read once); full: recompute every row and check. Both keep your "
        "confirmations and replace the results only on success",
    )
    run.add_argument(
        "--verify-content",
        action=argparse.BooleanOptionalAction,
        help="verify that each image's contents are unchanged before reusing its histogram "
        "(on by default for a new run; as in the earlier run otherwise). This reads the image "
        "files again but avoids recomputing unchanged histograms; changing it recomputes "
        "every row. --no-verify-content opts out, and the run manifest records that",
    )


_DAMAGED_LEFT_OUT = 3
"""The exit code of a run that is written without its damaged images."""


def run_command(args: argparse.Namespace) -> int:
    """Print the plan of the run (:func:`.plan_preprocessing`), run it, and print what it did.

    Every rule (the earlier run's inputs, the axis roles, the image type, the settings over
    the recorded ones) is the Python API's (:mod:`.dataset_run`); this only reads the options
    and prints.
    """
    plan = plan_preprocessing(
        args.experiment,
        args.output,
        axes=args.axes,
        exclude=() if args.no_exclude else (tuple(args.exclude) or None),
        masks_folder=False if args.no_masks else args.masks,
        mask_axes=args.mask_axes or None,
        missing_as_singleton=args.missing_as_singleton,
        image_type=args.image_type,
        keep_z_stacks=args.keep_z_stacks,
    )
    if plan.refusal is not None:  # no experiment recorded, or no published description
        print(format_issues([plan.refusal]))
        return 1
    links = lab_links_option(args)
    if links is False:
        return 1
    if plan.axes_problem is not None:
        print(
            axes_problem_text(
                plan.axes_problem, plan.preflight, args.axes, bool(args.missing_as_singleton)
            )
        )
    request = _run_request(args, plan, links)
    if plan.axes_problem is not None or request is None:
        return 1
    _print_inputs(args, plan, request)
    if links is not None:
        print(lab_links_text(links))
        print()
    result = preprocess_dataset(
        plan, settings=request, progress=print_progress, **consumer_keywords(args)
    )
    if result.issues:
        print(format_issues(result.issues))
        print()
    print(run_summary(result))
    if result.intensity is not None:
        print()
        print(intensity_text(result.intensity))
    if result.channel_identity is not None:
        print(f"\n{channel_identity_text(result.channel_identity)}")
    return _completed(result)


def _completed(result: RunResult) -> int:
    """Say where the results are, if they were written; return the exit code."""
    if not result.written:
        return 1
    print(f"\n{completed_text(result.output_folder, warned=_warned(result))}")
    return _DAMAGED_LEFT_OUT if result.damaged else 0


def _warned(result: object) -> bool:
    """Return True when the ``RunResult`` has a warning of its checks or of the intensity checks."""
    found = result.intensity
    return bool(result.issues) or (found is not None and bool(found.warnings))


def completed_text(output: Path, *, warned: bool) -> str:
    """Return the hand-off of a run that wrote its outputs (review 7.1): which folder to give on.

    Parameters
    ----------
    output
        The run's output folder.
    warned
        True when warnings were printed above: only then does the text send the user to them.

    Returns
    -------
    str
    """
    folder = quote_word(str(output))
    return "\n".join(
        [
            f"Preprocessing completed. {'Review the warnings above. ' if warned else ''}Use "
            f"{output} as the input folder for your next MorphoBricks analysis.",
            "If your analysis uses masks, check their pixel values and relationships first:",
            f"  morphobricks-preprocessing masks --output {folder}",
            *by_hand_lines(str(output)),
        ]
    )


def lab_links_option(args: argparse.Namespace) -> LabLinks | None | Literal[False]:
    """Return the links of ``--lab-links``, None without it, or False after printing a refusal.

    The file is read before any image: a key not of the fixed set, a value of the wrong type
    or an empty one stops the command (``lab_links_invalid``), and so does
    ``--confirm-repeat-codes`` with nothing to confirm.
    """
    confirm = args.confirm_repeat_codes
    if args.lab_links is None:
        if confirm:
            print(_links_issue("--confirm-repeat-codes is given without --lab-links.", ()))
            return False
        return None
    try:
        links = read_lab_links(args.lab_links, confirmed=confirm)
    except LabLinksError as exc:
        print(_links_issue(str(exc), (args.lab_links,)))
        return False
    if confirm and links.repeat_codes is None:
        message = f"--confirm-repeat-codes is given, but {args.lab_links} has no repeat_codes."
        print(_links_issue(message, (args.lab_links,)))
        return False
    return links


def _links_issue(message: str, paths: tuple[str, ...]) -> str:
    """Return the printed refusal of a lab-tool links option."""
    action = (
        "Give a JSON object with repository_url, commit and experiment_path (text), and "
        "optionally repeat_codes (each lab-tool repeat code to a repeat ID); nothing else."
    )
    return format_issues([error(INVALID, message, paths, action)])


def lab_links_text(links: LabLinks) -> str:
    """Return the lines that show the run's lab-tool links and whether its codes are confirmed."""
    lines = ["Lab-tool links (recorded in the run manifest only; they change no result):"]
    lines += [
        f"  {key}: {value}" for key, value in links.to_dict().items() if key != "repeat_codes"
    ]
    if links.repeat_codes is not None:
        state = "confirmed" if links.repeat_codes_confirmed else "not confirmed"
        lines.append(f"  repeat codes ({state}):")
        lines += [f"    {code} -> {repeat}" for code, repeat in sorted(links.repeat_codes.items())]
    return "\n".join(lines)


def print_progress(done: int, total: int, path: str) -> None:
    """Print which file is read or written, as ``[2/10] path``."""
    if path:
        print(f"[{done + 1}/{total}] {path}", flush=True)


def print_pictures(phase: str, done: int, total: int, path: str) -> None:
    """Print ``Making the report's pictures (3 of 12)``; the run's own checks print nothing.

    Comparing the masks with the images is one line, not one per image.
    """
    if phase == "outlines" and path and done == 0:
        print(f"Comparing the masks with {plural(total, 'image')} for the report", flush=True)
    if phase == "bank" and path:
        print(f"Writing the image bank ({done + 1} of {total}) {path}", flush=True)
    if phase == "pictures" and path:
        print(f"Making the report's pictures ({done + 1} of {total})", flush=True)


def mapping_option(
    args: argparse.Namespace, pre: Preflight, recorded: RunManifest | None
) -> AxisMapping | None | Literal[False]:
    """Return the mapping of ``--axes``, None for the recorded one, or False when refused.

    The rule is :func:`.dataset_run.resolve_axes`, shared with :func:`.plan_preprocessing`;
    this prints its refusal in the command's words (``convert`` uses it).
    """
    mapping, _, problem = resolve_axes(pre, recorded, args.axes)
    if problem is None:
        return mapping
    print(axes_problem_text(problem, pre, args.axes))
    return False


def axes_problem_text(
    problem: str, pre: Preflight, given: str | None, single: bool | None = None
) -> str:
    """Return why no axis roles can be used (:func:`.dataset_run.resolve_axes`), in CLI words.

    With ``single`` (``--missing-as-singleton``, given by ``check`` and ``run``), an axis that
    needs a role has each one named, in place of the suggested value the run would refuse.
    """
    axes = reference_axes(pre.metadata.files)
    suggested = pre.suggested_mapping.roles_string if pre.suggested_mapping else axes
    if problem == NO_IMAGES:  # no arrangement to give roles to: say why, not "--axes None"
        return format_issues(pre.issues) or "No readable images were found."
    if problem == AXES_NEEDED:
        if single is not None and (choose := role_choices_text(pre.metadata.files, single)):
            return choose
        return (
            "Give the role of each axis with --axes (for example "
            f"{axes_option(suggested)}); 'check' prints the suggested value. Later runs in "
            "the same output folder reuse it."
        )
    return (
        f"{axes_option(given)} does not fit the images, whose axes are {axes}: give one role "
        f"(X, Y, Z, C, T or -) for each of the {len(axes)} axes, for example "
        f"{axes_option(suggested)}."
    )


def _run_request(
    args: argparse.Namespace, plan: PreprocessingPlan, links: LabLinks | None
) -> RunRequest | None:
    """Return the run request of ``--settings`` and the options (which win over it).

    The rule is every route's (:func:`.run_request.resolve_run_request`): a key neither names
    is the earlier run's, else the default. None, after printing why, when refused.
    """
    try:
        given = given_settings(args.settings)
        options = {
            key: getattr(args, dest)
            for dest, key in SETTING_OPTIONS
            if getattr(args, dest) is not None
        }
        # The options win, --workers and --max-ram as one choice (layered_workers): a
        # number of workers given drops the file's max_ram, as the help says.
        workers = layered_workers(given, options)
        for key in replaced_workers(given, options):  # decision 55: said, never silent
            other = "max_ram" if key == "workers" else "workers"
            option = f"--{other.replace('_', '-')} {_shown(other, getattr(args, other))}"
            print(f"{option}: the settings file's {key} ({_shown(key, given[key])}) is not used")
        given = {k: v for k, v in given.items() if k not in WORKER_KEYS} | options | workers
        if "robust_quantiles" in given:
            given["robust_quantiles"] = tuple(given["robust_quantiles"])
        return resolve_run_request(
            plan, {"common": given}, lab_links=links, checking=print_pictures
        )
    except (ValueError, OSError) as exc:
        where = f" ({args.settings})" if args.settings else ""
        print(f"Settings not used{where}: {exc}")
        return None


def _print_inputs(args: argparse.Namespace, plan: PreprocessingPlan, request: RunRequest) -> None:
    """Print the axis roles and the image type the plan uses (the run's, decided there)."""
    recorded, review = plan.recorded, plan.axis_review
    if plan.axes is None:
        print(f"Axis roles: as confirmed for the earlier run ({recorded.mapping.roles_string})")
    else:
        named = args.axes is None  # resolve_axes: every image names its axes
        print("Axis roles (as every image names them):" if named else "Axis roles:")
        print(mapping_summary(plan.axes, plan.preflight.metadata.files))
        print()
        print(axis_check_summary(review))
    if plan.inputs.missing_reused:
        print(REUSED_MISSING)
    for line in slices_lines(plan.preflight.metadata.files):
        print(line)
    print()
    print(f"Image type: {plan.image_type_used or 'not stated'}")
    print(image_type_note(plan.image_type_source, plan.image_type, plan.image_type_used))
    print()
    if args.settings and (left := request.defaults_text()):  # a file may leave settings out
        print(f"{left}\n")
    if plan.reread is not None and args.mode != FULL:
        print(f"{plan.reread}\n", flush=True)
    _print_cost(plan, request)
    if request.mode.image_bank:
        need = planned_bank(plan.preflight, plan.image_type_used, plan.output_folder)
        print(f"{bank_text(*need)}\n", flush=True)


def _print_cost(plan: PreprocessingPlan, request: RunRequest) -> None:
    """Say what reading the kept Z-stacks will take, when this run reads every image (#824)."""
    every = plan.recorded is None or plan.reread is not None or request.mode.name == FULL
    if every and plan.inputs.keep_z_stacks and plan.axis_review is not None:
        verify = request.mode.verify_content
        if text := cost_text(plan.preflight, plan.axis_review, request.memory_limit, verify):
            print(f"{text}\n", flush=True)


def image_type_note(
    source: str | None, review: ImageTypeReview | None, used: str | None = None
) -> str:
    """Say where the run's image type comes from (:func:`.image_type.run_image_type`).

    The headers' suggestion is shown when it differs from the type used, never applied (owner
    decision of 5 December 2026).
    """
    if source == GIVEN_TYPE:
        return "  given with --image-type"
    if source == DESCRIBED_TYPE:
        lines = ["  as the description declares it for every acquisition"]
    elif source == RECORDED_TYPE:
        lines = ["  as in the earlier run"]
    else:
        lines = ["  the description declares several types: the run reads each as declared"]
    if review is not None and review.suggested and review.suggested != used:
        lines.append(f"  (the headers suggest {review.suggested}: {review.reason})")
    return "\n".join(lines)


def _shown(key: str, value: object) -> object:
    """Show a ``max_ram`` byte count as :func:`.run_request.cap_text` does, else ``value``."""
    if key != "max_ram" or not isinstance(value, int):
        return value
    return cap_text(value)
