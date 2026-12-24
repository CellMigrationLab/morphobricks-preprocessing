"""What to do about images whose planes do not fit the memory limit (``plane_over_memory_limit``).

A plane stored compressed in one piece is decoded whole, so the way out is one conversion to
OME-Zarr with a limit high enough for that one decode: the copy is stored in chunks of 1024 x
1024 pixels (:data:`.ome_zarr_copy.CHUNK_SIDE`) and is then read in pieces within the default
limit, by this step and by every later one. A run with a higher limit also works, but each later
program decodes the whole plane again. The texts name the command and the limit that work, and
say so when this computer has too little free memory (:func:`.memory_figures.process_memory`).

:func:`.planes.check_planes` finds the images; :func:`with_advice` completes its error for a run
or a check, and for a conversion, which is never told to convert.
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import dataclass, replace
from pathlib import Path

from morphobricks_normalization.ranges import HistogramSettings

from .axes import AxisMapping
from .memory_figures import process_memory
from .planes import format_bytes, plane_layout
from .shell_words import axes_option, by_hand_text, quote_word
from .validation import ValidationIssue
from .zarr_input import is_zarr_store

OVER_LIMIT = "plane_over_memory_limit"
COPY_SUFFIX = "_zarr"
"""Added to the experiment folder's name for the folder of copies the command names."""
MEMORY_SETTING = "Memory limit (GiB)"
"""The notebook's box for the memory limit."""
READ_IN_PIECES = (
    "The copies are read in pieces within the default limit, here and in every later program."
)
SMALLER_CHUNKS = "Or export the OME-Zarr images again with smaller chunks, such as 1024 x 1024."


@dataclass(frozen=True)
class ConvertCommand:
    """What the ``convert`` command of a run's experiment needs to be typed as it is.

    Attributes
    ----------
    root
        The experiment folder.
    axes
        The confirmed roles, as ``--axes`` takes them.
    output
        The run's output folder, or None for the default one.
    exclude, missing_as_singleton
        The run's exclusions and its answer on missing dimensions.
    """

    root: Path
    axes: str
    output: Path | None = None
    exclude: Sequence[str] = ()
    missing_as_singleton: bool = False

    def text(self, limit: str) -> str:
        """Return the command with ``--memory-limit limit``, each path quoted for the shell."""
        copies = self.root.with_name(self.root.name + COPY_SUFFIX)
        words = [
            f"morphobricks-preprocessing convert {quote_word(str(self.root))}",
            f"--to {quote_word(str(copies))} {axes_option(self.axes)} --store ome-zarr",
            f"--memory-limit {limit}",
        ]
        if self.output is not None:
            words.append(f"--output {quote_word(str(self.output))}")
        words += [f"--exclude {quote_word(path)}" for path in self.exclude]
        words += ["--missing-as-singleton"] if self.missing_as_singleton else []
        given = "" if self.output is None else str(self.output)
        return " ".join(words) + by_hand_text(str(self.root), str(copies), given, *self.exclude)


def _limit_for(need: int) -> tuple[str, str]:
    """Return a limit of at least ``need`` bytes: for ``--memory-limit``, and in GiB for the box.

    Rounded up to whole GiB, or to whole MiB below 1 GiB.
    """
    if need >= 2**30:
        gib = -(-need // 2**30)
        return f"{gib}GiB", str(gib)
    mib = -(-need // 2**20)
    return f"{mib}MiB", f"{-(-mib * 100 // 1024) / 100:g}"


def _in_the_notebook(need: int, chunked: bool) -> str:
    """Return the notebook's settings and buttons: the limit, then the copy unless ``chunked``."""
    box = (
        "untick Use the recommended settings under Settings and set "
        f"{MEMORY_SETTING} to {_limit_for(need)[1]}"
    )
    if chunked:
        return box
    return (
        f"{box}; tick Also save a copy as OME-Zarr on the first screen; then click Write the "
        "OME-Zarr copy under Axes"
    )


def notebook_advice(need: int, chunked: bool) -> str:
    """Return what to do in the notebook about images that need ``need`` bytes.

    ``chunked`` is True when some of them are OME-Zarr already, which a conversion copies as
    they are: only a higher limit, or an export with smaller chunks, then helps.
    """
    steps = f"{_too_little_memory(need)}In the notebook: {_in_the_notebook(need, chunked)}."
    return f"{steps} {SMALLER_CHUNKS if chunked else READ_IN_PIECES}"


def _too_little_memory(need: int) -> str:
    """Return the sentence for a computer without ``need`` bytes free now, "" when it has them.

    When the platform gives no figure, the user is told how much has to be free.
    """
    free = process_memory("available")
    if free is None:
        return f"This needs {format_bytes(need)} of free memory. "
    if free >= need:
        return ""
    return (
        f"This computer has {format_bytes(free)} of memory free now, too little for the "
        f"{format_bytes(need)} needed: a higher limit is not safe here. Close other programs, do "
        f"this on a computer with at least {-(-need // 2**30)} GiB free, or export the images "
        "again as tiled TIFF files. "
    )


def with_advice(
    issues: Sequence[ValidationIssue],
    root: Path,
    mappings: Mapping[str, AxisMapping],
    command: ConvertCommand | None,
    bin_count: int | None = None,
    histogram_settings: HistogramSettings | None = None,
) -> list[ValidationIssue]:
    """Return ``issues`` with what to do about ``plane_over_memory_limit``.

    Parameters
    ----------
    issues
        What :func:`.planes.check_planes` found.
    root, mappings
        The experiment folder and each image's mapping, as given to it.
    command
        The conversion to advise, or None inside a conversion: only the limit is then named.
    bin_count, histogram_settings
        The run's, as given to ``check_planes``.
    """

    def advised(issue: ValidationIssue) -> ValidationIssue:
        if issue.code != OVER_LIMIT:
            return issue
        need = 0  # enough for the run's bins and for the conversion, which plans with the default
        for bins, settings in ((bin_count, histogram_settings), (None, None)):
            for rel in issue.paths:
                layout = plane_layout(  # a limit of 1 byte: the smallest part is what counts
                    root / rel,
                    mappings[rel],
                    memory_limit=1,
                    bin_count=bins,
                    histogram_settings=settings,
                )
                need = max(need, layout.min_memory_estimate)
        chunked = any(is_zarr_store(root / rel) for rel in issue.paths)
        return replace(issue, action=_action(need, None if chunked else command, chunked))

    return [advised(issue) for issue in issues]


def _action(need: int, command: ConvertCommand | None, chunked: bool) -> str:
    """Return what to do: convert once, or only raise the limit (a conversion, OME-Zarr images)."""
    limit, box = _limit_for(need)
    raised = f"--memory-limit {limit} (in the notebook: {MEMORY_SETTING} set to {box})"
    short = _too_little_memory(need)
    if command is None:
        smaller = f" {SMALLER_CHUNKS}" if chunked else ""
        return f"{short}Give a higher limit: {raised}.{smaller}"
    return (
        f"{short}Convert the images once to OME-Zarr, then run on the copies with the "
        f"commands it prints:\n    {command.text(limit)}\n"
        f"In the notebook: {_in_the_notebook(need, False)}. {READ_IN_PIECES} "
        f"run --memory-limit {limit} also reads the images as they are, but later programs then "
        "have to decode each whole plane again."
    )


__all__ = [
    "ConvertCommand",
    "MEMORY_SETTING",
    "notebook_advice",
    "with_advice",
]
