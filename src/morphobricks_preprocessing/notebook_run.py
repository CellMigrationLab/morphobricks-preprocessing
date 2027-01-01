"""Step 3 of the notebook: settings, the run plan and the run."""

from __future__ import annotations

import html
import traceback
from dataclasses import replace

import ipywidgets as widgets
from morphobricks_normalization.dtypes import (
    MAX_BIN_COUNT,
    MIN_FLOAT_BIN_COUNT,
    default_bin_count,
    is_integer,
)

from . import notebook_style as ui
from .axes import AxisReview
from .dataset_run import EARLIER_RUN_CHANGED, plan_preprocessing, preprocess_dataset
from .notebook_options import (
    _WIDE,
    HISTOGRAM_RANGE_OPTIONS,
    MAX_RAM_HELP,
    MODE_HELP,
    MODE_OPTIONS,
    RUN_DEFAULTS,
    VERIFY_CONTENT_HELP,
    WORKER_OPTIONS,
    WORKERS_HELP,
    cap_help,
    default_max_ram_gib,
    serial_note,
)
from .notebook_plots import IntensityPanel
from .notebook_progress import BUSY_NOTE, COUNTED_PHASES, PREPARING
from .notebook_render import _bins_help, _label, blocked_line, change_lines, issues_html
from .notebook_report_link import ReportLink, warnings_summary
from .notebook_run_attempt import _RunAttempt
from .notebook_run_settings import _RunSettingsFile
from .notebook_z_stacks import COMPUTE
from .report import checks_found, rebuild_line
from .run import Preflight, RunResult
from .run.modes import AUTO
from .run.workers import available_memory, max_ram_needed, memory_is_physical
from .validation import has_errors, plural

READING = "Reading images"
NO_STATISTICS = (
    "There is nothing to calculate: every image of this run is a Z-stack, and histograms, "
    "normalization and image quality measures are not computed for Z-stacks."
)


class _RunStep(_RunAttempt, _RunSettingsFile):
    """Step 3: settings, what will happen, and the run."""

    # Step 3 ------------------------------------------------------------------------------

    def _build_run_step(self) -> None:
        """Build step 3: readiness, settings, mode, what will happen, the run and its results."""
        self.readiness = widgets.HTML()
        self.readiness_card = ui.card("Before you run", [self.readiness])
        self._build_settings()
        self.plan = widgets.HTML()
        self.plan_card = ui.card("What will happen", [self.plan])
        self.run_button = ui.button(
            f" {COMPUTE[0]}",
            style="success",
            icon="play",
            tooltip=COMPUTE[1],
            main=True,
        )
        self.progress = widgets.IntProgress(
            value=0, min=0, max=1, bar_style="info", layout=widgets.Layout(width="99%")
        )
        ui.set_visible(self.progress, False)
        self.run_blocker = widgets.HTML()
        self.run_status = widgets.HTML()
        self.run_next = widgets.HTML()
        self.run_tiles = widgets.HTML()
        self.run_issues = widgets.HTML()
        self.details = widgets.Textarea(
            layout=widgets.Layout(width="99%", height="14em"), disabled=True
        )
        self.details_box = ui.accordion("Technical details (log)", [self.details])
        self.run_checks = IntensityPanel(
            "Intensity check limits",
            "The limits of the intensity checks the run makes from its histogram table. The "
            "run records them in <b>run_manifest.json</b>; a change here is used by the next "
            "run. A summary of the warnings is shown under the run's result; the plots and "
            "details are on the report page the run writes (<b>report.html</b>).",
        )
        self.report_link = ReportLink()
        self.recommended.observe(lambda _: self._recommended_ticked(), names="value")
        for control in (
            self.bins,
            self.histogram_range,
            self.robust_low,
            self.robust_high,
            self.memory_gib,
            self.mode,
            self.verify_content,
        ):
            control.observe(lambda _: self._settings_edited(), names="value")
        self.histogram_range.observe(
            lambda change: ui.set_visible(self.robust_box, change["new"] == "robust"), names="value"
        )
        self.run_button.on_click(lambda _: self.run())
        self._observe_intent()  # every setting the user chooses, per key (review bw B1)

    def _build_settings(self) -> None:
        """Build the settings card: the recommended settings, the advanced ones and the mode."""
        self.recommended = widgets.Checkbox(
            value=True, description="Use the recommended settings", indent=False
        )
        self.recommended_hint = ui.help_text("")
        self.bins = widgets.BoundedIntText(
            value=65_536, min=1, max=MAX_BIN_COUNT, description="Bins per plane", style=_label()
        )
        self.bins_hint = ui.help_text("")
        self._init_bins_intent()
        self.memory_gib = widgets.BoundedFloatText(
            value=RUN_DEFAULTS["memory_limit"] / 2**30,
            min=0.01,
            max=4096,
            step=0.5,
            description="Memory limit (GiB)",
            style=_label(),
        )
        self.advanced = widgets.VBox(
            [
                self.bins,
                self.bins_hint,
                widgets.HTML("<b>Histogram range</b>"),
                *self._build_histogram_range(),
                self.memory_gib,
                ui.help_text(
                    "The most working memory one image plane may use. A larger plane is read in "
                    "blocks instead: the results are the same, but reading takes longer. Raise "
                    "it only if the computer has enough memory. Mask conversions and mask "
                    "pictures are limited only when you change this value; one that needs more "
                    "is then refused. At 1 GiB they are not limited."
                ),
            ]
        )
        ui.set_visible(self.advanced, False)
        self.mode = widgets.RadioButtons(
            options=MODE_OPTIONS, value=RUN_DEFAULTS["mode"], layout=widgets.Layout(**_WIDE)
        )
        self.verify_content = widgets.Checkbox(
            value=True,
            description="Verify each image's content (SHA-256) before reusing its rows",
            indent=False,
            layout=widgets.Layout(**_WIDE),
        )
        self.settings_card = ui.card(
            "Settings",
            [
                self.recommended,
                self.recommended_hint,
                self.advanced,
                widgets.HTML("<b>Mode</b>"),
                self.mode,
                ui.help_text(MODE_HELP),
                self.verify_content,
                ui.help_text(VERIFY_CONTENT_HELP),
                *self._build_workers(),
                *self._build_image_bank(),
                *self._build_settings_file(),
            ],
        )

    def _build_workers(self) -> list[widgets.Widget]:
        """Build the worker threads choice (issue #107) and its memory cap; return the widgets.

        Auto by default, under a cap of half the memory available now (owner, 16 November
        2026; the default of every route since the owner decision of 7 December 2026, the
        run's :func:`.run.workers.default_workers`): Auto alone bounds only by the CPUs.
        One image at a time when the available memory cannot be read. The cap is shown with
        Auto only. Until the user changes either, the default follows the dataset
        (:meth:`_fit_default_workers`).
        """
        available = available_memory()
        cap = default_max_ram_gib(available)
        self._default_cap = cap
        self._workers_chosen = False
        """True once the user changed the workers or the cap: their values are kept then."""
        self._setting_workers = False
        self.workers = widgets.Dropdown(
            options=WORKER_OPTIONS, value=1 if cap is None else AUTO, layout=widgets.Layout(**_WIDE)
        )
        self.max_ram_gib = widgets.BoundedFloatText(
            value=cap or 0,
            min=0,
            max=65_536,
            step=0.5,
            description="Memory cap (GiB)",
            style=_label(),
        )
        physical = memory_is_physical()
        self.max_ram_box = widgets.VBox(
            [
                self.max_ram_gib,
                ui.help_text(MAX_RAM_HELP),
                ui.help_text(cap_help(available, cap, physical)),
            ]
        )
        self.workers_note = widgets.HTML()
        ui.set_visible(self.max_ram_box, self.workers.value == AUTO)
        self.workers.observe(
            lambda change: ui.set_visible(self.max_ram_box, change["new"] == AUTO), names="value"
        )
        for control in (self.workers, self.max_ram_gib):
            control.observe(lambda _: self._workers_edited(), names="value")
        return [
            widgets.HTML("<b>Images read at once</b>"),
            self.workers,
            self.workers_note,
            ui.help_text(WORKERS_HELP),
            self.max_ram_box,
        ]

    def _workers_edited(self) -> None:
        """Note the user's own choice of workers or cap (never changed for them from then on)."""
        if not self._setting_workers:
            self._workers_chosen = True
            self.workers_note.value = ""

    def _fit_default_workers(self, review: AxisReview | None) -> None:
        """Preview 1 worker when the default cap cannot hold this dataset's largest image.

        Only while the user has changed neither the workers nor the cap, and once the axis
        roles give each image's layout (``review``). A preview only: until the user chooses,
        the run is given no workers and plans its own default under its lock, on the images
        it still has to read and the memory available when it starts (review br blocker 1;
        :func:`.run.workers.default_workers`), and reports a one-at-a-time read. Here the
        largest image is of every image analysed (the reused ones too), from the headers
        (:func:`.run.workers.max_ram_needed`). A user's own values are given to the run, and
        so is the refusal they give.
        """
        if self._workers_chosen or self._default_cap is None or review is None:
            return
        layouts = self._plan_layouts(review).values()
        bins = self.bins.value
        need = max_ram_needed(layouts, lambda layout: bins or default_bin_count(layout.dtype))
        cap = self._default_cap
        fits = need <= round(cap * 2**30)
        self._setting_workers = True
        try:
            self.workers.value = AUTO if fits else 1
        finally:
            self._setting_workers = False
        self.workers_note.value = (
            "" if fits else ui.status("warn", html.escape(serial_note(cap, need)))
        )

    def _build_histogram_range(self) -> list[widgets.Widget]:
        """Build the histogram range choice and its robust quantiles; return the widgets."""
        self.histogram_range = widgets.RadioButtons(
            options=HISTOGRAM_RANGE_OPTIONS,
            value=RUN_DEFAULTS["histogram_range"],
            layout=widgets.Layout(**_WIDE),
        )
        self.robust_low, self.robust_high = (
            widgets.BoundedFloatText(
                value=value, min=0, max=100, step=0.01, description=text, style=_label()
            )
            for value, text in zip(
                RUN_DEFAULTS["robust_quantiles"],
                ("Lower quantile (%)", "Upper quantile (%)"),
                strict=True,
            )
        )
        self.robust_box = widgets.VBox([self.robust_low, self.robust_high])
        ui.set_visible(self.robust_box, False)
        return [
            self.histogram_range,
            self.robust_box,
            ui.help_text(
                "For histograms that are not exact (float images, and integer images with "
                "more values than bins). A few extreme pixels, such as hot pixels, can "
                "squeeze every other pixel into a few bins of the minimum-to-maximum range; "
                "the run then warns about a narrow range. The robust range bins between "
                "the two quantiles and counts the pixels outside separately. 8- and 16-bit "
                "histograms are the same either way. Changing it reads every image again."
            ),
        ]

    def _reset_settings(self, pre: Preflight) -> None:
        """Set the bin count limits and default for the checked pixel type.

        A bin count the user chose (edited or loaded) is kept when this pixel type takes it;
        when it does not, the run waits until a bin count is chosen again, naming it (review
        br blocker 2): a check never replaces the user's choice silently.
        """
        dtype = pre.metadata.dtype
        self._default_bins = None
        if (
            dtype is not None
            and pre.metadata.files
            and all(f.dtype_supported for f in pre.metadata.files if f.readable)
        ):
            self._default_bins = default_bin_count(dtype)
            top = min(MAX_BIN_COUNT, 2 ** (dtype.itemsize * 8)) if is_integer(dtype) else None
            low = 1 if is_integer(dtype) else MIN_FLOAT_BIN_COUNT
            self.bins_hint.value = f"<div class='mb-help'>{_bins_help(dtype)}</div>"
            self._bins_for_type(low, top or MAX_BIN_COUNT)
        self._prefill_check()
        self._recommended_changed()

    def _recommended_changed(self) -> None:
        """Show or hide the advanced settings, and say what the recommended ones are.

        The user's tick sets them back (:meth:`._Prefill._recommended_ticked`, review bw B1);
        the notebook ticks it only when they are at their defaults (:meth:`._Prefill._show_inputs`).
        """
        recommended = self.recommended.value
        ui.set_visible(self.advanced, not recommended)
        bins = getattr(self, "_default_bins", None)
        bins_text = f"{bins:,} bins per plane" if bins else "the default bin count"
        self.recommended_hint.value = (
            f"<div class='mb-help'>Recommended: {bins_text}, each plane's minimum to maximum as "
            f"the histogram range and a memory limit of {RUN_DEFAULTS['memory_limit'] / 2**30:g} "
            "GiB per plane. Ticking it also resets the hidden min_central_bins (set only from a "
            "settings file) to its default. Untick to change them.</div>"
        )
        self._refresh_run_step()

    def _settings_edited(self) -> None:
        """Show "What will happen" again after a setting changed: it plans the next run."""
        self._plan_for_next_run = True
        self._refresh_z_estimate()
        self._refresh_run_step()

    def _refresh_plan_card(self) -> None:
        """Hide "What will happen" after a run until a setting changes: it plans a *next* run."""
        done = self.result is not None and self.result.written
        ui.set_visible(self.plan_card, not done or getattr(self, "_plan_for_next_run", False))

    def _refresh_run_step(self) -> None:
        """Update what is still to do before the run, and what will happen."""
        if self.result is None:
            self.run_next.value = ""
        pre = self.preflight
        # The masks have their own item below: a mask error is fixed on the masks card.
        folder_ok = pre is not None and not has_errors(self._step1_issues())
        review = None
        if pre is not None and self.confirmed_mapping is not None:
            # Axis confirmation can resolve a preflight missing-axes error, but
            # folder, exclusion and other metadata errors must still block the run.
            review = self._axis_review(pre.metadata, self.confirmed_mapping)
            folder_ok = not has_errors(
                (
                    *pre.discovery.issues,
                    *pre.exclusion_issues,
                    *review.combined_issues(pre.metadata),
                )
            )
        items = [
            (folder_ok, "Check the experiment folder and fix any errors (step 1)"),
            (self.confirmed_mapping is not None, "Confirm the axis roles (step 2)"),
            *self._gate_items(),
        ]
        masks = self._masks_ready_item(review)
        if masks is not None:
            items.insert(1, masks)
        if self._output_file_in_the_way() is not None:
            items.insert(0, (False, "Choose an output folder that is not a file (step 1)"))
        self._refresh_masks(review)
        missing = [text for done, text in items if not done]
        if missing:
            self.run_next.value = ""
            title = ui.status(
                "warn", "Almost ready.", [f"Still to do: {missing[0][0].lower()}{missing[0][1:]}."]
            )
        else:
            title = ui.status("ok", "Ready to run.")
        self.readiness.value = title + ui.checklist(items)
        words, tooltip = self._run_words()
        self.run_button.disabled, self.run_button.tooltip = bool(missing), tooltip
        if self.run_button.icon == "play":  # not while it says that it is working
            self.run_button.description = f" {words}"
        self.run_lock.again = f"Then click {words} again."
        blocked = [f"still to do: {text[0].lower()}{text[1:]}" for text in missing[:1]]
        if len(missing) > 1:
            blocked.append(f"and {len(missing) - 1} more (see Before you run)")
        self.run_blocker.value = blocked_line(blocked) + self._older_run_note()
        self._fit_default_workers(review if folder_ok else None)
        self.plan.value = self._plan_html(review if folder_ok else None)
        self._refresh_plan_card()
        self._refresh_mask_step()

    def _gate_items(self) -> list[tuple[bool, str]]:
        """Return the answers after the axis roles that the run waits for (the image type)."""
        return [(self.confirmed_image_type is not None, "Confirm the image type (step 2)")]

    def run(self) -> RunResult | None:
        """Compute or update the histogram table (pass 2) and show what happened."""
        self._refresh_run_step()
        if self.run_button.disabled:
            return None
        try:
            self._histogram_settings()
        except ValueError as exc:
            self._clear_attempt()  # review bc F2: a refused press is this press's result
            self.run_status.value = ui.status(
                "error",
                "The histogram range cannot be used.",
                [str(exc), "Correct the quantiles in Settings above."],
            )
            return None
        try:
            self._widget_settings()  # a chosen bin count the checked pixel type cannot take
        except ValueError as exc:
            self._clear_attempt()
            self.run_status.value = ui.status("error", "The settings cannot be used.", [str(exc)])
            return None
        self._start_run()
        try:
            # The run checks every header again before its first image, with no image read to
            # report: the line says which header, and its elapsed time goes on (owner, v0.9.0).
            with self.log.attached(), self._run_wait.ticking():
                self.result = self._call_run()
        except Exception as exc:  # unexpected failures still get a readable message
            self._run_failed(exc)
            return None
        finally:
            if self.run_next.value == BUSY_NOTE:
                self.run_next.value = ""
            self._idle(self.run_button, f" {self._run_words()[0]}", "play")
        self._finish_run(self.result)
        return self.result

    def _call_run(self) -> RunResult:
        """Run :meth:`_given_inputs` through the Python API's plan (step 1's check reused).

        The settings go through every route's run request
        (:meth:`.notebook_run_settings._RunSettingsFile._run_request`): the widgets give each.
        """
        g = self._given_inputs()
        inputs = ("exclude", "masks_folder", "mask_axes", "missing_as_singleton", "image_type",
                  "keep_z_stacks")  # fmt: skip
        plan = plan_preprocessing(
            self.preflight, self._output_folder(), axes=g.mapping,
            **{name: getattr(g, name) for name in inputs},
        )  # fmt: skip
        if self._prefill_for == plan.output_folder.resolve():  # bound to the run shown
            plan = replace(plan, recorded_sha256=self._recorded_generation)
        request, tool = self._run_request(plan), self._next_tool()
        result = preprocess_dataset(plan, settings=request, progress=self._progress, consumer=tool)
        if any(issue.code == EARLIER_RUN_CHANGED for issue in result.issues):
            self._refill_unedited()  # the run now recorded, with every value the user edited
            self._settings_edited()
        return result

    def _checking(self, phase: str, done: int, total: int, path: str) -> None:
        """Show the run's own checks: each phase, and each header or image of how many.

        A phase's start and end calls without a path are placeholders (``("masks", 0, 1, "")``
        with no masks): only the headers' start, or a call with a path, gives the real total;
        an end is drawn as "N of N" only when the phase counted that total.
        """
        wait = self._run_wait
        label = PREPARING[phase]
        if wait.label != label:
            counted = phase == "headers" or bool(path)  # a call with a path has the real total
            wait.phase(label, total if counted and phase in COUNTED_PHASES else 0)
        if phase not in COUNTED_PHASES:
            return
        if path or (total > 0 and done >= total and wait.total == total):
            wait.step(done, total, path)

    def _run_failed(self, exc: Exception) -> None:
        """Show an unexpected failure in plain words, with the traceback in the details."""
        self.log.lines.append(traceback.format_exc())
        self.progress.bar_style = "danger"
        self.run_status.value = ui.status(
            "error",
            "The run stopped because of an unexpected problem.",
            [f"{type(exc).__name__}: {exc}", "Open Technical details below for the full report."],
        )
        self._show_log()

    def _finish_run(self, result: RunResult) -> None:
        """Show what the run did and, when it wrote the table, its intensity checks."""
        self._plan_for_next_run = False
        self._refresh_plan_card()
        self._show_run_result(result)
        if result.written:
            self._recorded_after_run(result)  # bound to the generation it wrote (bw B2)
            self._refresh_mask_step(open_run=True)  # the press opens the run it wrote (bc B4)
            page = self.report_link.show(result.output_folder, summary=warnings_summary(result))
        if result.report_written and not (result.written and page):  # no page: the plain report
            self.run_report.show(result.output_folder, "The run")
        self._show_log()
        if result.written:
            # A new table, even at the same path: its earlier statistics and answers go (#524).
            self._forget_comparison()
            if not result.plane_count:  # Z-stacks only: the run wrote no table
                self.csv_file.value = ""
                self.stats_status.value = ui.status("info", NO_STATISTICS)
                return
            self.csv_file.value = str(result.csv_path)
            self.stats_status.value = ui.status(
                "info",
                "The table the run just wrote is selected.",
                ["Click Calculate statistics to compare the groups (optional)."],
            )

    def _show_run_result(self, result: RunResult) -> None:
        """Show what the run wrote, or why it stopped."""
        self.run_next.value = ""
        self.progress.bar_style = "success" if result.written else "danger"
        self.run_issues.value = issues_html(result.issues) if result.issues else ""
        if not result.written:
            self._show_stopped(result)
            return
        lines = [html.escape(f"Manifest: {result.manifest_path}")]
        if result.plane_count:  # none when every image is a Z-stack
            lines.insert(0, html.escape(f"Table: {result.csv_path}"))
        if result.design_path is not None:
            lines.append(html.escape(f"Experiment design: {result.design_path}"))
        lines.append(f"Mode: <b>{result.mode}</b>")
        lines.append(f"Images read at once (worker threads): <b>{result.workers}</b>")
        if result.rebuild_reason:
            lines.append(html.escape(rebuild_line(result)))
        if result.replaced:
            lines.append("Replaced: " + html.escape(", ".join(result.replaced)))
        changes = change_lines(result.input_changes)
        if changes:
            lines.append(
                "Inputs that differ from the earlier run:<ul>"
                + "".join(f"<li>{line}</li>" for line in changes)
                + "</ul>"
            )
        done = f"Done: {plural(result.plane_count, 'plane')} in the table."
        if kept := len(self._kept_stacks()):
            table = done[:-1] + ", " if result.plane_count else "Done: "
            done = f"{table}{plural(kept, 'Z-stack')} read and kept as 3-D."
        self.run_status.value = ui.status("ok", done, lines, raw=True)
        self._show_run_tiles(result)
        if not result.plane_count:
            self.run_next.value = ui.next_steps(
                "Open the report below, then go to a tool that analyses volumes.",
                "There is no histogram table: histograms and image quality measures are not "
                "computed for Z-stacks. Give the next tool this run's output folder.",
            )
            return
        self.run_next.value = ui.next_steps(
            "Open the report below and read what to look at first.",
            "To compare the groups here (optional), open Compare groups on this page, choose how "
            "to group the images, then click Calculate statistics. "
            "You can also finish here: the histogram table is ready for later MorphoBricks bricks.",
        )

    def _show_stopped(self, result: RunResult) -> None:
        """Say what a run that stopped wrote (its report), or that it was refused (PP-8c)."""
        if any(issue.code == "output_locked" for issue in result.issues):
            self.run_lock.show(result.output_folder)
        if result.report_written:
            title = "The run stopped: no table or manifest was written."
            first = "Its report was written; the earlier results are as they were."
        else:
            title = "Nothing was written."
            first = "The run was refused before it started."
        self.run_status.value = ui.status(
            "error",
            title,
            [first, "Read the messages below; each one says what to do.", "Then run again."],
        )

    def _show_run_tiles(self, result: RunResult) -> None:
        """Show the run's headline numbers."""
        kept = 0 if result.rebuild_reason else len(result.unchanged)
        tiles = [
            ("🧩", f"{result.plane_count:,}", "planes in the table"),
            ("📖", f"{len(result.read):,}", "images read"),
            ("⏯️", f"{len(result.resumed):,}", "images resumed from an interrupted run"),
            ("♻️", f"{kept:,}", "images kept from the last run"),
            ("🆕", f"{len(result.new):,}", "new images"),
            ("✏️", f"{len(result.changed):,}", "changed images"),
            ("🗑️", f"{len(result.removed):,}", "images removed"),
            ("⛔", f"{len(result.excluded):,}", "excluded images"),
            (*checks_found(result.issues), "checks"),
        ]
        self.run_tiles.value = ui.tiles(tiles)

    def _progress(self, done: int, total: int, path: str) -> None:
        self.progress.max = max(total, 1)
        self.progress.value = done
        wait = self._run_wait
        if not path:
            wait.phase("Writing the table")
            return
        if wait.label != READING:
            wait.phase(READING, total)
        wait.step(done, total, path)
