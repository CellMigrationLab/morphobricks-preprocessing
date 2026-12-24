"""*Tag channels*: which label each channel is, answered on the guided step.

The card holds the guided step (:mod:`.notebook_channels_guide`: a question, a few rows of
dropdowns, one Submit), the imaging units (condition / biological repeat / technical repeat) a
Submit refused (:mod:`.notebook_channels_repeat`), and the summary lines. Nothing is saved when
it opens, and nothing is tagged from a header with no click. The page is complete when every
channel and image type is answered.

:class:`TagGrid` reads and saves through an :class:`.notebook_channels_view.AnswerStore`. The
image type has a card of its own (:class:`.notebook_channels_type.ImageTypeRows`) and is only
read here.
"""

from __future__ import annotations

from collections.abc import Callable, Mapping, Sequence

import ipywidgets as widgets

from . import notebook_style as ui
from .channel_answers import tagged
from .channel_labels import UnitLayout, proposal_for, remaining, tags_of
from .draft_answers import DraftAnswers, UnitKey
from .notebook_channel_thumbs import CONTRAST_TEXT
from .notebook_channels_guide import ChannelGuide
from .notebook_channels_matrix import TagMatrix
from .notebook_channels_repeat import RepeatRows
from .notebook_channels_summary import _GridSummary
from .notebook_channels_type import ImageTypeColumn
from .notebook_channels_view import AnswerStore, save_change


class TagGrid(_GridSummary):
    """The *Tag each channel* card: the guided step, the refused units and the summary."""

    def __init__(
        self,
        store: AnswerStore,
        types: ImageTypeColumn,
        on_change: Callable[[], None] = lambda: None,
    ) -> None:
        self.store, self.types, self._on_change = store, types, on_change
        self.layouts: Sequence[UnitLayout] = ()
        self.labels: list[str] = []
        self.message = ""
        self.same_channels = True
        """Whether every imaging unit has the same channels in the same order (fast mode, Spec
        ADR 0006): the draft's own mode on opening, then what Submit answers."""
        self.matrix = TagMatrix(self)
        self.by_repeat = RepeatRows(self)
        self.guide = ChannelGuide(self)
        self.usage_html = widgets.HTML()
        self.status = widgets.HTML()
        self.problem = widgets.HTML()
        self.widget = ui.card(
            "Tag each channel",
            [
                widgets.HTML(f"<div class='mb-help'>{CONTRAST_TEXT}</div>"),
                self.guide.widget,
                self.by_repeat.box,
                self.problem,
                self.usage_html,
                self.status,
            ],
            visible=False,
        )

    def open(self, layouts: Sequence[UnitLayout], labels: list[str]) -> None:
        """Show the card for these units and labels (the confirmed label list); saves no tag."""
        kept = None
        if layouts is not self.layouts or self.by_repeat.other_draft():
            kept = self.guide.unsubmitted()  # D59: before the reset
            self.matrix.opening()
            self.by_repeat.restore(layouts)  # refused units stay refused
            self.guide.reset(layouts)
        self.layouts, self.labels = layouts, labels
        if kept is not None:
            self.guide.restore(kept, layouts)  # the unsubmitted answer, if it still fits
        self.by_repeat.reconcile()  # refusals of units removed or changed by a re-check
        self.refresh()
        ui.set_visible(self.widget, True)

    def close(self) -> None:
        """Hide the card."""
        ui.set_visible(self.widget, False)

    @property
    def complete(self) -> bool:
        """True when every position of every unit is tagged and every type answered."""
        return remaining(self.layouts, self.store.answers().units, self.labels).done

    def commit(
        self,
        tags: Mapping[UnitKey, Sequence[str | None]],
        cells: Sequence[tuple[UnitKey, int]],
        then: Callable[[DraftAnswers], DraftAnswers],
    ) -> bool:
        """Save the units' tags the user's click set (``cells`` clicked), redraw; False if refused.

        The click is one change (:func:`.channel_answers.tagged`, ``then`` in the same write).
        ``then`` sets the whole tag review, which memory takes before any other write.
        """
        ok = save_change(self.store, tagged(self.layouts, tags, cells, then))
        ok and self.by_repeat.adopt()  # before anything else can stop
        self.message = "" if ok else ui.status("error", "Not saved.", [self.store.refusal()])
        ok and self.matrix.sync_statement(cells)  # the user's clicked cells (ADR 0006)
        self.refresh()
        self._on_change()
        return ok

    def colour(self, layout: UnitLayout) -> bool:
        """Return True when a unit is shown as colour (RGB): answered so, or its header says so."""
        return layout.usable and self.types.shown(layout) == "rgb"

    def shown_tags(self, layout: UnitLayout) -> tuple[str | None, ...]:
        """Return the tags shown under a unit's pictures: its saved tags, else its header's.

        A position not tagged takes the label its header proposes, unless that label is already
        tagged elsewhere in the unit. Display only: a proposal is never saved from here.
        """
        shown = list(tags_of(layout, self.store.answers().units.get(layout.key)))
        proposal = proposal_for(layout, self.labels)
        if proposal is not None and self.types.saved(layout.key) != "rgb":
            for index, tag in enumerate(shown):
                if tag is None and proposal[index] not in shown:
                    shown[index] = proposal[index]
        return tuple(shown)

    def refresh(self) -> None:
        """Redraw the guided step, the refused units and the summary from the saved answers."""
        self.guide.render()
        self.by_repeat.build(max((u.channels for u in self.layouts if u.usable), default=3))
        self._summary()


__all__ = ["TagGrid"]
