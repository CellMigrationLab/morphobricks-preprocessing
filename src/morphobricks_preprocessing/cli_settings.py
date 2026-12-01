"""The command line's ``settings``: write the brick's effective settings (Spec ADR 0011).

``settings [-o FILE] [--from FILE] [--section NAME ...] [--overwrite]`` writes the settings a run
would use: the defaults of the package's ``defaults.toml``, or ``--from FILE`` merged onto them
(:func:`.settings.load_settings`), every value checked. ``--section`` (repeatable) limits the
output to ``common`` and the sections named (:func:`.settings.limit_sections`). The output is
TOML, or JSON when ``-o`` ends in ``.json`` (:func:`.settings.write_settings`); without ``-o``
the TOML goes to the standard output. An existing file is never replaced unless ``--overwrite``
is given. The command reads no experiment and writes nothing else. An unknown section or key, a
value the run or Cellpose would refuse, or a file that cannot be read or written is refused,
naming it, with exit status 1 and nothing written; else 0.
"""

from __future__ import annotations

import argparse
import sys

from .settings import limit_sections, load_settings, settings_text, write_settings


def add_settings_parser(commands: argparse._SubParsersAction) -> argparse.ArgumentParser:
    """Add the ``settings`` command and its options; return its parser.

    Parameters
    ----------
    commands
        The command line's subcommands.

    Returns
    -------
    argparse.ArgumentParser
        The ``settings`` command's parser.
    """
    command = commands.add_parser(
        "settings",
        help="write the effective settings (the defaults, or a settings file merged onto them) "
        "to edit, keep or share",
    )
    command.add_argument(
        "-o",
        "--output",
        metavar="FILE",
        help="the file to write: TOML, or JSON for a .json name (default: the standard output)",
    )
    command.add_argument(
        "--from",
        dest="source",
        metavar="FILE",
        help="a settings file (TOML, or JSON for a .json name) merged onto the defaults; it may "
        "set only what it changes",
    )
    command.add_argument(
        "--section",
        dest="sections",
        action="append",
        metavar="NAME",
        help="write only common and this section (repeatable; default: every section)",
    )
    command.add_argument(
        "--overwrite",
        action="store_true",
        help="replace the file given with -o if it exists (default: refused)",
    )
    return command


def settings_command(args: argparse.Namespace) -> int:
    """Write the effective settings to ``-o`` or the standard output; return the exit status."""
    try:
        settings = load_settings(args.source)
        if args.sections is not None:
            settings = limit_sections(settings, args.sections)
        if args.output is None:
            sys.stdout.write(settings_text(settings))
            return 0
        path = write_settings(settings, args.output, overwrite=args.overwrite)
    except FileExistsError as exc:
        print(f"Settings not written: {exc}. Give --overwrite to replace it.")
        return 1
    except (ValueError, OSError) as exc:
        print(f"Settings not written: {exc}")
        return 1
    print(f"Settings written to {path}.")
    return 0
