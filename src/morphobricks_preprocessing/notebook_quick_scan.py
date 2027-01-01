"""The quick scan of the shipped notebook's first step: look before every header is read.

Owner decision (10 November 2026): the first step is *choose the folders*, then a **quick
scan** that only walks the folders (the same walk as the folder check: labels and image counts,
no image header is read) and opens **one** image chosen at random, so the user sees that this is
the right experiment before waiting for every header. Only then the explicit click **Looks
right: read all image headers** starts the folder check (the "deep scan"), with its progress.

The random image is for looking only. Its path and the seed that chose it are shown; it is drawn
from its own header by the rules of the folder pictures (:mod:`.header_preview`: only when the
header names Y and X, bound to the file as read). When that header names a channel axis, every
channel is drawn side by side across the page, each with its own contrast and its ``c=`` index,
up to :data:`.header_preview.CHANNELS_SHOWN`; with more, the line under them says "6 of N
channels shown" (owner, 10 November 2026). Nothing of the quick scan is kept: no label,
axis, header or picture of it feeds the check, the draft or the run. Changing a folder makes the
scan stale, and the check is not offered until the folders are scanned again.

The page is one column (owner, same day): the picture row, then the conditions found in a short
table, with every folder one click away.
"""

from __future__ import annotations

import html
import random
import secrets
from collections.abc import Iterator
from contextlib import contextmanager

import ipywidgets as widgets

from . import notebook_style as ui
from .discovery import DiscoveryResult, discover_experiment
from .image_tree import entries_of
from .notebook_folder_inputs import chosen_order
from .notebook_progress import Wait
from .notebook_render import blocked_line, issues_html
from .run.recorded import normalise_relative_path
from .validation import plural

SCAN_LABEL, DEEP_LABEL = " Scan the folders", " Looks right: read all image headers"
SEED_RANGE = 1_000_000
SCAN_REPEATS = "biological repeats not counted: no repeat groups declared yet"
"""The scan's words for the biological repeats: a folder scan declares no repeat group."""


def tree_html(discovery: DiscoveryResult, excluded: frozenset[str]) -> str:
    """Return the folders found as a table: labels and image count per folder (HTML)."""
    rows = [("Condition", "Biological repeat", "Technical repeat", "Images")]
    for leaf in discovery.leaves:
        count = sum(image not in excluded for image in leaf.images)
        rows.append((*leaf.labels, f"{count:,}"))
    return ui.table(rows, numeric_from=3)


def scan_summary(discovery: DiscoveryResult, excluded: frozenset[str]) -> str:
    """Return one line of counts: images, folders and conditions.

    Biological repeats are not counted: they are the repeat groups the description declares,
    never the repeat folders a scan finds (issue #456), and a scan declares none.
    """
    leaves = discovery.leaves
    images = sum(image not in excluded for image in discovery.images)
    conditions = {leaf.condition for leaf in leaves}
    parts = [
        plural(images, "image"),
        plural(len(leaves), "folder"),
        plural(len(conditions), "condition"),
        SCAN_REPEATS,
    ]
    left_out = len(discovery.images) - images
    if left_out:
        parts.append(f"{plural(left_out, 'image')} excluded")
    return " · ".join(parts)


def conditions_html(discovery: DiscoveryResult, excluded: frozenset[str]) -> str:
    """Return the folders found in short: one row per condition, every folder on demand (HTML)."""
    rows = [("Condition", "Biological repeats", "Folders", "Images")]
    by_condition: dict[str, list] = {}
    for leaf in discovery.leaves:
        by_condition.setdefault(leaf.condition, []).append(leaf)
    for condition, leaves in by_condition.items():
        repeats = list(dict.fromkeys(leaf.biological_repeat for leaf in leaves))
        count = sum(image not in excluded for leaf in leaves for image in leaf.images)
        rows.append((condition, ", ".join(repeats), f"{len(leaves):,}", f"{count:,}"))
    every = (
        f"<details class='mb-about'><summary>All {plural(len(discovery.leaves), 'folder')}"
        f"</summary>{tree_html(discovery, excluded)}</details>"
    )
    return ui.table(rows, numeric_from=2) + every


def random_image(images: list[str], seed: int) -> str | None:
    """Return the image the seed chooses among ``images`` (sorted first), None without one."""
    return random.Random(seed).choice(sorted(images)) if images else None


class _QuickScan:
    """The quick scan card of the stepper's first step, and the gate of the folder check."""

    def _build_quick_scan(self) -> None:
        """Build the scan button, its results and the line saying what blocks the check."""
        self._scanned: tuple | None = None
        self._scan: DiscoveryResult | None = None
        self._scan_generation = 0  # each press of Scan the folders is a new one (review bc B5)
        self._scan_ticking = False
        self.scan_seed: int | None = None
        self.scan_image: str | None = None
        self.scan_button = ui.button(
            SCAN_LABEL,
            style="primary",
            icon="search",
            tooltip="List the folders and show one image; no image header is read",
            main=True,
        )
        self.scan_status = widgets.HTML()
        self.scan_tree = widgets.HTML()
        self.scan_example = widgets.VBox()
        self.scan_another = ui.button(
            " Show another image", icon="random", tooltip="Choose another image at random"
        )
        self.scan_box = widgets.VBox(  # one column: the pictures, then the folders
            [self.scan_example, self.scan_roles_card, self.scan_another, self.scan_tree],
            layout=widgets.Layout(width="99%"),
        )
        self.scan_box.add_class("mb-scan")
        ui.set_visible(self.scan_box, False)
        self.check_blocker = widgets.HTML()
        self.scan_button.on_click(lambda _: self._scan_pressed())
        self.scan_another.on_click(lambda _: self._show_scan_example(None))
        self._check_label = (DEEP_LABEL, "check")
        self.check_button.description, self.check_button.icon = self._check_label
        self.check_button.button_style = "success"
        self.check_button.tooltip = "Read every image header and check the experiment"
        for box in (self.folder, self.output, self.masks_folder, self.exclude, self.folder_order):
            box.observe(lambda _: self._refresh_scan_gate(), names="value")
        self._refresh_scan_gate()

    def _scan_inputs(self) -> tuple:
        """Return the folders and exclusions as typed now (what a scan is a scan of)."""
        return self._check_inputs()

    def _scan_current(self) -> bool:
        """Return whether the folders shown were scanned as they are typed now."""
        return self._scanned is not None and self._scanned == self._scan_inputs()

    def _forget_scan(self) -> None:
        """Forget the scan: its walk, the image shown and its headers (review bc B5).

        Not only hidden: a scan of other folders never comes back as current when the boxes
        are typed back to what it scanned; a new press of **Scan the folders** is needed.
        """
        self._scan = self._scanned = None
        self.scan_image = self.scan_seed = None
        self._scan_headers = {}
        ui.set_visible(self.scan_box, False)
        self.scan_tree.value, self.scan_example.children = "", []

    def _refresh_scan_gate(self) -> None:
        """Offer the folder check only for folders scanned as typed; say what blocks it."""
        current = self._scan_current()
        if self._scanned is not None and not current:
            self._forget_scan()  # the tree and picture are of other folders
            self.scan_status.value = ui.status(
                "info",
                "The folders changed.",
                ["Press Scan the folders: nothing is read until then."],
            )
        usable = current and self._scan is not None and bool(self._scan.images)
        self.check_button.disabled = not usable
        if usable:
            reasons: list[str] = []
        elif not ui.clean_path(self.folder.value):
            reasons = ["no experiment folder is given"]
        elif not current:
            reasons = ["the folders are not scanned as they are now: click Scan the folders"]
        else:
            reasons = ["the scan found no image to read"]
        self.check_blocker.value = blocked_line(reasons)

    def _scan_pressed(self) -> None:
        """*Scan the folders* pressed: restore the earlier work first, else scan (#579).

        The only start of a scan or a restore in the stepper: an edited folder box starts
        neither.
        """
        before = (self.preflight, self._scanned)
        restore = getattr(self, "_restore_earlier_work", None)
        if restore is not None:
            restore()
        if (self.preflight, self._scanned) == before:
            self._quick_scan()

    def _quick_scan(self) -> DiscoveryResult | None:
        """Walk the folders (no header is read), show the tree and one random image.

        Returns
        -------
        DiscoveryResult or None
            What the walk found; None when no experiment folder is given.
        """
        folder = ui.clean_path(self.folder.value)
        if not folder:
            self.scan_status.value = ui.status(
                "warn", "Enter the experiment folder first.", ["Paste its path or use Browse…."]
            )
            return None
        if self.preflight is not None:  # #520, #579: a new scan makes the earlier check history
            self._clear_checked("")
        self._busy(self.scan_button, "Scanning…")
        self._forget_scan()  # nothing of an earlier scan stays shown, or usable (#579, bc B5)
        self._refresh_scan_gate()
        self._scan_generation += 1
        generation, inputs = self._scan_generation, self._scan_inputs()  # what is scanned
        wait = Wait(self.scan_status)
        wait.start("Listing the folders")
        seen = [0]

        def listed(path: str) -> None:
            seen[0] += 1
            wait.step(seen[0], 0, path)

        try:
            # The time goes on between folders, and while the one image is opened (bc F4).
            with self.log.attached(), wait.ticking(), self._ticking_scan():
                found = discover_experiment(
                    inputs[0], inputs[1], progress=listed, folder_order=chosen_order(self)
                )
                if generation != self._scan_generation or inputs != self._scan_inputs():
                    return self._scan_discarded()  # a late result is of other folders (B5)
                self._scan, self._scanned = found, inputs
                self._reset_scan_axes()
                wait.phase("Opening one image")
                self._show_scan_example(None, status=False)
        except Exception as exc:
            self._scan_failed(exc)
            if isinstance(exc, OSError) or isinstance(getattr(exc, "code", None), str):
                return None
            raise
        finally:
            self._idle(self.scan_button, SCAN_LABEL, "search")
        excluded = frozenset(normalise_relative_path(path) for path in self._excluded())
        self.scan_tree.value = conditions_html(found, excluded)
        errors = [issue for issue in found.issues if issue.is_error]
        order = [issue for issue in found.issues if issue.code == "folder_order_unsure"]
        self.scan_status.value = ui.status(
            "error" if errors else "ok" if found.images else "warn",
            f"Found {scan_summary(found, excluded)} (listed in {wait.took()}). No image header "
            "was read yet: if this is your experiment, read the headers below.",
        ) + (issues_html([*errors, *order]) if errors or order else "")
        ui.set_visible(self.scan_box, bool(found.leaves))
        self._refresh_scan_gate()
        self._show_log()
        return found

    @contextmanager
    def _ticking_scan(self) -> Iterator[None]:
        """Mark the scan's timed block (the tests see the image opened inside it)."""
        self._scan_ticking = True
        try:
            yield
        finally:
            self._scan_ticking = False

    def _scan_discarded(self) -> None:
        """Discard a scan whose folders were edited while they were listed; say so."""
        self._forget_scan()
        self.scan_status.value = ui.status(
            "info",
            "The folders changed while they were listed: that scan is not used.",
            ["Press Scan the folders again."],
        )
        self._refresh_scan_gate()

    def _scan_failed(self, exc: BaseException) -> None:
        """Forget the scan that failed and say why; the folder check stays disabled."""
        self._forget_scan()
        self.scan_status.value = ui.status(
            "error",
            "The folders could not be scanned.",
            [
                f"{type(exc).__name__}: {exc}",
                "Nothing of an earlier scan is used. On Google Colab, make sure Google Drive "
                "is mounted and the folder is there, then press Scan the folders again.",
            ],
        )
        self._refresh_scan_gate()

    def _show_scan_example(self, seed: int | None, *, status: bool = True) -> None:
        """Show one image chosen at random by ``seed`` (a new seed when None), display only."""
        found = self._scan
        if found is None:
            return
        excluded = {normalise_relative_path(path) for path in self._excluded()}
        images = [image for image in found.images if image not in excluded]
        self.scan_seed = secrets.randbelow(SEED_RANGE) if seed is None else seed
        self.scan_image = random_image(images, self.scan_seed)
        ui.set_visible(self.scan_another, len(images) > 1)
        if self.scan_image is None:
            self.scan_example.children = []
            return
        chosen = widgets.HTML(
            f"<div class='mb-help'>One image chosen at random (seed {self.scan_seed}), for "
            f"looking only: <b>{html.escape(self.scan_image)}</b>. Choose any other below.</div>"
        )
        if status:
            self._busy(self.scan_another, "Opening…")
        try:
            self._scan_entries(found, images)
        finally:
            if status:
                self._idle(self.scan_another, " Show another image", "random")
        self.scan_example.children = [chosen, self.scan_viewer.widget]
        ui.set_visible(self.scan_tree, self.preflight is None or not self._checked_current())

    def _scan_entries(self, found: DiscoveryResult, images: list[str]) -> None:
        """List the scanned images in the viewer and show the one chosen."""
        if self._checked_current():
            self.scan_viewer.select(self.scan_image)  # the check's images are listed already
            return
        kept = set(images)
        entries = tuple(e for e in entries_of(found.leaves) if e.image in kept)
        self.scan_viewer.set_entries(entries, self.scan_image)

    def _checked_current(self) -> bool:
        """Return whether the folder check on screen is of the folder typed now."""
        return self.preflight is not None and self._checked_folder == ui.clean_path(
            self.folder.value
        )


__all__ = [
    "DEEP_LABEL",
    "SCAN_LABEL",
    "_QuickScan",
    "conditions_html",
    "random_image",
    "scan_summary",
    "tree_html",
]
