"""Z-stacks in the shipped notebook: keep them as 3-D volumes, or make flat copies (step Z5).

A run with Z-stacks needs an explicit choice and has no default (Spec ADR 0010 VZ32). When the
roles on Axes give an image several depth slices, one card asks: **keep the 3-D stacks**, or
**make flat (2-D) copies** (:mod:`.notebook_projection`). Nothing is selected until the user does;
only the choice of an earlier run in the same output folder is taken over, and said, as on every
route (:func:`.run.recorded.resolve_inputs`). Keeping shows, before anything is read:

- what the run will and will not do with them;
- what reading every plane once will cost (:mod:`.z_stack_service`: arithmetic from the headers);
- the **next tool**: optional. The one chosen is checked against these images as the run checks it
  (:func:`.z_stack_service.tool_refusals`), and its refusal is shown here, before the roles can be
  confirmed.

:meth:`_ZStackChoice._keeps_stacks` is the one answer every axis review, the plan and the run use.
"""

from __future__ import annotations

import html

import ipywidgets as widgets

from . import notebook_style as ui
from .notebook_render import issues_brief_html
from .z_stack_service import found_words, next_tools, reading_cost, stack_depths, tool_refusals

KEEP, FLATTEN = "keep", "flatten"
COMPUTE = ("Compute histograms", "Read every new or changed image and write the table")
READ_ONLY = ("Read the images", "Open every plane of every Z-stack; no histogram is computed")
"""The run button's text and tooltip; the second when every image is a Z-stack that is kept."""
CHOICES = [
    ("Keep the 3-D stacks, for a next tool that analyses volumes", KEEP),
    ("Make flat (2-D) copies, for tools that analyse planes", FLATTEN),
]
INTRO = (
    "These images are Z-stacks (3-D). Few MorphoBricks tools take Z-stacks; the others refuse a "
    "run that holds them. Choose what fits your next step. Nothing is chosen for you, and your "
    "images are only read either way."
)
KEPT_MEANS = (
    "Every run opens every plane, to check that the files can be read. Histograms, normalization "
    "and image quality measures are <b>not computed</b> for Z-stacks. A tool that analyses planes "
    "only refuses the run."
)
TAKEN_OVER = "The earlier run in this output folder kept its 3-D stacks, so that is chosen here."
NO_TOOL = ("Not decided: do not check", "")
TOOL_REFUSES = "the next tool you chose does not take these images: see Z-stacks above"


def cost_html(lines: list[str], left_out: str) -> str:
    """Return what the read check costs, in words, and what could not be estimated."""
    text = ui.status("warn", left_out) if left_out else ""
    if not lines:
        return text
    return (
        "<div><b>What reading them will take</b> (worked out from the file headers; no image was "
        "read)</div><ul>" + "".join(f"<li>{html.escape(line)}</li>" for line in lines) + "</ul>"
    ) + text


class _ZStackChoice:
    """The Axes step's question for Z-stacks, and the answer every review and run uses."""

    def _build_z_choice(self) -> None:
        """Build the question and what keeping means; nothing is selected."""
        self._z_check: object | None = None  # the folder check the choice is for
        self._z_adopting = False
        self._z_taken_over = False  # the choice shown is the earlier run's
        self._z_shown: tuple | None = None
        self._z_costed: tuple | None = None  # the folder check, review and depths of the estimate
        self._tool_checked: tuple[object, tuple, tuple] | None = None
        self.z_choice = widgets.RadioButtons(
            options=CHOICES, value=None, layout=widgets.Layout(width="99%")
        )
        self.z_found = widgets.HTML()
        self.z_estimate = widgets.HTML()
        self.next_tool = widgets.Dropdown(
            options=[NO_TOOL], value="", layout=widgets.Layout(width="440px")
        )
        self.next_tool_status = widgets.HTML()
        self.keep_box = widgets.VBox(
            [
                widgets.HTML(f"<div>{KEPT_MEANS}</div>"),
                self.z_estimate,
                widgets.HBox([widgets.HTML("<b>Next tool (optional)</b>&nbsp;"), self.next_tool]),
                self.next_tool_status,
            ]
        )
        ui.set_visible(self.keep_box, False)
        self.z_choice.observe(lambda _: self._z_choice_edited(), names="value")
        self.next_tool.observe(lambda _: self._z_choice_edited(), names="value")

    # The answer ------------------------------------------------------------------------------

    def _keeps_stacks(self) -> bool:
        """Return True once the user chose, on this folder check, to keep the 3-D stacks."""
        if getattr(self, "z_choice", None) is None:
            return False
        self._forget_choice_of_another_check()
        return self.z_choice.value == KEEP

    def _forget_choice_of_another_check(self) -> None:
        """Ask again after a new folder check, unless the output folder's run kept its stacks."""
        check = None if self.preflight is None else self.preflight.discovery
        if check is self._z_check:
            return
        self._z_check = check
        recorded = getattr(self, "_recorded", None)
        kept = check is not None and recorded is not None and recorded.keep_z_stacks
        self._z_taken_over = kept
        self._z_adopting = True
        try:
            self.z_choice.value = KEEP if kept else None
            self.next_tool.value = ""  # never taken over from an earlier run (ADR 0009)
        finally:
            self._z_adopting = False

    def _z_choice_edited(self) -> None:
        """Check the roles again: what the choice allows depends on it."""
        if not self._z_adopting and self.preflight is not None and self.confirmed_mapping is None:
            self._mapping_changed()

    def _stack_depths(self, review: object) -> dict[str, int]:
        """Return the depth slices of each image that has several (:func:`stack_depths`)."""
        if self.preflight is None or getattr(review, "file_mappings", None) is None:
            return {}
        return stack_depths(self.preflight, review)

    def _kept_stacks(self) -> dict[str, int]:
        """Return the Z-stacks the run keeps, with their depth, under the confirmed roles."""
        if not self._keeps_stacks() or self.confirmed_mapping is None:
            return {}
        return self._stack_depths(
            self._axis_review(self.preflight.metadata, self.confirmed_mapping)
        )

    def _run_words(self) -> tuple[str, str]:
        """Return the run button's text and tooltip: histograms, or only reading Z-stacks."""
        files = () if self.preflight is None else self.preflight.metadata.files
        if files and len(self._kept_stacks()) == len(files):
            return READ_ONLY
        return COMPUTE

    # What keeping means ------------------------------------------------------------------------

    def _refresh_z_choice(self, review: object, depths: dict[str, int]) -> None:
        """Say what was found and, when the stacks are kept, the cost and the next tool."""
        found = found_words(depths, len(review.file_mappings))
        self.z_found.value = f"<div>Found: <b>{html.escape(found)}</b>.</div>"
        keep = self._keeps_stacks()
        ui.set_visible(self.keep_box, keep)
        if not keep:
            return
        if self._z_taken_over:
            self.z_found.value += f"<div>{TAKEN_OVER}</div>"
        self._list_next_tools()
        self._z_costed = (self.preflight, review, depths)
        self._refresh_z_estimate()
        self.next_tool_status.value = self._next_tool_html()

    def _refresh_z_estimate(self) -> None:
        """Say what reading the kept stacks takes with the settings now shown, at once.

        Also called when a setting changes: checking the content reads every file more often.
        """
        costed = getattr(self, "_z_costed", None)  # an embedding tool may build no Axes step
        if costed is None or costed[0] is not self.preflight:
            return
        _, review, depths = costed
        limit = self._memory_limit()
        verify = self.verify_content.value
        key = (self._z_check, self.mapping, tuple(depths), limit, verify)
        if self._z_shown != key:  # the headers are opened once per check, roles and setting
            cost = reading_cost(self.preflight, review, depths, limit, verify_content=verify)
            self.z_estimate.value = cost_html(*cost)
            self._z_shown = key

    # The next tool ---------------------------------------------------------------------------

    def _list_next_tools(self) -> None:
        """List the installed tools that say what images they take (Spec ADR 0009)."""
        options = [NO_TOOL, *next_tools()]
        if tuple(self.next_tool.options) == tuple(options):
            return
        chosen = self.next_tool.value
        self._z_adopting = True
        try:
            self.next_tool.options = options
            self.next_tool.value = chosen if chosen in dict(options).values() else ""
        finally:
            self._z_adopting = False

    def _next_tool(self) -> str | None:
        """Return the ID of the next tool to check the run for, or None."""
        return (self.next_tool.value or None) if self._keeps_stacks() else None

    def _next_tool_issues(self) -> tuple:
        """Return why the chosen tool refuses these images, as the run would; empty if it fits.

        Checked again only when the tool, the folder check (or a pixel size), the roles or the
        image type changed.
        """
        tool, mapping = self._next_tool(), self.confirmed_mapping or self.mapping
        if tool is None or mapping is None:
            return ()
        pre, kind = self.preflight, self.confirmed_image_type
        key, last = (tool, mapping, kind, self.missing_as_singleton.value), self._tool_checked
        if last is None or last[0] is not pre or last[1] != key:
            review = self._axis_review(pre.metadata, mapping)
            if not review.ok:
                return ()
            self._tool_checked = (pre, key, tool_refusals(tool, pre, review, kind))
        return self._tool_checked[2]

    def _calibration_written(self, output: object, written: object) -> None:
        """Check the next tool again: it may need the pixel size or Z step just changed."""
        super()._calibration_written(output, written)
        if self._next_tool() is not None:
            self.next_tool_status.value = self._next_tool_html()
            self._update_confirm_button()
            self._refresh_quick_axes(drawn=True)

    def _set_locked(self, locked: bool) -> None:
        """Lock the choice and the next tool with the roles; *Change axis roles* frees them."""
        super()._set_locked(locked)
        if getattr(self, "z_choice", None) is not None:  # the shipped notebook's steps only
            self.z_choice.disabled = self.next_tool.disabled = locked

    def _gate_items(self) -> list[tuple[bool, str]]:
        """Add the chosen next tool to what the run waits for."""
        items = super()._gate_items()
        if self._next_tool() is not None:
            fits = not self._next_tool_issues()
            items.append(
                (
                    fits,
                    "Choose a next tool that takes these images, or none (Axes: Change axis roles)",
                )
            )
        return items

    def _next_tool_html(self) -> str:
        """Say whether the chosen tool takes these images."""
        if self._next_tool() is None:
            only = len(self.next_tool.options) == 1
            return ui.help_text(
                "No installed tool says which images it takes, so none can be checked here."
                if only
                else "Choose the tool you will use next to check now that it takes these images."
            ).value
        issues = self._next_tool_issues()
        if issues:
            names = {value: name for name, value in self.next_tool.options}
            said = f"{names[self.next_tool.value]} does not take these images; the run would stop."
            return (
                ui.status("error", said)
                + f"<details><summary>Why, and what to do</summary>{issues_brief_html(issues)}"
                "</details>"
            )
        return ui.status("ok", "This tool takes these images.")


__all__ = ["CHOICES", "FLATTEN", "INTRO", "KEEP", "NO_TOOL", "_ZStackChoice", "cost_html"]
