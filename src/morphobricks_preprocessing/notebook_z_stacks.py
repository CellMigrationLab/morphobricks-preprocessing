"""Z-stacks in the shipped notebook: keep them as 3-D volumes, or make flat copies (step Z5).

A run with Z-stacks needs an explicit choice and has no default (Spec ADR 0010 VZ32). When the
roles on Axes give an image several depth slices, one card asks: **keep the 3-D stacks**, or
**make flat (2-D) copies** (:mod:`.notebook_projection`). Nothing is selected until the user does;
only the choice of an earlier run in the same output folder is taken over, and said, as on every
route (:func:`.run.recorded.resolve_inputs`). Keeping shows, before anything is read:

- what the run will and will not do with them;
- what reading every plane once will cost (:mod:`.volume_estimate`: arithmetic from the headers);
- the **next tool**: optional. The one chosen is checked against these images as the run checks it
  (:func:`.consumer_check.first_check`), and its refusal is shown here, before the roles can be
  confirmed.

:meth:`_ZStackChoice._keeps_stacks` is the one answer every axis review, the plan and the run use.
"""

from __future__ import annotations

from pathlib import Path

import ipywidgets as widgets

from . import notebook_style as ui
from .axes import AxisReview
from .consumer_check import first_check, run_state
from .consumer_discovery import discover
from .consumer_request import ConsumerRequest
from .notebook_render import issues_brief_html
from .planes import PlaneLayout, PlaneReadError, format_bytes, plane_layout
from .run.preflight import fit_calibration
from .validation import ValidationIssue, has_errors, plural
from .volume_estimate import FAST, SLOW, VolumeEstimate, duration_words, estimate_volumes

KEEP, FLATTEN = "keep", "flatten"
CHOICES = [
    ("Keep the 3-D stacks, for a next tool that analyses volumes", KEEP),
    ("Make flat (2-D) copies, for tools that analyse planes", FLATTEN),
]
INTRO = (
    "These images are Z-stacks (3-D). Most MorphoBricks tools analyse flat planes; some analyse "
    "volumes. Choose what fits your next step. Nothing is chosen for you, and your images are "
    "only read either way."
)
KEPT_MEANS = (
    "Every plane is read once, to check that the files open. Histograms, normalization and "
    "image quality measures are <b>not computed</b> for Z-stacks. A tool that analyses planes "
    "only refuses the run."
)
TAKEN_OVER = "The earlier run in this output folder kept its 3-D stacks, so that is chosen here."
NO_TOOL = ("Not decided: do not check", "")
TOOL_REFUSES = "the next tool you chose does not take these images: see Z-stacks below"


def estimate_html(found: VolumeEstimate) -> str:
    """Return what the read check costs, in words, with what the seconds assume."""

    def span(role: str, word: str) -> str:
        low, high = found.sizes[role]
        return plural(low, word) if low == high else f"{low} to {plural(high, word)}"

    each = ", ".join((span("T", "time point"), span("Z", "Z plane"), span("C", "channel")))
    fast, slow = (duration_words(s) for s in found.seconds)
    lines = [
        f"<b>{plural(found.images, 'Z-stack')}</b>, one field of view each: {each}. "
        f"<b>{found.planes:,} planes</b> to read.",
        f"Size: {format_bytes(found.stored_bytes)} stored, {format_bytes(found.decoded_bytes)} "
        "once unpacked.",
        f"Pieces to unpack (TIFF pages or OME-Zarr chunks): {found.decodes:,}"
        + (
            f", for {found.parts:,} stored: a piece that holds several planes is unpacked again "
            "for each of them."
            if found.decodes > found.parts
            else "."
        ),
        f"Memory: about {format_bytes(found.memory)} for the largest image, for each image read "
        "at the same time.",
        f"Disk space while the run is not finished: up to {format_bytes(found.staging_bytes)}.",
        f"Time: <b>{fast if fast == slow else f'from {fast} to {slow}'}</b>. An estimate, not a "
        f"measurement: it assumes one image at a time, a disk that reads {SLOW[0]} to "
        f"{FAST[0]:,} MB per second and a computer that unpacks {SLOW[1]} to {FAST[1]:,} MB per "
        "second. A network folder or Google Drive can be much slower.",
    ]
    return (
        "<div><b>What reading them will take</b> (worked out from the file headers; no image was "
        "read)</div><ul>" + "".join(f"<li>{line}</li>" for line in lines) + "</ul>"
    )


class _ZStackChoice:
    """The Axes step's question for Z-stacks, and the answer every review and run uses."""

    def _build_z_choice(self) -> None:
        """Build the question and what keeping means; nothing is selected."""
        self._z_check: object | None = None  # the folder check the choice is for
        self._z_adopting = False
        self._z_taken_over = False  # the choice shown is the earlier run's
        self._z_shown: tuple | None = None
        self._tool_checked: tuple[tuple, tuple[ValidationIssue, ...]] | None = None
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

    def _stack_depths(self, review: AxisReview | None) -> dict[str, int]:
        """Return each image's depth slices under its own roles, for those with several."""
        mappings = getattr(review, "file_mappings", None) or {}
        if self.preflight is None:
            return {}
        found = {}
        for f in self.preflight.metadata.files:
            mapping = mappings.get(f.relative_path)
            dim = None if mapping is None else mapping.index_of("Z")
            if dim is not None and int(f.shape[dim]) > 1:
                found[f.relative_path] = int(f.shape[dim])
        return found

    def _kept_stacks(self) -> dict[str, int]:
        """Return the Z-stacks the run keeps, with their depth, under the confirmed roles."""
        if not self._keeps_stacks() or self.confirmed_mapping is None:
            return {}
        return self._stack_depths(
            self._axis_review(self.preflight.metadata, self.confirmed_mapping)
        )

    # What keeping means ------------------------------------------------------------------------

    def _refresh_z_choice(self, review: AxisReview, depths: dict[str, int]) -> None:
        """Say what was found and, when the stacks are kept, the cost and the next tool."""
        flat = len(review.file_mappings) - len(depths)
        few, many = min(depths.values()), max(depths.values())
        planes = f"{few}" if few == many else f"{few} to {many}"
        self.z_found.value = (
            f"<div>Found: <b>{plural(len(depths), 'Z-stack')}</b> of {planes} Z planes"
            + (f", and {plural(flat, 'plane image')}" if flat else "")
            + ".</div>"
        )
        keep = self._keeps_stacks()
        ui.set_visible(self.keep_box, keep)
        if not keep:
            return
        if self._z_taken_over:
            self.z_found.value += f"<div>{TAKEN_OVER}</div>"
        self._list_next_tools()
        key = (self._z_check, self.mapping, tuple(depths), self._memory_limit())
        if self._z_shown != key:  # the headers are opened once per check and roles
            self.z_estimate.value = self._estimate_card(review, depths)
            self._z_shown = key
        self.next_tool_status.value = self._next_tool_html()

    def _stack_layouts(self, review: AxisReview, paths: object) -> dict[str, PlaneLayout]:
        """Return how each Z-stack is read by the check: its planes only, nothing measured."""
        root, layouts = Path(self.preflight.discovery.root), {}
        for path in paths:
            try:
                layouts[path] = plane_layout(
                    root / path,
                    review.file_mappings[path],
                    memory_limit=self._memory_limit(),
                    measure=False,
                )
            except PlaneReadError:  # the run names it (unsupported_layout)
                continue
        return layouts

    def _estimate_card(self, review: AxisReview, depths: dict[str, int]) -> str:
        bound = self.preflight.header_fingerprints
        layouts = self._stack_layouts(review, depths)
        stacks = [
            (layout, review.file_mappings[path], bound[path].size)
            for path, layout in layouts.items()
            if bound.get(path) is not None
        ]
        found = estimate_volumes(stacks)
        text = "" if found is None else estimate_html(found)
        if left := len(depths) - len(stacks):
            text += ui.status("warn", f"{plural(left, 'Z-stack')} could not be estimated.")
        return text

    # The next tool ---------------------------------------------------------------------------

    def _list_next_tools(self) -> None:
        """List the installed tools that say what images they take (Spec ADR 0009)."""
        found = discover(())
        options = [NO_TOOL]
        for name in found.available:
            options.append((found.consumers[name].manifest.display_name, name))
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

    def _next_tool_issues(self) -> tuple[ValidationIssue, ...]:
        """Return why the chosen tool refuses these images, as the run would; empty if it fits.

        Checked again only when the tool, the folder check (or a pixel size), the roles or the
        image type changed.
        """
        tool, mapping = self._next_tool(), self.confirmed_mapping or self.mapping
        if tool is None or mapping is None:
            return ()
        pre, kind = self.preflight, self.confirmed_image_type
        key = (tool, id(pre), mapping, kind, self.missing_as_singleton.value)
        if self._tool_checked is None or self._tool_checked[0] != key:
            review = self._axis_review(pre.metadata, mapping)
            if not review.ok:
                return ()
            state = run_state(fit_calibration(pre, review)[0], review, kind)
            self._tool_checked = (key, tuple(first_check(ConsumerRequest(tool), state).issues))
        return self._tool_checked[1]

    def _gate_items(self) -> list[tuple[bool, str]]:
        """Add the chosen next tool to what the run waits for."""
        items = super()._gate_items()
        if self._next_tool() is not None:
            fits = not has_errors(self._next_tool_issues())
            items.append((fits, "Choose a next tool that takes these images, or none (step 2)"))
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
        if has_errors(issues):
            return ui.status(
                "error", "This tool does not take these images; the run would stop."
            ) + issues_brief_html(issues)
        return ui.status("ok", "This tool takes these images.")


__all__ = ["CHOICES", "FLATTEN", "INTRO", "KEEP", "NO_TOOL", "_ZStackChoice", "estimate_html"]
