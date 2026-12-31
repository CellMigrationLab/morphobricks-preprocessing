"""Validation issues: expected problems reported to the user instead of raised.

Every check in the preflight returns :class:`ValidationIssue` objects. An error
blocks processing; a warning is reported and processing continues. The
severities follow ``docs/advanced/contract.md`` §8.
"""

from __future__ import annotations

from collections.abc import Iterable, Sized
from dataclasses import dataclass
from enum import StrEnum

from ._report_text import texts


class Severity(StrEnum):
    """How serious an issue is."""

    ERROR = "error"
    """Processing is blocked until the issue is resolved."""

    WARNING = "warning"
    """Processing continues; the affected items are reported."""


@dataclass(frozen=True)
class ValidationIssue:
    """One problem found while checking an experiment.

    Attributes
    ----------
    severity
        :attr:`Severity.ERROR` blocks processing; :attr:`Severity.WARNING` does not.
    code
        Stable machine-readable identifier, e.g. ``"reserved_folder_name"``.
    message
        What happened, in plain language.
    paths
        Affected paths relative to the experiment root, with ``/`` separators.
        ``"."`` stands for the experiment root itself.
    action
        What the user can do about it.
    """

    severity: Severity
    code: str
    message: str
    paths: tuple[str, ...] = ()
    action: str = ""

    @property
    def is_error(self) -> bool:
        """True if this issue blocks processing."""
        return self.severity is Severity.ERROR

    def __str__(self) -> str:
        lines = [f"{self.severity.value.capitalize()}: {self.message}"]
        lines += [f"  - {path}" for path in self.paths]
        if self.action:
            lines.append(f"  Suggested action: {self.action}")
        return "\n".join(lines)


def error(code: str, message: str, paths: Iterable[str] = (), action: str = "") -> ValidationIssue:
    """Build an error issue; ``paths`` are stored sorted."""
    return ValidationIssue(Severity.ERROR, code, message, tuple(sorted(paths)), action)


def warning(
    code: str, message: str, paths: Iterable[str] = (), action: str = ""
) -> ValidationIssue:
    """Build a warning issue; ``paths`` are stored sorted."""
    return ValidationIssue(Severity.WARNING, code, message, tuple(sorted(paths)), action)


def told(
    code: str, paths: Iterable[str] = (), /, *, text: str = "", **values: object
) -> ValidationIssue:
    """Build the warning ``code`` with its words of ``report_text/warnings.toml``.

    ``values`` fill the places of the words; ``text`` names other words than the code's.
    """
    said = texts("warnings")(text or code, **values)
    return warning(code, said["message"], paths, said["action"])


def has_errors(issues: Iterable[ValidationIssue]) -> bool:
    """Return True if any issue blocks processing."""
    return any(issue.is_error for issue in issues)


def plural(count: int, singular: str, plural_form: str | None = None) -> str:
    """Return e.g. ``"1 file"`` or ``"3 files"`` for plain-language messages."""
    word = singular if count == 1 else (plural_form or f"{singular}s")
    return f"{count:,} {word}"


def agree(items: Sized, one: str, several: str) -> str:
    """Return the word that agrees with how many items there are.

    The one grammar helper of the brick's messages, beside :func:`plural`.

    Parameters
    ----------
    items
        The items the word is about.
    one, several
        The word for one item and for several, e.g. ``"is"`` and ``"are"``.

    Returns
    -------
    str
        ``one`` for exactly one item, ``several`` otherwise.
    """
    return one if len(items) == 1 else several


class StepRefused(ValueError):
    """What a function that does several steps in one call raises when one of them refuses.

    ``code`` is stable, ``message`` says why and ``action`` what to do (``str()`` is both);
    ``issues`` are what the checks found, when they refused.
    """

    def __init__(
        self, code: str, message: str, action: str, issues: Iterable[ValidationIssue] = ()
    ) -> None:
        self.code, self.message, self.action = code, message, action
        self.issues = tuple(issues)
        super().__init__(f"{message} {action}")


class OutputFolderNeeded(ValueError):
    r"""A drive or root folder as the experiment, and no output folder given (Windows CI).

    Such a folder (``C:\``, ``/``) has no name and no parent, so it has no default output
    folder beside it: the user has to choose one. A coded refusal (``code``), which the
    notebook's folder check reports instead of raising.
    """

    code = "output_folder_needed"

    def __init__(self, folder: object) -> None:
        super().__init__(
            f"{folder} is a drive or root folder: there is no folder next to it for the "
            "results. Choose an output folder (--output)."
        )
