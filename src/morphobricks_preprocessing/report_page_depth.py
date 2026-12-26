"""What the report page says of the depth of Z-stacks (design ``html-report.md`` section 7a).

- :func:`copies_card`: neighbouring slices with exactly the same pixels (:mod:`.plane_copies`);
- :func:`ends_card`: objects of the masks that the first or the last slice cuts, where they are
  :data:`CUT_SHARE` of a condition's objects or more; :func:`objects_lines` says it for every mask.

A stack is often cut on purpose, so that is told as a fact. Pure: no file is read.
"""

from __future__ import annotations

from collections import Counter

from .report_kit import table_html
from .report_page_design import named
from .report_page_model import About, Action, PageInputs
from .report_page_objects import percent_text, stack_ends
from .validation import plural

CUT_SHARE = 0.1
"""Share of a condition's objects cut at an end of the stack from which a card says so."""
ROWS = 20
"""Rows of a table at most; the card says how many are left out."""
SECTION = "stacks"
"""The anchor of the page's section on Z-stacks."""


def first_rows(headers: tuple[str, ...], rows: list[tuple], numeric: range) -> str:
    """Return a table of the first :data:`ROWS` rows, and how many are left out."""
    left = len(rows) - ROWS
    note = f'<p class="note">{left:,} more not listed.</p>' if left > 0 else ""
    return table_html(headers, rows[:ROWS], numeric=numeric) + note


def copies_text(inputs: PageInputs) -> str:
    """Return whether neighbouring slices are alike, in one sentence for the section."""
    copies = inputs.stacks.copies
    if copies is None:
        return (
            "Whether neighbouring slices hold exactly the same pixels is not known: run "
            "preprocessing again to see it."
        )
    found = plural(len(copies), "Z-stack") if copies else "no Z-stack"
    return (
        f"Neighbouring slices with exactly the same pixels: in {found}. Empty slices, of one "
        "single value, are not counted, and neighbouring time points are not compared."
    )


def copies_card(inputs: PageInputs) -> list[Action]:
    """Return the card on Z-stacks whose neighbouring slices are the same image; none without."""
    copies, rows = inputs.stacks.copies or {}, []
    times = {f.relative_path: f.t_count for f in inputs.manifest.files}
    for path, channels in sorted(copies.items()):
        for name, c in channels.items():
            where = f"slices {c.z + 1} and {c.z + 2}"
            if times.get(path, 1) > 1:
                where += f", time point {c.t + 1}"
            rows.append((path, name, f"{c.same:,}", f"{c.pairs:,}", where))
    if not rows:
        return []
    stacks = plural(len(copies), "Z-stack")
    found = [c for channels in copies.values() for c in channels.values()]
    same, pairs = sum(c.same for c in found), sum(c.pairs for c in found)
    return [
        Action(
            "check",
            f"Neighbouring slices are the same image in {stacks}",
            f"In {stacks}, {same:,} of {pairs:,} slices have exactly the pixels of the slice "
            "before, all channels counted. Two recordings differ at least by the noise of the "
            "camera, so one slice is a copy of the other: the focus may not have moved, or a "
            "program wrote or filled in the slice twice. Images without noise, such as "
            "simulated or strongly processed ones, can also be alike.",
            (
                "Open the Z-stack in the microscope's software or in Fiji and go through these "
                "slices: does the picture change?",
                "If the slices are copies, do not measure depth or volume there. Export the "
                "images again from the original files, if you have them.",
            ),
            first_rows(
                ("Z-stack", "channel", "slices like the one before", "of", "first"),
                rows,
                range(2, 4),
            ),
            (SECTION,),
            f"copied slices in {stacks}",
            about=About(
                "same_slice_twice",
                images=tuple(copies),
                channels=tuple(name for channels in copies.values() for name in channels),
            ),
        )
    ]


def ends_card(inputs: PageInputs) -> list[Action]:
    """Return the card on objects cut at the ends of the stacks; none where they are few."""
    rows, names, every, cut = [], [], [], []
    for name, conditions in stack_ends(inputs).items():
        total = sum(conditions.values(), Counter())
        shares = {c: n["cut"] / n["objects"] for c, n in conditions.items() if n["objects"]}
        if max(shares.values(), default=0) < CUT_SHARE:
            continue
        names.append(name)
        cut += [c for c, share in shares.items() if share >= CUT_SHARE]
        every.append(f"{name}: {total['cut']:,} of {total['objects']:,}")
        rows += [
            (name, inputs.condition(c), n["objects"], n["cut"], percent_text(shares[c]),
             n["first"], n["last"])
            for c, n in conditions.items() if c in shares
        ]  # fmt: skip
    if not rows:
        return []
    return [
        Action(
            "check",
            f"The first or last slice cuts objects: {'; '.join(every)}",
            "These objects of the masks are on the first or the last slice, so the rest of them "
            "may lie outside the Z-stack. This is normal when a part of a thicker sample was "
            "imaged on purpose. Their volume and height are then too small. Labels are counted: "
            "the numbers are right only if an object keeps its label from slice to slice.",
            (
                "Look whether the share is alike in the conditions: if not, volumes differ for "
                "that reason alone.",
                "Where volume or shape matters, leave these objects out. What does not need the "
                "whole object, such as the mean brightness, can be kept with care.",
                "To have whole objects, image more slices above and below next time.",
            ),
            first_rows(
                (
                    "mask",
                    "condition",
                    "objects",
                    "on either",
                    "share",
                    "on the first slice",
                    "on the last slice",
                ),
                rows,
                range(2, 7),
            )  # fmt: skip
            + f'<p class="note">Shown from {percent_text(CUT_SHARE)} of the objects of a '
            "condition; this limit is provisional. Every time point is counted.</p>",
            ("masks",),
            f"{named(names)} cut by the first or last slice",
            about=About("objects_cut_by_stack", masks=tuple(names), conditions=tuple(cut)),
        )
    ]
