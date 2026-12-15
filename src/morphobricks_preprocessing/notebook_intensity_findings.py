"""HTML of the intensity findings summarised under a run's result.

A table of issues, and what to do about each kind.

The titles and labels of each check are ``notebook_plots``'s.
"""

from __future__ import annotations

import html
from collections.abc import Callable, Mapping, Sequence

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
