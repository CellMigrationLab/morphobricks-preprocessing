"""The open questions ``describe`` prints, and which option answers each one (pure).

Moved from :mod:`.cli_describe` with ``--id`` (owner, 4 December 2026). A question is listed
with only the options that can answer it: ``--accept-ids`` accepts a proposal, so an ID that
cannot be proposed (``control``, ``files``) is answered by ``--id FOLDER=ID`` alone, and the
line never offers ``--accept-ids`` for it.
"""

from __future__ import annotations

from .describe_ids import needs_id
from .draft import Draft, OpenQuestion
from .draft_ids import IdKind
from .validation import plural

QUESTION_TEXT = {
    "id_pending": "choose the ID of {subject} (accept the proposal or type another)",
    "repeat_not_confirmed": (
        "confirm, only if it is true, that the samples of {subject} were prepared and acquired "
        "comparably; otherwise review the experimental grouping in the notebook. Do not confirm "
        "an incorrect experimental design"
    ),
    "confirmed_on_missing": "{subject} is confirmed but has no date: confirm it again",
}
"""What the user must do for each open question of a draft, in plain words."""


def proposal(kind: IdKind, folder: str, proposed: str | None, named: str | None = None) -> str:
    """Say what is proposed for a folder, the user's ``--id``, or why nothing is proposed."""
    if named is not None:
        return f"ID {named!r} (yours, --id)"
    if proposed is not None:
        return f"proposed ID {proposed!r}"
    return f"no ID proposed. {needs_id(kind, folder)}"


def unproposed(draft: Draft) -> dict[str, tuple[IdKind, str]]:
    """Return the ID questions with no proposal, by subject: --accept-ids cannot answer them."""
    out: dict[str, tuple[IdKind, str]] = {
        f"condition {k}": ("conditions", k)
        for k, slot in draft.conditions.items()
        if slot.proposed is None
    }
    out |= {
        f"technical repeat {k}": ("technical_repeats", k)
        for k, slot in draft.technical_repeats.items()
        if slot.proposed is None
    }
    return out | {
        f"repeat {k}": ("repeats", k) for k, rep in draft.repeats.items() if rep.id.proposed is None
    }


def _text(q: OpenQuestion, named_by: dict[str, tuple[IdKind, str]]) -> str:
    """Return one open question in words; an unproposable ID names its ``--id`` option."""
    if q.code == "id_pending" and q.subject in named_by:
        return needs_id(*named_by[q.subject])
    return QUESTION_TEXT[q.code].format(subject=q.subject)


def fast_question_lines(
    draft: Draft, *, accept_ids: bool, comparable: bool, dated: bool, named: bool
) -> list[str]:
    """Return the draft's questions the fast-mode options leave open, or say none is left.

    ``--accept-ids`` answers every ID question that has a proposal, ``--comparable`` with a
    valid ``--confirmed-on`` (``dated``) every repeat question; ``named`` says ``--id`` was
    given. The questions are listed only while some remain, each heading naming only the
    options that answer what is left.
    """
    named_by = unproposed(draft)
    questions = draft.open_questions()
    left = [
        q
        for q in questions
        if not (
            (accept_ids and q.subject not in named_by)
            if q.code == "id_pending"
            else (comparable and dated)
        )
    ]
    if not questions:
        return ["", "No question is open."]
    if not left:
        given = ["--accept-ids", "--comparable", "--confirmed-on"]
        given = ["--id", *given] if named else given
        return [
            "",
            f"The draft's {plural(len(questions), 'open question')} are answered by your "
            f"options ({', '.join(given)}).",
        ]
    return _open_lines(left, named_by)


def _open_lines(left: list[OpenQuestion], named_by: dict[str, tuple[IdKind, str]]) -> list[str]:
    """List the open questions under the options that answer them; the notebook answers all."""
    options = []
    if any(q.code == "id_pending" and q.subject in named_by for q in left):
        options.append("--id FOLDER=ID")
    if any(q.code == "id_pending" and q.subject not in named_by for q in left):
        options.append("--accept-ids")
    if any(q.code != "id_pending" for q in left):
        options.append("--comparable and --confirmed-on YYYY-MM-DD")
    out = [
        "",
        f"{plural(len(left), 'open question')} (answer them with {', '.join(options)}, "
        "or in the notebook):",
    ]
    return out + [f"  - {_text(q, named_by)}" for q in left]


def question_lines(draft: Draft, *, strict: bool = False) -> list[str]:
    """Return what the user still has to answer, one line each (no fast-mode option given).

    ``strict``: the per-acquisition mode, which only the notebook answers.
    """
    questions = draft.open_questions()
    if not questions:
        return ["", "No question is open."]
    named_by = unproposed(draft)
    if not strict:
        return _open_lines(questions, named_by)
    out = ["", f"{plural(len(questions), 'open question')} (answered by you, in the notebook):"]
    return out + [f"  - {_text(q, named_by)}" for q in questions]


def question_blockers(draft: Draft) -> list[str]:
    """Return the draft's open questions as what stops publication, in plain words."""
    named_by = unproposed(draft)
    return [_text(q, named_by) for q in draft.open_questions()]


__all__ = [
    "QUESTION_TEXT",
    "fast_question_lines",
    "proposal",
    "question_blockers",
    "question_lines",
    "unproposed",
]
