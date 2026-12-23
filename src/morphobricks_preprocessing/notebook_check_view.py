"""HTML pieces of the *Check and save* screen (presentation only: the words of the review).

The sentences come from :mod:`.description_review`; here they are escaped and laid out, with the
colour chips of *Your channels* and orange for what needs attention.
"""

from __future__ import annotations

import html
from collections.abc import Mapping, Sequence

from . import notebook_style as ui
from .description_candidate import CandidateCheck
from .description_reconcile import CHANNELS_CHANGED, Reconciliation, UnitFolders
from .description_removal import RemovalQuestion
from .description_review import MemberView, ReplicateView, unit_text
from .draft import OpenQuestion
from .draft_answers import UnitKey
from .notebook_channels_view import ORANGE, RGB_COLOURS, blank_chip, chip, rgb_chip
from .validation import ValidationIssue, plural

SAME_WAY = "Were these prepared and imaged the same way, so they count as one replicate?"
SAME_WAY_HELP = (
    "Look at the folders, their pictures and their channels: answer yes only if the samples of "
    "these folders were prepared and imaged under the same circumstances (the same day, the same "
    "settings). They are then one biological replicate, compared with each other."
)
QUESTION_WORDS = {
    "id_pending": "a short name is missing for {subject} (Design)",
    "repeat_not_confirmed": "{subject}: answer “same way?” above",
    "confirmed_on_missing": "{subject}: answer “same way?” again above",
    "unit_channels_missing": "the channels of {subject} are not tagged (Channels)",
    "unit_channel_untagged": "{subject} is not tagged (Channels)",
    "channel_undeclared": "the label {subject} is used but not declared (Channels)",
    "unit_image_type_unanswered": "the image type of {subject} is not answered (Channels)",
    "unit_type_not_kept": (
        "{subject}: this cannot be saved, because the experiment was saved with one image type "
        "for every folder. Your draft is kept. Give the folders their saved image type back "
        "(Channels). If that type was wrong for every folder, describe the images again with a "
        "new output folder; the run still refuses a type that the image headers contradict"
    ),
    "unit_channels_stale": (
        "the tags of {subject} were saved for another image: tag its channels again (Channels)"
    ),
    "unit_channel_count_unknown": (
        "the channels of {subject} are not known from its images: confirm the axis roles "
        "(Axes) and check that every image of it can be read and has the same number of "
        "channels"
    ),
}

NEW_TYPE_WORDS = (
    "{subject}: nothing is saved yet, and your draft is kept. Either give every folder the type "
    "{list_type} again (Channels). Or, to use another type for some or all folders, name the "
    "channels there, answer “No” to “Is the channel order the same for the whole dataset?”, tag "
    "them and Submit; but a run takes one image type only"
)
"""``unit_type_not_kept`` for an experiment that was never saved: its list can still change."""


def comparisons_html(sentences: Sequence[str]) -> str:
    """Return the comparison sentences as a list."""
    items = "".join(f"<li>{html.escape(s)}</li>" for s in sentences)
    return f"<b>What is compared</b><ul style='margin:4px 0 8px'>{items}</ul>"


def _channels(channels: Sequence[str | None], labels: Sequence[str]) -> str:
    return " ".join(
        (rgb_chip(c) if c in RGB_COLOURS else chip(c, labels)) if c else blank_chip("not tagged")
        for c in channels
    )


def member_html(
    member: MemberView, labels: Sequence[str], counts: Mapping[UnitKey, int] | None = None
) -> str:
    """Return one folder of a replicate: where, how many images, and its channels.

    ``counts`` are the channel counts of each unit's image now (as *Check and save* gates the
    save on them): tags saved for another count are not shown as the folder's channels, only
    said to be stale, as the to-do list says (``unit_channels_stale``).
    """
    name = html.escape(f"{member.condition}/{member.source_repeat}")
    lines = [f"<b>{name}</b> <span class='mb-help'>{plural(member.image_count, 'image')}</span>"]
    for unit in member.units:
        where = "" if unit.key[2] == "single" else f"{html.escape(unit.key[2])}: "
        now = None if counts is None else counts.get(unit.key)
        if unit.channels and now is not None and now != len(unit.channels):
            tags = (
                f"<span style='color:{ORANGE}'>{len(unit.channels)} tags saved for another "
                f"image (it has {now} channels now): tag its channels again</span>"
            )
        else:
            tags = _channels(unit.channels, labels) if unit.channels else blank_chip("not tagged")
        lines.append(f"<div class='mb-help'>{where}{tags}</div>")
    return "".join(lines)


def replicate_title(view: ReplicateView) -> str:
    """Return the heading of a replicate: its ID (or folder label) and shown-as name."""
    name = view.repeat_id or f"folder name {view.label}"
    shown = (
        f" <span class='mb-help'>shown as {html.escape(view.display_name)}</span>"
        if (view.display_name)
        else ""
    )
    return f"<b style='font-size:1.05em'>Replicate {html.escape(name)}</b>{shown}"


def missing_html(view: ReplicateView) -> str:
    """Say, in orange, which acquisitions lack a label others have."""
    lines = [
        f"{html.escape(unit_text(key))} has no {html.escape(label)}: an analysis of "
        f"{html.escape(label)} that includes it is refused (A_SCOPE_INCOMPLETE)."
        for key, label in view.missing
    ]
    return "".join(f"<div style='color:{ORANGE}'>{line}</div>" for line in lines)


def names_html(names: Sequence[tuple[str, Sequence[str]]]) -> str:
    """Return the short names, by kind, with the warning that they never change."""
    rows = "".join(
        f"<div><b>{html.escape(title)}:</b> {html.escape(', '.join(ids))}</div>"
        for title, ids in names
    )
    return (
        "<b>Short names</b> <span class='mb-help'>(these never change once saved; the "
        f"<i>shown as</i> names can)</span>{rows or '<div>none yet</div>'}"
    )


TODO_SHOWN = 8
"""The most missing answers listed at once on *Check and save*; the others are folded."""


def todo_html(
    questions: Sequence[OpenQuestion], extra: Sequence[str], *, new_list_type: str = ""
) -> str:
    """Return what is still to answer before saving, or nothing.

    ``new_list_type``: the channel list's image type in words, for an experiment never saved.
    """
    new = {"unit_type_not_kept": NEW_TYPE_WORDS} if new_list_type else {}
    words = {**QUESTION_WORDS, **new}
    lines = [
        words.get(q.code, "{subject}").format(
            subject=q.subject.replace("repeat ", "replicate ", 1).replace(" / single", ""),
            list_type=new_list_type,
        )
        for q in questions
    ]
    lines += list(extra)
    if not lines:
        return ""
    title = f"Still to answer before saving: {len(lines)}."
    if len(lines) <= TODO_SHOWN:
        return ui.status("warn", title, lines)
    # Every line is still there: the first ones shown, the others one click away.
    first = [html.escape(line) for line in lines[: TODO_SHOWN - 2]]
    rest = "".join(f"<li>{html.escape(line)}</li>" for line in lines[TODO_SHOWN - 2 :])
    more = (
        f"<details><summary>and {len(lines) - len(first)} more</summary><ul>{rest}</ul></details>"
    )
    return ui.status("warn", title, [*first, more], raw=True)


def _issue_lines(issues: Sequence[ValidationIssue]) -> list[str]:
    return [f"{html.escape(i.message)} ({html.escape(i.code)})" for i in issues]


def run_stop_html(check: CandidateCheck | None) -> str:
    """Return the line beside the save button when the run's checks would refuse, else "".

    Saving stays allowed (owner decision, 2026-11-10): a valid description may be saved even
    when the images contradict it or this version cannot run it, but the user is told, beside
    the button, that the run will stop and on which refusals. Nothing is said while the checks
    wait for the axis roles.
    """
    if check is None or not check.can_save or not check.run_refusals:
        return ""
    codes = [i.code for i in check.run_refusals]
    named = ", ".join(
        f"{code} ({codes.count(code)}x)" if codes.count(code) > 1 else code
        for code in dict.fromkeys(codes)
    )
    return ui.status(
        "warn",
        "You can save, but the run will stop.",
        [f"Refused: {named}.", "Each reason is listed above, with the folder it names."],
    )


def fast_block_html(check: object) -> str:
    """Return why a fast-mode description cannot be published yet, else "".

    Owner decision of 20 November 2026 (ADR 0006 section 10): in fast mode the answers are
    always saved in the draft, but publishing is refused while any image contradicts the
    channel list or is not checked against it; every reason is listed, with the fix.
    """
    reasons = () if check is None else check.fast_refusals
    if not reasons:
        return ""
    return ui.status(
        "error",
        "Not publishable in fast mode yet: every image must fit the channel list.",
        [
            *(html.escape(r) for r in reasons),
            html.escape(
                "Your answers are kept in the draft. Tag the units of these images on their own "
                "(or fix the images), then check and save again."
            ),
        ],
        raw=True,
    )


def saved_html(when: str, run_allowed: bool, roles_confirmed: bool) -> str:
    """Say that the description is saved, and that the run can start only once it can.

    The run's checks need the confirmed axis roles: before them nothing says the run can
    start, only that the axes come first.
    """
    if run_allowed:
        return ui.status("ok", f"Saved {when}. The run can start.")
    if not roles_confirmed:
        return ui.status(
            "info",
            f"Saved {when}.",
            [
                "Confirm the axis roles (step 2) first: the run's checks of the images "
                "need them, and the run waits for those checks."
            ],
        )
    return ui.status("ok", f"Saved {when}.", ["See Run for what is still to do."])


def blocked_html(
    published: CandidateCheck | None, rec: Reconciliation | None, asked: Sequence[str]
) -> str:
    """Say what already stops the run while answers are missing and the candidate is unchecked.

    A refusal is never hidden until the user acts: the run's checks of the *saved* description
    (``published``) and the header changes the folder check found (``rec``) are shown as soon as
    they are known, beside the questions still open. ``asked`` are the replicates whose "same
    way?" was asked again and is not answered yet. Returns "" when nothing stops the run but the
    missing answers.
    """
    refusals = published.run_refusals if published is not None else ()
    changed = [
        _folders(u.folders) for u in (rec.unchanged if rec else ()) if CHANNELS_CHANGED in u.reasons
    ]
    if not refusals and not changed:
        return ""
    questions = (
        "the “same way?” of "
        + ", ".join(asked)
        + " is asked again and not answered yet (the run checks only an answered description)"
        if asked
        else "answers are still missing (listed above)"
    )
    lines = [html.escape(questions)]
    if refusals:
        lines.append(
            "the run's checks refuse the saved description:<ul style='margin:2px 0'>"
            + "".join(f"<li>{line}</li>" for line in _issue_lines(refusals))
            + "</ul>"
        )
    else:
        lines.append(
            html.escape(
                "the folder check found a header contradiction: the image headers of "
                + ", ".join(changed)
                + " no longer fit the saved channels (the run's checks name each refusal once "
                "the axis roles are confirmed, step 2)"
            )
        )
    return ui.status("error", "The run is blocked by both:", lines, raw=True)


def checks_html(check: CandidateCheck | None) -> str:
    """Return what the strict reader, the run's checks and the derived CSV say."""
    if check is None:
        return ""
    if check.refusals:
        return ui.status(
            "error", "The description would be refused:", _issue_lines(check.refusals), raw=True
        )
    parts: list[str] = []
    hetero = check.heterogeneous
    if hetero is not None:
        parts.append(
            ui.status(
                "warn",
                "It can be saved, but this version cannot run it.",
                [html.escape(hetero.message), html.escape(hetero.action)],
                raw=True,
            )
        )
    elif not check.physical_run:
        parts.append(
            ui.status(
                "info", "The images are checked against it once the axis roles are confirmed."
            )
        )
    elif check.run_refusals:
        parts.append(
            ui.status(
                "error",
                "The images contradict it: the run would stop.",
                _issue_lines(check.run_refusals),
                raw=True,
            )
        )
    else:
        parts.append(
            ui.status("ok", "The images were checked by their headers.", [check.agreement])
        )
    if check.warnings:
        parts.append(
            ui.status("warn", "Valid, with warnings:", _issue_lines(check.warnings), raw=True)
        )
    changes = check.changes or ("no row changes",)
    details = (
        ui.status("ok", "The strict reader accepts the exact bytes that will be saved.")
        + "<b>experiment_design.csv</b> <span class='mb-help'>(written only when you save, from "
        "the description)</span><ul style='margin:2px 0'>"
        + "".join(f"<li>{html.escape(c)}</li>" for c in changes)
        + "</ul>"
    )
    parts.append(f"<details><summary class='mb-help'>Details</summary>{details}</details>")
    return "".join(parts)


def _folders(unit: UnitFolders) -> str:
    return unit_text((unit.condition, unit.source_repeat, unit.technical))


def changes_html(rec: Reconciliation) -> str:
    """Say in orange what changed in the folders (or their headers) since the save."""
    lines = [f"new: {_folders(u.folders)} · {plural(u.image_count or 0, 'image')}" for u in rec.new]
    lines += [f"removed: {_folders(u.folders)}" for u in rec.removed]
    lines += [
        f"{c.repeat_id} / {c.condition_id}: {c.before} images saved, {c.after} now"
        for c in rec.counts
    ]
    lines += [
        f"headers changed: {_folders(u.folders)} · its image headers no longer fit the saved "
        "channels (the run's checks say which)"
        for u in rec.unchanged
        if CHANNELS_CHANGED in u.reasons
    ]
    if not lines:
        return ""
    return ui.status(
        "warn",
        "The folders changed since the description was saved.",
        lines,
    )


def removal_text(question: RemovalQuestion) -> str:
    """Return the orange question of one removal (a whole condition, or some of its folders)."""
    folders = ", ".join(_folders(u) for u in question.units)
    what = (
        f"Every folder of {question.condition_id} is gone ({folders}): remove the condition?"
        if question.last_member
        else f"{folders} of {question.condition_id} is gone: remove it from the experiment?"
    )
    refs = (
        f" First change what {', '.join(question.referenced_by)} is compared against."
        if question.last_member and question.referenced_by
        else ""
    )
    return f"<span style='color:{ORANGE}'>{html.escape(what + refs)}</span>"


__all__ = [
    "SAME_WAY",
    "SAME_WAY_HELP",
    "blocked_html",
    "changes_html",
    "checks_html",
    "comparisons_html",
    "member_html",
    "missing_html",
    "names_html",
    "removal_text",
    "replicate_title",
    "run_stop_html",
    "saved_html",
    "todo_html",
]
