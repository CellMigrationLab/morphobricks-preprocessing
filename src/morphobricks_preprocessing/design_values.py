"""The values of ``experiment_design.csv``: its header, booleans, counts and dates.

The rules both design readers share (``docs/advanced/contract.md`` §12, §16): a header names
every column once (issue #83: a column named twice would leave a reader to choose one
value, silently), ``control`` and ``confirmed`` are booleans, the counts whole numbers
of at least 0 and ``confirmed_on`` a date in :data:`DATE_FORMAT`. Nothing here reads
files; :mod:`.design` reads them and re-exports :class:`DesignFormatError`.
"""

from __future__ import annotations

import datetime
import unicodedata
from collections.abc import Iterable

from .type_names import type_name

DATE_FORMAT = "YYYY-MM-DD"
"""The form of ``confirmed_on``: an ISO 8601 calendar date, e.g. ``2026-10-26``."""

_TRUE = frozenset({"true", "yes", "1"})
_FALSE = frozenset({"false", "no", "0", ""})


class DesignFormatError(ValueError):
    """Raised when a file is not an experiment design this version can read."""


def check_header(columns: Iterable[str], name: str) -> None:
    """Refuse a header that names a column twice, or has a column without a name.

    Names are compared ignoring case and outer whitespace, so ``repeat_group`` and
    `` Repeat_Group`` are the same column: no reader chooses between two values.
    Invisible format characters (a byte-order mark or zero-width space inside the file,
    Unicode category ``Cf``) are ignored too: a column that looks like ``condition`` is
    ``condition``.

    Parameters
    ----------
    columns
        The header's column names, in order.
    name
        The file's name, for the message.

    Raises
    ------
    DesignFormatError
        Naming the column and both positions, or the position of the unnamed column.
    """
    seen: dict[str, tuple[int, str]] = {}
    for number, column in enumerate(columns, start=1):
        key = _visible(column).strip().casefold()
        if not key:
            raise DesignFormatError(
                f"{name}: column {number} of the header has no name. Name it or delete it."
            )
        first_number, first = seen.setdefault(key, (number, column))
        if first_number != number:
            spelled = "" if first == column else f", the second written {column!r}"
            raise DesignFormatError(
                f"{name}: the header names the column {first!r} twice (columns "
                f"{first_number} and {number}{spelled}), so it is not clear which value "
                "to read. Delete one of the two columns."
            )


def _visible(text: str) -> str:
    """Return ``text`` without invisible format characters (Unicode category ``Cf``)."""
    return "".join(ch for ch in text if unicodedata.category(ch) != "Cf")


def shown_value(value: str, limit: int = 40) -> str:
    """Return ``value`` quoted for a message, shortened when it is very long (#411)."""
    if len(value) <= limit:
        return repr(value)
    return f"{value[:limit]!r}... ({len(value):,} characters)"


# The most digits a count may have: far above any image or repeat count, and checked before
# ``int()`` is called, so no count depends on Python's integer-string limit (#411).
MAX_COUNT_DIGITS = 18


def _check_count_length(value: str, column: str, where: str) -> None:
    """Refuse a count of more than :data:`MAX_COUNT_DIGITS` digits, before it is converted."""
    digits = sum(character.isdigit() for character in value)
    if digits > MAX_COUNT_DIGITS:
        raise DesignFormatError(
            f"{where}: {column} {shown_value(value)} has {digits:,} digits; a count has at "
            f"most {MAX_COUNT_DIGITS}."
        )


def check_strict_count(value: str, column: str, where: str) -> None:
    """Refuse a count that is not a whole number of at least 0, written without a leading zero.

    The check is lexical and bounded (:data:`MAX_COUNT_DIGITS`), never ``int()`` (#411).

    Raises
    ------
    DesignFormatError
        Naming the line and column (``where``, ``column``) and the value, shortened.
    """
    if not (value.isascii() and value.isdigit() and (value == "0" or value[0] != "0")):
        raise DesignFormatError(
            f"{where}: {column} must be a whole number of at least 0, not {shown_value(value)}."
        )
    _check_count_length(value, column, where)


def parse_bool(value: str, column: str, where: str) -> bool:
    """Return a ``control`` or ``confirmed`` value: true/false, yes/no, 1/0 in any case.

    Raises
    ------
    DesignFormatError
        For any other value, naming the line and column (``where``, ``column``).
    """
    lowered = value.lower()
    if lowered in _TRUE:
        return True
    if lowered in _FALSE:
        return False
    raise DesignFormatError(f"{where}: {column} must be true or false, not {value!r}.")


def parse_count(value: str, column: str, where: str) -> int:
    """Return a count: a whole number of at least 0, or 0 for an empty value.

    Raises
    ------
    DesignFormatError
        For anything else, naming the line and column (``where``, ``column``).
    """
    if not value:
        return 0
    _check_count_length(value, column, where)
    try:
        number = int(value)
    except ValueError:
        raise DesignFormatError(
            f"{where}: {column} must be a whole number, not {shown_value(value)}."
        ) from None
    if number < 0:
        raise DesignFormatError(f"{where}: {column} must not be negative.")
    return number


def is_date(value: str) -> bool:
    """Return True if ``value`` is a calendar date written as :data:`DATE_FORMAT`."""
    if len(value) != len(DATE_FORMAT) or value[4] != "-" or value[7] != "-":
        return False
    try:
        datetime.date.fromisoformat(value)
    except ValueError:
        return False
    return True


_TEXT, _BOOL, _COUNT = "text", "True or False", "a whole number of at least 0"
_TYPES = (
    *((c, _TEXT) for c in ("condition", "biological_repeat", "repeat_group", "confirmed_on")),
    *((c, _BOOL) for c in ("control", "confirmed")),
    *((c, _COUNT) for c in ("image_count", "technical_repeat_count")),
)
"""Each ``DesignRow`` column with the exact type it must hold, as a message says it."""


def type_faults(row: object) -> list[tuple[str, str]]:
    """Return ``(column, message)`` for each value of ``row`` of the wrong type (#410).

    A value is wrong when it has not its exact type, or is a count below 0.

    Exact types (``type(x) is ...``): a ``bool`` is not a count and ``1`` or ``"false"`` is
    not a ``control``; nothing is converted by truthiness or by ``str``.
    """
    faults = []
    for column, expected in _TYPES:
        value = getattr(row, column)
        right = {_TEXT: str, _BOOL: bool, _COUNT: int}[expected]
        if type(value) is not right:
            article = "a text" if expected == _TEXT else expected
            faults.append((column, f"{column} must be {article}, not {_found(value)}"))
        elif expected == _COUNT and value < 0:
            faults.append((column, f"{column} must be {expected}, not {value!r}"))
    return faults


def wrong_types(row: object) -> list[tuple[str, str]]:
    """Return ``(column, expected type)`` for each column of ``row`` with a type fault."""
    expected = dict(_TYPES)
    return [(column, expected[column]) for column, _ in type_faults(row)]


def _found(value: object) -> str:
    """Return a value and its type for a message, e.g. ``'false' (of type str)``."""
    return f"{value!r} (of type {type_name(value)})"
