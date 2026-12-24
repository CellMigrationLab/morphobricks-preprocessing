"""*Tag channels*: the imaging units a Submit refused, until the user acts on each.

Submit (:mod:`.notebook_channels_submit`) checks each unit's header against its row: a unit
whose header contradicts it is listed with the contradiction and not filled, never guessed. A
unit set from colour (RGB) to separate channels is listed too, whatever its history, until its
channels are confirmed (issue #430, :func:`.channel_answers.with_type`). A listed unit leaves
the list only by an explicit action on that unit: its editor's Confirm, a one-click
confirmation, or a Submit whose row fills it. A header or aliases that fit later never release
it, and only a unit removed from the folder drops its record. While any unit is listed the
description is not published (:meth:`RepeatRows.listed`).
"""

from __future__ import annotations

import html
from collections.abc import Mapping, Sequence
from dataclasses import replace
from typing import TYPE_CHECKING

import ipywidgets as widgets

from . import notebook_style as ui
from .channel_labels import tags_of
from .channel_matrix import difference_text, differences
from .draft_answers import DraftAnswers
from .notebook_channels_memory import Refusal, ReviewMemory
from .notebook_channels_override import OverrideEditor
from .notebook_channels_view import unit_name
from .repeat_review import TagReview
from .repeat_tags import (
    override_holds,
    recount,
    relapsed,
    repeat_apart,
    repeat_groups,
    repeat_lead,
)

if TYPE_CHECKING:
    from .channel_labels import UnitLayout
    from .draft_answers import UnitKey
    from .notebook_channels_grid import TagGrid


class RepeatRows(ReviewMemory):
    """The refused units and their confirmations, listed under the guided step."""

    def __init__(self, grid: TagGrid) -> None:
        self.grid = grid
        self.box = widgets.VBox()
        self.refused: dict[UnitKey, Refusal] = {}
        """Units a Submit did not fill: the contradiction, the unit, its row's first unit and tags.

        The first unit is None for a unit whose images disagree (:func:`.repeat_tags.repeat_apart`).
        Whether one is still listed is read from its persisted confirmation only
        (:meth:`_released`), never from aliases or headers that fit later. A unit leaves this
        record after a Submit that filled it, or when it is removed from the folder
        (:meth:`reconcile`).
        """
        self.override = OverrideEditor(self)
        """The per-unit override of a listed unit (:mod:`.notebook_channels_override`)."""
        self.draft: object = None
        """Which draft the record above belongs to (:meth:`other_draft`); None before the first."""
        self.unsaved = False
        """True while the last save of the review was refused (retried at the next change)."""
        self.staged: dict[UnitKey, Refusal] | None = None
        """A Submit's refusals while its one write is made; memory only once it succeeded."""
        self.seen: TagReview | None = None
        """The draft's review as memory last took or wrote it (:meth:`sync`, review as)."""
        self.notice = ""
        """A one-shot message of the last click (shown once, then cleared)."""
        self.message = ""
        """What is said now: the last notice and every unit still listed."""

    def listed(self) -> dict[UnitKey, str]:
        """Return the units still listed: refused by a row, and not released by an action on them.

        A refused unit is listed until the user acts on THAT unit: its editor's Confirm,
        **Confirm the same tags** or **Confirm all N like it**, each recorded as its confirmation
        in the draft (:meth:`_released`), or a Submit that fills it. Tags that fit its
        header only because another unit saved matching aliases, or because its header changed,
        never release it; a confirmation lapses when its tags or its own header names change. A
        unit in no row (colour, with channels R, G and B, or unusable) is not listed while it is
        so: there are no channel tags to confirm, and its refusal is kept (:meth:`reconcile`) to
        list it again once it is back in a row. A unit whose images disagree stays listed while
        they do: no tags make it one header. Nothing is listed from the memory of another draft
        (the notebook was pointed elsewhere and the grid is not open on it yet). Read from the
        draft's review (:meth:`sync`), never from memory behind it.
        """
        if self.other_draft():
            return {}
        self.sync()
        answers = self.grid.store.answers()
        out = {}
        current = {u.key: u for g in self._rows().values() for u in g}
        for key, refusal in self.refused.items():
            layout = current.get(key)  # the unit as read now, never as at the click
            if layout is None:
                continue  # gone (dropped by :meth:`reconcile`), or colour or unusable now
            if not self._released(key, layout, answers):
                lapsed = relapsed(self.override.confirmed.get(key), layout)
                unread = UNCONFIRMED if refusal.tags else RETYPED
                out[key] = refusal.text or (RELAPSED if lapsed else unread)
        return out

    def _released(self, key: UnitKey, layout: UnitLayout, answers: DraftAnswers) -> bool:
        """Return True when the user's explicit action on this unit releases its refusal.

        The one authority of :meth:`listed` and so the save: the unit's persisted
        confirmation (``tag_review.confirmed``) still holds for its tags and its own
        header names (:func:`.repeat_tags.override_holds`). A confirmation is written only by an
        action on that unit, in the same draft write as its tags: its editor's Confirm or
        a one-click confirmation (:mod:`.notebook_channels_override`). A unit whose images
        disagree has no header to confirm.
        """
        if self.refused[key].lead is None or repeat_apart((layout,)):
            return False
        tags = tags_of(layout, answers.units.get(key))
        return override_holds(self.override.confirmed.get(key), layout, tags)

    def reconcile(self) -> None:
        """Bring the refusals up to date with the grid's current layouts (on every opening).

        Only a unit removed from the folder is dropped: every other refusal is kept, whatever
        the layouts say now, and only an action on the unit releases it (:meth:`_released`).
        What is brought up to date is the reference and the reason shown: a unit in no row now
        (colour, unusable, or no labels yet) keeps its refusal as it is, to be read again once
        it is back in a row; a unit whose channel count changed has every channel chosen again
        (:func:`.repeat_tags.recount`); a unit whose images disagree now is refused for that
        (:func:`.repeat_tags.repeat_apart`), and one whose images agree again takes its row's
        reference and asks for its tags to be confirmed (never read from its new header); any
        other takes its row's *current* reference (:func:`.repeat_tags.repeat_lead`) and says
        where its header contradicts the row's tags at the click or its own tags
        (:func:`.channel_matrix.differences`), or that its tags are incomplete or unconfirmed.
        Memory behind the draft takes the draft's review first (:meth:`sync`, review as).
        """
        self.sync()
        grid, kept = self.grid, {}
        rows = self._rows()
        answers = grid.store.answers()
        present = {u.key: u for u in grid.layouts}
        for key, old in self.refused.items():
            group, layout = self._placed(rows, key)
            if layout is None or not grid.labels:
                if key in present:  # colour, unusable or no labels now: never a release
                    kept[key] = old._replace(layout=present[key])
                continue  # gone from the folder: the only way a refusal is dropped here
            why = repeat_apart(group).get(key)
            if why is not None:
                kept[key] = Refusal(html.escape(why), layout, None, old.tags, old.channels)
                continue
            lead = repeat_lead(group) or layout  # the unit itself is not apart
            if old.lead is None:  # its images agree again: no confirmation came with that
                kept[key] = Refusal(AGREED, layout, lead, old.tags, old.channels)
                continue  # before the count: it was refused with no row's tags to recount
            if (moved := recount(old.tags, layout)) is not None:
                kept[key] = Refusal(moved, layout, lead, old.tags, old.channels)
                continue  # never compared, cut or padded: every channel is chosen again
            own = tags_of(layout, answers.units.get(key))
            confirmed = self.override.confirmed.get(key)
            if relapsed(confirmed, layout):  # checked before anything may drop the refusal
                kept[key] = Refusal(RELAPSED, layout, lead, old.tags, old.channels)
                continue
            found = self.contradictions(layout, old, lead)
            found = found or differences(layout, own, lead, grid.labels, answers.channels)
            why = UNTRUSTED if grid.same_channels else "its own tags are incomplete"
            why = _found_text(found) if found else (why if None in own else UNCONFIRMED)
            if not old.tags and not found:  # no row refused it: it was colour, or not uniform
                why = RETYPED
            # a confirmed one is kept too: the source of the one-click offer
            kept[key] = Refusal(why, layout, lead, old.tags, old.channels)
        self.refused = kept
        self.override.confirmed = {k: v for k, v in self.override.confirmed.items() if k in kept}
        self.persist()

    @staticmethod
    def _placed(rows: Mapping, key: UnitKey) -> tuple[tuple, UnitLayout | None]:
        """Return the row of units a unit is in, and the unit as read now (None when gone)."""
        group = next((g for g in rows.values() if any(u.key == key for u in g)), ())
        return group, next((u for u in group if u.key == key), None)

    def contradictions(self, layout: UnitLayout, refusal: Refusal, lead: UnitLayout) -> tuple:
        """Return where the unit's header contradicts the row's tags at the click.

        Read against the aliases of the refusal (:attr:`Refusal.channels`), never the ones
        saved since: the one rule of :func:`.channel_matrix.differences`, on that snapshot.
        Nothing when the unit's channel count changed since (:func:`.repeat_tags.recount`).
        """
        if recount(refusal.tags, layout) is not None:
            return ()
        return differences(layout, refusal.tags, lead, self.grid.labels, refusal.channels)

    def _rows(self) -> dict:
        """Return every repeat folder and channel count with all its units, in any mode."""
        grid = self.grid
        colour = {u.key for u in grid.layouts if grid.colour(u)}
        return repeat_groups(grid.layouts, colour)

    def build(self, width: int) -> None:
        """List the units still refused, with the override of each."""
        lines = [f"{html.escape(unit_name(k))}: {text}" for k, text in self.listed().items()]
        listed = ui.status(
            "error",
            f"{len(lines)} imaging unit(s) not filled: their header contradicts their repeat "
            "folder's row, their images do not agree with each other, or they were colour (RGB) "
            "before and their channels are not confirmed yet. Nothing is reordered "
            "or guessed. Each leaves this list only by an action on it: confirm its tags "
            "(override it) or tag it by hand; a header or alias that fits later never releases "
            "it. Correct or separate the images of a unit whose images disagree. The "
            "description is not saved while they are listed.",
            lines,
            raw=True,
        )
        failed = ui.status(
            "error",
            "Not saved: the refusals and confirmations could not be written to the draft.",
            ["They stay in this session and are saved again at the next change."],
        )
        self.message = self.notice + (listed if lines else "") + (failed if self.unsaved else "")
        self.notice = ""
        said = [widgets.HTML(self.message)] if self.message else []
        self.box.children = [*said, *self.override.build(width)]

    @staticmethod
    def _row_error(tags: Sequence[str | None], labels: Sequence[str] | None = None) -> str | None:
        """Return why tags cannot be saved (a channel untagged, a label twice or gone), or None.

        ``labels``: the confirmed labels; a tag not among them counts as untagged (#510).
        """
        named = [t for t in tags if t and (labels is None or t in labels)]
        if not tags or len(named) != len(tags) or len(set(named)) != len(named):
            return "Tag every channel of the row, each label once."
        return None

    def _commit_user(self, save: dict, cells: list, review: TagReview) -> bool:
        """Save units' tags as the user's action; in fast mode they are tagged on their own.

        In fast mode they are on their own before the save, so its one statement save and redraw
        (:meth:`.TagGrid.commit`) mark them; a refused save takes that back. ``review`` (the whole
        tag review) is set in the same change: one draft write, whose outcome is :attr:`unsaved`.
        """
        own = set(self.grid.matrix.own)
        if self.grid.same_channels:
            self.grid.matrix.own.update(save)  # marked by commit
        # the review is adopted there (:meth:`adopt`)
        ok = self.grid.commit(save, cells, lambda a: replace(a, tag_review=review))
        if not ok and self.grid.matrix.own != own:  # not saved: not on their own either
            self.grid.matrix.own = own
            self.grid.refresh()
        return ok


RELAPSED = "its header changed since you confirmed it: confirm it again"
AGREED = (
    "its images agree again since the refusal: its tags are never read from the new header; "
    "confirm them"
)
UNCONFIRMED = (
    "refused by its repeat folder's row and not confirmed since: a header or aliases that fit "
    "now never release it; confirm its tags"
)
RETYPED = (
    "its channels are not confirmed since it was colour (RGB) or its images disagreed: choose "
    "them again and confirm them; they are never read from its header or from other folders"
)
UNTRUSTED = (
    "its own tags are incomplete: a refused unit is never tagged from its header, even one that "
    "fits now; confirm its tags"
)
"""Fast mode: a refused unit is listed until confirmed (:meth:`RepeatRows.listed`)."""


def _found_text(found: Sequence) -> str:
    """Return the refusal text of a unit's contradictions, one sentence each."""
    return "; ".join(html.escape(difference_text(d)) for d in found)


__all__ = ["RepeatRows"]
