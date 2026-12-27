"""The texts a run with a published description refuses with (plain words, no reader jargon).

Each function returns a :class:`.validation.ValidationIssue` whose ``code`` is the Spec's own
code (experiment-v1 section 8), so a script can match it, and whose message and action say in
plain words what is wrong and what to do. Presentation only: which codes apply is decided by
the reader, the physical checks and the layouts, never here.
"""

from __future__ import annotations

from collections.abc import Iterable
from pathlib import PurePath

from .channel_plan import channel_coverage, missing_from_repeats, partial_repeats
from .description import Description
from .description_layouts import (
    DeclaredLayout,
    heterogeneous_message,
    heterogeneous_units,
)
from .description_report import DescriptionIssue
from .description_rules import Code
from .fast_layout import CHANNEL_COUNT, FAST_LAYOUT_CONTRADICTION, contradiction_message
from .physical_check import (
    CHANNEL_COUNT_MISMATCH,
    HEADER_CONTRADICTION,
    HETEROGENEOUS_LAYOUT,
    IMAGE_TYPE_CONTRADICTS_HEADER,
    MASK_TYPE_NOT_DECLARED,
    RGB_OVERRIDE_NOT_THREE_SAMPLES,
    UNIT_NOT_DECLARED,
    UNIT_NOT_FOUND,
    UNIT_NOT_HOMOGENEOUS,
    PhysicalIssue,
    UnitKey,
)
from .shell_words import by_hand_text, option_text, quote_word
from .type_names import type_name
from .validation import ValidationIssue, error, warning

FIX = (
    "Open the experiment description in the notebook, correct it, publish it again, and run again."
)
_ACTIONS = {
    UNIT_NOT_FOUND: "Restore its images, or remove that acquisition from the description.",
    UNIT_NOT_DECLARED: "Add the acquisition to the description, or exclude its images.",
}
_DECLARE = (
    "If every object has its own positive label, declare it as instance labels{where}:\n"
    "    morphobricks-preprocessing declare-masks --output {output} --type {instances}\n"
    "To skip this mask type instead:\n"
    "    morphobricks-preprocessing declare-masks --output {output} --ignore {name}\n"
    "For a foreground/background mask, use {binary} instead. For labels grouping several "
    "objects, use {parent}. Then run preprocessing again."
)
"""The undeclared mask type's fix: each representation with what it means, none guessed."""


def declare_action(mask_type: str, output_folder: str | PurePath | None = None) -> str:
    """Return how to declare or skip an undeclared mask type, its name and folder quoted."""
    where = ""
    if output_folder is None:
        where, output = " (replacing OUTPUT with your output folder)", "OUTPUT"
    else:
        output = quote_word(str(output_folder))
    return _DECLARE.format(
        where=where,
        output=output,
        instances=quote_word(f"{mask_type}=instances"),
        name=quote_word(mask_type),
        binary=quote_word(f"{mask_type}=binary"),
        parent=quote_word(f"{mask_type}=parent_labels"),
    ) + by_hand_text("" if output_folder is None else str(output_folder), mask_type)


FAST_ACTION = (
    "Review the channel order in the acquisitions listed above. Tag acquisitions separately in "
    'the notebook where their channel lists differ (channels_from = "unit"), save the '
    "description and run again."
)
"""The fix of ``R_FAST_LAYOUT_CONTRADICTION`` (experiment-v1 section 8 names it: tag those units
on their own, ``channels_from = "unit"``); the message lists every image and its unit once."""

_SHOWN = 5
"""The most images whose ``--exclude`` options an action writes out."""


def leave_out_text(paths: Iterable[str]) -> str:
    """Return how to go on without these images on the command line, with the options to paste."""
    paths = list(dict.fromkeys(paths))
    one = len(paths) == 1
    options = " ".join(option_text("--exclude", path) for path in paths)
    if len(paths) > _SHOWN:
        options, paths = "--exclude PATH   (once for each image listed)", []
    return (
        f"To go on without {'it' if one else 'them'}, add to your command:\n"
        f"    {options}\n"
        "If an acquisition then has no image left, give this to the describe command, with a new "
        "output folder (--output) when the description is already published." + by_hand_text(*paths)
    )


def count_action(paths: Iterable[str]) -> str:
    """Return what to do about images with another number of channels than described."""
    paths = list(dict.fromkeys(paths))
    what = (
        "this image was exported wrongly, export it"
        if len(paths) == 1
        else ("these images were exported wrongly, export them")
    )
    return f"If {what} again. {leave_out_text(paths)}"


OVERRIDE_FIX = (
    "Images that store R, G and B as three interleaved samples under a header that does not "
    "say colour need no own tags: declare the RGB header override on their acquisitions "
    "instead (rgb_header_override = true; the notebook's Image type card)."
)
"""The fix of a type contradiction the RGB header override would accept (RH1), said once."""


def unit_text(key: UnitKey | None) -> str:
    """Name a unit by its folders: condition, biological repeat and acquisition."""
    if key is None:
        return "the experiment"
    return (
        f"condition folder {key.condition!r}, repeat folder {key.biological_repeat!r}, "
        f"acquisition folder {key.technical_repeat!r}"
    )


def _what(issue: PhysicalIssue) -> str:
    """Say in plain words what one physical refusal found."""
    where = unit_text(issue.unit)
    if issue.code == UNIT_NOT_FOUND:
        gone = f"The description lists {where}, but the experiment has no images there to analyse"
        if not issue.left_out:
            return f"{gone}."
        more = ", ..." if len(issue.left_out) > _SHOWN else ""
        return (
            f"{gone}: every image there was left out (excluded, or damaged): "
            f"{', '.join(issue.left_out[:_SHOWN])}{more}."
        )
    if issue.code == UNIT_NOT_DECLARED:
        return f"The experiment has images in {where}, which the description does not list."
    if issue.code == MASK_TYPE_NOT_DECLARED:
        return (
            f"The mask type {issue.detail!r} was found but has not been declared. Choose how "
            "its pixel values should be interpreted."
        )
    reasons = {
        UNIT_NOT_HOMOGENEOUS: "Images of one acquisition differ in their layout",
        CHANNEL_COUNT_MISMATCH: "An image has another number of channels than described",
        HEADER_CONTRADICTION: "An image header names a channel the description does not",
        IMAGE_TYPE_CONTRADICTS_HEADER: "The image type contradicts the image header",
        RGB_OVERRIDE_NOT_THREE_SAMPLES: (
            "An image of an acquisition with rgb_header_override is not three interleaved "
            "colour samples per pixel"
        ),
    }
    image = "" if issue.path is None else f", image {issue.path!r}"
    return f"{reasons[issue.code]} in {where}{image}: {issue.detail}."


def physical_issue(
    issue: PhysicalIssue, output_folder: str | PurePath | None = None
) -> ValidationIssue:
    """Return one physical check refusal as an error naming its code, unit and image.

    ``output_folder``, when known, is named in an undeclared mask type's commands; without it
    they say OUTPUT and what to replace it with.
    """
    paths = () if issue.path is None else (issue.path,)
    action = _ACTIONS.get(issue.code, FIX)
    if issue.code == MASK_TYPE_NOT_DECLARED:  # the type found, never a guessed representation
        action = declare_action(issue.detail, output_folder)
    elif issue.left_out:
        paths = issue.left_out
        action = f"Copy or export a damaged image again. {leave_out_text(paths)}"
    elif issue.path is not None and (
        issue.code == CHANNEL_COUNT_MISMATCH
        or (issue.code == UNIT_NOT_HOMOGENEOUS and issue.c_index is None)
    ):
        action = f"{count_action(paths)}\n{FIX}"
    return error(issue.code, _what(issue), paths, action)


def fast_layout_issue(issues: Iterable[PhysicalIssue]) -> ValidationIssue:
    """Return the one ``R_FAST_LAYOUT_CONTRADICTION`` naming every contradicting image (ADR 0006).

    Every image of every fast unit is listed once, with its FOV key, path and every
    contradiction found in it (kind, C index, expected and found), and the action names the
    one fix: tag those acquisitions separately in the notebook, then run again.
    """
    listed = {
        (fov_text(issue), issue.path): issue.contradictions
        for issue in issues
        if issue.code == FAST_LAYOUT_CONTRADICTION
    }
    counted = [
        path
        for (_, path), found in listed.items()
        if any(item.kind == CHANNEL_COUNT for item in found)
    ]
    action = f"{count_action(counted)}\n{FAST_ACTION}" if counted else FAST_ACTION
    if any(i.override_fits for i in issues if i.code == FAST_LAYOUT_CONTRADICTION):
        action += f" {OVERRIDE_FIX}"
    paths = [path for _, path in listed]
    return error(FAST_LAYOUT_CONTRADICTION, contradiction_message(listed), paths, action)


def fov_text(issue: PhysicalIssue) -> str:
    """Name an image's FOV key: condition, repeat and acquisition folders, then position ID."""
    unit = issue.unit
    return f"{unit.condition}/{unit.biological_repeat}/{unit.technical_repeat}/{issue.fov}"


def physical_issues(
    issues: Iterable[PhysicalIssue], output_folder: str | PurePath | None = None
) -> list[ValidationIssue]:
    """Return the physical refusals, every fast-mode contradiction as one issue (ADR 0006).

    One publication or run carries ``R_FAST_LAYOUT_CONTRADICTION`` at most once, with all
    images, beside every other applicable code (AQ2); the others are one issue each.
    ``output_folder`` is as in :func:`physical_issue`.
    """
    issues = list(issues)
    out = [physical_issue(i, output_folder) for i in issues if i.code != FAST_LAYOUT_CONTRADICTION]
    if any(i.code == FAST_LAYOUT_CONTRADICTION for i in issues):
        out.append(fast_layout_issue(issues))
    return out


_MEANINGS = {
    Code.E_FILE_ENCODING: "is not saved as UTF-8 text",
    Code.E_TOML_SYNTAX: "is not valid TOML text",
    Code.E_DUPLICATE_KEY: "names the same entry twice",
    Code.E_SCHEMA_ID: "is not an experiment description of this format",
    Code.E_SCHEMA_VERSION_MISSING: "does not say which format version it is",
    Code.E_SCHEMA_VERSION_UNSUPPORTED: "is of a format version this release does not read",
    Code.E_TYPE: "has a value of the wrong kind",
    Code.E_UNKNOWN_FIELD: "has a field this release does not know",
    Code.E_FORBIDDEN_FIELD: "has a field that is not allowed in it",
    Code.E_MISSING_FIELD: "is missing a required field",
    Code.E_EMPTY: "has an empty list or table",
    Code.E_TEXT_EMPTY: "has an empty text",
    Code.E_ENUM: "has a value that is not one of the allowed choices",
    Code.E_DATE_FORMAT: "has a date that is not written as YYYY-MM-DD",
    Code.E_VALUE_RANGE: "has a number out of its allowed range",
    Code.E_REPEAT_UNCONFIRMED: "has a biological repeat that is not confirmed",
    Code.E_UNKNOWN_CONDITION: "refers to a condition it does not define",
    Code.E_UNKNOWN_CHANNEL: "refers to a channel it does not define",
    Code.E_REFERENCE_UNKNOWN: "compares a condition against one it does not define",
    Code.E_REFERENCE_SELF: "compares a condition against itself",
    Code.E_REFERENCE_CYCLE: "has conditions compared against each other in a circle",
}
"""What a reader code means, in plain words, after "The experiment description"."""


def _meaning(code: str) -> str:
    """Say in plain words what a reader code means (a family's meaning for the others)."""
    if code in _MEANINGS:
        return _MEANINGS[code]
    kind, _, rest = code.partition("_")  # E_ID_SYNTAX: kind E, family ID
    family = rest.partition("_")[0]
    if kind == "E" and family in {"ID", "SINGLE"}:
        return "has an identifier that is not permitted"
    if kind == "E" and family == "RGB":
        return "has colour (RGB) settings that do not agree"
    if kind == "R":
        return "differs from what was published before in a way that is not allowed"
    return "breaks one of its rules"


def reader_issue(issue: DescriptionIssue) -> ValidationIssue:
    """Return one reader (or file) refusal: its plain meaning, then its table path and code."""
    code = issue.code.value
    parts = [f"at {issue.path}"] if issue.path else []
    if issue.code is Code.E_TYPE:  # the type found, which the code alone does not say
        parts.append(f"value {issue.value!r} of type {type_name(issue.value)}")
    elif issue.value is not None:
        parts.append(f"value {issue.value!r}")
    shown = ", ".join([*parts, code])
    message = f"The experiment description (morphobricks.toml) {_meaning(code)} ({shown})."
    return error(code, message, (), FIX)


_WARNINGS = {
    Code.W_UNUSED_CHANNEL: "The label {key} is declared, but no folder's channels use it.",
    Code.W_REPEAT_MISSING_CONDITIONS: "Replicate {key} has no folder of {value}.",
    Code.W_REFERENCE_UNPAIRED: (
        "{key} and {value}, the condition it is compared against, share no replicate."
    ),
}


def reader_warning(issue: DescriptionIssue) -> ValidationIssue:
    """Return one warning of the strict reader (valid, never blocking) in plain words."""
    code = issue.code.value
    key = issue.path.partition(".")[2].strip('"')
    value = issue.value
    shown = ", ".join(map(str, value)) if isinstance(value, list | tuple) else str(value)
    text = _WARNINGS.get(issue.code, "{code} at {path}.")
    return warning(code, text.format(key=key, value=shown, code=code, path=issue.path))


def heterogeneous_issue(layouts: tuple[DeclaredLayout, ...]) -> ValidationIssue:
    """Return the refusal of an experiment whose units declare different image types."""
    action = (
        "Process the RGB and the separate-channel units as separate experiments. "
        "Units: " + "; ".join(heterogeneous_units(layouts)) + "."
    )
    return error(HETEROGENEOUS_LAYOUT, heterogeneous_message(layouts), (), action)


PARTIAL_COVERAGE = "partial_channel_coverage"
"""The run's warning naming each biological repeat with a channel in only some imaging units."""

MISSING_FROM_REPEATS = "channel_missing_from_repeats"
"""The run's warning naming each channel that whole biological repeats do not have."""


def coverage_issues(description: Description) -> list[ValidationIssue]:
    """Return the warnings about channels that not every imaging unit has, or nothing.

    ``partial_channel_coverage`` lists every repeat that has a channel in only some imaging
    units; ``channel_missing_from_repeats`` every channel that some repeats have and others do
    not have at all (owner decision of 15 December 2026).

    Never a refusal: the table holds what was acquired (an absent channel is blank, never zero)
    and the coverage is recorded in the manifest. A brick asked to compare or normalize such a
    channel across the repeat refuses (``A_SCOPE_INCOMPLETE``) unless the user selects and
    records the imaging units that have it. The warning counts imaging units, the refusal
    images (issue #321).
    """
    coverage = channel_coverage(description)
    found = []
    if partial := partial_repeats(coverage):
        text = (
            "Some biological repeats have a channel in only some of their imaging units (partial "
            "presence). Their images are measured as acquired: the missing channel is blank in "
            "the histogram table, never zero."
        )
        action = (
            "No action needed for this run. Later analyses that pool such a channel over a "
            "whole repeat refuse it (A_SCOPE_INCOMPLETE) unless you choose to use only the "
            "imaging units that have it; that choice is recorded."
        )
        found.append(warning(PARTIAL_COVERAGE, text, partial, action))
    if missing := missing_from_repeats(coverage):
        text = (
            "Some channels were not imaged in every biological repeat. The images are measured "
            "as acquired: the missing channel is blank in the histogram table, never zero."
        )
        action = (
            "Check that the channels of each folder are declared correctly. If they are, no "
            "action is needed for this run: a result about such a channel rests only on the "
            "biological repeats that have it."
        )
        found.append(warning(MISSING_FROM_REPEATS, text, missing, action))
    return found
