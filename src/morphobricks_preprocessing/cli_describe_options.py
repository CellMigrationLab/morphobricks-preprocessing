"""The ``describe`` command's options: its parser, help texts and fast-mode options.

Moved from :mod:`.cli_describe` (which re-exports :func:`add_describe_parser`) to keep that
module within the line limit. What the options mean is in :mod:`.cli_describe`.
"""

from __future__ import annotations

import argparse

from .cli_consumer import add_consumer_options
from .folder_order import FOLDER_ORDERS

__all__ = ["add_describe_parser"]


def add_describe_parser(commands: argparse._SubParsersAction) -> argparse.ArgumentParser:
    """Add the ``describe`` command and its options; return its parser."""
    describe = commands.add_parser(
        "describe",
        help="preview an experiment description or publish it with --publish",
        description="""\
Preview an experiment description: the proposed IDs of conditions and repeats,
and the questions still open. With --publish and the options below, validate
and save it (morphobricks.toml in the output folder); every check, run and masks
command needs a published description.

Fast publication from the command line creates a new description for an
experiment with one shared channel list. The same command given again adds the
folders that joined since. Use the notebook to edit an existing description,
change repeat pairing or describe acquisitions with different
channel lists or orders.""",
        epilog="""\
Example (two fluorescence channels stored in the order collagen, fibronectin):
  morphobricks-preprocessing describe my_experiment
  morphobricks-preprocessing describe my_experiment \\
      --channels COL,FN --image-type channels \\
      --accept-ids --comparable --confirmed-on 2026-12-04 --publish

Review the proposed IDs before accepting them. Give --comparable only if it is
true. Then check and run preprocessing.""",
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    describe.add_argument(
        "experiment",
        help="folder containing your original experiment images, organised by condition and repeat",
    )
    describe.add_argument(
        "--output",
        metavar="FOLDER",
        help="folder that holds (or will hold) the published description, morphobricks.toml "
        "(default: EXPERIMENT_MorphoBricks_Preprocessing beside the images folder)",
    )
    describe.add_argument(
        "--exclude",
        action="append",
        default=[],
        metavar="PATH",
        help="image to leave out, relative to the experiment folder (repeatable)",
    )
    describe.add_argument(
        "--strict",
        action="store_true",
        help="use separate channel descriptions for each acquisition; complete and publish "
        "them in the notebook. By default, one channel list is used for the whole experiment",
    )
    _add_fast_options(describe)
    describe.add_argument(
        "--publish",
        action="store_true",
        help="validate and save the description; without --publish, show a preview only. "
        "When a question is still open, exit with status 1 and list it",
    )
    return describe


def _add_folder_order(describe: argparse.ArgumentParser) -> None:
    """Add ``--folder-order`` (:mod:`.folder_order`)."""
    describe.add_argument(
        "--folder-order",
        choices=tuple(FOLDER_ORDERS),
        help="what the first folders are. condition_first (the default): condition / biological "
        "repeat / technical repeat; repeat_first: biological repeat / condition / technical "
        "repeat. Kept with the description, so check and run read the folders the same way",
    )


def _add_planned(describe: argparse.ArgumentParser) -> None:
    """Add ``--planned``: folders whose images are still to come (:mod:`.added_folders`)."""
    describe.add_argument(
        "--planned",
        action="append",
        default=[],
        metavar="FOLDER",
        help="a folder you will add later, for example control/day2/A01 (repeatable), so that a "
        "live session can measure its images as soon as they are saved. Give it with the other "
        "options and --publish. Once its images are there, give the same command again to add "
        "the folder to the description",
    )


def _add_dimension_options(describe: argparse.ArgumentParser) -> None:
    """Add what the user states about the stored dimensions, as for ``check`` and ``run``."""
    describe.add_argument(
        "--axes",
        metavar="ROLES",
        help="roles of the stored dimensions, in their stored order (as for check and run), when "
        "the image headers do not name them: for example ZYX for Z-stacks. Not needed for "
        "images whose headers name every axis",
    )
    describe.add_argument(
        "--missing-as-singleton",
        action="store_true",
        help="confirm that an image without a particular dimension has size 1 along it, for "
        "example a plane image beside Z-stacks; give it to check and run too",
    )


def _add_fast_options(describe: argparse.ArgumentParser) -> None:
    """Add the fast-mode statements of ``describe`` (Spec ADR 0006, :mod:`.fast_answers`)."""
    describe.add_argument(
        "--channels",
        metavar="ID,ID,...",
        help="channel names separated by commas, in the order stored in the images (C0, C1, "
        "...), for example COL,FN; give it only when all acquisitions have the same channels "
        "in the same order",
    )
    describe.add_argument(
        "--image-type",
        choices=("channels", "rgb"),
        help="channels: separate stains or markers, such as fluorescence; rgb: red, green "
        "and blue colour images (use --channels R,G,B). Never inferred",
    )
    describe.add_argument(
        "--accept-ids",
        action="store_true",
        help="accept the proposed identifiers of conditions and repeats; review them with "
        "describe first, and give --id for folders without a valid proposed ID",
    )
    describe.add_argument(
        "--id",
        action="append",
        default=[],
        metavar="FOLDER=ID",
        help="assign a folder an identifier without renaming it, for example "
        "--id control=ctrl (repeatable). If a name occurs at more than one folder level, "
        "write condition:NAME=ID, repeat:NAME=ID or technical:NAME=ID",
    )
    describe.add_argument(
        "--comparable",
        action="store_true",
        help="confirm that the samples of each biological repeat were prepared and acquired "
        "under comparable conditions; give this option only if that statement is true",
    )
    describe.add_argument(
        "--confirmed-on",
        metavar="YYYY-MM-DD",
        help="the date on which you confirm the description, written YYYY-MM-DD",
    )
    describe.add_argument(
        "--rgb-header-override",
        action="append",
        nargs="?",
        const=True,
        default=[],
        metavar="FOLDER",
        help="with --image-type rgb: use only for images known to store red, green and "
        "blue as three interleaved samples per pixel although their TIFF headers do not say "
        "RGB. Without a folder, applies to all acquisitions; otherwise give an acquisition "
        "folder relative to the experiment, for example CTRL/rep1 (repeatable). Place the "
        "experiment folder before this option. An image that is not three interleaved "
        "samples is still refused",
    )
    _add_folder_order(describe)
    _add_dimension_options(describe)
    add_consumer_options(describe)  # Spec ADR 0009 (O7): fast-mode publication only
    _add_planned(describe)
