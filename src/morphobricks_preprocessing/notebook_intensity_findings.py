"""HTML of the intensity card's findings: a table of issues, what to do, the plain Notes section.

Normalization 0.11.0's ``info`` notes (checks that could not be made) are never shown as
warnings (owner decisions 137 and 138 of 10 December 2026). The card itself, and the titles and
labels of each check, are ``notebook_plots``'s.
"""

from __future__ import annotations

import html
from collections.abc import Callable, Iterable, Mapping, Sequence

from morphobricks_normalization.checks import MIN_REPEATS_JUDGED
from morphobricks_normalization.issues import Issue

from . import notebook_style as ui
from .notebook_options import _CHECK_LABELS


def issues_table_html(issues: Sequence[Issue], channel_name: Callable[[str], str] = str) -> str:
    """Return a table, one row per issue: check, channel, images or repeats, what was found."""
    rows = [["Check", "Channel", "Image or biological repeat", "What was found"]]
    rows += [
        [_CHECK_LABELS[i.code], channel_name(i.channel), ", ".join(i.items), i.message]
        for i in issues
    ]
    return ui.table(rows)


def actions_html(issues: Sequence[Issue], titles: Mapping[str, str]) -> list[str]:
    """Return what to do, once per code of ``titles`` (in its order) that ``issues`` have."""
    actions = []
    for code, title in titles.items():
        found = [issue for issue in issues if issue.code == code]
        if found:
            actions.append(f"<b>{html.escape(title)}</b>: {html.escape(found[0].action)}")
    return actions


def notes_html(
    notes: Sequence[Issue],
    few_repeats: Iterable[tuple[str, int]],
    titles: Mapping[str, str],
    channel_name: Callable[[str], str] = str,
) -> str:
    """Render the "Notes" section: checks that could not be made, in plain text, not as warnings.

    Each condition of ``few_repeats`` (its name and number of biological repeats, fewer than
    ``MIN_REPEATS_JUDGED``) gets one plain line first: its repeats were not compared, since cells
    are unique individuals and only biological repeats show whether a result reproduces; the
    images (fields of view) of one repeat do not count as repeats. Then the normalization
    brick's ``notes``, as a table, and what to do about each kind (``titles`` by code).
    """
    lines = [
        "Shifted repeats were not checked: this needs at least "
        f"{MIN_REPEATS_JUDGED} biological repeats. Condition '{condition}' has {count} "
        f"biological repeat{'' if count == 1 else 's'}; its images (fields of view) do not "
        "count as repeats."
        for condition, count in few_repeats
    ]
    if not (notes or lines):
        return ""
    body = "".join(f"<p style='margin:4px 0'>{html.escape(line)}</p>" for line in lines)
    if notes:
        body += issues_table_html(notes, channel_name)
        body += "".join(f"<p style='margin:4px 0'>{a}</p>" for a in actions_html(notes, titles))
    return (
        "<div class='mb-help'><b>Notes</b> (checks that could not be made; these are not "
        f"warnings){body}</div>"
    )
