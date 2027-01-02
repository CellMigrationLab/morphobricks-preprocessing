"""Where a finding is, and how many images it is about: what stands beside it in the first list.

From the finding as data (:class:`.report_page_model.About`): the conditions, biological repeats,
channels and masks its title does not name already, then the number of images of all. Pure.
"""

from __future__ import annotations

import re
from collections.abc import Iterable, Sequence

from ._report_text import texts
from .report_page_design import named
from .report_page_model import ALL_IMAGES, NO_REPEATS, About, Action, PageInputs

say = texts("card")

NAMES = 3
"""Names of one kind said beside a finding at most."""


def images_of(inputs: PageInputs, about: About) -> set[str]:
    """Return the images a finding is about: those it names, else those of its groups."""
    files = inputs.manifest.files
    if about.images or about.within:
        return {f.relative_path for f in files} & {*about.images, *about.within}
    if about.conditions:
        return {f.relative_path for f in files if f.labels[0] in about.conditions}
    return {
        f.relative_path
        for f in files
        if any(f.relative_path == p or f.relative_path.startswith(f"{p}/") for p in about.paths)
    }


def _untold(names: Iterable[str], title: str, every: Sequence[str] = ()) -> str:
    """Return the names the title does not say; empty when they are all there are.

    A name that is a number never counts as said: it may be a number of images there.
    """
    found = list(dict.fromkeys(names))
    words = [rf"(?<!\w){re.escape(name)}(?!\w)" for name in found if not name.isdigit()]
    if set(found) >= set(every) and every or any(re.search(word, title) for word in words):
        return ""
    return named([name for name in found if name not in (ALL_IMAGES, NO_REPEATS)], NAMES)


def scope_of(inputs: PageInputs, action: Action) -> str:
    """Return where a finding is, and in how many images of the run; empty for the whole run."""
    about, files = action.about, inputs.manifest.files
    mine = images_of(inputs, about)
    within = [f.labels for f in files if f.relative_path in mine]
    conditions = [f.labels[0] for f in files if f.labels[0] in (about.conditions or ())]
    conditions = conditions or [labels[0] for labels in within]
    named_ones = about.images or about.within
    repeats = [inputs.repeat(*labels[:2]) for labels in within] if named_ones else []
    parts = [
        _untold(
            map(inputs.condition, sorted(set(conditions))),
            action.title,
            [inputs.condition(c) for c in sorted({f.labels[0] for f in files})],
        ),
        _untold(
            sorted(set(repeats)),
            action.title,
            sorted({inputs.repeat(*f.labels[:2]) for f in files}),
        ),
        _untold(about.channels, action.title),
        _untold(about.masks, action.title),
        say("images_of", n=len(mine), total=len(files)) if mine else "",
    ]
    return "; ".join(part for part in parts if part)


__all__ = ["images_of", "scope_of"]
