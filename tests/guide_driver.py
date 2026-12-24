"""Drive the channel step as a user does: the image types, then the guided step's rows."""

from __future__ import annotations

from collections.abc import Mapping, Sequence


def set_types(nb, types: str | Mapping = "channels") -> None:
    """Choose an image type for every folder without one (or per unit) and click Validate."""
    for layout in nb.channel_grid.layouts or nb.channel_types.layouts:
        key = layout.key
        value = types if isinstance(types, str) else types.get(key)
        if (
            layout.usable
            and value
            and (not isinstance(types, str) or not nb.channel_types.saved(key))
        ):
            nb.channel_types._chosen(layout, value)
    if not nb.type_line.apply.disabled:
        nb.type_line.apply.click()
    if nb.type_line.replace_box.layout.display != "none":
        nb.type_line.replace_yes.click()


def answer(nb, scope: str) -> None:
    """Answer the question: ``whole``, ``repeat`` or ``unit``."""
    guide = nb.channel_grid.guide
    guide.same.value = "yes" if scope == "whole" else "no"
    if scope != "whole":
        guide.narrow.value = scope


def row(nb, scope: str, *where, tags: Sequence[str | None]) -> bool:
    """Submit one row of the guided step alone (the other rows stay as they are).

    ``where`` is the row's key after its scope: a channel count, a repeat folder and a count,
    or a unit. The save and its checks are Submit's own (``notebook_channels_submit``).
    """
    from morphobricks_preprocessing.channel_scope import apart, taggable
    from morphobricks_preprocessing.notebook_channels_submit import submit

    grid = nb.channel_grid
    set_types(nb)
    answer(nb, scope)
    key = (scope, *where)
    chosen = next(r for r in grid.guide.rows if r.key == key)
    for drop, tag in zip(grid.guide.drops[key], tags, strict=True):
        drop.value = tag
    units = grid.store.answers().units
    left = [
        u
        for u in apart(taggable(grid.layouts, units))
        if scope == "whole" or (scope == "repeat" and (u.key[1], u.channels) == where)
    ]
    return submit(grid, [(chosen, tuple(tags))], left, fast=scope == "whole")


def set_row(nb, key: tuple[str, int], tags: Sequence[str]) -> bool:
    """Tag one repeat folder in every condition (one row of *Same order within each repeat*)."""
    return row(nb, "repeat", *key, tags=tags)


def tag_unit(nb, unit: tuple[str, str, str], tags: Sequence[str]) -> bool:
    """Tag one imaging unit by hand (one row of *Tag every imaging unit*)."""
    return row(nb, "unit", unit, tags=tags)


def tag_by_hand(nb, unit: tuple[str, str, str], tags: Sequence[str]) -> bool:
    """Tag one unit whatever its header says: its own row, then the override if it is listed."""
    if not tag_unit(nb, unit, tags):
        return False
    rows = nb.channel_grid.by_repeat
    if unit not in rows.listed():
        return True
    rows.override.buttons[unit].click()
    for index, tag in enumerate(tags):
        rows.override.cells[(unit, index)].value = tag
    return rows.override.confirm()


def tag_whole(nb, *lists: Sequence[str]) -> bool:
    """Tag the whole dataset: one list per channel count, then click Submit."""
    set_types(nb)
    answer(nb, "whole")
    guide = nb.channel_grid.guide
    for tags in lists:
        for drop, tag in zip(guide.drops[("whole", len(tags))], tags, strict=True):
            drop.value = tag
    return guide.submit()


def tag_rest(nb, tags: Sequence[str]) -> None:
    """Answer what is still open: the image types, then every untagged channel by its place."""
    set_types(nb)
    grid = nb.channel_grid
    if grid.complete:
        return
    if grid.guide.scope is None:
        answer(nb, "whole")
    for drops in grid.guide.drops.values():
        for index, drop in enumerate(drops):
            if drop.value is None:
                drop.value = tags[index]
    if grid.guide.rows:
        grid.guide.submit()


def tag_each(nb, tags: Sequence[str]) -> bool:
    """Tag every imaging unit in a row of its own: each header is checked for itself."""
    set_types(nb)
    answer(nb, "unit")
    for drops in nb.channel_grid.guide.drops.values():
        for drop, tag in zip(drops, tags, strict=True):
            drop.value = tag
    return nb.channel_grid.guide.submit()
