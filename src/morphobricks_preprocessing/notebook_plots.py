"""The notebook's plots (PNG images) and the intensity-check limits panel."""

from __future__ import annotations

import io
from collections.abc import Mapping, Sequence

import numpy as np
from morphobricks_normalization.checks import IntensityCheckSettings
from morphobricks_normalization.pooling import NoValidPixelsError, PooledHistogram
from morphobricks_normalization.records import PlaneRecord

try:
    import ipywidgets as widgets
    from matplotlib.figure import Figure
except ImportError as exc:  # pragma: no cover - depends on the environment
    raise ImportError(
        "The notebook interface needs ipywidgets and matplotlib. Install them with: "
        'pip install "morphobricks-preprocessing[notebook]"'
    ) from exc

from . import notebook_style as ui
from .intensity import (
    CHECK_TITLES,
    INTENSITY_CODES,
    IntensityReport,
    cumulative_share,
)
from .notebook_intensity_findings import actions_html, issues_table_html
from .notebook_options import _MAX_PLOTTED_GROUPS, INTENSITY_DEFAULTS
from .notebook_render import _label
from .notebook_report_limits import ReportLimitBoxes
from .notebook_values import display_range
from .planes import Plane
from .report_limits import ReportLimits
from .run_labels import NO_LABELS, RunLabels

OUTLIER_LIMIT_MIN = 0.5
"""The outlier box's step, in robust deviations: a bound of the interface, not a scientific
threshold. Until v0.11.1 it was also the box's minimum; the box now accepts any value and the
shared settings validate it (ChatGPT fo F1). The registered name is kept (ADR 0014 G3, G6;
decision 65 of 8 December 2026): removing or renaming it needs an owner decision."""


class IntensityPanel:
    """The four limits of the run's intensity checks, folded under "Check settings".

    The run's checks are made by :func:`.intensity.check_intensities`; their findings and plots
    are on the report page (``report.html``), not in the notebook (owner decision of
    14 December 2026).

    Parameters
    ----------
    title
        Card header.
    explanation
        Help line under it (HTML).
    """

    def __init__(self, title: str, explanation: str):  # noqa: ANN204
        self.records: list[PlaneRecord] = []
        # (the values shown, the exact values they were set from), in settings order
        self._used: tuple[tuple, tuple] | None = None
        self.problem = widgets.HTML("")
        self.report_limits = ReportLimitBoxes()
        self._build_settings_box()
        self.card = ui.card(title, [ui.help_text(explanation), self.settings_box])
        self.defaults_button.on_click(lambda _: self.restore_defaults())
        for box in (*self._boxes(), *self.report_limits.boxes.values()):
            box.observe(lambda _: self.checked(), names="value")

    def _build_settings_box(self) -> None:
        """Build the folded "Check settings": the limits and "Restore the defaults"."""
        self._build_limits()
        self.defaults_button = ui.button(
            " Restore the defaults",
            style="warning",
            icon="undo",
            tooltip="Every limit here, those under Advanced included",
        )
        self.settings_box = ui.accordion(
            "Check settings",
            [
                widgets.VBox(
                    [
                        self.outlier_limit,
                        ui.help_text(
                            "How far, in robust deviations (the spread of the others, "
                            "insensitive to single outliers), an image's median or high "
                            "percentile may be from the other images of its condition and "
                            "biological repeat. Default 3; larger values report fewer."
                        ),
                        self.saturation_percent,
                        ui.help_text(
                            "Share of an image's pixels at the largest value of its pixel type "
                            "(for example 255 in 8-bit images) above which it is reported as "
                            "saturated. Default 1 %."
                        ),
                        self.min_images,
                        ui.help_text(
                            "For the outlier check only: an image is compared with the others "
                            "of its condition and biological repeat when they are at least "
                            "this many, since a few images say little about what is usual. "
                            "Default 5. The repeat check below does not use it."
                        ),
                        self.repeat_fold_limit,
                        ui.help_text(
                            "Two biological repeats of a condition are reported when the "
                            "brightest is this many times the dimmest, in the images' median "
                            "or high percentile. Compared from 2 repeats on, whatever their "
                            "number of images. Any limit above 1; default 1.5; larger values "
                            "report fewer."
                        ),
                        self.report_limits.fold,
                        self.defaults_button,
                        self.problem,
                    ]
                )
            ],
        )

    def _build_limits(self) -> None:
        """Build the four limits of the checks, at their default values.

        The widgets take any number, never clamped to a range (ChatGPT fo F1): the shared
        settings class checks the limits (:meth:`settings` raises ``ValueError`` for one out of
        its range, as the command line and Python do), so a limit valid there is never changed
        by the notebook.
        """
        defaults = INTENSITY_DEFAULTS
        self.outlier_limit = widgets.FloatText(
            value=defaults.outlier_limit,
            step=OUTLIER_LIMIT_MIN,
            description="Outlier limit",
            style=_label(),
        )
        self.saturation_percent = widgets.FloatText(
            value=100 * defaults.saturation_limit,
            step=0.5,
            description="Saturated pixels (%)",
            style=_label(),
        )
        self.min_images = widgets.IntText(
            value=defaults.min_images, description="Fewest images", style=_label()
        )
        self.repeat_fold_limit = widgets.FloatText(
            value=defaults.repeat_fold_limit,
            step=0.1,
            description="Repeats differ (fold)",
            style=_label(),
        )

    def _shown(self) -> tuple[float, float, int, float]:
        """Return the values the four widgets show."""
        return (
            self.outlier_limit.value,
            self.saturation_percent.value,
            self.min_images.value,
            self.repeat_fold_limit.value,
        )

    def _boxes(self) -> tuple[widgets.Widget, ...]:
        """Return the four limit boxes, in settings order."""
        return (
            self.outlier_limit,
            self.saturation_percent,
            self.min_images,
            self.repeat_fold_limit,
        )

    def settings(self) -> IntensityCheckSettings:
        """Return the limits as currently set, checked; an out-of-range one is shown and raised.

        Raises
        ------
        ValueError
            For a limit outside its range (the settings class's message), one of the report
            page (:attr:`report_limits`) included, also shown
            under the boxes until the limits are valid again.
        """
        try:
            found = IntensityCheckSettings(**self.values())
            self.report_limits.settings()
        except ValueError as exc:
            self.problem.value = ui.status("error", "A check limit cannot be used", [str(exc)])
            raise
        self.problem.value = ""
        return found

    def checked(self) -> IntensityCheckSettings | None:
        """Return the limits checked, or None for an out-of-range one (shown under the boxes)."""
        try:
            return self.settings()
        except ValueError:
            return None

    def values(self) -> dict[str, object]:
        """Return the limits as currently set, by settings key, not checked.

        Each limit set by :meth:`use` is kept exactly while its widget is unedited, whatever
        the other widgets do (a fraction shown as a percentage does not always come back as
        the same float; ChatGPT fo F1).
        """
        shown = self._shown()
        typed = (shown[0], shown[1] / 100, shown[2], shown[3])
        if self._used is None:
            values = typed
        else:
            was, kept = self._used
            values = tuple(
                k if now == before else new
                for now, before, k, new in zip(shown, was, kept, typed, strict=True)
            )
        keys = ("outlier_limit", "saturation_limit", "min_images", "repeat_fold_limit")
        return dict(zip(keys, values, strict=True))

    def use(self, settings: IntensityCheckSettings) -> None:
        """Show ``settings`` as the limits, e.g. those an earlier run recorded."""
        self.outlier_limit.value = settings.outlier_limit
        self.saturation_percent.value = 100 * settings.saturation_limit
        self.min_images.value = settings.min_images
        self.repeat_fold_limit.value = settings.repeat_fold_limit
        self._used = (
            self._shown(),
            (
                settings.outlier_limit,
                settings.saturation_limit,
                settings.min_images,
                settings.repeat_fold_limit,
            ),
        )

    def use_given(self, given: Mapping[str, object]) -> None:
        """Show the limits ``given`` names, leave the others as typed; never raises.

        A box holding an out-of-range limit does not stop the given ones from being shown: the
        error card is shown or cleared for the boxes as they are afterwards.
        """
        keys = ("outlier_limit", "saturation_limit", "min_images", "repeat_fold_limit")
        kept = list(self.values().values())  # each exact while its box is unedited, unchecked
        for i, key in enumerate(keys):
            if key in given:
                kept[i] = given[key]
        self.outlier_limit.value = kept[0]
        self.saturation_percent.value = 100 * kept[1]
        self.min_images.value = kept[2]
        self.repeat_fold_limit.value = kept[3]
        self._used = (self._shown(), tuple(kept))
        self.checked()  # the error card follows the boxes as they now are

    def restore_defaults(self) -> None:
        """Set the default limits again."""
        self.use(INTENSITY_DEFAULTS)
        self.report_limits.use_given(ReportLimits().to_dict())
        self.checked()


def intensity_findings_html(report: IntensityReport, labels: RunLabels = NO_LABELS) -> str:
    """Render the intensity warnings as a table, then what to do about each kind."""
    if not report.warnings:
        return ""
    titles = {code: CHECK_TITLES[code] for code in INTENSITY_CODES}
    actions = actions_html(report.warnings, titles)
    table = issues_table_html(report.warnings, labels.channel)
    return table + ui.status("info", "What to do", actions, raw=True)


def plane_png(plane: Plane, size: float = 4.2) -> bytes:
    """Render a plane as a PNG image for the preview."""
    pixels = plane.pixels
    vmin, vmax = display_range(pixels)
    height = size * pixels.shape[0] / max(pixels.shape[1], 1)
    figure = Figure(figsize=(size, max(min(height, 2 * size), 0.5)))
    axes = figure.add_axes((0, 0, 1, 1))
    axes.imshow(pixels, cmap="gray", vmin=vmin, vmax=vmax, interpolation="nearest", aspect="auto")
    axes.set_axis_off()
    buffer = io.BytesIO()
    figure.savefig(buffer, format="png", dpi=100)
    return buffer.getvalue()


TILE_INCHES = 1.6
DRAWN_SIDE = 384
"""The most pixels along a side handed to the drawing (a larger plane is strided)."""
DPI = 100


def tile_label(label: str, shape: tuple[int, int]) -> str:
    """Return a tile's caption: its coordinate and the plane's height and width in pixels."""
    size = f"{shape[0]} × {shape[1]} px"
    return f"{label} · {size}" if label else f"{size} (height × width)"


def example_png(rows: Sequence[tuple[str, Sequence[tuple[str, np.ndarray]]]]) -> bytes:
    """Draw the example: one titled row of tiles per role, each tile with its label.

    Parameters
    ----------
    rows
        ``(row title, [(tile label, pixels), ...])`` per row; ``pixels`` is a (Y, X) array.

    Returns
    -------
    bytes
        A PNG picture.
    """
    columns = max(len(tiles) for _, tiles in rows)
    row_height = TILE_INCHES + 0.5
    figure = Figure(figsize=(max(columns, 2) * TILE_INCHES, len(rows) * row_height), dpi=DPI)
    for r, (title, tiles) in enumerate(rows):
        top = 1 - r / len(rows)
        figure.text(0.01, top - 0.02 / len(rows), title, fontsize=9, fontweight="bold", va="top")
        for c, (label, pixels) in enumerate(tiles):
            width = 1 / max(columns, 2)
            box = (
                c * width + 0.01,
                top - 1 / len(rows) + 0.02 / len(rows),
                width - 0.02,
                TILE_INCHES / row_height / len(rows) - 0.02 / len(rows),
            )
            axes = figure.add_axes(box)
            step = max(1, max(pixels.shape) // DRAWN_SIDE)
            shown = pixels[::step, ::step]
            low, high = display_range(shown)
            axes.imshow(shown, cmap="gray", vmin=low, vmax=high, interpolation="nearest")
            axes.set_anchor("N")
            axes.set_axis_off()
            axes.set_title(label, fontsize=8, pad=2)
    buffer = io.BytesIO()
    figure.savefig(buffer, format="png", dpi=DPI)
    return buffer.getvalue()


def distribution_png(groups: dict[tuple[str, ...], list]) -> bytes | None:
    """Plot the cumulative intensity distribution of each group, one panel per channel ID.

    Channels are never pooled together (issue #104) and are matched by canonical ID, never by
    position: each panel holds one channel's curves, one per group that has it (up to 12
    groups), each with its own intensity axis. A group's curve pools the planes that have the
    channel: call it only after :func:`.report.group_summaries` accepted the grouping (it
    refuses partial presence unless the user chose ``planes_with_channel``).
    """
    shown = list(groups.items())[:_MAX_PLOTTED_GROUPS]
    channels = sorted({c for _, members in shown for r in members for c in r.channels})
    panels = []
    for channel in channels:
        curves = []
        for key, members in shown:
            having = [r.channel_histogram(channel) for r in members if r.has_channel(channel)]
            if not having:
                continue
            try:
                pooled = PooledHistogram(having)
            except NoValidPixelsError:
                continue
            label = " / ".join(key[-2:]) if len(key) > 1 else key[0]
            curves.append((label, pooled, cumulative_share(pooled)))
        if curves:
            panels.append((channel, curves))
    if not panels:
        return None
    figure = Figure(figsize=(7.2, 3.4 * len(panels)))
    for index, (channel, curves) in enumerate(panels):
        axes = figure.add_subplot(len(panels), 1, index + 1)
        low = min(p.percentile(0.1) for _, p, _ in curves)
        high = max(p.percentile(99.9) for _, p, _ in curves)
        for label, pooled, cumulative in curves:
            axes.step(pooled.values, cumulative, where="post", label=label, linewidth=1.4)
        if high > low:
            axes.set_xlim(low, high)
        axes.set_ylim(0, 1)
        axes.set_xlabel(f"Intensity, channel {channel}")
        axes.set_ylabel("Share of pixels at or below")
        axes.grid(alpha=0.3)
        axes.legend(fontsize=8, loc="lower right", frameon=False)
        title = f"Channel {channel}"
        if len(groups) > _MAX_PLOTTED_GROUPS:
            title += f": first {_MAX_PLOTTED_GROUPS} of {len(groups)} groups"
        axes.set_title(title, fontsize=9)
    figure.tight_layout()
    buffer = io.BytesIO()
    figure.savefig(buffer, format="png", dpi=100)
    return buffer.getvalue()
