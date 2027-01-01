"""The order of the folder levels: condition first, or biological repeat first.

An experiment is read as condition / biological repeat / technical repeat, or, when you say so,
as biological repeat / condition / technical repeat (owner, 1 January 2027). No folder is moved
or renamed. :func:`labels_of` is the one place where folder names become labels: everything
after it has the condition first, whatever the order on disk.

The order is stated once, when the experiment is described (``folder_order``), and kept beside the
description in the output folder (:data:`ORDER_FILENAME`), where every later step reads it. Without
that file the order is condition first. :func:`order_hint` warns when the names look like the other
order; it never changes the order.
"""

from __future__ import annotations

import os
import re
import tomllib
from collections import defaultdict
from collections.abc import Iterable, Sequence
from pathlib import Path

from morphobricks_normalization.records import LEVELS, SINGLE

from .description_file import DESCRIPTION_FILENAME
from .validation import ValidationIssue, error, told

CONDITION_FIRST, REPEAT_FIRST = "condition_first", "repeat_first"
FOLDER_ORDERS = {CONDITION_FIRST: (0, 1, 2), REPEAT_FIRST: (1, 0, 2)}
"""The level (:data:`LEVELS`) of the first, second and third folder, for each order."""
ORDER_FILENAME = "folder_order.toml"
"""The order you stated, in the output folder beside the description."""
_VERSION = 1

_MOST = 0.75
"""The share of the folders that must look alike, or hold a name, before a hint is given."""
_WORD = re.compile(r"[^\W\d_]+|\d+")
_LETTER = re.compile(r"[A-Za-z]?[\W_]*\d{0,4}")  # not Y-27632
_REPEAT_WORDS = frozenset(
    "rep reps repeat replicate biorep biorepeat biological bio br r n exp expt experiment donor "
    "patient animal mouse day d date week batch run round session jan feb mar apr may jun jul aug "
    "sep oct nov dec".split()
)
_PLACE_WORDS = frozenset(
    "tech technical techrep well dish coverslip slide section plate chamber field fov position "
    "pos image images img series stack tile scan roi".split()
)
_CONDITION_WORDS = frozenset("condition cond treatment group".split())


def labels_of(names: Sequence[str], order: str | None) -> tuple[str, str, str]:
    """Return the condition, biological repeat and technical repeat of a folder.

    Parameters
    ----------
    names
        The folder's names, from the experiment folder down; none for that folder itself.
    order
        One of :data:`FOLDER_ORDERS`; None is condition first.

    Returns
    -------
    tuple of str
        ``single`` for each level the folder does not have.
    """
    labels = [SINGLE] * len(LEVELS)
    for level, name in zip(FOLDER_ORDERS[order or CONDITION_FIRST], names, strict=False):
        labels[level] = name
    return tuple(labels)


def missing_levels(depth: int, order: str | None) -> list[str]:
    """Return the :data:`LEVELS` that a folder ``depth`` folders down does not have."""
    return [LEVELS[level] for level in FOLDER_ORDERS[order or CONDITION_FIRST][depth:]]


def check_order(order: str | None) -> str | None:
    """Return ``order``, or raise ``ValueError`` when it is not one of :data:`FOLDER_ORDERS`."""
    if order is not None and order not in FOLDER_ORDERS:
        raise ValueError(f"folder_order: {' or '.join(FOLDER_ORDERS)}, got {order!r}")
    return order


def order_text(order: str) -> str:
    """Return the text of :data:`ORDER_FILENAME`."""
    return (
        "# The order of the folders of this experiment, as you stated it.\n"
        f'version = {_VERSION}\nfolder_order = "{order}"\n'
    )


def read_order(output_folder: str | os.PathLike | None) -> str | None:
    """Return the order stated for an output folder, or None when none was stated.

    Raises
    ------
    ValueError
        When the file is not one this package writes.
    """
    path = None if output_folder is None else Path(output_folder) / ORDER_FILENAME
    if path is None or not os.path.lexists(path):
        return None
    try:
        found = tomllib.loads(path.read_text(encoding="utf-8"))
        if set(found) != {"version", "folder_order"} or found["version"] != _VERSION:
            raise ValueError("it holds other keys, or another version")
        return check_order(str(found["folder_order"]))
    except (OSError, ValueError) as problem:
        raise ValueError(f"{path} cannot be read: {problem}") from problem


def stated_order(
    output_folder: str | os.PathLike | None, order: str | None
) -> tuple[str | None, list[ValidationIssue]]:
    """Return the order to read the folders in, and why it cannot be used.

    Parameters
    ----------
    output_folder
        The output folder, which may hold the order stated before.
    order
        The order stated now; None keeps the one stated before.

    Returns
    -------
    tuple
        The order, None when none was ever stated; and an error when the file cannot be read, or
        when the experiment is already described in the other order.
    """
    check_order(order)
    try:
        before = read_order(output_folder)
    except ValueError as problem:
        action = "Put the file back as it was, or describe the experiment into a new output folder."
        return order, [error("folder_order_invalid", f"{problem}.", [ORDER_FILENAME], action)]
    now = before or CONDITION_FIRST
    if order in (None, now) or output_folder is None:
        return order or before, []
    if not os.path.lexists(Path(output_folder) / DESCRIPTION_FILENAME):
        return order, []
    return order, [
        error(
            "folder_order_differs",
            f"The experiment is already described in this output folder with the order {now}, and "
            f"{order} is asked for. Every label would change.",
            [DESCRIPTION_FILENAME],
            "Describe the experiment into a new output folder (--output) to use the other order.",
        )
    ]


def _words(name: str) -> list[str]:
    parts = re.sub(r"(?<=[a-z])(?=[A-Z])", " ", name)
    return [word.casefold() for word in _WORD.findall(parts)]


def _like_repeat(name: str) -> bool:
    """Return True for a name such as ``repeat_01``, ``N2``, ``donorA``, ``day 3`` or a date."""
    found = _words(name)
    words, numbers = [w for w in found if not w.isdigit()], [w for w in found if w.isdigit()]
    if not words:
        return len(numbers) == 3 or len(numbers) == 1 and len(numbers[0]) in (6, 8)
    if [len(w) in (6, 8) for w in numbers] == [True] and all(len(w) < 4 for w in words):
        return True  # a date with initials
    known = [w for w in words if w in _REPEAT_WORDS]
    letters = [w for w in words if w not in known]
    named = any(len(w) > 1 for w in known) or name[0].isalpha() and words[0] in known  # not 10nM
    named = named and all(len(w) == 1 for w in letters)
    return named and bool(numbers or letters)


def _like_place(name: str) -> bool:
    """Return True for a well, dish, section or field, a letter or a number: no condition."""
    return bool(set(_words(name)) & _PLACE_WORDS) or _LETTER.fullmatch(name) is not None


def _suggested(pairs: Iterable[tuple[str, str]]) -> tuple[list[str], list[str]] | None:
    """Return the repeats and the conditions when ``(outer, inner)`` names look like them."""
    inside: dict[str, set[str]] = defaultdict(set)
    for outer, inner in pairs:
        inside[inner].add(outer)
    outers = sorted({outer for found in inside.values() for outer in found})
    counted = [name.lstrip("0") for name in outers] == [str(i + 1) for i in range(len(outers))]
    alike = len(outers) if counted else sum(map(_like_repeat, outers))
    if len(outers) < 2 or alike < _MOST * len(outers):
        return None
    conditions = [
        name
        for name, found in sorted(inside.items())
        if len(found) >= max(2, _MOST * len(outers))
        and not (_like_repeat(name) or _like_place(name))
    ]
    # Names that differ by their number alone (HD01, HD02) are a series of samples, not conditions.
    stems = {name.rstrip("0123456789") for name in conditions}
    series = len(stems) < 2 and not any(set(_words(stem)) & _CONDITION_WORDS for stem in stems)
    return None if len(conditions) < 2 or series else (outers, conditions)


def _few(names: Sequence[str]) -> str:
    return ", ".join([*names[:3], *(["..."] if len(names) > 3 else [])])


def order_hint(
    folders: Iterable[Sequence[str]], order: str | None, *, asked: bool = False
) -> list[ValidationIssue]:
    """Warn when the folder names look like the other order; empty when they do not.

    Only names are compared: the folders of one level look like repeats (``repeat_01``, ``N2``, a
    day or a date), and the same other names come back in nearly all of them.

    Parameters
    ----------
    folders
        The names of each image folder, from the experiment folder down.
    order
        The order the folders are read in.
    asked
        The order was stated before, and is not asked about again.
    """
    if asked or order == CONDITION_FIRST:
        return []
    pairs = {(names[0], names[1]) for names in folders if len(names) > 1}
    swapped = order == REPEAT_FIRST
    found = _suggested((b, a) for a, b in pairs) if swapped else _suggested(pairs)
    if found is None:
        return []
    repeats, conditions = found
    first, second = (conditions, repeats) if swapped else (repeats, conditions)
    a, b = next((a, b) for a, b in sorted(pairs) if a in first and b in second)
    return [
        told(
            "folder_order_unsure",
            first,
            text="folder_order_unsure_repeat_first" if swapped else "",
            repeats=_few(repeats),
            conditions=_few(conditions),
            first=a,
            second=b,
        )
    ]


def missing_condition(leaves: Iterable, order: str | None) -> list[ValidationIssue]:
    """Refuse repeats that hold images directly beside repeats that hold conditions.

    With the repeat first, the condition can be the level that is missing. It is then missing
    everywhere: ``single`` stands for an experiment without conditions (experiment-v1 section 3.2).
    """
    leaves = list(leaves)
    lacking = [leaf.relative_path for leaf in leaves if leaf.condition == SINGLE]
    if order != REPEAT_FIRST or not lacking or len(lacking) == len(leaves):
        return []
    return [
        error(
            "condition_folder_missing",
            "Some biological repeats hold condition folders, and these hold their images directly, "
            "so the condition of those images is not known.",
            lacking,
            "Move these images into a condition folder inside their repeat, or out of the "
            "experiment folder.",
        )
    ]


__all__ = [
    "CONDITION_FIRST",
    "FOLDER_ORDERS",
    "ORDER_FILENAME",
    "REPEAT_FIRST",
    "check_order",
    "labels_of",
    "missing_condition",
    "missing_levels",
    "order_hint",
    "order_text",
    "read_order",
    "stated_order",
]
