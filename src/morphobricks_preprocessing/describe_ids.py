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

from collections.abc import Sequence

from .draft import Draft, DraftError
from .draft_ids import IdKind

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


def id_option(folder: str, value: str = "<ID>") -> str:
    """Return the ``--id`` option that names ``folder``'s ID (``<ID>`` as a placeholder)."""
    return f"--id {folder}={value}"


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
            refusals.append(f"--id {item}: {folder!r} names folders of two levels: give {levels}")
            continue
        key = found[0]
        if key in seen:
            refusals.append(f"--id {item}: {folder!r} is named twice; give one ID")
            continue
        seen[key] = value
        try:
            draft = draft.confirm_id(key[0], key[1], value)
        except DraftError as exc:
            refusals.append(
                f"--id {item}: {value!r} cannot be the ID of {NOUNS[key[0]]} {key[1]} "
                f"({', '.join(exc.codes) or exc}); give an allowed ID: {id_option(folder)}"
            )
    return draft, refusals


__all__ = ["LEVELS", "apply_ids", "id_option"]
