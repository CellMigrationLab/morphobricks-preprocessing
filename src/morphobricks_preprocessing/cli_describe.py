"""The command line's ``describe``: show the experiment description draft (Stage 1, PR 17).

``describe EXPERIMENT [--output FOLDER]`` prints what the folders and the output folder say
about the experiment description (experiment-v1) in plain language: the IDs proposed for
the conditions, technical repeats and biological repeats, the repeats and their folders, the
references, and every question still open. It reads the folder structure and, when it compares
a published description, the image headers (no pixel is read); it writes nothing. A folder
label that is not Unicode NFC is refused (``R_FOLDER_NOT_NFC``, experiment-v1 section 3.3):
nothing is drafted from it.

The draft comes from the existing functions only: it is built from the folders
(:func:`.draft.draft_from_discovery`); no file of the output folder, ``experiment_design.csv``
included, is read to propose or prefill it (experiment-v1 section 7); when ``morphobricks.toml``
is published, the folders and the headers of their images are compared with it
(:func:`.reconcile_observe.observe_folders` with the headers, then
:func:`.description_reconcile.reconcile`),
exactly as the notebook compares them on reopening, so both say the same. This module
adds no rule.

**Nothing is confirmed for the user.** An ID, a repeat's comparability (N35), a reference and
a removal are the user's answers, given in the notebook or stated in the fast-mode options
below; the command never reads the clock. ``--publish`` publishes only a draft that has no
open question and holds every decision confirmed; otherwise it exits with status 1 and lists
what is missing. Without the fast-mode options (or with ``--strict``) the command line holds
no answers, so ``--publish`` refuses every draft built from the folders; for a published
description that matches the folders it reports that there is nothing to publish.

**Fast mode (Spec ADR 0006, owner decision FC1) is the default for a new description.** With
``--channels`` (the tagged unit's channel IDs in order), ``--image-type``, ``--accept-ids``,
``--comparable`` and ``--confirmed-on``, every answer is the user's (``--id FOLDER=ID`` names
the ID of a folder that has no proposal, such as ``control``: :mod:`.describe_ids`), stated in
the command (:mod:`.fast_answers`), and ``--publish`` publishes a fast-mode file in one command
after every image's header was checked against the list (a contradiction lists every image,
``R_FAST_LAYOUT_CONTRADICTION``, and nothing is written). ``--rgb-header-override [FOLDER]``
states that colour scanner TIFFs whose header does not say colour are R, G and B (recorded as
``rgb_header_override = true`` on those units, as the notebook records it). The open questions
are listed only while the options leave some open. ``--strict`` keeps the per-unit
mode, whose per-acquisition answers are given in the notebook. A published description is
never switched between modes here.

Exit status: 1 for an error (a folder that cannot be described, a description that cannot be
read, a publication refused), else 0, as every command.
"""

from __future__ import annotations

import argparse
from pathlib import Path

from .cli_consumer import consumer_keywords, consumer_options_given
from .cli_describe_options import add_describe_parser as add_describe_parser
from .dataset_describe import (
    CHANNEL_ORDER_DIFFERS,
    DatasetDescription,
    FastStatements,
    tagged_headers,
)
from .dataset_describe import describe_fast as describe_fast_dataset
from .dataset_scan import DatasetScan, scan_dataset
from .describe_ids import apply_ids
from .describe_questions import fast_question_lines, proposal, question_blockers, question_lines
from .description import DescriptionError
from .description_reconcile import (
    CHANNELS_CHANGED,
    NEW_UNIT,
    REMOVED_UNIT,
    RENAMED_FOLDER,
    Reconciliation,
    Status,
    UnitFolders,
)
from .draft import Draft, draft_from_discovery
from .draft_answers import valid_day
from .printed_commands import axes_option, by_hand_lines, quote_word
from .report import format_issues
from .run.description_file import PublicationRefused
from .validation import has_errors
from .z_stack_service import copy_folders, why_no_copies

FAST_HINT = (
    "\nFast mode is the default for a new description (one channel list for the experiment, "
    "Spec ADR 0006): publish in one command with --channels, --image-type, --accept-ids, "
    "--comparable, --confirmed-on and --publish; --strict tags each acquisition on its own in "
    "the notebook."
)
OVERRIDE_NEEDS_CHANNELS = (
    "--rgb-header-override needs the colour channel list of a new fast-mode description: "
    "add --channels R,G,B --image-type rgb. Nothing was written."
)
OVERRIDE_CLI = (
    "On the command line: describe again with --rgb-header-override (every acquisition) or "
    "--rgb-header-override FOLDER (that acquisition folder, repeatable), if their three "
    "samples are R, G and B in this order."
)
OVERRIDE_ONLY_FAST = (
    "--rgb-header-override is a statement of a new fast-mode description (with --channels "
    "R,G,B --image-type rgb); a published description, or the strict mode, records it in the "
    "notebook (Channels, Image type). Nothing was written."
)
CONSUMER_ONLY_FAST = (
    "Nothing was written: {options} check the fast-mode publication of a new description "
    "(with --channels). Check a run with run --consumer ID; strict answers are checked with "
    "register_dataset(..., consumer=ID) in Python."
)
ID_ONLY_NEW = (
    "--id names the IDs of a new fast-mode description; a published description, or the "
    "strict mode, names them in the notebook. Nothing was written."
)
PUBLISHED_UNCHANGED = (
    "{options} would change the published description in {output}, which describe never "
    "changes. Nothing was written. To check the experiment against it, repeat the command "
    "without these options. To change it, use the notebook's step 6 (Check and save); or publish a "
    "new description into another output folder (--output)."
)
NOT_IN_DRAFT = (
    "the channels of each acquisition, the image type and the meaning of the masks are not "
    "part of this draft and are answered in the notebook; the command line cannot publish "
    "without them"
)
REASON_TEXT = {
    NEW_UNIT: "a new folder joined it",
    REMOVED_UNIT: "a folder of it is gone",
    RENAMED_FOLDER: "a folder of it was renamed",
}
"""Why a repeat must be confirmed again. A header change alone is not one (experiment-v1
section 10: only a change of a unit's ordered channel list, its folders or its grouping reopens
it): the date stays, and the run refuses the images until the description fits them, as in the
notebook (#258)."""
HEADERS_TEXT = (
    "  headers changed: {folders} (its image headers no longer fit the published channels: the "
    "run stops until they do; give the channel the new header name, or tag the channels again, "
    "in the notebook, Channels)"
)


def _confirm_again(rec: Reconciliation) -> dict[str, tuple[str, ...]]:
    """Return, per repeat, the reasons that reopen its confirmation (header changes left out)."""
    found = {
        repeat: tuple(r for r in reasons if r != CHANNELS_CHANGED)
        for repeat, reasons in rec.reopened.items()
    }
    return {repeat: reasons for repeat, reasons in found.items() if reasons}


PREVIEW_NOTE = (
    "Preview only. No description has been saved. Your options are reflected above; the "
    "channel list and the image headers are validated when you publish (--publish)."
)
"""Said after a preview of a new description (review P1.3)."""

PUBLISHED_NOTE = (
    "This experiment already has a published description. The command displays it but does "
    "not change its channel list or experimental design. To edit it, open the existing "
    "description in the notebook and use Check and save."
)
"""Said whenever describe shows an existing description (review P1.4)."""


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
NO_COMMANDS = "Some images are Z-stacks (3-D), and no command can be given for these images yet."
SPLIT_FIRST = "Then describe each experiment again: its next commands are printed then."


def _scan_refused(scan: DatasetScan) -> bool:
    """Print what the scan found; return True when it stops the command."""
    if has_errors(scan.issues):
        print(format_issues(scan.issues))
        return True
    if scan.issues:
        print(format_issues(scan.issues), end="\n\n")
    if scan.description_issues:
        print(format_issues(scan.description_issues))
    return bool(scan.description_issues)


def describe_command(args: argparse.Namespace) -> int:
    """Print the draft (or the comparison with the published description); return the status."""
    scan = scan_dataset(args.experiment, args.output, exclude=args.exclude)
    if _scan_refused(scan):
        return 1
    root, output = scan.experiment, scan.output_folder
    found = scan.published
    if found is not None:
        if (again := _described_again(args, scan)) is not None:
            return again
        lines = reconciliation_lines(scan.reconciliation, output)
        blockers = reconciliation_blockers(scan.reconciliation)
    else:
        draft = _named(args, scan.draft)
        if draft is None:
            return 1
        if not args.strict and args.channels is not None:
            lines = draft_lines(draft, root, questions=False)
            return describe_fast(args, scan, draft, lines)
        lines, blockers = draft_lines(draft, root), draft_blockers(draft)
        if not args.strict:
            lines.append(FAST_HINT)
    ignored = _ignored_options(args, published=found is not None, output=output)
    if ignored is not None:
        print(ignored)
        return 1
    print("\n".join(lines))
    if found is not None:
        print(f"\n{PUBLISHED_NOTE}")
    if not args.publish:
        if found is None:
            print()
            print(PREVIEW_NOTE)
        return 0
    print()
    if not blockers and scan.headers_changed:  # the scan's own finding, never the printed text
        print(
            "The published description no longer matches the image headers. It was not "
            "changed. Correct the channel names or order in the notebook, save the "
            "description, then run preprocessing again."
        )
        return 1  # a header contradiction is never a success (review of v0.10.1)
    if not blockers:
        print("Nothing to publish: the published description matches the folders.")
        return 0
    print("Not published. What is missing:")
    print("\n".join(f"  - {item}" for item in blockers))
    return 1


UNCHANGED = "Nothing changed: {path} already holds exactly this description. Nothing was written."


def _described_again(args: argparse.Namespace, scan: DatasetScan) -> int | None:
    """Return the status of a command that repeats the published fast-mode description.

    None when it states something else, or no channel list: a change is refused as before.
    The statements are checked as for a new description, with its draft; nothing is written.
    """
    if args.strict or args.channels is None:
        return None
    draft, refusals = apply_ids(draft_from_discovery(scan.discovery, scan.excluded), args.id)
    if refusals:
        return None
    result = describe_fast_dataset(
        scan,
        _statements(args),
        publish=False,
        draft=draft,
        missing_as_singleton=args.missing_as_singleton,
        **consumer_keywords(args),
    )
    if not result.unchanged:
        return None
    print(UNCHANGED.format(path=scan.output_folder / "morphobricks.toml"))
    if args.publish:
        _print_next(args, scan, result)
    return 0


def _ignored_options(args: argparse.Namespace, *, published: bool, output: Path) -> str | None:
    """Return the refusal of an option describe would ignore, or None: never silently ignored."""
    given = _fast_options_given(args)
    if published and given:  # review of v0.10.1
        return PUBLISHED_UNCHANGED.format(options=", ".join(given), output=output)
    if published and args.id:
        return ID_ONLY_NEW
    if args.rgb_header_override:
        new_fast = not published and not args.strict
        return OVERRIDE_NEEDS_CHANNELS if new_fast else OVERRIDE_ONLY_FAST
    if consumer_options_given(args):  # reached only outside the fast-mode publication
        return CONSUMER_ONLY_FAST.format(options=", ".join(consumer_options_given(args)))
    return None


def _named(args: argparse.Namespace, draft: Draft) -> Draft | None:
    """Return the draft with the IDs ``--id`` names, or None after printing every refusal."""
    if args.id and args.strict:
        print(ID_ONLY_NEW)
        return None
    named, refusals = apply_ids(draft, args.id)
    if refusals:
        print("Nothing was written. These IDs cannot be used:")
        print("\n".join(f"  - {item}" for item in refusals))
        return None
    return named


def _statements(args: argparse.Namespace) -> FastStatements:
    """Return the fast-mode statements of the command's options."""
    return FastStatements(
        channels=[c for c in (args.channels or "").split(",") if c],
        image_type=args.image_type or "",
        comparable=args.comparable,
        confirmed_on=args.confirmed_on,
        accept_ids=args.accept_ids,
        rgb_header_override=args.rgb_header_override,
    )


def _print_next(args: argparse.Namespace, scan: DatasetScan, result: DatasetDescription) -> None:
    """Print the commands to go on with, or why no one ``--axes`` fits the images."""
    answer = result.run_axes
    if answer.refused and not answer.single_planes:
        print("\n".join([NO_AXES, format_issues(answer.refused), SPLIT]))
        return
    args.missing_as_singleton = args.missing_as_singleton or answer.single_planes
    print("\n".join(next_steps(args, list(scan.excluded), result)))


def describe_fast(
    args: argparse.Namespace, scan: DatasetScan, draft: Draft, lines: list[str]
) -> int:
    """Print the fast-mode draft of a new description and publish it on ``--publish``.

    Fast mode is the default for a new description (Spec ADR 0006, FC1): one channel list for
    the experiment, the order of the tagged unit (the first in folder order). Every answer is
    the command's (:class:`.dataset_describe.FastStatements`), checked and published by
    :func:`.dataset_describe.describe_fast`, the function a Python caller's
    :func:`.dataset_describe.register_dataset` runs: every image's header is checked against the
    list before anything is written, and a contradiction lists every image
    (``R_FAST_LAYOUT_CONTRADICTION``), with nothing published.
    """
    result, refused = None, None
    try:
        result = describe_fast_dataset(
            scan,
            _statements(args),
            publish=args.publish,
            draft=draft,
            missing_as_singleton=args.missing_as_singleton,
            **consumer_keywords(args),
        )
    except (PublicationRefused, DescriptionError, ValueError) as exc:
        if not args.publish:  # only the publication's refusals are expected: never hidden
            raise
        refused = exc
    if result is None:  # publication refused: the unit and its names are still printed
        key, header_names, _ = tagged_headers(scan, draft)
    else:
        key, header_names = result.tagged_unit, result.header_names
    names = list(header_names)
    lines = [
        *lines,
        *fast_question_lines(
            draft,
            accept_ids=args.accept_ids,
            comparable=args.comparable,
            dated=args.confirmed_on is not None and valid_day(args.confirmed_on),
            named=bool(args.id),
        ),
        "",
        "Fast mode (the default; --strict for the per-unit mode): one channel list for the "
        "experiment, the order of the tagged unit "
        + ("(none)" if key is None else f"{' / '.join(key)}, header names {names}"),
    ]
    print("\n".join(lines))
    print()
    if not args.publish:
        if result is not None and _print_order(result):
            print()
        print(PREVIEW_NOTE)
        return 0
    if not _fast_published(result, refused):
        return 1
    _print_next(args, scan, result)
    return 0


NO_AXES = "No next command can be given yet: no one --axes fits all these images."
SPLIT = "Then describe each experiment again: its next commands are printed then."
SINGLE_PLANES = (
    "Some images lack dimensions that the others have. The commands below read them as having one "
    "plane along each (--missing-as-singleton). Use them only if that is right for these images."
)
"""Said before the next commands, by the run's answer on the axis roles (:mod:`.dataset_axes`)."""


def _fast_published(result: DatasetDescription | None, refused: Exception | None) -> bool:
    """Print what stopped the publication, or what was published; return whether it was."""
    if refused is not None:
        print(f"Not published: {refused}")
        return False
    if result.blockers:
        print("Not published. What is missing:")
        print("\n".join(f"  - {item}" for item in result.blockers))
        return False
    if result.description is None and result.issues:
        print("Not published: some images cannot be checked against the channel list.")
        print(format_issues(result.issues))
        return False
    if result.refusal is not None:
        print(f"Not published: {result.refusal}")
        return False
    if result.issues:
        print(format_issues(result.issues))
        if result.override_fits:
            print(OVERRIDE_CLI)
        return False
    if result.unchecked:  # every image's count and type checked, never a guessed count
        print(
            "Not published: these images could not be checked against the channel list (their "
            "header does not state the channel count, or cannot be read; name their axes, for "
            "example with the notebook or convert, and describe again):"
        )
        print("\n".join(f"  - {path}" for path in result.unchecked))
        return False
    print(
        f"Experiment description saved to {result.path}. Channels, in their stored "
        f"order: {', '.join(result.description.channel_layout.channels)}. {result.agreement}"
    )
    _print_order(result)
    if result.run_axes.single_planes:
        print(SINGLE_PLANES)
    return True


def _print_order(result: DatasetDescription) -> bool:
    """Print the warning that the headers name the channels in another order, if there is one."""
    found = [issue for issue in result.warnings if issue.code == CHANNEL_ORDER_DIFFERS]
    if found:
        print(format_issues(found))
    return bool(found)


def next_steps(
    args: argparse.Namespace, excluded: list[str], result: DatasetDescription
) -> list[str]:
    """Return the check and run commands after a publication (review P1.2), paths quoted.

    The experiment folder is the one given; ``--output`` and ``--exclude`` are kept when given.
    Z-stacks have both answers instead (:func:`_z_stack_steps`).
    """
    options = f" --output {quote_word(args.output)}" if args.output else ""
    options += "".join(f" --exclude {quote_word(path)}" for path in excluded)
    options += " --missing-as-singleton" if args.missing_as_singleton else ""
    experiment = quote_word(args.experiment)
    if result.has_z_stacks:
        return _z_stack_steps(args, excluded, result, f"{experiment}{options}")
    return [
        "Next, check the experiment and run preprocessing:",
        f"  morphobricks-preprocessing check {experiment}{options}",
        f"  morphobricks-preprocessing run {experiment}{options}",
        "If check suggests an --axes value, review it and give it to run.",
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
        clash = [issue for issue in result.warnings if issue.code != CHANNEL_ORDER_DIFFERS]
        why = [text for issue in clash for text in (issue.message, issue.action)]
        return [NO_COMMANDS, *why, SPLIT_FIRST]
    intro, keep, project, after = Z_CHOICE
    roles = f" {axes_option(result.suggested_axes.roles_string)}"
    scan = result.scan
    kept = [
        keep,
        f"  morphobricks-preprocessing check {given} --keep-z-stacks",
        f"  morphobricks-preprocessing run {given}{roles} --keep-z-stacks",
    ]
    stopped = why_no_copies(
        scan.experiment, set(scan.discovery.images) - {*excluded, *scan.excluded}
    )
    if stopped:
        by_hand = by_hand_lines(args.experiment, args.output or "", *excluded)
        return [STACKS_FOUND, *kept, f"{stopped}. {TIFF_COPIES}", HEADER_ROLES, *by_hand]
    copies = copy_folders(scan.output_folder)
    return [
        intro,
        *kept,
        project,
        *(
            f"  morphobricks-preprocessing convert {given}{roles} --project {method} "
            f"--to {quote_word(str(folder))}"
            for method, folder in copies.items()
        ),
        after,
        HEADER_ROLES,
        *by_hand_lines(args.experiment, args.output or "", *excluded, *map(str, copies.values())),
    ]


def _fast_options_given(args: argparse.Namespace) -> list[str]:
    """Return the fast-mode statements given, which only a new description can take."""
    given = {
        "--channels": args.channels is not None,
        "--image-type": args.image_type is not None,
        "--accept-ids": args.accept_ids,
        "--comparable": args.comparable,
        "--confirmed-on": args.confirmed_on is not None,
        "--missing-as-singleton": args.missing_as_singleton,
    }
    return [name for name, used in given.items() if used]


def draft_lines(draft: Draft, root: Path, *, questions: bool = True) -> list[str]:
    """Return the plain-language report of a draft.

    Its open questions are listed unless ``questions`` is False: fast mode says itself which
    of them its options leave open.
    """
    out = [
        f"Draft experiment description of {root}",
        "Drawn from the folders alone. Nothing here is confirmed: IDs below are proposals.",
        "",
        "Conditions (folder: proposal)",
    ]
    out += [
        f"  {folder}: {proposal('conditions', folder, slot.proposed, slot.confirmed)}"
        for folder, slot in sorted(draft.conditions.items())
    ]
    out += ["", "Technical repeats (folder: proposal)"]
    out += [
        f"  {folder}: {proposal('technical_repeats', folder, slot.proposed, slot.confirmed)}"
        for folder, slot in sorted(draft.technical_repeats.items())
    ]
    out += ["", "Biological repeats"]
    for group, repeat in sorted(draft.repeats.items()):
        state = f"confirmed on {repeat.confirmed_on}" if repeat.confirmed else "not confirmed"
        said = proposal("repeats", group, repeat.id.proposed, repeat.id.confirmed)
        out.append(f"  {group}: {said}; {state}")
        out += [
            f"    {m.condition} / {m.source_repeat}: {m.image_count} images" for m in repeat.members
        ]
    if draft.references:
        out += ["", "References (condition is compared against)"]
        out += [f"  {c} -> {r}" for c, r in sorted(draft.references.items())]
    if questions:
        out += question_lines(draft)
    return out


def draft_blockers(draft: Draft) -> list[str]:
    """Return everything that stops this draft from being published, in plain words."""
    return question_blockers(draft) or [NOT_IN_DRAFT]


def _folders(unit: UnitFolders) -> str:
    return f"{unit.condition} / {unit.source_repeat} / {unit.technical}"


def reconciliation_lines(rec: Reconciliation, output: Path) -> list[str]:
    """Return the plain-language comparison of the published description with the folders."""
    out = [
        f"The published description ({output / 'morphobricks.toml'}) compared with the folders.",
        "The folder structure, the image counts and the channels the image headers state are "
        "compared (no pixel is read).",
        "",
        f"{len(rec.unchanged)} acquisitions as published.",
    ]
    out += [f"  new, no ID yet: {_folders(u.folders)}" for u in rec.new]
    out += [
        HEADERS_TEXT.format(folders=_folders(u.folders))
        for u in rec.unchanged
        if CHANNELS_CHANGED in u.reasons
    ]
    out += [f"  gone, kept until you confirm: {_folders(u.folders)}" for u in rec.removed]
    for change in rec.counts:
        out.append(
            f"  {change.repeat_id} / {change.condition_id}: {change.before} images published, "
            f"{change.after} now"
        )
    for repeat, reasons in _confirm_again(rec).items():
        why = ", ".join(REASON_TEXT.get(reason, reason) for reason in reasons)
        out.append(f"  repeat {repeat} must be confirmed again: {why}")
    if not (rec.new or rec.removed or rec.counts or rec.reopened):
        out.append("  No change.")
    return out


def reconciliation_blockers(rec: Reconciliation) -> list[str]:
    """Return what stops a publication from the comparison, in plain words."""
    blockers = [
        f"{_folders(u.folders)} is new: say which repeat, condition and technical repeat it is"
        for u in rec.new
    ]
    blockers += [
        f"{_folders(u.folders)} is gone: confirm that it is removed, or restore it"
        for u in rec.with_status(Status.REMOVED)
    ]
    blockers += [f"repeat {repeat}: confirm it again" for repeat in _confirm_again(rec)]
    blockers += [
        f"{c.repeat_id} / {c.condition_id}: the image count changed ({c.before} to {c.after}); "
        "this command cannot publish it"
        for c in rec.counts
    ]
    return blockers
