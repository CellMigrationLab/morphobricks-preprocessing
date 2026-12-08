"""The IDs ``describe --id FOLDER=ID`` names on the command line (owner, 4 December 2026; pure).

A condition, biological-repeat or technical-repeat folder whose label cannot be an ID
(``control`` and ``files`` are forbidden names, ``E_FORBIDDEN_FIELD``; experiment-v1 4.7) has
no proposal (:mod:`.draft_ids`): the user names its ID. In the notebook that is a text field;
on the command line it is ``--id control=ctrl`` (repeatable). Each ID is the user's, adopted
exactly as typed and checked with the notebook's own rules (:meth:`.draft.Draft.confirm_id`),
so the command line accepts what the notebook accepts and refuses what it refuses.

``FOLDER`` is the folder label as the draft lists it. A label that names folders of two
levels (a condition and a technical repeat both called ``a``) needs the level:
``--id condition:a=A``, ``--id repeat:a=A`` or ``--id technical:a=A``.
"""

from __future__ import annotations

import unicodedata
from collections.abc import Collection, Iterable, Sequence

from .description_rules import Code, Refusal
from .draft import Draft, DraftError
from .draft_ids import IdKind, id_problems
from .shell_words import by_hand_text, quote_word

LEVELS: dict[str, IdKind] = {
    "condition": "conditions",
    "repeat": "repeats",
    "technical": "technical_repeats",
}
"""The level prefixes of ``--id`` and the draft table each names."""
NOUNS: dict[IdKind, str] = {
    "conditions": "condition folder",
    "repeats": "biological repeat",
    "technical_repeats": "technical repeat folder",
}


_RESERVED = "This name is reserved. Choose another identifier."
_USED = "This identifier has already been used for another entry. Choose an unused identifier."
REASONS: dict[str, str] = {
    Code.E_FORBIDDEN_FIELD: _RESERVED,
    Code.E_ID_RESERVED: _RESERVED,
    Code.E_ID_SYNTAX: (
        "This identifier contains characters that are not permitted. Choose a valid identifier."
    ),
    Code.E_ID_TEXT: (
        "This identifier is empty, starts or ends with a space, or reads as a missing value "
        "(such as NA or none). Choose a valid identifier."
    ),
    Code.E_ID_NOT_NFC: (
        "This identifier contains accented characters in a form that is not permitted (not "
        "Unicode NFC). Type it again, or choose another identifier."
    ),
    Code.E_SINGLE_MISUSE: (
        "'single' is kept, in lower case, for a level without its own folder. Choose another "
        "identifier."
    ),
    Code.E_ID_CASE_COLLISION: (
        "This identifier differs from another identifier only in upper/lower case. Choose a "
        "distinct identifier."
    ),
    Refusal.R_USED_ID_REUSED: _USED,
    "id_in_use_in_draft": _USED,
    "in_use": _USED,
}
"""Why an ID is refused, in words, by the code the ID rules give (``id_problems``, the draft)."""


def reasons(codes: Iterable[str]) -> str:
    """Say why an ID is refused, each reason once, then the codes in brackets."""
    codes = tuple(dict.fromkeys(codes)) or ("in_use",)
    said = dict.fromkeys(REASONS.get(code, "This identifier is not permitted.") for code in codes)
    shown = ", ".join(code for code in codes if code != "in_use")
    text = " ".join(said)
    return f"{text[:-1]} ({shown})." if shown else text


def example_id(kind: IdKind, folder: str, used: Collection[str] = ()) -> str:
    """Return an allowed ID to show for ``folder``: ``ctrl`` for ``control``, else from its name."""
    if folder == "control":
        return "ctrl"
    base = unicodedata.normalize("NFC", folder.strip()) or "Group"
    for candidate in (base, f"{base}_1", f"{base}_2", "Group1"):
        if not id_problems(kind, candidate, used):
            return candidate
    return "Group1"


def id_option(folder: str, value: str) -> str:
    """Return the ``--id`` option that names ``folder``'s ID, quoted for the shell where needed."""
    return f"--id {quote_word(f'{folder}={value}')}"


def needs_id(kind: IdKind, folder: str, used: Collection[str] = ()) -> str:
    """Say why ``folder`` has no proposed ID and which ``--id`` names one (a concrete example)."""
    codes = id_problems(kind, folder, used)
    example = example_id(kind, folder, used)
    noun, option = NOUNS[kind], id_option(folder, example)
    if {"E_FORBIDDEN_FIELD", "E_ID_RESERVED"} & set(codes):
        why = f" because {folder!r} is reserved ({', '.join(codes)})."
    else:
        why = f". {reasons(codes)}"
    return (
        f"The {noun} {folder!r} needs another identifier{why} Keep the folder name and add "
        f"{option} (or type the ID in the notebook)."
    ) + by_hand_text(f"{folder}={example}")


def _keys(draft: Draft, kind: IdKind) -> Sequence[str]:
    """Return the labels of one level of the draft."""
    table = {
        "conditions": draft.conditions,
        "repeats": draft.repeats,
        "technical_repeats": draft.technical_repeats,
    }[kind]
    return tuple(table)


def _locate(draft: Draft, folder: str) -> list[tuple[IdKind, str]]:
    """Return the (level, label) entries ``folder`` names: a bare label, or ``level:label``."""
    found = [(kind, folder) for kind in LEVELS.values() if folder in _keys(draft, kind)]
    level, sep, label = folder.partition(":")
    if not found and sep and level in LEVELS and label in _keys(draft, LEVELS[level]):
        found = [(LEVELS[level], label)]
    return found


def apply_ids(draft: Draft, given: Sequence[str]) -> tuple[Draft, list[str]]:
    """Return the draft with every ``--id FOLDER=ID`` confirmed, and every refusal in words.

    A refusal names the option to give again; on any refusal the caller publishes nothing.
    """
    refusals: list[str] = []
    seen: dict[tuple[IdKind, str], str] = {}
    for item in given:
        folder, sep, value = item.rpartition("=")
        if not sep or not folder or not value:
            refusals.append(f"--id {item}: write it as FOLDER=ID, for example --id control=ctrl")
            continue
        found = _locate(draft, folder)
        if not found:
            known = sorted({k for kind in LEVELS.values() for k in _keys(draft, kind)})
            refusals.append(
                f"--id {item}: {folder!r} is not a condition, biological-repeat or "
                f"technical-repeat folder of this experiment (folders: {', '.join(known)})"
            )
            continue
        if len(found) > 1:
            prefixes = [p for p, kind in LEVELS.items() if (kind, folder) in found]
            levels = " or ".join(id_option(f"{p}:{folder}", value) for p in prefixes)
            refusals.append(
                f"--id {item}: the name {folder!r} occurs at more than one folder level. "
                f"Specify which level you mean: {levels}."
                + by_hand_text(*(f"{p}:{folder}={value}" for p in prefixes))
            )
            continue
        key = found[0]
        if key in seen:
            refusals.append(f"--id {item}: {folder!r} is named twice; give one ID")
            continue
        seen[key] = value
        try:
            draft = draft.confirm_id(key[0], key[1], value)
        except DraftError as exc:
            example = example_id(key[0], key[1], draft.used_ids.get(key[0], ()))
            refusals.append(
                f"--id {item}: {value!r} cannot be the ID of {NOUNS[key[0]]} {key[1]!r}. "
                f"{reasons(exc.codes)} For example: {id_option(folder, example)}"
                + by_hand_text(f"{folder}={example}")
            )
    return draft, refusals


__all__ = ["LEVELS", "REASONS", "apply_ids", "example_id", "id_option", "needs_id", "reasons"]
