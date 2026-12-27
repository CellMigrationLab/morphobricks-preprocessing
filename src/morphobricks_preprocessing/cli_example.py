"""The command line's ``example``: write the example experiment (:func:`.example.write_example`).

It prints the next command to type. A folder that already holds something is refused with exit
status 1 and nothing written; else 0.
"""

from __future__ import annotations

import argparse
from pathlib import Path

from .example import EXAMPLE_CHANNELS, EXAMPLE_IMAGES, EXAMPLE_MASKS, write_example
from .printed_commands import by_hand_lines, quote_word


def add_example_parser(commands: argparse._SubParsersAction) -> argparse.ArgumentParser:
    """Add the ``example`` command and its option; return its parser.

    Parameters
    ----------
    commands
        The command line's subcommands.

    Returns
    -------
    argparse.ArgumentParser
        The ``example`` command's parser.
    """
    command = commands.add_parser(
        "example",
        help="write a small example experiment: 12 public images with cell and nucleus masks",
    )
    command.add_argument(
        "--output",
        required=True,
        metavar="FOLDER",
        help="the folder to write it to: a new or an empty one",
    )
    return command


def example_command(args: argparse.Namespace) -> int:
    """Write the example and print the next command; return the exit status."""
    try:
        folder = write_example(args.output)
    except OSError as exc:
        print(f"Example not written: {exc}. Give --output a new folder.")
        return 1
    experiment = str(Path(folder, EXAMPLE_IMAGES))
    lines = [
        f"Example written to {folder}: 12 images in {EXAMPLE_IMAGES}, their masks in "
        f"{EXAMPLE_MASKS}, and README.md with the source and the licence.",
        f"Channels, in this order: {','.join(EXAMPLE_CHANNELS)}.",
        "Next, look at the proposed description of the experiment:",
        f"  morphobricks-preprocessing describe {quote_word(experiment)}",
        *by_hand_lines(experiment),
    ]
    print("\n".join(lines))
    return 0
