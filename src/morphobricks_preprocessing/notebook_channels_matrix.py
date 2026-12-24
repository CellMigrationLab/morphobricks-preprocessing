"""*Tag channels*, fast mode: **Every imaging unit has the same channels in the same order**.

The statement is the user's answer *Yes* on the guided step (:mod:`.notebook_channels_guide`),
saved in the draft as ``channel_layout`` and each unit's ``channels_from`` (Spec ADR 0006,
:mod:`.fast_statement`), so the published description is a fast-mode file; answered otherwise,
the draft is strict. A published file reopens in its own mode. The units that follow the
statement are the layout: those with the channel count of the first unit in folder order that
are not tagged on their own (:func:`.channel_matrix.layout_group`).
"""

from __future__ import annotations

from collections.abc import Sequence
from datetime import date
from typing import TYPE_CHECKING

from .channel_labels import UnitLayout, tags_of
from .channel_matrix import layout_group
from .draft_answers import DraftAnswers, UnitKey
from .fast_statement import published_fast, statement_changed, with_statement
from .notebook_channels_view import user_units
from .notebook_values import natural_key

if TYPE_CHECKING:
    from .notebook_channels_grid import TagGrid

Template = tuple[str | None, ...]


class TagMatrix:
    """The *same channels* statement of the tag grid: its layout, list and saved markers."""

    def __init__(self, grid: TagGrid) -> None:
        self.grid = grid
        self.templates: dict[UnitKey, Template] = {}
        """The layout's list of tags, by its first unit (this session; never saved)."""
        self.own: set[UnitKey] = set()
        """Units the user tagged on their own (this session; never saved)."""
        self.clicked: set[UnitKey] = set()
        """Units whose cells the user clicked this session: only they may become ``unit``."""
        self.marked_own: set[UnitKey] = set()
        """Units marked ``unit`` when the page opened (ADR 0006): kept, never turned back."""

    def opening(self) -> None:
        """Forget the session's lists for new units, and take the draft's own mode.

        A published file reopens in its own mode (ADR 0006, section 10), or in the one the draft
        switched it to. An unpublished draft with ``channel_layout`` is fast mode; one whose
        units hold saved tags (not colour) without it is strict and stays so (review of #546,
        F1: it was published with the first repeat's order). Any other draft keeps the mode.
        """
        self.templates, self.own = {}, set()
        answers = self.grid.store.answers()
        self.marked_own = {k for k, u in answers.units.items() if u.channels_from == "unit"}
        published = published_fast(answers)
        if published is not None:
            self.grid.same_channels = published != answers.switch_mode
        elif answers.channel_layout is not None:
            self.grid.same_channels = True
        elif any(u.image_type != "rgb" and any(u.channels) for u in answers.units.values()):
            self.grid.same_channels = False

    def owner(self, answers: DraftAnswers) -> tuple[object, str]:
        """Return what an unsubmitted choice belongs to: the draft and the published file."""
        return self.grid.by_repeat.draft_id(), answers.base_sha256

    def sync_statement(self, cells: Sequence[tuple[UnitKey, int]] = ()) -> bool:
        """Save the statement and the units' markers the mode and the tags give (ADR 0006).

        It follows the user's tags and answer, and dates a new or changed list with the day of
        that action. ``cells`` are the cells the user just clicked: their units are the user's
        tags (only such a unit may become ``unit``). True when something changed.
        """
        self.clicked.update(key for key, _ in cells)
        answers = self.grid.store.answers()
        new = self.stated(answers)
        return statement_changed(answers, new) and self.grid.store.update(new)

    def stated(
        self, answers: DraftAnswers, cells: Sequence[tuple[UnitKey, int]] = ()
    ) -> DraftAnswers:
        """Return ``answers`` with the statement and markers the mode and the tags give.

        The one computation of :meth:`sync_statement`; the guided step's Submit puts it in its
        one draft write (:mod:`.notebook_channels_submit`), so the save after it changes
        nothing. ``cells`` are the cells that write tags: their units are the user's tags.
        """
        group = self.group()
        clicked = self.clicked | {key for key, _ in cells}
        return with_statement(
            answers,
            self.grid.layouts,
            group[0] if group else None,
            self.template(group) if group else (),
            (
                self.own | self.marked_own,
                clicked | user_units(self.grid.store, "tags"),
                user_units(self.grid.store, "type"),
            ),
            ticked=self.grid.same_channels,
            day=date.today().isoformat(),
        )

    def group(self) -> tuple[UnitLayout, ...]:
        """Return the units of the layout, led by its first unit in folder order."""
        ordered = sorted(self.grid.layouts, key=lambda u: tuple(map(natural_key, u.key)))
        colour = {u.key for u in ordered if self.grid.colour(u)}
        return layout_group(ordered, colour, self.own)

    def template(self, group: Sequence[UnitLayout]) -> Template:
        """Return the layout's list of tags: as set this session, else its first unit's tags.

        The first unit's tags are kept as the list once every channel of it is tagged.
        """
        lead = group[0]
        labels = self.grid.labels  # a label taken out of the list is untagged everywhere
        tags = self.templates.get(lead.key)
        if tags is None:
            tags = tags_of(lead, self.grid.store.answers().units.get(lead.key))
            if None not in tags:
                self.templates[lead.key] = tags
        return tuple(t if t in labels else None for t in tags)


__all__ = ["TagMatrix"]
