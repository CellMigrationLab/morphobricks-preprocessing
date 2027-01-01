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

from .added_folders import differences, ids_there, plan_folders, write_plan
from .cli_consumer import consumer_keywords, consumer_options_given
from .cli_describe_options import add_describe_parser as add_describe_parser
from .cli_next_steps import NO_AXES, SINGLE_PLANES, SPLIT, next_steps
from .dataset_describe import (
    CHANNEL_NOT_IN_HEADER,
    CHANNEL_ORDER_DIFFERS,
    DAMAGED_CODE,
    DatasetDescription,
    FastStatements,
    tagged_headers,
)
from .dataset_describe import describe_fast as describe_fast_dataset
from .dataset_scan import REPEAT_FIRST, DatasetScan, recorded_order, scan_dataset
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
from .report import format_issues
from .run.description_file import PublicationRefused
from .validation import has_errors, plural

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
AXES_ONLY_FAST = (
    "--axes confirms the axis roles for a new fast-mode description (with --channels); the "
    "strict mode asks for them in the notebook. Nothing was written."
)
PUBLISHED_UNCHANGED = (
    "{options} would change the published description in {output}, which describe never "
    "changes; it only adds new folders. Nothing was written. To check the experiment against "
    "it, repeat the command without these options. To change it, use the notebook's step 6 "
    "(Check and save); or publish a new description into another output folder (--output)."
)
NOT_IN_DRAFT = (
    "the channels, the image type and the meaning of the masks are not part of this draft. When "
    "every acquisition has the same channels, give --channels and --image-type (and declare masks "
    "afterwards with declare-masks); otherwise answer them in the notebook"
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


SHARED_REPEATS = (
    "  The folders are read with the repeat first, so each repeat is proposed as one preparation "
    "shared by its conditions (paired). Confirm it only if that is true."
)
"""Said with the repeats of a repeat-first experiment: pairing is confirmed, never assumed."""

PREVIEW_NOTE = (
    "Preview only. No description has been saved. Your options are reflected above; the "
    "channel list and the image headers are validated when you publish (--publish)."
)
"""Said after a preview of a new description (review P1.3)."""

PUBLISHED_NOTE = (
    "This experiment already has a published description. The command displays it but does "
    "not change its channel list or experimental design. To add new folders, give the whole "
    "command that made it again, with --publish. To edit it, open the existing description in "
    "the notebook and use Check and save."
)
"""Said whenever describe shows an existing description (review P1.4)."""


def _refused(args: argparse.Namespace, scan: DatasetScan) -> bool:
    """Print what the scan found, or a plan's missing options; return True when it stops."""
    if args.planned and (args.strict or args.channels is None or not args.publish):
        print(_PLAN_NEEDS_ALL)
        return True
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
    scan = scan_dataset(
        args.experiment, args.output, exclude=args.exclude, folder_order=args.folder_order
    )
    if _refused(args, scan):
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
        lines, blockers = draft_lines(draft, root, strict=args.strict), draft_blockers(draft)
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


UNCHANGED = "Nothing changed: {path} already holds exactly this description. {kept}"


def _described_again(args: argparse.Namespace, scan: DatasetScan) -> int | None:
    """Return the status of a command that repeats the published fast-mode description.

    None when it states something else, or no channel list: a change is refused as before.
    The statements are checked as for a new description, with its draft.
    """
    if args.strict or args.channels is None:
        return None
    if scan.reconciliation is not None and scan.reconciliation.new:
        return _folders_added(args, scan)
    if args.planned:
        return _planned_alone(args, scan)
    draft = draft_from_discovery(scan.discovery, scan.excluded)
    draft, refusals = apply_ids(draft, args.id)
    if refusals:
        return None
    before = recorded_order(scan.experiment, scan.output_folder)
    result = describe_fast_dataset(
        scan,
        _statements(args),
        publish=args.publish,  # the same again publishes nothing; it keeps the folders' order
        draft=draft,
        missing_as_singleton=args.missing_as_singleton,
        **consumer_keywords(args),
    )
    if not result.unchanged:
        return None
    now = recorded_order(scan.experiment, scan.output_folder)
    kept = "Nothing was written." if now == before else "The order of the folders is now kept too."
    print(UNCHANGED.format(path=scan.output_folder / "morphobricks.toml", kept=kept))
    if args.publish:
        _print_next(args, scan, result)
    return 0


def _planned_alone(args: argparse.Namespace, scan: DatasetScan) -> int:
    """Plan folders while the description stays as it is; return the status."""
    draft = _named(args, scan.draft)
    if draft is None:
        return 1
    if differ := differences(_statements(args), draft, scan.published):
        print(_NOT_PLANNED)
        print("\n".join(f"  - {item}" for item in differ))
        return 1
    return 0 if _planned(args, scan) else 1


def _folders_added(args: argparse.Namespace, scan: DatasetScan) -> int:
    """Add the folders that joined since the publication; print what happens; return the status."""
    draft = _named(args, scan.draft)
    if draft is None:
        return 1
    lines = reconciliation_lines(scan.reconciliation, scan.output_folder)
    return describe_fast(args, scan, draft, lines)


def _planned(args: argparse.Namespace, scan: DatasetScan) -> bool:
    """Keep the planned folders beside the published description; return False when refused."""
    if not args.planned:
        return True
    found = (scan.discovery, scan.excluded, scan.draft)
    plan, problems = plan_folders(args.planned, args.id, args.confirmed_on, found)
    if problems:
        print(_NOT_PLANNED)
        print("\n".join(f"  - {item}" for item in problems))
        return False
    path = write_plan(scan.output_folder, plan)
    print(_PLANNED.format(count=plural(len(plan.folders), "planned folder"), path=path))
    print("\n".join(f"  {folder}" for folder in plan.folders))
    return True


_NOT_PLANNED = "The planned folders were not saved:"
_PLAN_NEEDS_ALL = (
    f"{_NOT_PLANNED} --planned goes with the whole command that describes the experiment "
    "(--channels, --image-type, --accept-ids, --comparable, --confirmed-on) and --publish. "
    "Nothing was written."
)
_PLANNED = (
    "{count} saved to {path}. A live session can measure their images as soon as they are saved. "
    "Before the final run, give this command again without --planned: it adds the folders and "
    "confirms their repeats."
)


def _ignored_options(args: argparse.Namespace, *, published: bool, output: Path) -> str | None:
    """Return the refusal of an option describe would ignore, or None: never silently ignored."""
    given = _fast_options_given(args)
    if published and given:  # review of v0.10.1
        return PUBLISHED_UNCHANGED.format(options=", ".join(given), output=output)
    if published and args.id:
        return ID_ONLY_NEW
    if args.strict and args.axes is not None:
        return AXES_ONLY_FAST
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
    named, refusals = apply_ids(draft, ids_there(args.id, args.planned, draft))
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
        axes=args.axes,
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
        key, header_names, *_ = tagged_headers(scan, draft)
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
    if not _fast_published(result, refused) or not _planned(args, scan):
        return 1
    _print_next(args, scan, result)
    return 0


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
        _print_order(result)
        print(format_issues(result.issues))
        if result.override_fits:
            print(OVERRIDE_CLI)
        return False
    if result.unchecked:  # every image's count and type checked, never a guessed count
        print(
            "Not published: these images could not be checked against the channel list (their "
            "header does not state the channel count, or cannot be read; if you can name their "
            "axes, describe again with --axes, for example --axes ZYX):"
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
    """Print what the headers say against the channel list, and any damaged image."""
    told = (CHANNEL_ORDER_DIFFERS, CHANNEL_NOT_IN_HEADER, DAMAGED_CODE)
    found = [issue for issue in result.warnings if issue.code in told]
    if found:
        print(format_issues(found))
    return bool(found)


def _fast_options_given(args: argparse.Namespace) -> list[str]:
    """Return the fast-mode statements given, which only a new description can take."""
    given = {
        "--channels": args.channels is not None,
        "--image-type": args.image_type is not None,
        "--accept-ids": args.accept_ids,
        "--comparable": args.comparable,
        "--confirmed-on": args.confirmed_on is not None,
        "--missing-as-singleton": args.missing_as_singleton,
        "--axes": args.axes is not None,
    }
    return [name for name, used in given.items() if used]


def draft_lines(
    draft: Draft, root: Path, *, questions: bool = True, strict: bool = False
) -> list[str]:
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
    if draft.folder_order == REPEAT_FIRST:
        out.append(SHARED_REPEATS)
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
        out += question_lines(draft, strict=strict)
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
