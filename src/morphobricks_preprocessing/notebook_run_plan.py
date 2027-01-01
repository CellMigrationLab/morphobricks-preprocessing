"""Step 3 of the notebook: "What will happen" before the run (PP-10).

The plan names the images to analyse, the files written, the planes read in blocks, the
mode and its effect, and the inputs that differ from the earlier run in the output folder,
with their effect, from the run's own function (:func:`.run.planned.planned_changes`).
:meth:`_RunPlan._given_inputs` is the one place the notebook's inputs to the run are
gathered, for the plan and for the run.
"""

from __future__ import annotations

import html
from pathlib import Path

from morphobricks_normalization.table_format import OUTPUT_FILENAME

from . import notebook_style as ui
from .axes import AxisReview
from .discovery import default_output_folder
from .discovery_report import REPORT_TEXT_FILENAME
from .image_bank import bank_text, planned_bank
from .manifest import MANIFEST_FILENAME
from .notebook_options import _PLAN_PATHS, IMAGE_TYPE_NAMES
from .notebook_render import change_lines
from .planes import PlaneLayout, format_bytes
from .run import FULL
from .run.planned import (
    MemoryPlan,
    conversion_need,
    earlier_run,
    memory_plan,
    notebook_advice,
    older_run_issues,
    plane_layouts,
    planned_changes,
    reread_text,
    restart_text,
)
from .run.recorded import GivenInputs, InputChange
from .validation import plural


class _RunPlan:
    """Step 3's "What will happen" card, and the inputs given to the run."""

    def _plan_html(self, review: AxisReview | None = None) -> str:
        """Describe what the run will do: images, files, memory, mode and input changes."""
        folder = ui.clean_path(self.folder.value)
        if self.preflight is None or not folder:
            return "<div class='mb-help'>Check the experiment folder in step 1 first.</div>"
        output = Path(self._output_folder() or default_output_folder(folder))
        lines = self._plan_input_lines(output)
        # Which images are read in blocks depends on the axis roles, so it is only
        # worked out once they are confirmed (``review`` is None until then).
        blocks_line, over_card = self._memory_plan(review) if review is not None else ("", "")
        if blocks_line:
            lines.append(blocks_line)
        if self.image_bank.value:
            need = planned_bank(self.preflight, self.confirmed_image_type, output)
            lines.append(html.escape(bank_text(*need)))
        lines.extend(self._plan_mode_lines(output))
        return "<ul>" + "".join(f"<li>{line}</li>" for line in lines) + "</ul>" + over_card

    def _older_run_note(self) -> str:
        """Return what is not taken over from an older run, in the open beside the Run button."""
        folder = ui.clean_path(self.folder.value)
        if self.preflight is None or not folder:
            return ""
        found = older_run_issues(Path(self._output_folder() or default_output_folder(folder)))
        return "".join(ui.status("warn", i.message, [i.action]) for i in found)

    def _plan_input_lines(self, output: Path) -> list[str]:
        """Describe the images to analyse and the files written (HTML lines)."""
        files = self.preflight.metadata.files
        excluded = self.preflight.excluded
        kept = self._kept_stacks()
        table = (
            f"<b>{OUTPUT_FILENAME}</b> (one row per plane, its channels in columns), "
            if len(kept) < len(files) or not files
            else ""
        )
        lines = [
            f"<b>{plural(len(files), 'image')}</b> will be analysed"
            + (f" ({len(excluded):,} excluded)." if excluded else "."),
            f"Output folder: <b>{html.escape(str(output))}</b>",
            f"Files written: {table}<b>{MANIFEST_FILENAME}</b> (what was read, with which "
            f"settings) and the report, <b>{REPORT_TEXT_FILENAME}</b>.",
        ]
        if kept:
            lines.append(
                f"<b>{plural(len(kept), 'Z-stack')}</b> kept as 3-D: every plane is read once, "
                "and no histogram, normalization or image quality measure is computed for them."
            )
        if self.confirmed_image_type is not None:
            lines.append(
                f"Image type: <b>{IMAGE_TYPE_NAMES[self.confirmed_image_type]}</b>, recorded in "
                "the manifest for later bricks (the histograms are the same for either type)."
            )
        masks = self._plan_masks_line()
        if masks:
            lines.append(masks)
        zarrs = sum(f.is_ome_zarr for f in files)
        if zarrs:
            lines.append(
                f"<b>{plural(zarrs, 'OME-Zarr image')}</b> will be read directly, with the axes "
                f"{'its' if zarrs == 1 else 'their'} metadata declares."
            )
        return lines

    def _plan_mode_lines(self, output: Path) -> list[str]:
        """Describe the mode, the earlier run and the inputs that differ from it (HTML lines)."""
        manifest = output / MANIFEST_FILENAME
        if self.mode.value == FULL:
            lines = [
                "Mode <b>full</b>: every image is read again and every row and check is "
                "recomputed; no row of an earlier run is reused."
            ]
        elif manifest.exists():
            lines = [self._earlier_run_line(manifest)]
        else:
            lines = ["No earlier run was found: every image will be read (mode <b>restart</b>)."]
        if (restart := restart_text()) is not None:
            lines.insert(0, f"<b>{html.escape(restart)}</b>")
        if self._recorded is not None:
            lines.append(
                "The inputs start from those the earlier run recorded: the excluded images, "
                "the bins, the histogram range, the intensity limits, the limits of the "
                "report page, the image type and the answer about missing axes. Any "
                "you change is listed below."
            )
        changes = change_lines(self._planned_changes(output))
        if changes:
            lines.append(
                "Inputs that differ from those of the earlier run, used by this run and named "
                "in its report:<ul>" + "".join(f"<li>{line}</li>" for line in changes) + "</ul>"
            )
        lines.append(
            "Your confirmations are kept in either mode. The table and manifest are written "
            "only when the whole run succeeds; until then the earlier results stay as they "
            "are. The report is written either way."
        )
        return lines

    def _earlier_run_line(self, manifest: Path) -> str:
        """Describe the earlier run a ``restart`` builds on."""
        earlier, _ = earlier_run(manifest.parent.resolve())
        if earlier is None:
            return "An earlier run was found but cannot be read; it will be replaced."
        found = (
            f"An earlier run was found ({plural(len(earlier.files), 'image')}, "
            f"{html.escape(earlier.written_at or 'unknown date')}). Mode <b>restart</b>: "
        )
        if (reread := reread_text(earlier.versions)) is not None:
            return f"{found}<b>{html.escape(reread)}</b>"
        return (
            f"{found}only new or changed images will be read, except kept Z-stacks, which "
            "every run reads; if the bin count, histogram range or axis roles changed, "
            "every image is read again."
        )

    def _planned_changes(self, output: Path) -> tuple[InputChange, ...]:
        """Return the input changes the run would report, from the run's own functions."""
        if not output.is_dir() or self.run_checks.checked() is None:
            return ()  # an out-of-range limit is shown under the check settings (fo F1)
        return planned_changes(
            self._given_inputs(),
            output,
            calibration=self._shown_calibration(output)[0].calibration,
        )

    def _given_inputs(self) -> GivenInputs:
        """Return the inputs the run is given: one source for the run and its plan."""
        return GivenInputs(
            experiment_root=Path(ui.clean_path(self.folder.value)).resolve(),
            mapping=self.confirmed_mapping,
            exclude=tuple(self._excluded()),
            masks_folder=self._masks_given(),
            mask_axes=dict(self._mask_axes) or None,
            image_type=self.confirmed_image_type,
            bin_count=self.bins.value or None,
            missing_as_singleton=self.missing_as_singleton.value,
            intensity_settings=self.run_checks.settings(),
            report_limits=self.run_checks.report_limits.settings(),
            histogram_settings=self._histogram_settings_or_none(),
            verify_content=self.verify_content.value,
            keep_z_stacks=self._keeps_stacks() or None,
        )

    def _plan_layouts(self, review: AxisReview) -> dict[str, PlaneLayout]:
        """Return how each image's planes are read, from the headers only.

        Opening every header takes a moment on large experiments, and this runs on
        every settings edit, so the layouts are kept until the checked folder, the
        axis roles, the memory limit or the bin count change.
        """
        bins = self.bins.value or None
        histogram = self._histogram_settings_or_none()
        key = (
            self.confirmed_mapping,
            self.missing_as_singleton.value,
            self._memory_limit(),
            bins,
            histogram,
        )
        cached = self._layouts_cache
        # A new check of the folder gives a new Preflight, even for the same folder.
        if cached is not None and cached[0][0] is self.preflight and cached[0][1:] == key:
            return cached[1]
        layouts = plane_layouts(
            self.preflight.discovery.root,
            review.file_mappings,
            memory_limit=self._memory_limit(),
            bin_count=bins,
            histogram_settings=histogram,
        )
        self._layouts_cache = ((self.preflight, *key), layouts)
        return layouts

    def _over_advice(self, plan: MemoryPlan, review: AxisReview) -> str:
        """Return what to do about the images over the limit, their headers read once."""
        headers = {meta.relative_path: meta for meta in self.preflight.metadata.files}
        limit = self._memory_limit()
        if any(headers[rel].is_ome_zarr for rel in plan.over):
            return notebook_advice(plan.need, limit, chunked=True)
        cached, key = self._over_need_cache, (review.file_mappings, plan.over)
        if cached is None or cached[0] is not self.preflight or cached[1] != key:
            root = self.preflight.discovery.root
            cached = (self.preflight, key, conversion_need(root, *key))
            self._over_need_cache = cached
        return notebook_advice(cached[2], limit, chunked=False)

    def _memory_plan(self, review: AxisReview) -> tuple[str, str]:
        """Return the "read in blocks" bullet and the "cannot be read" card, if any."""
        plan = memory_plan(self._plan_layouts(review))
        limit = format_bytes(self._memory_limit())
        line = card = ""
        if plan.blocked:
            largest = format_bytes(plan.largest)
            line = (
                f"<b>{plural(len(plan.blocked), 'image')}</b> "
                f"{'has' if len(plan.blocked) == 1 else 'have'} "
                f"planes too large to measure whole within the memory limit of {limit} "
                f"(reading one channel and computing its histogram at once needs up to "
                f"{largest}), so they will be read in blocks. The histograms are exactly the "
                "same; reading takes longer. To read them whole, raise the memory limit to "
                f"{largest} or more in <b>Settings</b> above (untick <b>Use the recommended "
                "settings</b>), "
                "if this computer has enough memory."
                + ui.path_list(list(plan.blocked), limit=_PLAN_PATHS)
            )
        if plan.over:
            need = format_bytes(plan.need)
            advice = self._over_advice(plan, review)
            card = ui.status(
                "error",
                f"{plural(len(plan.over), 'image')} cannot be read within the memory limit; "
                "the run will stop.",
                [
                    f"Opening one needs up to {need}, more than the limit of {limit}: a plane "
                    "saved compressed in one piece can only be read whole."
                    + ui.path_list(list(plan.over), limit=_PLAN_PATHS),
                    f"<b>What to do:</b> {advice} Or exclude these images in step 1.",
                ],
                raw=True,
            )
        return line, card
