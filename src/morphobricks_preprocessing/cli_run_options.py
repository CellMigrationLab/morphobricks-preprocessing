"""The ``run`` command's settings options and the size parsers the commands share.

Moved from :mod:`.cli_run` to keep that module within the line limit: :func:`parse_size`
(memory sizes such as ``1GiB``), :func:`parse_workers` (``--workers``), :func:`parse_max_ram`
(``--max-ram``) and :func:`add_run_settings` (``--settings`` and the histogram, memory, worker
and intensity-check options of ``run``). Every option left out is None: the run request
(:func:`.run_request.resolve_run_request`) takes it from ``--settings``, else the earlier run,
else the default, as on every route.
"""

from __future__ import annotations

import argparse
import re
from fractions import Fraction

from morphobricks_normalization.ranges import DEFAULT_ROBUST_QUANTILES, HISTOGRAM_RANGES

from .run_request import LIMIT_KEYS, ReportLimits, limit_help

__all__ = [
    "INTENSITY_HELP",
    "SETTING_OPTIONS",
    "add_report_limits",
    "add_run_settings",
    "parse_max_ram",
    "parse_size",
    "parse_threads",
    "parse_workers",
]

_UNITS = {
    "": 1,
    "B": 1,
    "KIB": 2**10,
    "MIB": 2**20,
    "GIB": 2**30,
    "KB": 10**3,
    "MB": 10**6,
    "GB": 10**9,
}


def parse_size(text: str) -> int:
    """Parse a memory size such as ``"1GiB"``, ``"1.5 GiB"`` or ``"1073741824"``.

    The size must be an exact whole number of bytes above 0, computed without rounding
    (``"1.5GiB"`` is 1610612736 bytes; ``"1.5"`` and ``"0.5B"`` are refused, issue #80).
    ``argparse`` calls it while reading the command line, so a refused size stops the
    command before anything is read.

    Raises
    ------
    argparse.ArgumentTypeError
        If the text is not a whole positive number of bytes.
    """
    match = re.fullmatch(r"\s*([0-9]+(?:\.[0-9]+)?)\s*([A-Za-z]*)\s*", text, flags=re.ASCII)
    unit = match.group(2).upper() if match else None
    if not match or unit not in _UNITS:
        raise argparse.ArgumentTypeError(
            f"{text!r} is not a memory size; use for example 1GiB, 512MiB or a number of bytes."
        )
    size = Fraction(match.group(1)) * _UNITS[unit]
    if size.denominator != 1 or size <= 0:
        raise argparse.ArgumentTypeError(
            f"{text!r} is not a whole number of bytes above 0; use for example 1GiB, 512MiB "
            "or a whole number of bytes."
        )
    return int(size)


def parse_workers(text: str) -> int | str:
    """Parse ``--workers``: a whole number of at least 1, or ``auto`` (issue #107).

    Raises
    ------
    argparse.ArgumentTypeError
        For any other text.
    """
    if text == "auto":
        return text
    if not re.fullmatch(r"[0-9]+", text, flags=re.ASCII) or int(text) < 1:
        raise argparse.ArgumentTypeError(f"{text!r} is not a whole number of at least 1 or auto.")
    return int(text)


def parse_threads(text: str) -> int:
    """Parse the tiled route's ``--workers``: a whole number of at least 1 (no ``auto`` here).

    The notebook's tissue-mask card reads its workers box with it too, so both refuse alike.

    Raises
    ------
    argparse.ArgumentTypeError
        For any other text, ``auto`` included.
    """
    if text == "auto":
        raise argparse.ArgumentTypeError("'auto' is not offered here; give a whole number.")
    return parse_workers(text)


def parse_max_ram(text: str) -> int:
    """Parse ``--max-ram``: a memory size (:func:`parse_size`), or ``0`` for no cap.

    Raises
    ------
    argparse.ArgumentTypeError
        If the text is neither.
    """
    return 0 if text.strip() == "0" else parse_size(text)


def add_run_settings(run: argparse.ArgumentParser) -> None:
    """Add the settings of ``run``; each one left out is the earlier run's, else the default.

    Parameters
    ----------
    run
        The ``run`` command's parser.
    """
    run.add_argument(
        "--settings",
        metavar="FILE",
        help="a settings file (TOML, or JSON for a .json name; 'settings' writes one, the "
        "notebook's Save settings too): its [common] keys are the run's settings, the options "
        "below win over it. A key it does not name keeps the earlier run's value, else its "
        "default",
    )
    run.add_argument(
        "--bins",
        type=int,
        help="number of intensity-histogram bins for each channel of an image plane (default: "
        "depends on the pixel type)",
    )
    run.add_argument(
        "--histogram-range",
        choices=HISTOGRAM_RANGES,
        help="range of histograms that are not exact (float images, and integer images with "
        "more values than bins): minmax (default, each plane's minimum to maximum) or robust "
        "(between the --robust-quantiles, the pixels outside counted separately); 8- and "
        "16-bit histograms are the same either way",
    )
    run.add_argument(
        "--robust-quantiles",
        type=float,
        nargs=2,
        metavar=("LOW", "HIGH"),
        help="quantiles in percent of the robust range, also used by the range check "
        f"(default {DEFAULT_ROBUST_QUANTILES[0]:g} {DEFAULT_ROBUST_QUANTILES[1]:g})",
    )
    run.add_argument(
        "--memory-limit",
        type=parse_size,
        metavar="SIZE",
        help="working-memory limit per plane, e.g. 2GiB (default: 1GiB)",
    )
    run.add_argument(
        "--workers",
        type=parse_workers,
        metavar="N|auto",
        help="images read in parallel (default auto on every route: as many as the CPUs allow "
        "under half the available memory; one at a time if the images are small, or, reported, if "
        "that memory is unknown or too little); 1: one after another; a number drops the "
        "--settings file's max_ram. Does not change the scientific results",
    )
    run.add_argument(
        "--max-ram",
        type=parse_max_ram,
        metavar="SIZE",
        help="total memory budget of --workers auto, for example --max-ram 8GiB (default: "
        "half the memory available; 0: no cap). An image over a budget you give stops the "
        "run before any pixel is read. Not with a number of workers (drops the file's)",
    )
    _add_image_bank(run)
    _add_intensity_checks(run)


def _add_image_bank(run: argparse.ArgumentParser) -> None:
    """Add the choice of the image bank (:mod:`.image_bank`), off unless given."""
    run.add_argument(
        "--image-bank",
        action=argparse.BooleanOptionalAction,
        help="also write the image bank: a second copy of your images at full size, with the "
        "outlines of the objects, for other programs to read. The space it takes is said before "
        "it is written (default: no image bank)",
    )


def _add_intensity_checks(run: argparse.ArgumentParser) -> None:
    """Add one option per limit of the intensity warnings."""
    checks = run.add_argument_group(
        "intensity checks", "limits of the warnings printed after the run; the defaults suit most"
    )
    for name, (kind, metavar, text) in INTENSITY_HELP.items():
        checks.add_argument(
            "--" + name.replace("_", "-"), dest=name, type=kind, metavar=metavar, help=text
        )


def add_report_limits(run: argparse.ArgumentParser) -> None:
    """Add one option per limit of the report page (:mod:`.report_limits`)."""
    page = run.add_argument_group(
        "report page limits",
        "from which size the report page names something; no measured value changes",
    )
    defaults = ReportLimits().to_dict()
    for name, text in limit_help().items():
        shown = f"{text} (default {defaults[name]:g})".replace("%", "%%")
        page.add_argument(
            "--" + name.replace("_", "-"), dest=name, type=float, metavar="N", help=shown
        )


SETTING_OPTIONS = (
    ("mode", "mode"),
    ("verify_content", "verify_content"),
    ("workers", "workers"),
    ("max_ram", "max_ram"),
    ("memory_limit", "memory_limit"),
    ("image_bank", "image_bank"),
    ("bins", "bin_count"),
    ("histogram_range", "histogram_range"),
    ("robust_quantiles", "robust_quantiles"),
    ("outlier_limit", "outlier_limit"),
    ("saturation_limit", "saturation_limit"),
    ("min_images", "min_images"),
    ("repeat_fold_limit", "repeat_fold_limit"),
    *((key, key) for key in LIMIT_KEYS),
)
"""Each settings option of ``run`` (its ``dest``) and the ``common`` key it gives."""

INTENSITY_HELP = {
    "outlier_limit": (
        float,
        "N",
        "robust deviations beyond which an image is reported (default 3)",
    ),
    "saturation_limit": (
        float,
        "FRACTION",
        "fraction of saturated pixels above which an image is reported (default 0.01, 1 %%)",
    ),
    "min_images": (int, "N", "fewest images the image comparison needs (default 5)"),
    "repeat_fold_limit": (
        float,
        "N",
        "report two biological repeats of a condition when the brightest is N times the dimmest "
        "or more (default 1.5)",
    ),
}
