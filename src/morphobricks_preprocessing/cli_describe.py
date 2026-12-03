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
``--comparable`` and ``--confirmed-on``, every answer is the user's, stated in the command
(:mod:`.fast_answers`), and ``--publish`` publishes a fast-mode file in one command after every
image's header was checked against the list (a contradiction lists every image,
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

from .description import Description, DescriptionError
from .description_reconcile import (
    CHANNELS_CHANGED,
    NEW_UNIT,
    REMOVED_UNIT,
    RENAMED_FOLDER,
    Reconciliation,
    Status,
    UnitFolders,
    reconcile,
)
from .description_run_text import physical_issues
from .discovery import DiscoveryResult, default_output_folder, discover_experiment
from .draft import Draft, DraftError, OpenQuestion, draft_from_discovery
from .draft_answers import DraftAnswers, description_from_draft, valid_day
from .draft_ids import IdKind, id_problems
from .fast_answers import fast_answers, tagged_unit
from .metadata import inspect_images
from .name_issues import non_nfc_folders_issue
from .physical_check import check_physical
from .reconcile_observe import observe_folders
from .report import format_issues
from .run.description_file import PublicationRefused, publish_description
from .run.description_run import load_description, without_global_channel_checks
from .run.recorded import normalise_relative_path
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
QUESTION_TEXT = {
    "id_pending": "choose the ID of {subject} (accept the proposal or type another)",
    "repeat_not_confirmed": (
        "confirm that the folders of {subject} were prepared and acquired under the same "
        "circumstances, so they are comparable"
    ),
    "confirmed_on_missing": "{subject} is confirmed but has no date: confirm it again",
}
"""What the user must do for each open question of a draft, in plain words."""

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


def add_describe_parser(commands: argparse._SubParsersAction) -> argparse.ArgumentParser:
    """Add the ``describe`` command and its options; return its parser."""
    describe = commands.add_parser(
        "describe",
        help="show the draft experiment description (proposals, open questions) in plain "
        "language; writes nothing, and confirms nothing",
    )
    describe.add_argument("experiment", help="the experiment folder")
    describe.add_argument(
        "--output",
        metavar="FOLDER",
        help="output folder holding morphobricks.toml "
        "(default: next to the experiment, <name>_MorphoBricks_Preprocessing)",
    )
    describe.add_argument(
        "--exclude",
        action="append",
        default=[],
        metavar="PATH",
        help="image to leave out, relative to the experiment folder (repeatable)",
    )
    describe.add_argument(
        "--strict",
        action="store_true",
        help="describe in the strict per-unit mode: each acquisition's channels confirmed on "
        "its own (in the notebook). Default: fast mode, one channel list for the experiment "
        "(Spec ADR 0006)",
    )
    _add_fast_options(describe)
    describe.add_argument(
        "--publish",
        action="store_true",
        help="publish the description only when no question is open and every decision is "
        "confirmed; otherwise exit with status 1 and list what is missing. Nothing is "
        "confirmed for you",
    )
    return describe


def _add_fast_options(describe: argparse.ArgumentParser) -> None:
    """Add the fast-mode statements of ``describe`` (Spec ADR 0006, :mod:`.fast_answers`)."""
    describe.add_argument(
        "--channels",
        metavar="ID,ID,...",
        help="fast mode: the channel IDs of the first acquisition in folder order (the tagged "
        "unit, named in the output), in source order C0, C1, ...; its header names are "
        "confirmed as their header names. Every acquisition is stated to have them",
    )
    describe.add_argument(
        "--image-type",
        choices=("channels", "rgb"),
        help="fast mode: the image type of the list (never inferred)",
    )
    describe.add_argument(
        "--accept-ids", action="store_true", help="fast mode: accept every proposed ID"
    )
    describe.add_argument(
        "--comparable",
        action="store_true",
        help="fast mode: every biological repeat's folders were prepared and acquired under "
        "the same circumstances (your answer, dated --confirmed-on)",
    )
    describe.add_argument(
        "--confirmed-on",
        metavar="YYYY-MM-DD",
        help="fast mode: the day of your statements (never read from the clock)",
    )
    describe.add_argument(
        "--rgb-header-override",
        action="append",
        nargs="?",
        const=True,
        default=[],
        metavar="FOLDER",
        help="fast mode, with --image-type rgb (give the experiment folder before this "
        "option, or it is taken as FOLDER): the images of this acquisition folder (relative "
        "to the experiment, for example CTRL/rep1; repeatable; without a folder: every "
        "acquisition) store R, G and B as three interleaved samples per pixel although their "
        "TIFF header does not say colour. Records rgb_header_override = true on those units, "
        "as the notebook's Image type card does; an image that is not three interleaved "
        "samples is still refused",
    )


def describe_command(args: argparse.Namespace) -> int:
    """Print the draft (or the comparison with the published description); return the status."""
    root = Path(args.experiment).resolve()
    output = Path(args.output).resolve() if args.output else default_output_folder(root)
    excluded = sorted({normalise_relative_path(path) for path in args.exclude})
    discovery = discover_experiment(root, output)
    # A description is drafted from the folders: a label that is not NFC is refused (Spec
    # experiment-v1 section 3.3), never normalized or renamed.
    issues = [*discovery.issues, *non_nfc_folders_issue(discovery.leaves)]
    if has_errors(issues):
        print(format_issues(issues))
        return 1
    if issues:
        print(format_issues(issues), end="\n\n")
    found, problems = load_description(output)
    if problems:
        print(format_issues(problems))
        return 1
    if found is not None:
        lines, blockers = _published(found.description, discovery, excluded, output)
    else:
        draft = draft_from_discovery(discovery, excluded)
        if not args.strict and args.channels is not None:
            lines = draft_lines(draft, root, questions=False)
            return describe_fast(args, draft, discovery, excluded, output, lines)
        lines, blockers = draft_lines(draft, root), draft_blockers(draft)
        if not args.strict:
            lines.append(FAST_HINT)
    if args.rgb_header_override:  # never silently ignored
        new_fast = found is None and not args.strict
        print(OVERRIDE_NEEDS_CHANNELS if new_fast else OVERRIDE_ONLY_FAST)
        return 1
    print("\n".join(lines))
    if not args.publish:
        return 0
    print()
    if not blockers and any(line.startswith("  headers changed:") for line in lines):
        print(
            "Nothing to publish: no answer is missing. The run stops until the image headers "
            "fit the published description (headers changed, above)."
        )
        return 0
    if not blockers:
        print("Nothing to publish: the published description matches the folders.")
        return 0
    print("Not published. What is missing:")
    print("\n".join(f"  - {item}" for item in blockers))
    return 1


def describe_fast(
    args: argparse.Namespace,
    draft: Draft,
    discovery: DiscoveryResult,
    excluded: list[str],
    output: Path,
    lines: list[str],
) -> int:
    """Print the fast-mode draft of a new description and publish it on ``--publish``.

    Fast mode is the default for a new description (Spec ADR 0006, FC1): one channel list for
    the experiment, the order of the tagged unit (the first in folder order). Every answer is
    the command's (:mod:`.fast_answers`); every image's header is checked against the list
    before anything is written, and a contradiction lists every image
    (``R_FAST_LAYOUT_CONTRADICTION``), with nothing published.
    """
    key = tagged_unit(draft)
    images = [image for image in discovery.images if image not in excluded]
    inspected = inspect_images(discovery.root, images)
    headers = inspected.files
    units = _image_units(discovery)
    tagged = next(
        (m for m in headers if key is not None and units.get(m.relative_path) == key), None
    )
    names = () if tagged is None else tuple(tagged.raw_channel_names)
    lines = [
        *lines,
        *_fast_question_lines(draft, args),
        "",
        "Fast mode (the default; --strict for the per-unit mode): one channel list for the "
        "experiment, the order of the tagged unit "
        + ("(none)" if key is None else f"{' / '.join(key)}, header names {list(names)}"),
    ]
    print("\n".join(lines))
    if not args.publish:
        return 0
    print()
    channels = [c for c in (args.channels or "").split(",") if c]
    override, unknown = override_units(args.rgb_header_override, discovery, draft)
    answers, blockers = fast_answers(
        draft,
        channels,
        args.image_type or "",
        names,
        accept_ids=args.accept_ids,
        comparable=args.comparable,
        confirmed_on=args.confirmed_on,
        rgb_override=override,
    )
    blockers += unknown
    if not channels:
        blockers.insert(0, "give the tagged unit's channel IDs in order (--channels)")
    if args.image_type is None:
        blockers.insert(0, "give the image type of the list (--image-type)")
    if answers is None or blockers:
        print("Not published. What is missing:")
        print("\n".join(f"  - {item}" for item in blockers))
        return 1
    # The experiment-wide channel and dimension checks are replaced by the description's own
    # (as in a described run); every other error, an unreadable header first, refuses.
    refused = [i for i in without_global_channel_checks(inspected.issues) if i.is_error]
    if refused:  # an image whose header cannot be read is never published unchecked
        print("Not published: some images cannot be checked against the channel list.")
        print(format_issues(refused))
        return 1
    return _publish_fast(draft, answers, discovery, headers, output)


def override_units(
    given: list[str | bool], discovery: DiscoveryResult, draft: Draft
) -> tuple[list[tuple[str, str, str]], list[str]]:
    """Return the units ``--rgb-header-override`` names, and every folder it names in vain.

    ``True`` (the option without a folder) names every imaging unit of the draft (an
    acquisition folder whose images are all excluded is none); a folder is an acquisition
    (leaf) folder relative to the experiment, with ``/`` (or Windows) separators.
    """
    leaves = {leaf.relative_path: leaf.labels for leaf in discovery.leaves}
    found, unknown = set(), []
    every = any(value is True for value in given)
    if every and len(given) > 1:  # a folder beside "every acquisition" is never dropped
        unknown.append(
            "--rgb-header-override is given both without a folder (every acquisition) and with "
            "folders: give one or the other"
        )
    if every:
        rows = draft.unit_rows()
        return sorted({(r.condition, r.biological_repeat, r.technical_repeat) for r in rows}), (
            unknown
        )
    for value in given:
        folder = str(value).replace("\\", "/").strip("/") or "."
        if folder in leaves:
            found.add(leaves[folder])
        else:
            unknown.append(
                f"--rgb-header-override {value}: not an acquisition folder of this experiment "
                f"(acquisition folders: {', '.join(sorted(leaves))})"
            )
    return sorted(found), unknown


def _image_units(discovery: DiscoveryResult) -> dict[str, tuple[str, str, str]]:
    """Return each image's unit key (condition, repeat, technical) from its leaf folder.

    The labels are discovery's, so a branch that stops early (``condition/image.tif``, or an
    image in the experiment folder itself) has ``single`` for its missing levels, as in the
    draft; the path is never split into levels here.
    """
    return {image: leaf.labels for leaf in discovery.leaves for image in leaf.images}


def _publish_fast(
    draft: Draft,
    answers: DraftAnswers,
    discovery: DiscoveryResult,
    headers: list,
    output: Path,
) -> int:
    """Check every image against the list, then publish; nothing is written on any refusal."""
    try:
        candidate = description_from_draft(draft, answers)
    except DraftError as exc:
        print(f"Not published: {exc}")
        return 1
    report = check_physical(candidate, discovery, headers)
    if report.issues:
        print(format_issues(physical_issues(report.issues)))
        if any(issue.override_fits for issue in report.issues):
            print(OVERRIDE_CLI)
        return 1
    if report.unchecked:  # every image's count and type checked, never a guessed count
        print(
            "Not published: these images could not be checked against the channel list (their "
            "header does not state the channel count, or cannot be read; name their axes, for "
            "example with the notebook or convert, and describe again):"
        )
        print("\n".join(f"  - {path}" for path in report.unchecked))
        return 1
    output.mkdir(parents=True, exist_ok=True)
    try:
        publication = publish_description(
            output, candidate, base_sha256="absent", write_design=True
        )
    except (PublicationRefused, DescriptionError, ValueError) as exc:
        print(f"Not published: {exc}")
        return 1
    print(
        f"Published {publication.path} in fast mode (channel list "
        f"{list(candidate.channel_layout.channels)})."
    )
    return 0


def _proposal(kind: IdKind, folder: str, slot_proposed: str | None) -> str:
    """Say what is proposed for a folder, or why nothing is."""
    if slot_proposed is not None:
        return f"proposed ID {slot_proposed!r}"
    why = ", ".join(id_problems(kind, folder))
    return f"no ID can be proposed ({why or 'in use'}): you name it"


def _fast_question_lines(draft: Draft, args: argparse.Namespace) -> list[str]:
    """Return the draft's questions the fast-mode options leave open, or say none is left.

    ``--accept-ids`` answers every ID question (a folder with no proposal is named when
    publishing), ``--comparable`` with a valid ``--confirmed-on`` every repeat question. The
    questions are listed only while some remain, so a command that answers them all never
    says that they are answered in the notebook.
    """
    dated = args.confirmed_on is not None and valid_day(args.confirmed_on)
    unproposed = _unproposed(draft)
    questions = draft.open_questions()
    left = [q for q in questions if not _answered(q, args, dated, unproposed)]
    if not questions:
        return ["", "No question is open."]
    if not left:
        return [
            "",
            f"The draft's {plural(len(questions), 'open question')} are answered by your "
            "options (--accept-ids, --comparable, --confirmed-on).",
        ]
    out = [
        "",
        f"{plural(len(left), 'open question')} (answer them with --accept-ids, --comparable "
        "and --confirmed-on YYYY-MM-DD, or in the notebook):",
    ]
    out += [f"  - {QUESTION_TEXT[q.code].format(subject=q.subject)}" for q in left]
    return out


def _unproposed(draft: Draft) -> set[str]:
    """Return the ID questions with no proposal: --accept-ids cannot answer them."""
    out = {f"condition {k}" for k, slot in draft.conditions.items() if slot.proposed is None}
    out |= {
        f"technical repeat {k}"
        for k, slot in draft.technical_repeats.items()
        if slot.proposed is None
    }
    return out | {f"repeat {k}" for k, rep in draft.repeats.items() if rep.id.proposed is None}


def _answered(q: OpenQuestion, args: argparse.Namespace, dated: bool, unproposed: set) -> bool:
    """Return whether the fast-mode options answer one open question of the draft."""
    if q.code == "id_pending":
        return args.accept_ids and q.subject not in unproposed
    return args.comparable and dated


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
        f"  {folder}: {_proposal('conditions', folder, slot.proposed)}"
        for folder, slot in sorted(draft.conditions.items())
    ]
    out += ["", "Technical repeats (folder: proposal)"]
    out += [
        f"  {folder}: {_proposal('technical_repeats', folder, slot.proposed)}"
        for folder, slot in sorted(draft.technical_repeats.items())
    ]
    out += ["", "Biological repeats"]
    for group, repeat in sorted(draft.repeats.items()):
        state = f"confirmed on {repeat.confirmed_on}" if repeat.confirmed else "not confirmed"
        out.append(f"  {group}: {_proposal('repeats', group, repeat.id.proposed)}; {state}")
        out += [
            f"    {m.condition} / {m.source_repeat}: {m.image_count} images" for m in repeat.members
        ]
    if draft.references:
        out += ["", "References (condition is compared against)"]
        out += [f"  {c} -> {r}" for c, r in sorted(draft.references.items())]
    if questions:
        out += _question_lines(draft)
    return out


def _question_lines(draft: Draft) -> list[str]:
    """Return what the user still has to answer, one line each."""
    questions = draft.open_questions()
    if not questions:
        return ["", "No question is open."]
    out = ["", f"{plural(len(questions), 'open question')} (answered by you, in the notebook):"]
    out += [f"  - {QUESTION_TEXT[q.code].format(subject=q.subject)}" for q in questions]
    return out


def draft_blockers(draft: Draft) -> list[str]:
    """Return everything that stops this draft from being published, in plain words."""
    blockers = [QUESTION_TEXT[q.code].format(subject=q.subject) for q in draft.open_questions()]
    return blockers or [NOT_IN_DRAFT]


def _published(
    published: Description, discovery: DiscoveryResult, excluded: list[str], output: Path
) -> tuple[list[str], list[str]]:
    """Compare the published description with the folders and headers; return report, blockers.

    The headers of every image to analyse are read (no pixel), so a header rewritten under the
    same files is a change here as in the notebook (:func:`.description_reopen.published_state`).
    """
    images = [image for image in discovery.images if image not in excluded]
    headers = inspect_images(discovery.root, images).files
    rec = reconcile(published, observe_folders(discovery, excluded, headers))
    return reconciliation_lines(rec, output), reconciliation_blockers(rec)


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
