"""The ``run`` command's choice for Z-stacks (Spec ADR 0010; owner answer of 2 December 2026).

``--keep-z-stacks`` is the explicit, recorded choice to describe and run Z-stacks as volumes,
without projection (``RunMode(keep_z_stacks=True)``, the run manifest's ``z_handling``):
there is no default, so a run with volumes and no choice is refused (``z_stacks_not_chosen``).
"""

from __future__ import annotations

import argparse

from .run import RunMode


def add_keep_option(run: argparse.ArgumentParser) -> None:
    """Add ``--keep-z-stacks`` / ``--no-keep-z-stacks`` to the ``run`` command."""
    run.add_argument(
        "--keep-z-stacks",
        action=argparse.BooleanOptionalAction,
        help="run Z-stacks as volumes, without projection: histograms, normalization and QC "
        "are not computed for them, and the choice is recorded. Required for Z-stacks (no "
        "default); left out: as in the earlier run",
    )


def run_mode_of(args: argparse.Namespace, links: object) -> RunMode:
    """Return the run's :class:`RunMode` from the command line, the choice for Z-stacks included."""
    return RunMode(
        args.mode,
        args.verify_content,
        links,
        args.workers,
        args.max_ram,
        keep_z_stacks=getattr(args, "keep_z_stacks", None),
    )
