"""What the report page says of the depth of Z-stacks (design ``html-report.md`` section 7a).

- :func:`copies_card`: neighbouring slices with exactly the same pixels (:mod:`.plane_copies`);
- :func:`ends_card`: objects of the masks that the first or the last slice cuts, where they are
  ``cut_objects_limit`` of a condition's objects or more; :func:`objects_lines` says it for every
  mask.

A stack is often cut on purpose, so that is told as a fact. Pure: no file is read.
"""

from __future__ import annotations

from collections import Counter

from ._report_text import texts
from .report_kit import note_html, table_html
from .report_page_model import About, Action, PageInputs
from .report_page_objects import percent_text, stack_ends
from .validation import plural

say = texts("depth")


def copies_text(inputs: PageInputs) -> str:
    """Return whether neighbouring slices are alike, in one sentence for the section."""
    copies = inputs.stacks.copies
    if copies is None:
        return say("copies_not_known")
    found = plural(len(copies), "Z-stack") if copies else say("no_z_stack")
    return say("copies_found", found=found)


def copies_card(inputs: PageInputs) -> list[Action]:
    """Return the card on Z-stacks whose neighbouring slices are the same image; none without."""
    copies, rows = inputs.stacks.copies or {}, []
    times = {f.relative_path: f.t_count for f in inputs.manifest.files}
    for path, channels in sorted(copies.items()):
        for name, c in channels.items():
            where = say("slice_pair", first=c.z + 1, second=c.z + 2)
            if times.get(path, 1) > 1:
                where += say("time_point", t=c.t + 1)
            rows.append((path, name, f"{c.same:,}", f"{c.pairs:,}", where))
    if not rows:
        return []
    stacks = plural(len(copies), "Z-stack")
    found = [c for channels in copies.values() for c in channels.values()]
    same, pairs = sum(c.same for c in found), sum(c.pairs for c in found)
    return [
        Action(
            **say("copies", stacks=stacks, same=same, pairs=pairs),
            body=table_html(
                say("copies_columns"),
                rows,
                numeric=range(2, 4),
            ),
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
    limit = inputs.limits.cut_objects_limit
    for name, conditions in stack_ends(inputs).items():
        total = sum(conditions.values(), Counter())
        shares = {c: n["cut"] / n["objects"] for c, n in conditions.items() if n["objects"]}
        if max(shares.values(), default=0) < limit:
            continue
        names.append(name)
        cut += [c for c, share in shares.items() if share >= limit]
        every.append(f"{name}, {total['cut']:,} of {total['objects']:,}")
        rows += [
            (name, inputs.condition(c), n["objects"], n["cut"], percent_text(shares[c]),
             n["first"], n["last"])
            for c, n in conditions.items() if c in shares
        ]  # fmt: skip
    if not rows:
        return []
    return [
        Action(
            **say("cut", every="; ".join(every)),
            body=table_html(
                say("cut_columns"),
                rows,
                numeric=range(2, 7),
            )  # fmt: skip
            + note_html(say("cut_note", percent=100 * limit)),
            about=About("objects_cut_by_stack", masks=tuple(names), conditions=tuple(cut)),
        )
    ]
