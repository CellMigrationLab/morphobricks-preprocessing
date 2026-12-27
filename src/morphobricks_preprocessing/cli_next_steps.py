"""The next commands ``describe``, ``check`` and ``convert`` print, from the run's own answer.

The roles in ``--axes`` are those the run takes for the images (:func:`.dataset_axes.axes_for_run`).
When the headers do not name an axis that has several planes, only the user can say what it is:
:func:`role_steps` then gives one ``run`` command for each role the run takes, and chooses none.
Z-stacks have both answers (:func:`next_steps`), neither chosen. Moved from
:mod:`.cli_describe`.
"""

from __future__ import annotations

import argparse
from collections.abc import Sequence

from .dataset_check import AxisAnswer, axes_for_run, slices_note
from .dataset_describe import (
    CHANNEL_NOT_IN_HEADER,
    CHANNEL_ORDER_DIFFERS,
    DAMAGED_CODE,
    AxisMapping,
    DatasetDescription,
)
from .printed_commands import axes_option, by_hand_lines, option_text, quote_word
from .z_stack_service import copy_folders, cost_text, why_no_copies

NO_AXES = "No next command can be given yet: no one --axes fits all these images."
SPLIT = "Then describe each experiment again: its next commands are printed then."
SINGLE_PLANES = (
    "Some images lack dimensions that the others have. The commands below read them as having one "
    "plane along each (--missing-as-singleton). Use them only if that is right for these images."
)
"""Said before the next commands, by the run's answer on the axis roles (:mod:`.dataset_axes`)."""

KEEP = "--keep-z-stacks"
_MEANINGS = {
    "Z": "depth (Z), and you keep the 3-D stacks (for 2-D copies, use convert --project instead)",
    "C": "channel (C)",
    "T": "time (T)",
}


STACKS_FOUND = "Some images are Z-stacks (3-D)."
Z_CHOICE = (
    f"{STACKS_FOUND} Choose what to do with them; nothing is chosen for you.",
    "To keep the 3-D stacks, for tools that analyse volumes:",
    "To make 2-D copies first, run one of these (there is no default method; choose the one that "
    "fits your analysis):",
    "Then describe the copies as a new experiment: convert prints the commands.",
)
"""The words around the next commands when the published images hold Z-stacks (ADR 0010 VZ32)."""
TIFF_COPIES = "For tools that analyse planes, export TIFF images and describe them instead."
HEADER_ROLES = "The --axes roles are those the image headers suggest: review them first."
GIVEN_ROLES = "The --axes roles are those you gave to describe."
NO_COMMANDS = "Some images are Z-stacks (3-D), and no command can be given for these images yet."


def _new_roles(answer: AxisAnswer, given: AxisMapping) -> list[tuple[str, str]]:
    """Return ``(axis, role)`` for each axis that ``given`` gives a role and the headers do not."""
    pairs = zip(given.axes, answer.mapping.roles, given.roles, strict=True)
    return [(axis, role) for axis, before, role in pairs if before is None and role is not None]


def _meaning(new: list[tuple[str, str]]) -> str:
    """Return what these roles say, e.g. ``"Q is time (T)"``."""
    return " and ".join(f"{axis} is {_MEANINGS[role]}" for axis, role in new)


def role_needed(answer: AxisAnswer) -> str:
    """Return the sentence that says which axis needs a role, and that none is chosen."""
    names = [axis for axis, _ in _new_roles(answer, answer.choices[0])]
    one = len(names) == 1
    several = " (more than one plane)" if answer.several_planes else ""
    return (
        f"The {'axis' if one else 'axes'} {' and '.join(names)}{several} "
        f"{'needs' if one else 'need'} a role before preprocessing: Z (depth), C (channel) or "
        "T (time). The image headers do not say which, and nothing is chosen for you."
    )


def _only_role(answer: AxisAnswer) -> list[str]:
    """Return what the next commands take for granted when one role is left; empty without one."""
    if not answer.choices:
        return []
    means = _meaning(_new_roles(answer, answer.choices[0]))
    said = f"The commands below are right only if {means}: the other roles are taken."
    return [role_needed(answer), said]


def role_steps(answer: AxisAnswer, command: str, options: str = "") -> list[str]:
    """Return one ``run`` command per role the run takes for the axis that needs one.

    ``command`` is the command up to ``--axes``; ``options`` are the words after it.
    """
    lines = []
    for given in answer.choices:
        new = _new_roles(answer, given)
        stacks = any(role == "Z" for _, role in new) and KEEP not in options
        keep = f" {KEEP}" if stacks else ""
        lines += [
            f"If {_meaning(new)}:",
            f"  {command} {axes_option(given.roles_string)}{options}{keep}",
        ]
    return lines


def role_choices_text(files: Sequence, missing_as_singleton: bool) -> str | None:
    """Return the roles to choose from for ``run``, or None when the suggested ones will do.

    The suggested value leaves out an axis nobody named, which the run refuses when it has
    several planes.
    """
    answer = axes_for_run(files, missing_as_singleton=missing_as_singleton)
    if not answer.choices:
        return None
    return "\n".join(
        [
            role_needed(answer),
            "Add the roles that are true to your command:",
            *role_steps(answer, "add"),
            "Later runs in the same output folder reuse them.",
        ]
    )


def slices_lines(files: Sequence) -> list[str]:
    """Return the report page's note on slices saved as separate files, for the terminal."""
    note = slices_note(f.relative_path for f in files)
    return [] if note is None else ["", note]


def next_steps(
    args: argparse.Namespace, excluded: list[str], result: DatasetDescription
) -> list[str]:
    """Return the check and run commands after a publication (review P1.2), paths quoted.

    The experiment folder is the one given; ``--output`` and ``--exclude`` are kept when given.
    Z-stacks have both answers instead (:func:`_z_stack_steps`).
    """
    options = f" {option_text('--output', args.output)}" if args.output else ""
    options += "".join(f" {option_text('--exclude', path)}" for path in excluded)
    options += " --missing-as-singleton" if args.missing_as_singleton else ""
    experiment = quote_word(args.experiment)
    if result.has_z_stacks:
        return _z_stack_steps(args, excluded, result, f"{experiment}{options}")
    check, run = (f"morphobricks-preprocessing {word} {experiment}" for word in ("check", "run"))
    answer = result.run_axes
    if answer.choices:
        steps = [
            f"  {check}{options}",
            role_needed(answer),
            *role_steps(answer, run, options),
        ]
    else:  # the headers leave an axis without a name: the run then needs --axes
        axes = f" {axes_option(answer.mapping.roles_string)}" if answer.stated else ""
        steps = [f"  {check}{axes}{options}", f"  {run}{axes}{options}"]
        if not axes:
            steps.append("If check suggests an --axes value, review it and give it to run.")
    return [
        "Next, check the experiment and run preprocessing:",
        *steps,
        *by_hand_lines(args.experiment, args.output or "", *excluded),
    ]


def _z_stack_steps(
    args: argparse.Namespace, excluded: list[str], result: DatasetDescription, given: str
) -> list[str]:
    """Return the commands that keep the Z-stacks and those that project them, neither chosen.

    ``given``: the experiment and the options every command keeps. The copies go where the
    notebook puts them, one folder per method.
    """
    if result.suggested_axes is None:  # arranged differently: no one --axes fits them all
        told = (CHANNEL_ORDER_DIFFERS, CHANNEL_NOT_IN_HEADER, DAMAGED_CODE)  # said before
        clash = [issue for issue in result.warnings if issue.code not in told]
        why = [text for issue in clash for text in (issue.message, issue.action)]
        return [NO_COMMANDS, *why, SPLIT]
    intro, keep, project, after = Z_CHOICE
    answer = result.run_axes
    axes = answer.choices[0] if answer.choices else result.suggested_axes
    roles = f" {axes_option(axes.roles_string)}"
    scan, said_by = result.scan, HEADER_ROLES if args.axes is None else GIVEN_ROLES
    kept = [
        keep,
        f"  morphobricks-preprocessing check {given}{roles} --keep-z-stacks",
        f"  morphobricks-preprocessing run {given}{roles} --keep-z-stacks",
    ]
    stopped = why_no_copies(
        scan.experiment, set(scan.discovery.images) - {*excluded, *scan.excluded}
    )
    if stopped:
        by_hand = by_hand_lines(args.experiment, args.output or "", *excluded)
        return [
            STACKS_FOUND,
            *_only_role(answer),
            *kept,
            f"{stopped}. {TIFF_COPIES}",
            said_by,
            *by_hand,
        ]
    copies = copy_folders(scan.output_folder)
    return [
        intro,
        *_only_role(answer),
        *kept,
        project,
        *(
            f"  morphobricks-preprocessing convert {given}{roles} --project {method} "
            f"--to {quote_word(str(folder))}"
            for method, folder in copies.items()
        ),
        after,
        said_by,
        *by_hand_lines(args.experiment, args.output or "", *excluded, *map(str, copies.values())),
    ]


__all__ = ["NO_AXES", "SINGLE_PLANES", "SPLIT", "cost_text", "next_steps", "role_choices_text",
           "role_needed", "role_steps", "slices_lines"]  # fmt: skip
