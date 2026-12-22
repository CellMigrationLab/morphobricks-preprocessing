"""The shipped notebook's 7 steps, one on screen at a time (owner decisions 2026-11-09/10).

Pure composition of the cards the notebook already has. The order is the owner's of
10 November 2026, what the files hold first and what it means after:

1. **Images**: the folders, the quick scan, then every header read on an explicit click;
2. **Axes**: the role of each dimension with the example, and the pixel size;
3. **Channels**: confirm the image type (what the channel dimension holds:
   :mod:`.notebook_image_type_line`; owner, 12 November 2026: proposed at the quick scan,
   confirmed here, since it decides whether the channels are R, G and B or the stains), then
   name the stains and tag each folder's channels;
4. **Masks**: the masks paired with the images (and their axes), what each mask type is and,
   once a run recorded them, the mask step that reads every mask and describes how the types
   relate (it reads the masks the run recorded, so it cannot come earlier; bricks that use
   masks still refuse a mask it has not read, ``A_MASK_UNCHECKED``);
5. **Design**: conditions, biological repeats and comparisons in one grid, confirmed by one
   click (:mod:`.notebook_design_step`);
6. **Check and save**; 7. **Run**, with the collapsed *Compare groups*.

Each answer is still saved, refused and checked by the card that asks it; the stepper
(:mod:`.notebook_stepper`) only shows one page and says, from each card's state
(:mod:`.notebook_step_states`), which steps are done. A page holding a card the saved
reopening folded unfolds it when it is opened. ``folder_step`` and ``axis_step`` are unchanged
for embedders.
"""

from __future__ import annotations

import ipywidgets as widgets

from . import notebook_style as ui
from .dataset import CONSISTENCY_CODES
from .notebook_axes_quick import _QuickAxes
from .notebook_axis_step import ROLES_HELP
from .notebook_channels_type import ImageTypeRows
from .notebook_check_save import INTRO as CHECK_INTRO
from .notebook_compact import CHIPS, _CompactPages
from .notebook_design_step import _DesignStep
from .notebook_image_type_line import ImageTypeLine
from .notebook_masks_screen import INTRO as MASKS_INTRO
from .notebook_projection import _ProjectionCard
from .notebook_quick_scan import _QuickScan
from .notebook_scan_axes import _ScanAxes
from .notebook_step_states import _StepStates
from .notebook_stepper import Step, Stepper, about
from .notebook_viewers import VIEW_HELP, _Viewers
from .notebook_z_stacks import FLATTEN, TOOL_REFUSES
from .notebook_zarr_copy import _ZarrCopyCard
from .run import Preflight
from .z_stack_service import PROJECTED_WITH_STACKS

AXES_INTRO = (
    "<b>Why this matters:</b> every image is read as flat 2D planes, one per channel and time "
    "point. If your images are Z-stacks, this step asks whether to keep them in 3-D or to make "
    "flat copies. The roles below are suggested from the image metadata, which is "
    "not always right, so check them with the example before confirming. The pictures of the "
    "later steps are read only through the roles you confirm.<br>"
    + ROLES_HELP
    + " The pixel size is the size of one pixel along X and Y, from the image headers or stated "
    "by you; nothing is guessed, and an image without one is uncalibrated."
)
CHANNELS_INTRO = (
    "<b>What happens here:</b> first confirm the image type: what the channel dimension holds, "
    "one stain or marker per channel, or the red, green and blue of a colour picture. It is "
    "proposed from the image headers and recorded only when you click. Colour pictures have "
    "the channels R, G and B; otherwise name what you stained, then say, for every folder, "
    "which stain each channel is, looking at its picture. Nothing is chosen for you: names "
    "found in the image headers are offered only as suggestions, and each one needs your click."
)
DESIGN_INTRO = (
    "<b>What happens here:</b> you say which folders are which condition and biological "
    "repeat, and what each condition is compared against. A short name (ID) is what later "
    "bricks use; it never changes once the experiment description is saved. Later bricks "
    "normalise each biological repeat over all its conditions together, so folders of the same "
    "preparation must be the same repeat."
)
CONDITIONS_HELP = (
    "Each condition gets a short name (its ID), which later bricks use and which never changes "
    "once the experiment description is saved. The folder name is proposed when it can be used "
    "as it is; otherwise type one. The <i>shown as</i> name is only for plots and tables."
)
REPLICATES_HELP = (
    "Each biological replicate, and each technical-repeat folder, gets a short name (its ID), "
    "which never changes once the experiment description is saved. A replicate pairs one folder "
    "per condition (above); its name is proposed from the folder name when it can be used."
)
OVERVIEW_STEPS = 5
"""The overview on *Check and save* restates steps 1 to 5."""
MASKS_STEP, DESIGN_STEP = 3, 4
UNFOLDING = (MASKS_STEP, DESIGN_STEP)
"""The steps (0-based) that show a card the saved reopening folds."""


class _StepsFlow(
    _CompactPages,
    _DesignStep,
    _QuickScan,
    _QuickAxes,
    _ScanAxes,
    _ProjectionCard,
    _ZarrCopyCard,
    _Viewers,
    _StepStates,
):
    """``steps()``: the stepper of the shipped notebook, and the hooks that keep it current."""

    def steps(self) -> widgets.Widget:
        """Return the notebook's 7 steps, one shown at a time, with a strip and Back/Next.

        The shipped notebook shows this instead of the stacked
        pages. Every answer is given and saved on the card that asks it, as on the pages;
        Next is never blocked, and the save and the run still refuse what is missing.

        Returns
        -------
        ipywidgets.Widget
            The stepper; calling again returns the same one.
        """
        if getattr(self, "_stepper", None) is not None:
            return self._stepper.widget
        self.channel_grid.place_types = False  # the image type has its own card on Channels
        self.channel_grid.guided = self.channel_grid.GUIDED  # a question, rows, Submit (25 Nov)
        # the image type too: choices change a form, Validate saves them in one write (25 Nov)
        self.channel_types.form = {} if self.channel_grid.guided else None
        if ui.is_visible(self.channel_grid.widget):
            self.channel_grid.refresh()
        for box in (self.folder_next, self.axis_next):
            ui.set_visible(box, False)  # Next and the strip say where to go
        self.type_rows = ImageTypeRows(self.channel_types, lambda: self._channel_thumbs)
        self.type_rows.reopen = self.channel_grid.reopen = self._reopen_units
        self.type_line = ImageTypeLine(self.channel_types, self.type_rows)
        self.overview_box = widgets.VBox()
        self.overview_fold = ui.accordion("Your answers, step by step", [self.overview_box])
        self._build_quick_axes()
        self.axis_sizes_slot.children = [self.calibration_card]  # with the axes (owner)
        ui.set_visible(self.roles_help, False)  # said under About this step
        self._one_line_sizes = True
        self._build_viewers()
        self._use_viewers()
        self._build_scan_axes()
        self._build_projection_card()
        self.z_stacks_slot.children = [self.projection_card]
        self._build_zarr_copy()
        self._build_quick_scan()
        self.consistency_slot = widgets.VBox([self.consistency_card])
        self._build_design_step()
        self._stepper = Stepper(self._step_list(), self._step_shown)
        # The restore's message stays above every step: it says where the steps opened.
        head, strip, *rest = self._stepper.widget.children
        self._stepper.widget.children = (head, strip, self.restore_box, *rest)
        self.overview_box.children = [self._stepper.overview(OVERVIEW_STEPS)]
        if self.draft is not None:
            self._refresh_description()  # the comparisons show their proposal
        self._refresh_type_rows()
        self._refresh_quick_axes()
        self._refresh_steps()
        return self._stepper.widget

    def _step_list(self) -> list[Step]:
        """Return the 7 steps: titles, purposes, the existing cards, and their states."""
        states = self._step_states()
        pages = [
            ("Images", "Choose the folders, look at one image, then read every header.",
             self._images_page()),
            ("Axes", "What each image dimension is, and the pixel size.",
             [about(AXES_INTRO), self.copy_note, self.axes_change_note, self.axis_box,
              self.quick_card, self.zarr_card]),
            ("Channels", "Confirm the image type, name what you stained, then tag the channels.",
             [about(CHANNELS_INTRO), self.type_line.widget, self.channel_labels.widget,
              self.channels_look,
              self.channel_grid.widget, self.moves_box, self.names_box]),
            ("Masks", "What each mask type is; after a run, how the types relate.",
             [about(MASKS_INTRO), self.masks_card, self.masks_box, self.mask_step_card,
              self.mask_conversion.card, self.tissue_mask.card]),
            ("Design", "Conditions, biological repeats and comparisons.",
             [about(DESIGN_INTRO), self.design_step_card, self.design_edit,
              self.consistency_slot]),
            ("Check and save", "Check your experiment, confirm each replicate, then save.",
             [about(CHECK_INTRO), self.fold_bar, self.check_waiting, self.check_look,
              self.check_card, self.overview_fold]),
            ("Run", "Compute the histogram table; then check and compare the groups.",
             self._run_page()),
        ]  # fmt: skip
        waits = self._step_waits()
        return [
            Step(title, purpose, children, state, waits.get(i, _nothing), CHIPS.get(title, ""))
            for i, ((title, purpose, children), state) in enumerate(zip(pages, states, strict=True))
        ]

    def _conditions_card(self) -> widgets.Widget:
        return ui.card("Conditions", [ui.help_text(CONDITIONS_HELP), self.condition_rows])

    def _replicates_card(self) -> widgets.Widget:
        return ui.card(
            "Replicate and technical-repeat names",
            [ui.help_text(REPLICATES_HELP), self.names_status, self.replicate_rows,
             self.single_note],
        )  # fmt: skip

    def _step_waits(self) -> dict:
        """Return, by step (0-based), why it cannot be answered yet (HTML, empty when it can)."""
        return {
            0: self._consistency_note,
            2: self._wait_for_channels,
            DESIGN_STEP: self._wait_for_check,
        }

    def _consistency_note(self) -> str:
        """Say where the consistency warnings are, since step 1 counts them but shows them later."""
        if not ui.is_visible(self.consistency_slot):
            return ""
        return ui.status(
            "info",
            "The consistency warnings are on Design.",
            ["They depend on which folders are one replicate: see the pairing there first."],
        )

    def _wait_for_check(self) -> str:
        if self.draft is not None:
            return ""
        return ui.status("info", "Waiting for step 1.", ["Read the image headers first (Images)."])

    def _wait_for_channels(self) -> str:
        """Say what the channels wait for: the folder check, the axis roles, the image type."""
        if self._channels_key is None:
            return self.channels_waiting.value
        if not self.type_line.complete:
            return ui.status(
                "info",
                "Waiting for the image type.",
                ["Confirm it under Image type below: a folder is tagged after that."],
            )
        return ""

    # Hooks -------------------------------------------------------------------------------

    def _step_shown(self, index: int) -> None:
        """Unfold the saved reopening when a step shows one of the cards it folds."""
        if index in UNFOLDING and getattr(self, "_folded", False):
            self._unfold()
        if index == 0 and self.preflight is not None and self._checked_current():
            self.scan_viewer.refresh()  # the roles may have changed on Axes

    def _refresh_steps(self) -> None:
        """Update the strip and the consistency card's place (shown only when it warns)."""
        stepper = getattr(self, "_stepper", None)
        if stepper is None:
            return
        warns = self.preflight is not None and any(
            i.code in CONSISTENCY_CODES for i in self._step1_issues()
        )
        ui.set_visible(self.consistency_slot, warns)
        self._refresh_folds()
        stepper.refresh()

    def _refresh_run_step(self) -> None:
        """Update the run step, then the strip (every answer ends here)."""
        super()._refresh_run_step()
        self._refresh_steps()

    def _show_check(self, folder: str, pre: Preflight) -> None:
        """Show the check; a reopened experiment opens on its first step still to do."""
        super()._show_check(folder, pre)
        if getattr(self, "_stepper", None) is not None:
            # The headers are read: the viewer now shows the images as the check read them.
            self._show_checked_viewer()
            self._show_scan_axes()
            self._show_copy_note()
            self._refresh_zarr_card()
            self.scan_status.value = ""
            self._refresh_folds()
            self._go_first_open()

    def _clear_check_views(self) -> None:
        """Show nothing on the steps of a check no longer on screen (#101).

        No line, offer or picture of it, and no enabled *Confirm these axes*; the scan's
        folders stay listed while they are of the folders typed.
        """
        super()._clear_check_views()
        if getattr(self, "_stepper", None) is None:
            return
        for viewer in (self.scan_viewer, self.axes_viewer):
            viewer.clear()
        self.scan_example.children = []
        ui.set_visible(self.scan_tree, True)
        found = self._scan if self._scan_current() else None
        ui.set_visible(self.scan_box, found is not None and bool(found.leaves))
        self._show_scan_axes()  # empty without a check
        self._show_copy_note()
        self.axis_status.value = ""
        self.quick_text.value = self.quick_caption.value = ""
        self.quick_confirm.disabled = True
        self._refresh_quick_axes()  # nothing to offer: hidden
        self._refresh_projection_card(None)
        self._refresh_zarr_card()
        self._refresh_confirmed_viewers()

    def _go_first_open(self) -> None:
        """Open a reopened experiment's first step still to do (Run when none is)."""
        stepper = getattr(self, "_stepper", None)
        if stepper is None or self._published() is None:
            return
        stepper.go(self._first_open())

    def _first_open(self) -> int:
        """Return the first step still to do (0-based; Run when every answer is given)."""
        states = self._stepper.states()
        return next(
            (i for i, s in enumerate(states[: OVERVIEW_STEPS + 1]) if not s.done),
            OVERVIEW_STEPS + 1,
        )

    def _confirm_quick_axes(self) -> bool:
        """Confirm the offered axes; a reopened experiment then opens its next open step."""
        confirmed = super()._confirm_quick_axes()
        if confirmed:
            self._go_first_open()
        return confirmed

    def _mapping_changed(self) -> None:
        super()._mapping_changed()
        viewer = getattr(self, "axes_viewer", None)
        if viewer is not None and self._preview_drawn is None and viewer.view is not None:
            self.axes_viewer.draw()  # roles that cannot be used together: no picture of them
        self._refresh_quick_axes(drawn=True)  # the example was just redrawn
        if getattr(self, "scan_axes_line", None) is not None:
            self._show_scan_axes()

    def _toggle_confirmation(self) -> None:
        super()._toggle_confirmation()
        self._refresh_quick_axes()
        self._refresh_zarr_card()

    def _refresh_convert_card(self, review: object) -> None:
        super()._refresh_convert_card(review)
        self._refresh_projection_card(review)
        self._refresh_zarr_card()

    def _quick_mapping(self) -> object | None:
        """Offer no one-click confirmation while the next tool refuses these images."""
        return None if self._next_tool_issues() else super()._quick_mapping()

    def _confirm_blockers(self) -> list[str]:
        """Name the Z-stacks card when it is all that stops the confirmation."""
        blockers = super()._confirm_blockers()
        errors = getattr(self, "_review_errors", ())
        if errors == (PROJECTED_WITH_STACKS.replace("_", " "),) and blockers:
            blockers[0] = (
                "the folder holds projected copies and Z-stacks: see the red message above"
            )
        if errors == ("z stacks not chosen",) and blockers:
            blockers[0] = (
                "the images are Z-stacks: choose a projection under Z-stacks above and "
                "continue with the projected copies"
                if self.z_choice.value == FLATTEN and self._no_copies() is None
                else "the images are Z-stacks: choose under Z-stacks above to keep them or to "
                "make flat copies"
            )
        if self._next_tool_issues():
            blockers.append(TOOL_REFUSES)
        return blockers

    def _refresh_type_rows(self) -> None:
        """Open the image type for the folders the channel step opened, or close it."""
        rows = getattr(self, "type_rows", None)
        if rows is None:
            return
        if self._channels_key is None:
            rows.close()
        elif rows.types.layouts is not self._channel_layouts or not ui.is_visible(rows.widget):
            rows.open(self._channel_layouts)
        else:
            rows.refresh()
        self.type_line.refresh()

    def _refresh_channels(self) -> None:
        super()._refresh_channels()
        self._refresh_type_rows()
        self._refresh_confirmed_viewers()

    def _channels_changed(self) -> None:
        super()._channels_changed()
        if getattr(self, "channels_viewer", None) is not None:
            for viewer in (self.channels_viewer, self.check_viewer):
                viewer.relabel()  # the tags under the pictures

    def _use_viewers(self) -> None:
        """Put the viewers where the steps showed their own pictures (one component)."""
        self._folder_pictures = False  # Images: the viewer, not a picture per folder
        self.channel_grid.rows.pictures = False
        self.preview_card.children = [
            self.axes_viewer.widget,
            self.preview_caption,
            self.preview_checked.widget,
            self.preview_blocker,
        ]
        self.channels_look = ui.card(
            "Look at any image", [ui.help_text(VIEW_HELP), self.channels_viewer.widget]
        )
        self.check_look = ui.card(
            "Look at any image", [ui.help_text(VIEW_HELP), self.check_viewer.widget]
        )
        for card, viewer in (
            (self.channels_look, self.channels_viewer),
            (self.check_look, self.check_viewer),
        ):
            viewer.on_draw(lambda c=card, v=viewer: ui.set_visible(c, bool(v.entries)))
            ui.set_visible(card, False)

    def _hide_channels(self, why: str = "") -> None:
        super()._hide_channels(why)
        self._refresh_type_rows()
        self._refresh_confirmed_viewers()

    def _types_changed(self) -> None:
        super()._types_changed()
        self._refresh_type_rows()
        self._refresh_confirmed_viewers()
        self._refresh_steps()


def _nothing() -> str:
    return ""


__all__ = ["_StepsFlow"]
