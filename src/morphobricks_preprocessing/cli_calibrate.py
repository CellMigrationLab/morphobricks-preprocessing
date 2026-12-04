"""The command line's ``calibrate``: state pixel sizes in ``calibration.csv`` (design v0.4 §3).

``calibrate`` shows the statements of the output folder's ``calibration.csv`` and, with
``--size``, ``--pixels`` or ``--remove``, changes them and writes the file (holding the
folder's lock). Each statement names its target (``.`` for the whole experiment, or a folder
or image relative to the experiment folder) and the axes it sizes; each axis is stated on its
own, so nothing exchanges the sizes of Y and X. ``run`` reads the file, records every image's
sizes with their source, and names the change in its report; no row is recomputed.
"""

from __future__ import annotations

import argparse
import sys
from functools import partial
from pathlib import Path

from .calibration import (
    CALIBRATION_AXES,
    CALIBRATION_FILENAME,
    Calibration,
    CalibrationEntry,
    calibration_entry,
)
from .calibration_io import CalibrationFormatError, read_calibration
from .discovery import default_output_folder
from .recorded_sizes import PIXELS
from .report import format_issues
from .run import OutputLockedError
from .run.calibrate import update_calibration
from .run.lock import lock_issue
from .run.output_guard import output_experiment_issues, recorded_experiment_of


def add_calibrate_parser(commands: argparse._SubParsersAction) -> argparse.ArgumentParser:
    """Add the ``calibrate`` command and its options; return its parser."""
    parser = commands.add_parser(
        "calibrate",
        help="show or state the physical pixel sizes of the images",
        description="""\
Show or state the physical pixel sizes of the images (calibration.csv in the
output folder). A stated size replaces what the image metadata say; images
without a stated size keep the sizes in their metadata, or stay uncalibrated.
The image pixels are never changed.""",
        epilog="""\
Example (every image: 0.65 micrometres along X and Y):
  morphobricks-preprocessing calibrate my_experiment --size . XY 0.65 um
  morphobricks-preprocessing run my_experiment

Run preprocessing again afterwards to record the sizes.""",
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    parser.add_argument(
        "experiment",
        nargs="?",
        help="the experiment folder, to find its default output folder (or give --output)",
    )
    parser.add_argument("--output", metavar="FOLDER", help="the output folder")
    parser.add_argument(
        "--size",
        nargs=4,
        action="append",
        default=[],
        metavar=("TARGET", "AXES", "SIZE", "UNIT"),
        help="state the physical pixel size: TARGET is . for every image, or a folder or image "
        "path relative to the experiment; AXES are X, Y and/or Z (XY: the same size for both); "
        "UNIT is a length unit such as um or nm. Example: --size . XY 0.65 um (repeatable)",
    )
    parser.add_argument(
        "--pixels",
        nargs=2,
        action="append",
        default=[],
        metavar=("TARGET", "AXES"),
        help="use pixel units rather than physical lengths for these axes; does not rescale or "
        "modify the image pixels (repeatable)",
    )
    parser.add_argument(
        "--remove",
        nargs=2,
        action="append",
        default=[],
        metavar=("TARGET", "AXES"),
        help="remove the statements for TARGET along AXES; the image metadata are used "
        "again (repeatable)",
    )
    return parser


def calibrate_command(args: argparse.Namespace) -> int:
    """Show the statements, or change and write them; return the exit status."""
    experiment = Path(args.experiment).resolve() if args.experiment else None
    if args.output:
        output = Path(args.output).resolve()
    elif experiment is not None:
        output = default_output_folder(experiment)
    else:
        print("Give the experiment folder or --output to say whose calibration to show.")
        return 1
    # Never inside the experiment given, else the one the run there recorded (#486).
    inside = output_experiment_issues(output, experiment)
    if inside:
        print(format_issues(inside))
        return 1
    if experiment is None and recorded_experiment_of(output) is None:
        # Not refused (existing users' command lines), but never silent.
        print(
            "Note: no experiment was given and none is recorded in "
            f"{output}, so it was not checked that the output folder is outside the "
            "experiment (give the experiment folder to check it).",
            file=sys.stderr,
        )
    path = output / CALIBRATION_FILENAME
    try:
        if not (args.size or args.pixels or args.remove):
            shown = read_calibration(path)[0] if path.is_file() else Calibration()
            print(calibration_summary(shown))
            return 0
        _changed(Calibration(), args)  # refuse a wrong statement before taking the lock
        changed, written = update_calibration(
            output, partial(_changed, args=args), experiment_root=experiment
        )
    except OutputLockedError as exc:
        print(format_issues([lock_issue(exc)]))
        return 1
    except (CalibrationFormatError, OSError, ValueError) as exc:
        print(f"Nothing was changed: {exc}")
        return 1
    if written is not None:
        print(
            f"Calibration saved to {written}. Run preprocessing again to record these pixel "
            "sizes; existing verified histograms can be reused."
        )
    print(calibration_summary(changed))
    return 0


def _changed(calibration: Calibration, args: argparse.Namespace) -> Calibration:
    """Apply the removals, then the statements given, in the order given."""
    for target, axes in args.remove:
        calibration = calibration.without(target, _axes(axes))
    stated: list[CalibrationEntry] = []
    for target, axes, size, unit in args.size:
        if unit == PIXELS:
            raise ValueError("give --pixels TARGET AXES to state that axes are in pixels")
        stated.extend(calibration_entry(target, axis, size, unit) for axis in _axes(axes))
    for target, axes in args.pixels:
        stated.extend(calibration_entry(target, axis, None, PIXELS) for axis in _axes(axes))
    return calibration.stating(stated)


def _axes(text: str) -> tuple[str, ...]:
    """Return the axes of ``XY``, ``Z``, ...: X, Y and Z, each at most once."""
    if not text or any(axis not in CALIBRATION_AXES for axis in text) or len(set(text)) < len(text):
        raise ValueError(f"the axes {text!r} must be X, Y and/or Z, each at most once")
    return tuple(text)


def calibration_summary(calibration: Calibration) -> str:
    """Describe the statements, one per line, or say there are none."""
    if not calibration.entries:
        return (
            "No pixel sizes have been stated. Pixel sizes are taken from the image metadata "
            "where available; otherwise the images remain uncalibrated."
        )
    lines = ["Stated pixel sizes (calibration.csv):"]
    lines.extend(
        f"  {entry.target} {entry.axis}: {entry.describe()}" for entry in calibration.entries
    )
    return "\n".join(lines)
