"""The notebook's inputs start from those the earlier run recorded (audit I4).

A run given no value for an input keeps the one its output folder's manifest records
(design v0.4 §1). The notebook gives the run every input, so its widgets start from the
recorded inputs, worked out by the run's own rule (:func:`.run.planned.recorded_inputs`):
an untouched widget gives the recorded value, and an edit is a change the plan and the
run's report name. The exclusions, the histogram settings and the intensity limits are
filled when the output folder changes (as the design is read again, issue #98); the bin
count and the missing-axes answer with each check, and the image type is preselected in
step 2. An output folder without an earlier run sets back the values filled from another
folder that were not edited. The masks folder and mask axes are kept by leaving them
empty (:mod:`.notebook_masks`).
"""

from __future__ import annotations

from dataclasses import replace
from pathlib import Path

from morphobricks_normalization.ranges import HistogramSettings

from . import notebook_style as ui
from .dataset_run import recorded_generation
from .discovery import default_output_folder
from .notebook_options import HISTOGRAM_DEFAULTS, INTENSITY_DEFAULTS
from .run.planned import recorded_inputs
from .run.recorded import ResolvedInputs


class _Prefill:
    """Fill steps 1 and 3 from the earlier run in the output folder."""

    def _init_prefill(self) -> None:
        self._recorded: ResolvedInputs | None = None
        self._prefill_for: Path | None = None
        self._prefill_root: Path | None = None  # the experiment root ``_recorded`` is of (#519)
        self._prefilled: dict[str, object] = {}
        self._recorded_generation: str | None = None  # the earlier run the widgets show
        # The inputs filled at each check that the user changed: a check keeps them.
        self._edited: set[str] = set()
        # The recorded histogram settings without a widget (``min_central_bins``) are kept.
        self._histogram_base = HISTOGRAM_DEFAULTS

    def _prefill_from_output(self) -> None:
        """Fill the inputs from the earlier run, when the output folder changed."""
        if not hasattr(self, "run_checks"):
            return  # still building the pages
        output = self._prefill_target()
        folder = ui.clean_path(self.folder.value)
        root = Path(folder).resolve() if folder else None
        if output == self._prefill_for:
            if root != self._prefill_root and output is not None:
                # #519: the earlier run's confirmations are scoped by the experiment folder;
                # another one, with the same output folder, never inherits them. The inputs
                # shown (the output folder's settings, and the user's edits) are kept.
                self._recorded = recorded_inputs(output, root)
            self._prefill_root = root
            return
        self._prefill_for, self._prefill_root = output, root
        self._edited = set()
        self._read_recorded(output, root)
        if self._recorded is None:
            self._unfill()
        else:
            self._fill(self._recorded)
        self._prefill_bins()
        self._prefilled = self._prefill_values()

    def _prefill_target(self) -> Path | None:
        """Return the output folder, resolved, or None while no folder is given."""
        folder = ui.clean_path(self.folder.value)
        output = self._output_folder()
        if not folder and not output or self._output_file_in_the_way() is not None:
            return None
        return Path(output or default_output_folder(folder)).resolve()

    def _fill(self, recorded: ResolvedInputs) -> None:
        """Show the recorded exclusions, histogram settings and intensity limits."""
        self.exclude.value = "\n".join(recorded.exclude)
        if recorded.exclude:
            self.exclude_box.selected_index = 0  # an exclusion is never hidden
        histogram = recorded.histogram_settings
        # Ticking the recommended settings sets them back, so it goes first.
        chosen = getattr(self, "_bins_chosen", None) is not None  # kept (owner decision 58)
        self.recommended.value = (
            not chosen
            and histogram == HISTOGRAM_DEFAULTS
            and self._recorded_bins() in (None, getattr(self, "_default_bins", None))
        )
        self._histogram_base = histogram
        self.histogram_range.value = histogram.histogram_range
        self.robust_low.value, self.robust_high.value = histogram.robust_quantiles
        self.run_checks.use(recorded.intensity_settings or INTENSITY_DEFAULTS)
        self.verify_content.value = recorded.verify_content

    def _unfill(self) -> None:
        """Set back the values filled from another output folder that were not edited."""
        self._histogram_base = HISTOGRAM_DEFAULTS
        if not self._prefilled:
            return
        now = self._prefill_values()
        if now["exclude"] == self._prefilled["exclude"]:
            self.exclude.value = ""
        if now["intensity"] == self._prefilled["intensity"]:
            self.run_checks.restore_defaults()
        if now["verify_content"] == self._prefilled["verify_content"]:
            self.verify_content.value = True
        chosen = getattr(self, "_bins_chosen", None)
        group = ("recommended", "bins", "histogram", "memory")
        edits = {key for key in group if now[key] != self._prefilled[key]}
        if "bins" in self._edited or chosen is not None:
            edits.add("bins")
        if now["recommended"] or edits & {"recommended", "histogram"}:
            return  # the recommended settings, or the user's own histogram settings
        # Review of 8 December 2026 (round 5): ticking "recommended" sets back every value of
        # the group filled from the other folder; an edited bin count or memory limit is kept.
        self.recommended.value = True
        if edits:
            self.recommended.value = False
        if "bins" in edits:
            self.bins.value = now["bins"]
            self._bins_chosen = chosen if chosen is not None else now["bins"]
        if "memory" in edits:
            self.memory_gib.value = now["memory"]

    def _note_edits(self) -> None:
        """Note the inputs filled at a check that were changed since, before checking again."""
        if not self._prefilled:
            return
        now = self._prefill_values()
        if (now["bins"], now["recommended"]) != (
            self._prefilled["bins"],
            self._prefilled["recommended"],
        ):
            self._edited.add("bins")
        if now["singleton"] != self._prefilled["singleton"]:
            self._edited.add("singleton")

    def _prefill_check(self) -> None:
        """Show the recorded bin count after a check, which sets the pixel type's default.

        A bin count or "recommended" choice changed by the user is not filled again: the
        check sets it as it would without an earlier run.
        """
        if "bins" not in self._edited:
            self._prefill_bins()
        if self._prefilled:
            self._prefilled.update(
                bins=self.bins.value,
                recommended=self.recommended.value,
                singleton=self.missing_as_singleton.value,
            )

    def _prefill_bins(self) -> None:
        """Show the recorded bin count, when it was recorded for the checked pixel type."""
        bins = self._recorded_bins()
        if getattr(self, "_bins_chosen", None) is not None:
            return  # the user's own bin count (edited or loaded) is kept
        default = getattr(self, "_default_bins", None)
        if bins is None or bins == default:
            # The pixel type's default, also over a count shown from another run (review of
            # 8 December 2026, finding 1): never kept unless the user chose it.
            if default and "bins" not in self._edited and self.bins.value != default:
                self._set_bins(default)
            return
        self.recommended.value = False
        self._set_bins(bins)

    def _recorded_bins(self) -> int | None:
        """Return the recorded bin count the run would reuse for the checked images."""
        recorded, pre = self._recorded, self.preflight
        if recorded is None or recorded.bin_count is None or pre is None:
            return None
        dtype = pre.metadata.dtype
        # The run reuses a bin count only for the pixel type it was recorded for.
        if dtype is None or recorded.bins_recorded_for != dtype.name:
            return None
        return recorded.bin_count if self.bins.min <= recorded.bin_count <= self.bins.max else None

    def _recorded_missing_as_singleton(self) -> bool:
        """Return the missing-axes answer the earlier run recorded (False without one).

        Once the user changed it, a check asks again (False), as without an earlier run.
        """
        if "singleton" in self._edited:
            return False
        return self._recorded is not None and self._recorded.missing_as_singleton

    def _recorded_image_type(self, rgb_allowed: bool) -> str | None:
        """Return the image type the earlier run recorded, if it can be chosen now."""
        kind = None if self._recorded is None else self._recorded.image_type
        return None if kind == "rgb" and not rgb_allowed else kind

    def _read_recorded(self, output: Path | None, root: Path | None) -> None:
        """Read the earlier run in ``output`` whose values the widgets show, and its generation.

        The generation (the SHA-256 of its manifest, taken before it is read) binds the next
        press to it: a run another route published in between is not silently reverted to the
        values shown (``earlier_run_changed``; review of 7 December 2026, finding 1).
        """
        self._recorded_generation = None if output is None else recorded_generation(output)
        self._recorded = None if output is None else recorded_inputs(output, root)

    def _refill_unedited(self) -> None:
        """Show the run another route published since the prefill, keeping the user's edits.

        After ``earlier_run_changed`` (review of 7 December 2026, round 3, finding A): the values
        filled from the earlier run and not edited show the run now recorded, and the next press
        is bound to it; a value the user edited (it differs from the one filled) is kept. The
        missing-axes answer and the image type are answers, not filled values: they are kept
        as they are, and the plan names any difference from the run now recorded.
        """
        before = self._prefill_values()
        edited = {key for key, value in before.items() if value != self._prefilled.get(key)}
        edited |= {"bins", "singleton"} & self._edited
        self._prefill_for = None
        self._prefill_from_output()
        group = edited & {"recommended", "bins", "histogram", "memory"}
        if "recommended" in group or (group and not before["recommended"]):
            self.recommended.value = before["recommended"]  # ticked first: it sets the rest
        if "bins" in group and not before["recommended"]:
            self.bins.value = before["bins"]
            self._edited.add("bins")
        if "histogram" in group and not before["recommended"]:
            self.histogram_range.value = before["histogram"][0]
            self.robust_low.value, self.robust_high.value = before["histogram"][1:]
        if "memory" in group and not before["recommended"]:
            self.memory_gib.value = before["memory"]
        if "exclude" in edited:
            self.exclude.value = before["exclude"]
        if "intensity" in edited:
            self.run_checks.use(before["intensity"])
        if "singleton" in edited:
            self.missing_as_singleton.set(before["singleton"])
            self._edited.add("singleton")
        if "verify_content" in edited:
            self.verify_content.value = before["verify_content"]

    def _recorded_after_run(self) -> None:
        """Take the inputs the run just recorded as those of the output folder."""
        if self._prefill_for is not None:
            folder = ui.clean_path(self.folder.value)
            root = Path(folder).resolve() if folder else None
            self._read_recorded(self._prefill_for, root)
            self._prefilled = self._prefill_values()
            self._edited = set()  # what was run is now what is recorded

    def _prefill_values(self) -> dict[str, object]:
        """Return the values of the filled widgets, to tell later which were edited."""
        return {
            "exclude": self.exclude.value,
            "recommended": self.recommended.value,
            "bins": self.bins.value,
            "histogram": (
                self.histogram_range.value,
                self.robust_low.value,
                self.robust_high.value,
            ),
            "intensity": self.run_checks.settings(),
            "singleton": self.missing_as_singleton.value,
            "verify_content": self.verify_content.value,
            "memory": self.memory_gib.value,  # set back by ticking "recommended"
        }

    def _histogram_from(
        self, histogram_range: str, quantiles: tuple[float, float]
    ) -> HistogramSettings:
        """Return the histogram settings chosen, with the recorded ones without a widget."""
        return replace(
            self._histogram_base, histogram_range=histogram_range, robust_quantiles=quantiles
        )
