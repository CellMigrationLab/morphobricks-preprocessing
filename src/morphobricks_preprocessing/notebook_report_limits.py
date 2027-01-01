"""The report page's limits in the notebook: one box each, folded under "Check settings".

The boxes hold what the settings file holds (:mod:`.report_limits`), with the same names' help
(``defaults.toml``). They take any number, never clamped: :class:`.report_limits.ReportLimits`
refuses one out of its range, as on every route.
"""

from __future__ import annotations

from collections.abc import Mapping

import ipywidgets as widgets

from . import notebook_style as ui
from .run_request import LIMIT_KEYS, ReportLimits, limit_help

TITLE = "Advanced: limits of the report page"
LABELS = {
    "image_fold_limit": "Image stands out (fold)",
    "saturated_image_fold_limit": "The same, saturated (fold)",
    "background_fold_limit": "Background differs (fold)",
    "outlined_area_fold_limit": "Stain without outline (fold)",
    "saturated_signal_limit": "Saturated signal (share)",
    "lost_tissue_limit": "Tissue left (share)",
    "dark_time_point_limit": "Dark time point (share)",
    "dark_time_point_steps": "Dark time point (steps)",
    "film_change_fold_limit": "Film changes (fold)",
    "film_trend_limit": "Film changes (trend)",
    "cut_objects_limit": "Objects cut (share)",
    "unmatched_outlines_limit": "No partner (share)",
    "clear_stain_limit": "Clear stain (separation)",
    "near_zero_limit": "Close to zero (grey levels)",
    "image_area_fold_limit": "Image area differs (fold)",
    "dark_slice_limit": "Slice suddenly dark (share)",
    "stack_end_limit": "Signal at a stack end (share)",
    "depth_change_fold_limit": "Changes with depth (fold)",
    "film_move_limit": "Film moves (share of side)",
    "imaging_order_fold_limit": "Order of imaging (fold)",
}
"""What each box is called."""


class ReportLimitBoxes:
    """One box per limit of the report page, in a folded part.

    Attributes
    ----------
    boxes
        Each limit's box, by settings key.
    fold
        The folded part, to put on the page.
    """

    def __init__(self) -> None:
        defaults, shown = ReportLimits().to_dict(), []
        self.boxes: dict[str, widgets.FloatText] = {}
        for key, text in limit_help().items():
            box = widgets.FloatText(
                value=defaults[key],
                step=0.1 if defaults[key] >= 1 else 0.01,
                description=LABELS[key],
                style={"description_width": "13em"},
            )
            self.boxes[key] = box
            text = text.removeprefix("Report page: ")
            shown += [box, ui.help_text(f"{text} Default {defaults[key]:g}.")]
        intro = ui.help_text(
            "From which size the report page names something. No measured value changes, and no "
            "image is read again. The run records them in <b>run_execution.json</b>."
        )
        self.fold = ui.accordion(TITLE, [widgets.VBox([intro, *shown])])

    def values(self) -> dict[str, object]:
        """Return the limits as currently set, by settings key, not checked."""
        return {key: box.value for key, box in self.boxes.items()}

    def settings(self) -> ReportLimits:
        """Return the limits as currently set; ``ValueError`` for one out of its range."""
        return ReportLimits(**self.values())

    def use_given(self, given: Mapping[str, object]) -> None:
        """Show the limits ``given`` names, leave the others as typed; never raises."""
        for key in LIMIT_KEYS:
            if key in given:
                self.boxes[key].value = given[key]


__all__ = ["LABELS", "TITLE", "ReportLimitBoxes"]
