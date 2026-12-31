"""Choices and fixed settings shared by the notebook's steps."""

from __future__ import annotations

import math
from types import MappingProxyType

import ipywidgets as widgets

from .image_type import FLUORESCENCE, RGB
from .run.modes import AUTO, FULL, RESTART
from .run_request import default_max_ram
from .settings import CELLPOSE, COMMON, default_settings, run_arguments

RUN_DEFAULTS = MappingProxyType(default_settings()[COMMON])
"""The run step's starting values: the ``common`` section of ``defaults.toml`` (ADR 0011)."""
CELLPOSE_DEFAULTS = MappingProxyType(default_settings(CELLPOSE)[CELLPOSE])
"""The Cellpose forms' starting values: the ``cellpose`` section of ``defaults.toml``."""
HISTOGRAM_DEFAULTS = run_arguments(default_settings())["histogram_settings"]
"""The run step's recommended histogram settings, from the same ``common`` section."""
INTENSITY_DEFAULTS = run_arguments(default_settings())["intensity_settings"]
"""The intensity checks' starting limits, from the same ``common`` section."""

ROLE_OPTIONS = [
    ("Z - depth (focal planes)", "Z"),
    ("C - channel (stain or colour)", "C"),
    ("T - time (frames)", "T"),
    ("Y - height (image rows)", "Y"),
    ("X - width (image columns)", "X"),
    ("No role (only for length 1)", "-"),
]

IMAGE_TYPE_OPTIONS = [
    ("Fluorescence - each channel is a separate stain or marker", FLUORESCENCE),
    ("RGB - colour images (red, green, blue), e.g. brightfield or histology stains", RGB),
]
IMAGE_TYPE_NAMES = {FLUORESCENCE: "Fluorescence", RGB: "RGB"}

LEVEL_OPTIONS = [
    ("Condition", "condition"),
    ("Biological repeat", "biological_repeat"),
    ("Technical repeat", "technical_repeat"),
    ("Image", "image"),
]

# Problems a user can get past by leaving the affected images out (open question 6).
EXCLUDABLE_CODES = ("unreadable_tiff", "multiple_series", "unsupported_dtype")

_SKIPPED_CODES = ("non_tiff_file", "empty_folder")

# "What will happen" is a short summary, so its lists of images fold early.
_PLAN_PATHS = 5

# Step 3's histogram range (follow-up P6, normalization contract §1.4).
HISTOGRAM_RANGE_OPTIONS = [
    ("Minimum to maximum of each plane (recommended)", "minmax"),
    ("Robust: between two quantiles, the pixels outside counted separately", "robust"),
]

# Step 3's mode (design v0.4 §1, PP-7): what each reuses, and what both keep.
MODE_OPTIONS = [
    (
        "Restart (recommended): reuse the rows of unchanged images (except after an upgrade), "
        "read new or changed ones",
        RESTART,
    ),
    ("Full: read every image again and recompute every row and check", FULL),
]
MODE_HELP = (
    "Both modes keep your confirmations (labels, design, axis roles, image type, stated pixel "
    "sizes) and write the table only when the whole run succeeds: a run that stops leaves the "
    "earlier results as they are. Full takes longer; use it to start from scratch."
)
VERIFY_CONTENT_HELP = (
    "An image counts as unchanged when its size and modification time are (for OME-Zarr, "
    "those of every file). A file rewritten with the same size and its time set back would "
    "not be seen. Verifying the content also compares each image's SHA-256 before its earlier "
    "rows are reused. This reads each file whole: twice for every image, besides reading the "
    "pixels of one the run computes. Turning it on or off reads every image "
    "again."
)

# Step 3's worker threads (issue #107). Auto under a memory cap of half the memory available when
# the notebook starts (owner, 16 November 2026), the default of every route since the owner
# decision of 7 December 2026 (``run.workers.default_workers``).
WORKER_OPTIONS = [
    ("1: one image after another", 1),
    ("2 images at once", 2),
    ("4 images at once", 4),
    ("8 images at once", 8),
    ("Auto: as many as this computer's CPUs and the memory cap allow", AUTO),
]


def default_max_ram_gib(available: int | None) -> float | None:
    """Return the default memory cap, in GiB: half of ``available`` bytes, or None.

    Rounded down to 0.1 GiB. None when the available memory is unknown or the half is below
    0.5 GiB: the notebook then starts with one image at a time. The rule is the run's own
    default (:func:`.run.workers.default_max_ram`), shown in GiB.
    """
    if default_max_ram(available) is None:
        return None
    return int(available / 2 / 2**30 * 10) / 10


def cap_help(available: int | None, cap: float | None, physical: bool = False) -> str:
    """Return the line saying where the default memory cap comes from.

    ``physical``: the figure is the computer's physical memory, not what was available
    (:func:`.run.workers.memory_is_physical`, macOS), and the line says so.
    """
    if cap is None:
        what = "physical memory" if physical else "memory this computer has available"
        return (
            f"The {what} could not be read (or is too small to share), so the notebook starts "
            "with one image at a time. Unless you choose here, the run reads its own default "
            "when it starts, and records it in run_execution.json."
        )
    if physical:
        return (
            f"Default: {cap:g} GiB, half of the {available / 2**30:.1f} GiB of physical memory "
            "this computer has (other programs' use is not counted here). Change it if other "
            "programs need more or less. Unless you change it, the run takes its own default "
            "when it starts, and records it in run_execution.json."
        )
    return (
        f"Default: {cap:g} GiB, half of the {available / 2**30:.1f} GiB this computer had "
        "available when the notebook started. Change it if other programs need more or less. "
        "Unless you change it, the run takes half of what is available when it starts, and "
        "records it in run_execution.json."
    )


def serial_note(cap: float, need: int) -> str:
    """Return the note saying why the notebook starts this dataset with one image at a time.

    ``cap`` is the default memory cap in GiB; ``need`` the bytes the largest image needs
    (:func:`.run.workers.max_ram_needed`), rounded up to 0.1 GiB so that it reads as larger.
    """
    largest = math.ceil(need / 2**30 * 10) / 10
    return (
        f"Images read at once: 1, because the default memory cap ({cap:g} GiB) is smaller than "
        f"the largest image ({largest:.1f} GiB); outputs are identical for any number. A "
        "preview: the run decides when it starts, from the images it still has to read and "
        "the memory available then, and reports it (default_cap_read_serially)."
    )


WORKERS_HELP = (
    "Each image is read whole in its own thread. Unless you choose the number or the memory cap "
    "here, the run reads small images (fewer than 4 million pixel values, all channels and planes "
    "counted) one at a time, which is faster. The outputs are "
    "byte-identical whatever the number. The speed-up is modest: most of the histogram work holds "
    "Python's global interpreter lock (GIL), so the threads mostly take turns. More images at "
    "once also needs more memory: each holds its own plane (or block) in memory."
)
MAX_RAM_HELP = (
    "With Auto only: the memory the run may use, in GiB (0: no cap). Auto then reads only as "
    "many images at once as the largest one's estimated working memory fits; an image that "
    "alone needs more stops the run before any pixel is read."
)

_MAX_PLOTTED_GROUPS = 12
# Short names of the intensity checks, for the tiles and the table's first column.
_CHECK_LABELS = {
    "image_intensity_outlier": "Image outlier",
    "repeat_intensity_shift": "Repeats differ",
    "tissue_mostly_lost": "Much less tissue",
    "nearly_all_tissue": "Nearly all tissue",
    "no_glass_found": "No glass found",
    "glass_not_sure": "Glass not sure",
    "saturated_image": "Saturated",
    "saturated_signal": "Signal saturated",
    "no_intensity_spread": "No spread",
    "channel_without_finite_pixels": "Not checked",
    "image_outlier_not_assessable": "Outlier not assessable",
    "repeat_shift_not_assessable": "Repeats not compared",
    "saturation_not_assessable": "Saturation not assessable",
}
_PACKAGE_LOGGER = "morphobricks_preprocessing"
_WIDE = {"width": "99%"}
_PAIRING_COLUMNS = widgets.Layout(
    grid_template_columns="minmax(120px, 1fr) minmax(120px, 1fr) minmax(160px, 2fr)",
    grid_gap="4px 12px",
    width="99%",
)
