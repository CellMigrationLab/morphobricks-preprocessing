"""The texts a run with a published description refuses with (plain words, no reader jargon).

Each function returns a :class:`.validation.ValidationIssue` whose ``code`` is the Spec's own
code (experiment-v1 section 8), so a script can match it, and whose message and action say in
plain words what is wrong and what to do. Presentation only: which codes apply is decided by
the reader, the physical checks and the layouts, never here.
"""

from __future__ import annotations

import shlex
from collections.abc import Iterable

from .channel_plan import channel_coverage, partial_repeats
from .description import Description
from .description_layouts import (
    DeclaredLayout,
    heterogeneous_message,
    heterogeneous_units,
)
from .description_report import DescriptionIssue
from .description_rules import Code
from .fast_layout import FAST_LAYOUT_CONTRADICTION, contradiction_message
from .fast_layout import FIX as FAST_FIX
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
from .type_names import type_name
from .validation import ValidationIssue, error, warning

FIX = (
    "Open the experiment description in the notebook, correct it, publish it again, and run again."
)
_ACTIONS = {
    UNIT_NOT_FOUND: "Remove that acquisition from the description or restore its folder.",
    UNIT_NOT_DECLARED: "Add the acquisition to the description, or exclude its images.",
    MASK_TYPE_NOT_DECLARED: (
        "Declare the mask type in the description (the notebook's describe steps, or "
        "morphobricks-preprocessing declare-masks --output FOLDER --type "
        "TYPE=REPRESENTATION, where REPRESENTATION is what the mask is: instances, binary or "
        "parent_labels); or, if the run does not use it (an OME-Zarr label image of another "
        "tool, for example), skip it: declare-masks --output FOLDER --ignore TYPE; or remove "
        "its files."
    ),
}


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
        return f"The description lists {where}, but the experiment has no images there."
    if issue.code == UNIT_NOT_DECLARED:
        return f"The experiment has images in {where}, which the description does not list."
    if issue.code == MASK_TYPE_NOT_DECLARED:
        return (
            f"Masks of type {issue.detail!r} were found (in the masks folder, beside the "
            "images or as OME-Zarr label images), but are not declared in the description."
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


def physical_issue(issue: PhysicalIssue) -> ValidationIssue:
    """Return one physical check refusal as an error naming its code, unit and image."""
    paths = () if issue.path is None else (issue.path,)
    action = _ACTIONS.get(issue.code, FIX)
    if issue.code == MASK_TYPE_NOT_DECLARED:  # the type found, never a guessed representation
        typed = shlex.quote(f"{issue.detail}=REPRESENTATION")
        action = action.replace("TYPE=REPRESENTATION", typed)
        action = action.replace("--ignore TYPE", f"--ignore {shlex.quote(issue.detail)}")
    return error(issue.code, _what(issue), paths, action)


def fast_layout_issue(issues: Iterable[PhysicalIssue]) -> ValidationIssue:
    """Return the one ``R_FAST_LAYOUT_CONTRADICTION`` naming every contradicting image (ADR 0006).

    Every image of every fast unit is listed once, with its FOV key, path and every
    contradiction found in it (kind, C index, expected and found), and the action names the
    one fix: tag those units on their own, then run again.
    """
    listed = {
        (fov_text(issue), issue.path): issue.contradictions
        for issue in issues
        if issue.code == FAST_LAYOUT_CONTRADICTION
    }
    units = sorted({unit_text(i.unit) for i in issues if i.code == FAST_LAYOUT_CONTRADICTION})
    action = f"{FAST_FIX} Units: " + "; ".join(units) + "."
    if any(i.override_fits for i in issues if i.code == FAST_LAYOUT_CONTRADICTION):
        action += f" {OVERRIDE_FIX}"
    paths = [path for _, path in listed]
    return error(FAST_LAYOUT_CONTRADICTION, contradiction_message(listed), paths, action)


def fov_text(issue: PhysicalIssue) -> str:
    """Name an image's FOV key: condition, repeat and acquisition folders, then position ID."""
    unit = issue.unit
    return f"{unit.condition}/{unit.biological_repeat}/{unit.technical_repeat}/{issue.fov}"


def physical_issues(issues: Iterable[PhysicalIssue]) -> list[ValidationIssue]:
    """Return the physical refusals, every fast-mode contradiction as one issue (ADR 0006).

    One publication or run carries ``R_FAST_LAYOUT_CONTRADICTION`` at most once, with all
    images, beside every other applicable code (AQ2); the others are one issue each.
    """
    issues = list(issues)
    out = [physical_issue(i) for i in issues if i.code != FAST_LAYOUT_CONTRADICTION]
    if any(i.code == FAST_LAYOUT_CONTRADICTION for i in issues):
        out.append(fast_layout_issue(issues))
    return out


def reader_issue(issue: DescriptionIssue) -> ValidationIssue:
    """Return one reader (or file) refusal as an error with its code, table path and value."""
    code = issue.code.value
    shown = "" if issue.value is None else f" (value {issue.value!r})"
    if issue.code is Code.E_TYPE:  # the type found, which the code alone does not say
        shown = f" (value {issue.value!r}, of type {type_name(issue.value)})"
    message = (
        f"The experiment description morphobricks.toml cannot be used: {code} at "
        f"{issue.path}{shown}."
    )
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


def coverage_issues(description: Description) -> list[ValidationIssue]:
    """Return the warning listing every partially represented repeat and channel, or nothing.

    Never a refusal: the table holds what was acquired (an absent channel is blank, never zero)
    and the coverage is recorded in the manifest. A brick asked to compare or normalize such a
    channel across the repeat refuses (``A_SCOPE_INCOMPLETE``) unless the user selects and
    records the imaging units that have it. The warning counts imaging units, the refusal
    images (issue #321).
    """
    partial = partial_repeats(channel_coverage(description))
    if not partial:
        return []
    return [
        warning(
            PARTIAL_COVERAGE,
            "Some biological repeats have a channel in only some of their imaging units (partial "
            "presence). Their images are measured as acquired: the missing channel is blank in "
            "the histogram table, never zero.",
            partial,
            "No action needed for this run. Later analyses that pool such a channel over a "
            "whole repeat refuse it (A_SCOPE_INCOMPLETE) unless you choose to use only the "
            "imaging units that have it; that choice is recorded.",
        )
    ]
