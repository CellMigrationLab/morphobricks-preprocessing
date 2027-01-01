"""What a check of single images gives back: the images it names, and what it could not look at.

Every check of :mod:`.image_groups`, :mod:`.image_focus`, :mod:`.image_twice` and
:mod:`.image_channels` returns one :class:`CheckResult`; the report page words and draws it. A
result names images to look at and leaves none out. Pure.
"""

from __future__ import annotations

from collections.abc import Iterable, Mapping
from dataclasses import dataclass

NOTHING, CHECK, PARTLY, NOT_CHECKED = "ok", "check", "partial", "none"
"""The marks, kinds of :data:`.report_kit.CHIPS`: nothing to check, please check, partly checked,
not checked."""


def mark_of(found: int, checked: int, total: int) -> str:
    """Return the mark of a check or of a section of the page, the one rule for both.

    A finding wins, then what was not looked at: the tick only where every image was, with nothing
    found.
    """
    if found:
        return CHECK
    if not checked:
        return NOT_CHECKED
    return PARTLY if checked < total else NOTHING


@dataclass(frozen=True)
class Pair:
    """Where the two images of a pair are: their conditions, repeats and wells, each in order.

    ``repeats`` and ``wells`` are the folder names; an experiment without wells has "" twice.
    """

    conditions: tuple[str, str]
    repeats: tuple[str, str]
    wells: tuple[str, str]

    @property
    def rank(self) -> int:
        """0 across conditions, 1 across repeats of one, 2 across wells of one, 3 in one well."""
        levels = (self.conditions, self.repeats, self.wells)
        return next((i for i, (a, b) in enumerate(levels) if a != b), 3)


@dataclass(frozen=True)
class Flag:
    """One finding.

    Attributes
    ----------
    images
        The path of the image, the two paths of a pair, or the images of a repeat.
    channel
        The channel it is about; None for a finding about the image as a whole.
    score
        Its value: what was measured, or the likeness of a pair.
    typical, typical_score
        The image of the same group with the middle value, and that value; None without one.
    distance
        For a check against the spread of the group: how many spreads the score is from the
        other images, below 0 when it is lower. None for a check of the score itself.
    measure
        What was measured (a column of ``image_qc.csv``, or how a pair was found).
    pair
        For a pair, where its two images are.
    questions
        The questions (:data:`.image_groups.QUESTIONS`) the image stands out in.
    spots
        For a pair of one field found by its bright spots: how many are ``matched`` of those
        ``shared``, the ``share`` of the field in common, the ``turn`` in degrees and the ``shift``
        in pixels, and the channels that are ``alike`` and ``differ`` (as in
        ``discovery_report.json``).
    """

    images: tuple[str, ...]
    channel: str | None = None
    score: float | None = None
    typical: str | None = None
    typical_score: float | None = None
    distance: float | None = None
    measure: str = ""
    pair: Pair | None = None
    questions: tuple[str, ...] = ()
    spots: Mapping[str, object] | None = None


@dataclass(frozen=True)
class CheckResult:
    """What one check looked at and what it names.

    Attributes
    ----------
    code
        The stable code of the finding, as in ``report_findings.json``.
    checked, total
        The images it looked at, of all the images of the run.
    not_checked
        Why the others were not looked at: ``(reason, number of images)``, one reason an image.
        The words of a reason are in the table ``reasons`` of ``report_text/image_findings.toml``.
    limit
        The limit of the distance of a flag, or of its score where it has none.
    flags
        What it names, what to look at first in front.
    noted
        What it would name in a group too small to be sure (reason ``few_images_alone``): for
        Details, and no finding.
    loose
        The images of groups of which it would name more than half (reason ``no_standard``).
    """

    code: str
    checked: int
    total: int
    not_checked: tuple[tuple[str, int], ...] = ()
    limit: float | None = None
    flags: tuple[Flag, ...] = ()
    noted: tuple[Flag, ...] = ()
    loose: tuple[str, ...] = ()

    @property
    def mark(self) -> str:
        """The mark of the check (:func:`mark_of`)."""
        return mark_of(len(self.flags), self.checked, self.total)


def result_of(
    code: str,
    images: Iterable[str],
    reasons: Mapping[str, str],
    flags: Iterable[Flag] = (),
    limit: float | None = None,
    noted: Iterable[Flag] = (),
) -> CheckResult:
    """Return the result of a check of ``images``; ``reasons`` says why some were not looked at."""
    every = set(images)
    why = [reasons[path] for path in every if path in reasons]
    counted = tuple((reason, why.count(reason)) for reason in sorted(set(why)))
    return CheckResult(
        code, len(every) - len(why), len(every), counted, limit, tuple(flags), tuple(noted)
    )


__all__ = [
    "CHECK",
    "NOTHING",
    "NOT_CHECKED",
    "PARTLY",
    "CheckResult",
    "Flag",
    "Pair",
    "mark_of",
    "result_of",
]
