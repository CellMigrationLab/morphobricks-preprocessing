"""The notebook's inputs start from those the earlier run recorded (audit I4).

A run given no value for an input keeps the one its output folder's manifest records
(design v0.4 §1). The notebook gives the run every input, so its widgets start from the
recorded inputs, worked out by the run's own rule (:func:`.run.planned.recorded_inputs`):
an untouched widget gives the recorded value, and an edit is a change the plan and the
run's report name. The exclusions, the histogram settings and the intensity limits are
filled when the output folder changes (as the design is read again, issue #98); the bin
count and the missing-axes answer with each check, and the image type is preselected in
step 2. The masks folder and mask axes are kept by leaving them empty (:mod:`.notebook_masks`).

**The user's intent, per key** (review bw, blocker B1). Every setting the user chose, by an
edit or a loaded settings file, is noted in one sparse mapping, :attr:`_Prefill._intent`, keyed
by the settings file's own keys (``exclude``, ``verify_content``, each histogram setting, the
hidden ``min_central_bins`` too, each intensity limit, ``memory_limit``; the bin count is
``_bins_chosen``, owner decision 58). A programmatic fill is never an intent
(:meth:`_Prefill._programmatic`). Each time the values shown are worked out again (another
output folder, an output folder without an earlier run, or a press refused because another
route published a run in between), each key shows the user's own value if there is one, else
the recorded one, else the default: the rule of every route (owner decision 10). Ticking "Use
the recommended settings" is the user's reset of exactly its keys (the bin count, the histogram
settings and the memory limit) to their defaults, kept as such.
"""

from __future__ import annotations

from collections.abc import Iterator
from contextlib import contextmanager
from dataclasses import replace
from pathlib import Path

from morphobricks_normalization.ranges import HistogramSettings

from . import notebook_style as ui
from .discovery import default_output_folder
from .notebook_options import HISTOGRAM_DEFAULTS, INTENSITY_DEFAULTS, RUN_DEFAULTS
from .report_limits import LIMIT_KEYS, ReportLimits
from .run import RunResult
from .run.planned import recorded_snapshot
from .run.recorded import ResolvedInputs
from .run_request import HISTOGRAM_KEYS, INTENSITY_KEYS

DEFAULT_MEMORY_GIB = RUN_DEFAULTS["memory_limit"] / 2**30
RECOMMENDED_KEYS = ("histogram_range", "robust_quantiles", "min_central_bins", "memory_limit")
"""The keys "Use the recommended settings" sets back, with the bin count."""


class _Prefill:
    """Fill steps 1 and 3 from the earlier run in the output folder."""

    def _init_prefill(self) -> None:
        self._recorded: ResolvedInputs | None = None
        self._prefill_for: Path | None = None
        self._prefill_root: Path | None = None  # the experiment root ``_recorded`` is of (#519)
        self._prefilled: dict[str, object] = {}
        self._recorded_generation: str | None = None  # the earlier run the widgets show
        # The answers filled at each check that the user changed: a check keeps them.
        self._edited: set[str] = set()
        # The recorded histogram settings without a widget (``min_central_bins``) are kept.
        self._histogram_base = HISTOGRAM_DEFAULTS
        self._intent: dict[str, object] = {}
        """The user's own value of each setting chosen (edited or loaded), by settings key."""
        self._filling = 0  # > 0 while the notebook, not the user, sets the widgets

    @contextmanager
    def _programmatic(self) -> Iterator[None]:
        """Set widgets for the user: no value set inside is the user's intent."""
        self._filling += 1
        try:
            yield
        finally:
            self._filling -= 1

    def _observe_intent(self) -> None:
        """Note each setting the user changes as their intent (review bw, blocker B1)."""
        checks = self.run_checks
        controls = {
            "exclude": (self.exclude,),
            "verify_content": (self.verify_content,),
            "histogram_range": (self.histogram_range,),
            "robust_quantiles": (self.robust_low, self.robust_high),
            "memory_limit": (self.memory_gib,),
            "outlier_limit": (checks.outlier_limit,),
            "saturation_limit": (checks.saturation_percent,),
            "min_images": (checks.min_images,),
            "repeat_fold_limit": (checks.repeat_fold_limit,),
            **{key: (box,) for key, box in checks.report_limits.boxes.items()},
        }
        for key, widgets_of_key in controls.items():
            for control in widgets_of_key:
                control.observe(lambda _, key=key: self._note_intent(key), names="value")
        # "Restore the defaults" sets back every limit, also those already at default.
        checks.defaults_button.on_click(lambda _: self._note_intent(*INTENSITY_KEYS, *LIMIT_KEYS))

    def _note_intent(self, *keys: str) -> None:
        """Note the values shown of ``keys`` as the user's own, unless the notebook set them."""
        if self._filling:
            return
        for key in keys:
            self._intent[key] = self._shown(key)

    def _shown(self, key: str) -> object:
        """Return the value of setting ``key`` the widgets show, as its intent is kept."""
        if key == "exclude":
            return self.exclude.value
        if key == "verify_content":
            return self.verify_content.value
        if key == "memory_limit":
            return self.memory_gib.value
        if key == "robust_quantiles":
            return (self.robust_low.value, self.robust_high.value)
        if key == "histogram_range":
            return self.histogram_range.value
        if key == "min_central_bins":
            return self._histogram_base.min_central_bins
        if key in LIMIT_KEYS:
            return self.run_checks.report_limits.values()[key]
        return self.run_checks.values()[key]  # not checked: an out-of-range limit is shown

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
                shown = self._recorded_generation
                self._read_recorded(output, root)
                if self._recorded_generation != shown:
                    # Review cb, blocker B2: another route published in the output folder since
                    # the values shown were read. The press is bound to the run now recorded,
                    # so every setting the user did not choose shows it (per key, as at
                    # another output folder), never the older run's values under its binding.
                    self._show_inputs()
                    self._prefill_bins()
                    self._prefilled = self._prefill_values()
            self._prefill_root = root
            return
        self._prefill_for, self._prefill_root = output, root
        self._edited = set()
        self._read_recorded(output, root)
        self._show_inputs()
        self._prefill_bins()
        self._prefilled = self._prefill_values()

    def _prefill_target(self) -> Path | None:
        """Return the output folder, resolved, or None while no folder is given."""
        folder = ui.clean_path(self.folder.value)
        output = self._output_folder()
        if not folder and not output or self._output_file_in_the_way() is not None:
            return None
        return Path(output or default_output_folder(folder)).resolve()

    def _show_inputs(self) -> None:
        """Show each setting: the user's own value, else the recorded one, else the default.

        Per key (review bw, blocker B1): the exclusions, ``verify_content``, each histogram
        setting (``min_central_bins``, without a widget, too), each intensity limit and the
        memory limit (never recorded: given or default, owner decision 34). The bin count is
        :meth:`_prefill_bins`'s. "Use the recommended settings" is ticked when the settings
        it sets are at their defaults, unless the user unticked it.
        """
        recorded = self._recorded
        histogram = HISTOGRAM_DEFAULTS if recorded is None else recorded.histogram_settings
        intensity = (None if recorded is None else recorded.intensity_settings) or (
            INTENSITY_DEFAULTS
        )
        values: dict[str, object] = {
            "exclude": "" if recorded is None else "\n".join(recorded.exclude),
            "verify_content": True if recorded is None else recorded.verify_content,
            "memory_limit": DEFAULT_MEMORY_GIB,
            **{key: getattr(histogram, key) for key in HISTOGRAM_KEYS},
            **{key: getattr(intensity, key) for key in INTENSITY_KEYS},
            **(ReportLimits() if recorded is None else recorded.report_limits).to_dict(),
        }
        values |= {key: value for key, value in self._intent.items() if key in values}
        defaults = {key: getattr(HISTOGRAM_DEFAULTS, key) for key in HISTOGRAM_KEYS}
        at_default = all(values[key] == value for key, value in defaults.items())
        with self._programmatic():
            self.recommended.value = bool(self._intent.get("recommended", True)) and (
                at_default
                and values["memory_limit"] == DEFAULT_MEMORY_GIB
                and self._bins_at_default()
            )
            # The range and quantiles are the widgets' (_histogram_from); the base keeps the rest.
            self._histogram_base = replace(histogram, min_central_bins=values["min_central_bins"])
            self.histogram_range.value = values["histogram_range"]
            self.robust_low.value, self.robust_high.value = values["robust_quantiles"]
            self.memory_gib.value = values["memory_limit"]
            self.exclude.value = values["exclude"]
            if values["exclude"]:
                self.exclude_box.selected_index = 0  # an exclusion is never hidden
            # Never raises (jh-B1): a saved limit out of range is shown with its error card.
            self.run_checks.report_limits.use_given({k: values[k] for k in LIMIT_KEYS})
            self.run_checks.use_given({k: values[k] for k in INTENSITY_KEYS})
            self.verify_content.value = values["verify_content"]

    def _bins_at_default(self) -> bool:
        """Return True when the bin count shown next is the pixel type's default."""
        if getattr(self, "_bins_chosen", None) is not None:
            return False  # the user's own count, kept (owner decision 58)
        if getattr(self, "_bins_default_chosen", False):
            return True
        return self._recorded_bins() in (None, getattr(self, "_default_bins", None))

    def _recommended_ticked(self) -> None:
        """Note the user's tick or untick of "Use the recommended settings".

        Ticked, it is the user's reset of exactly its keys (:data:`RECOMMENDED_KEYS` and the
        bin count) to their defaults, kept as their intent (review bw, blocker B1).
        """
        if not self._filling:
            self._intent["recommended"] = self.recommended.value
            if self.recommended.value:
                with self._programmatic():
                    self._bins_chosen = self._bins_conflict = None  # the recommended bin count
                    self._bins_default_chosen = True
                    if getattr(self, "_default_bins", None):
                        self._set_bins(self._default_bins)
                    self._histogram_base = HISTOGRAM_DEFAULTS
                    self.histogram_range.value = HISTOGRAM_DEFAULTS.histogram_range
                    self.robust_low.value, self.robust_high.value = (
                        HISTOGRAM_DEFAULTS.robust_quantiles
                    )
                    self.memory_gib.value = DEFAULT_MEMORY_GIB
                self._note_intent(*RECOMMENDED_KEYS)
        self._recommended_changed()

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
        if getattr(self, "_bins_default_chosen", False):
            if default and self.bins.value != default:
                self._set_bins(default)  # the user's "recommended": the default, kept (bw B1)
            return
        if bins is None or bins == default:
            # The pixel type's default, also over a count shown from another run (review of
            # 8 December 2026, finding 1): never kept unless the user chose it.
            if default and "bins" not in self._edited and self.bins.value != default:
                self._set_bins(default)
            return
        with self._programmatic():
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

        The generation (the SHA-256 of its manifest) binds the next press to it: a run another
        route published in between is not silently reverted to the values shown
        (``earlier_run_changed``; review of 7 December 2026, finding 1). Both are read as one
        snapshot (:func:`.run.planned.recorded_snapshot`, review bw B2).
        """
        if output is None:
            self._recorded_generation, self._recorded = None, None
        else:
            self._recorded_generation, self._recorded = recorded_snapshot(output, root)

    def _refill_unedited(self) -> None:
        """Show the run another route published since the prefill, keeping the user's intent.

        After ``earlier_run_changed`` (review of 7 December 2026, round 3, finding A): every
        setting the user did not choose shows the run now recorded, and the next press is bound
        to it; each one the user chose keeps their value (:meth:`_show_inputs`, per key, review
        bw B1). The missing-axes answer and the image type are answers, not filled values: they
        are kept as they are, and the plan names any difference from the run now recorded.
        """
        singleton = self.missing_as_singleton.value
        changed = singleton != self._prefilled.get("singleton") or "singleton" in self._edited
        bins = "bins" in self._edited
        self._prefill_for = None
        self._prefill_from_output()
        if bins:
            self._edited.add("bins")
        if changed:
            self.missing_as_singleton.set(singleton)
            self._edited.add("singleton")

    def _recorded_after_run(self, result: RunResult) -> None:
        """Bind the widgets to the generation the run just published (review bw, blocker B2).

        Read as one snapshot; when it is still the run's own manifest (``manifest_sha256``),
        its inputs are those of the output folder. When another route published after the
        run released its lock, the widgets still show this run's values: they stay bound to
        it, so the next press is refused (``earlier_run_changed``) and then shows the newer run
        with the user's own values (:meth:`_refill_unedited`), never pairing this run's
        widgets with the newer run's generation.
        """
        if self._prefill_for is None:
            return
        folder = ui.clean_path(self.folder.value)
        root = Path(folder).resolve() if folder else None
        generation, recorded = recorded_snapshot(self._prefill_for, root)
        written = result.manifest_sha256
        if written is not None and generation == written:
            self._recorded_generation, self._recorded = generation, recorded
        else:
            self._recorded_generation = written or generation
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
            "intensity": self.run_checks.values(),
            "report_limits": self.run_checks.report_limits.values(),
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
