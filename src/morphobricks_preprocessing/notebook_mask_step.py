"""Step 3 of the notebook: **Describe the masks**, the optional mask step (plan §10, PP-10d).

When the output folder of step 1 holds a run that recorded masks (a run of this session, or an
earlier one in a reopened notebook), the button runs the command line's ``masks`` step with the
same functions (:func:`.run.mask_step.prepare_mask_step`, then
:func:`.dataset_masks.check_mask_step`, the sequence ``masks`` and Python run) and the inputs
the run recorded: the experiment folder, the masks folder, the mask axes and the exclusions; the
help line names the run it describes. It reads the masks and writes ``mask_relationships.json``
to the output folder holding its lock, and shows each mask type, the relationships between the
types and their hierarchy, as suggestions to check (contract §15). The thresholds are the
defaults; the command line's ``masks`` can change them. A refusal is shown on the card (the
locked output folder with :class:`.notebook_output._LockCard`), and an embedding brick that
hides the output folder (``show_output=False``) does not get the card. Masks that changed while
they were read (``mask_changed_during_scan``, issue #165) get their error card, which says to
wait until nothing writes to them, not to correct them.
"""

from __future__ import annotations

import html
import traceback
from pathlib import Path

import ipywidgets as widgets

from . import notebook_style as ui
from .dataset_masks import (
    CHANGED,
    LOCKED,
    MASK_STEP_MEMORY,
    NO_DESCRIPTION,
    UNUSABLE,
    check_mask_step,
)
from .discovery import default_output_folder
from .fingerprint import current_fingerprint
from .manifest import MANIFEST_FILENAME
from .mask_scan import MASK_REPORT_FILENAME
from .mask_text import (
    mask_ambiguous_lines,
    mask_hierarchy_lines,
    mask_relationship_rows,
    mask_thresholds_used,
    mask_type_rows,
    per_plane_note,
    published_columns,
)
from .notebook_folder_inputs import has_default_output
from .notebook_mask_conversion import MaskConversionCard
from .notebook_output import _LockCard
from .notebook_progress import PREPARING, Wait
from .notebook_render import issues_html
from .notebook_report_link import ReportLink
from .notebook_tissue_mask import TissueMaskCard
from .run import MaskStep, MaskStepResult, RecordedMasks, mask_step
from .validation import agree, has_errors, plural

_STALE = object()
"""Marks the step as describing no run (a run is going on): the next refresh reads it again."""
_LABEL = " Describe the masks"
_ICON = "sitemap"
READING_MASKS = "Reading the masks, one image at a time"
_SUGGESTIONS = (
    "These are suggestions from the masks' pixels: check the relationships before using them. "
    "Each mask keeps the ID it was given on Masks."
)


def _heading(text: str) -> str:
    """Return a bold heading inside the card, spaced from the table above it."""
    return f"<div style='margin:12px 0 4px'><b>{html.escape(text)}</b></div>"


class _MaskStepCard:
    """Step 3's optional mask step: the button, its progress and the description."""

    def _build_mask_step_card(self) -> None:
        """Build the card, its button disabled until the output folder holds recorded masks."""
        self._mask_step_seen: object = _STALE
        self._mask_step_recorded: RecordedMasks | None = None
        self.mask_step_button = ui.button(
            _LABEL,
            style="info",
            icon=_ICON,
            tooltip="Read the masks the run recorded and describe how they relate",
            main=True,
        )
        self.mask_step_hint = widgets.HTML()
        self.mask_step_progress = widgets.IntProgress(
            value=0, min=0, max=1, bar_style="info", layout=widgets.Layout(width="99%")
        )
        ui.set_visible(self.mask_step_progress, False)
        self.mask_step_status = widgets.HTML()
        self.mask_step_lock = _LockCard("Then click Describe the masks again.")
        self.mask_step_result = widgets.HTML()
        self.mask_step_link = ReportLink()
        self.mask_step_card = ui.card(
            "Describe the masks (optional)",
            [
                ui.help_text(
                    "Reads every mask the run recorded. Optional for the histogram table; "
                    "bricks that use masks accept only masks this step has read. It describes "
                    "each mask type (one object per label, or labels in several pieces), how "
                    "the types relate (inside, grouped by, the same objects) and their "
                    "hierarchy, with the counts behind each, and writes "
                    f"<b>{MASK_REPORT_FILENAME}</b> to the output folder, as the command "
                    "line's masks step does; the report page (report.html) then shows them. "
                    "The relationship thresholds are the defaults; "
                    "the command line's masks step can change them."
                ),
                self.mask_step_hint,
                self.mask_step_button,
                self.mask_step_progress,
                self.mask_step_status,
                self.mask_step_lock.card,
                self.mask_step_result,
                self.mask_step_link.widget,
            ],
        )
        self.mask_step_button.on_click(lambda _: self._on_describe_masks())
        self.mask_conversion = MaskConversionCard(
            self._memory_limit_set
        )  # Spec ADR 0005 BM12, under this card
        self.tissue_mask = TissueMaskCard()  # Spec ADR 0005 BM15, beside Convert a mask

    def _refresh_mask_step(self, *, open_run: bool = False) -> None:
        """Offer the step when the output folder's run recorded masks; clear it for another.

        ``open_run``: a press that just published the run asks the tissue-mask card to open it
        (review bc B4); an edit of a folder box never does.
        """
        ui.set_visible(self.mask_step_card, self._show_output)
        ui.set_visible(self.mask_conversion.card, self._show_output)
        output = self._mask_step_output()
        self.mask_conversion.refresh(output)
        memo = getattr(self, "_press_memo", None)
        self.tissue_mask.refresh(output, memo=memo, open_run=open_run)
        ui.set_visible(self.tissue_mask.card, self._show_output and self.tissue_mask.offered)
        manifest = None if output is None else current_fingerprint(output / MANIFEST_FILENAME)
        if self._mask_step_seen == (output, manifest):
            return
        self._mask_step_seen = (output, manifest)
        self._clear_mask_step()
        with self.log.attached():
            recorded = None if output is None else mask_step.recorded_masks(output)
        self._mask_step_recorded = recorded if recorded and recorded.mask_types else None
        self.mask_step_button.disabled = self._mask_step_recorded is None
        self.mask_step_hint.value = f"<div class='mb-help'>{_recorded_hint(recorded)}</div>"

    def _mask_step_output(self) -> Path | None:
        """Return step 1's output folder, resolved; None without a folder or when hidden."""
        if not self._show_output:
            return None
        output = self._output_folder()
        folder = ui.clean_path(self.folder.value)
        if output:
            return Path(output).resolve()
        if not folder or not has_default_output(folder):  # none, or a drive or root (C:\)
            return None
        return default_output_folder(Path(folder).resolve()).resolve()

    def _mask_step_stale(self) -> None:
        """Clear the step and disable it while a run replaces the results it describes."""
        self._mask_step_seen = _STALE
        self._clear_mask_step()
        self.mask_step_button.disabled = True

    def _clear_mask_step(self) -> None:
        """Clear the progress, status and description of an earlier click."""
        ui.set_visible(self.mask_step_progress, False)
        self.mask_step_status.value = self.mask_step_result.value = ""
        self.mask_step_link.clear()
        self.mask_step_lock.hide()

    def _on_describe_masks(self) -> MaskStepResult | None:
        """Describe the masks the last run recorded and write ``mask_relationships.json``.

        Returns
        -------
        MaskStepResult or None
            None when the button is disabled or the step was refused or failed (the card
            says why).
        """
        self._refresh_mask_step()
        if self.mask_step_button.disabled:
            return None
        self._busy(self.mask_step_button, "Reading the masks…")
        self._clear_mask_step()
        self._mask_wait = Wait(self.mask_step_status, bar=False)  # the bar is the widget above
        self._mask_wait.start("Pairing the masks the run recorded")
        try:
            with self.log.attached():
                return self._describe_recorded_masks()
        except Exception as exc:  # unexpected failures still get a readable message
            self.log.lines.append(traceback.format_exc())
            self._mask_step_failed(
                "The masks could not be described because of an unexpected problem.",
                [f"{type(exc).__name__}: {exc}", "Open Technical details for the full report."],
            )
            return None
        finally:
            self._idle(self.mask_step_button, _LABEL, _ICON)
            self._show_log()

    def _describe_recorded_masks(self) -> MaskStepResult | None:
        """Pair, read and describe the masks with the run's recorded inputs; show the result."""
        step = mask_step.prepare_mask_step(
            None, self._mask_step_recorded.output_folder, memory_limit=self._memory_limit()
        )
        if not step.ready:
            self._show_mask_step_refused(step)
            return None
        ui.set_visible(self.mask_step_progress, True)
        self.mask_step_progress.value, self.mask_step_progress.bar_style = 0, "info"
        # The one sequence of the mask step (dataset_masks.check_mask_step), shown in cards.
        checked = check_mask_step(
            step, progress=self._mask_step_progressed, checking=self._report_drawn
        )
        result = checked.result
        if checked.failure == CHANGED:  # still being written: wait, nothing to correct
            self._mask_step_failed(
                "The masks changed while they were read: no report was written.",
                ["Read the message below; it names the masks and what to do."],
            )
            self.mask_step_result.value = issues_html(list(checked.failure_issues))
            return None
        if any(i.code == MASK_STEP_MEMORY for i in checked.failure_issues):  # roadmap B5
            self._mask_step_failed(
                "The masks are too large to read within the memory limit.",
                [
                    checked.detail,
                    "Raise the memory limit (step 3: Memory limit), or do what else the "
                    "message says, then retry.",
                ],
            )
            return None
        if checked.failure == UNUSABLE:  # masks whose pixels cannot be used (planes, labels)
            self._mask_step_failed(
                "The masks cannot be used.",
                [checked.detail, "Correct or replace the mask named, run again, then retry."],
            )
            return None
        if checked.failure == LOCKED:
            self.mask_step_progress.bar_style = "danger"
            self.mask_step_status.value = ui.status(
                "error",
                "The masks were not read: the output folder is locked.",
                ["No mask was read and nothing was written."],
            )
            self.mask_step_lock.show(step.output_folder)
            return None
        if checked.failure == NO_DESCRIPTION:  # the description is gone or unreadable (#418)
            self._mask_step_failed(
                "The masks were not read: the experiment description cannot be read.",
                ["No mask was read. Read the message below; it says what to do."],
            )
            self.mask_step_result.value = issues_html(list(result.issues))
            return None
        self.mask_step_progress.bar_style = "success"
        self._show_mask_description(step, result)
        return result

    def _mask_step_progressed(self, done: int, total: int, image: str) -> None:
        self.mask_step_progress.max = max(total, 1)
        self.mask_step_progress.value = done
        wait = self._mask_wait
        if not image:
            wait.phase("Writing the description")
            return
        if wait.label != READING_MASKS:
            wait.phase(READING_MASKS, total)
        wait.step(done, total, image)

    def _report_drawn(self, phase: str, done: int, total: int, image: str) -> None:
        """Show which picture of the report page is being made."""
        wait, label = self._mask_wait, PREPARING[phase]
        if wait.label != label:
            wait.phase(label, total)
        wait.step(done, total, image)

    def _mask_step_failed(self, title: str, lines: list[str]) -> None:
        """Show a failure as a red card; nothing was written."""
        self.mask_step_progress.bar_style = "danger"
        self.mask_step_status.value = ui.status("error", title, [*lines, "Nothing was written."])

    def _show_mask_step_refused(self, step: MaskStep) -> None:
        """Say why the masks cannot be read: no recorded experiment, mask errors or no masks."""
        if step.refusal is not None:
            title, issues = "The run's experiment folder is not recorded.", [step.refusal]
        elif has_errors(step.issues):
            title, issues = "An error stops the step: no mask was read.", list(step.issues)
        else:
            title, issues = "No masks were found with the inputs the run recorded.", []
        self.mask_step_status.value = ui.status(
            "error", title, ["Nothing was written. Read the messages below; each says what to do."]
        )
        self.mask_step_result.value = issues_html(issues) if issues else ""

    def _show_mask_description(self, step: MaskStep, result: MaskStepResult) -> None:
        """Show the mask types, relationships and hierarchy, and where the report is."""
        report = result.report
        self.mask_step_status.value = _described_status(result)
        # The declarations the scan was checked against, never the editable draft (#550).
        ids, kinds = published_columns(result.description)
        relationships = mask_relationship_rows(report)
        same = "".join(
            f"<li>{html.escape(first)} and {html.escape(second)}</li>"
            for first, second in report.same_objects
        )
        hierarchy = html.escape("\n".join(mask_hierarchy_lines(report)))
        parts = [
            _heading("Mask types (suggestions to check)"),
            ui.table(
                mask_type_rows(report, ids, kinds),
                numeric_from=2 if kinds is None else 3,  # from the Images column
            ),
            f"<div class='mb-help'>{html.escape(per_plane_note(report, ids))}</div>",
            _heading("Relationships found (suggestions to check)"),
            ui.table(relationships, numeric_from=3)
            if len(relationships) > 1
            else "<div class='mb-help'>None: no mask type is inside or grouped by another.</div>",
        ]
        if same:
            parts += [
                _heading("Two segmentations of the same objects (to check)"),
                f"<ul>{same}</ul>",
            ]
        ambiguous = "".join(
            f"<li>{html.escape(line)}</li>" for line in mask_ambiguous_lines(report)
        )
        if ambiguous:
            parts += [
                _heading("Objects given no parent (a tie, to check)"),
                f"<ul>{ambiguous}</ul>",
            ]
        parts += [_heading("Hierarchy (direct parents only)"), f"<pre>{hierarchy}</pre>"]
        if step.issues or result.issues:
            parts.append(issues_html([*step.issues, *result.issues]))
        self.mask_step_result.value = "".join(parts)
        intro = "The mask step wrote the report page again, with each mask file's state."
        self.mask_step_link.show(step.output_folder, intro)
        link = getattr(self, "report_link", None)
        if link is not None and link.widget.outputs:  # step 3's link: the same, newer page
            link.show(step.output_folder)


def _described_status(result: MaskStepResult) -> str:
    """Return the card of a written report: amber when files were refused one by one (#551)."""
    report = result.report
    refused = sorted({path for issue in result.issues if issue.is_error for path in issue.paths})
    partial = (  # the report is written without them; they stay "not yet checked"
        [
            f"But {plural(len(refused), 'mask file')} {agree(refused, 'was', 'were')} refused: "
            "they stay not yet checked and are left out of the report. Read the messages "
            "below; each says what to do."
        ]
        if has_errors(result.issues)
        else []
    )
    return ui.status(
        "warn" if partial else "ok",
        f"The masks are described: {plural(len(report.types), 'mask type')} in "
        f"{plural(report.images, 'image')}.",
        [
            *map(html.escape, partial),
            *([f"{result.reused_text}."] if result.reused_text else []),
            f"Written: <b>{html.escape(str(result.path))}</b>",
            f"Thresholds: {html.escape(mask_thresholds_used(report))}.",
            f"<b>{html.escape(_SUGGESTIONS)}</b>",
        ],
        raw=True,
    )


def _recorded_hint(recorded: RecordedMasks | None) -> str:
    """Name the run the step describes, or say why the button is disabled."""
    if recorded is None:
        return (
            "Available after a run that recorded masks: it reads the masks that run recorded "
            "(the masks folder is given in step 1)."
        )
    when = f", written {html.escape(recorded.written_at)}" if recorded.written_at else ""
    run = (
        f"the run in <b>{html.escape(str(recorded.output_folder))}</b>{when}, of "
        f"<b>{html.escape(str(recorded.experiment_root))}</b>"
    )
    if not recorded.mask_types:
        return (
            f"Describes {run}: it recorded no masks. Give a masks folder in step 1 and run again."
        )
    masks = recorded.masks_folder
    source = f" from <b>{html.escape(str(masks))}</b>" if masks else ""
    return (
        f"Describes {run}: {plural(len(recorded.mask_types), 'mask type')}{source}: "
        f"<b>{html.escape(', '.join(recorded.mask_types))}</b>."
    )
