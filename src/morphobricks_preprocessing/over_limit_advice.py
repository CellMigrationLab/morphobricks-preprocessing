"""What to do about images whose planes do not fit the memory limit of a run.

Two errors of :func:`.planes.check_planes`: ``plane_over_memory_limit`` (a plane stored compressed
in one piece is decoded whole) and ``compression_not_bounded`` (a codec that is only read whole).
For both, one conversion to OME-Zarr works: it only reads each plane, with less memory than a run,
which also measures it, so the default limit is mostly enough. The copy is stored in chunks of
about 1024 x 1024 pixels (:data:`.ome_zarr_copy.CHUNK_SIDE`), which preprocessing then reads in pieces
within the default limit; a later program that needs a whole plane still needs the memory for it.
A run with a higher limit also reads the images as they are. The texts name the command that works,
with a limit only where the default one is too low, and say so when this computer has too little
free memory (:func:`.memory_figures.process_memory`).

:func:`with_advice` completes the errors for a run or a check, and for a conversion, which is
never told to convert.
"""

from __future__ import annotations

from collections.abc import Iterable, Mapping, Sequence
from dataclasses import dataclass, replace
from pathlib import Path
from typing import TypedDict, Unpack

from morphobricks_normalization.ranges import HistogramSettings

from .axes import AxisMapping
from .discovery import default_output_folder
from .memory_figures import process_memory
from .planes import DEFAULT_MEMORY_LIMIT, format_bytes, plane_layout
from .shell_words import axes_option, by_hand_text, quote_word
from .validation import ValidationIssue
from .zarr_input import is_zarr_store

CODEC = "compression_not_bounded"
ADVISED = frozenset({"plane_over_memory_limit", CODEC})
"""The errors this module completes."""
COPY_SUFFIX = "_zarr"
"""Added to the experiment folder's name for the folder of copies the command names."""
MEMORY_SETTING = "Memory limit (GiB)"
"""The notebook's box for the memory limit."""
READ_IN_PIECES = (
    "Preprocessing then reads the copies in pieces, within the default limit. A later program that "
    "needs a whole image at once still needs the memory for it."
)
OTHER_TIFF = "Or export the images again as tiled TIFF files, uncompressed or with LZW or deflate."
SMALLER_CHUNKS = "Or export the OME-Zarr images again with smaller chunks, such as 1024 x 1024."


class LayoutOptions(TypedDict, total=False):
    """How :func:`.planes.plane_layout` counts the memory of a plane: its own keywords."""

    bin_count: int | None
    histogram_settings: HistogramSettings | None
    measure: bool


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
        The run's output folder; named only when it is not the default one.
    exclude, missing_as_singleton
        The run's exclusions and its answer on missing dimensions.
    """

    root: Path
    axes: str
    output: Path
    exclude: Sequence[str] = ()
    missing_as_singleton: bool = False

    def text(self, need: int) -> str:
        """Return the command for planes of ``need`` bytes, each path quoted for the shell.

        It names a memory limit only when the default one is too low.
        """
        copies = self.root.with_name(self.root.name + COPY_SUFFIX)
        words = [
            f"morphobricks-preprocessing convert {quote_word(str(self.root))}",
            f"--to {quote_word(str(copies))} {axes_option(self.axes)} --store ome-zarr",
        ]
        if need > DEFAULT_MEMORY_LIMIT:
            words.append(f"--memory-limit {_limit_for(need)[0]}")
        usual = bool(self.root.name) and self.output == default_output_folder(self.root)
        if not usual:
            words.append(f"--output {quote_word(str(self.output))}")
        words += [f"--exclude {quote_word(path)}" for path in self.exclude]
        words += ["--missing-as-singleton"] if self.missing_as_singleton else []
        given = "" if usual else str(self.output)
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


def _set_the_box(need: int) -> str:
    """Return the notebook's settings that give a limit of ``need`` bytes."""
    return (
        "untick Use the recommended settings under Settings and set "
        f"{MEMORY_SETTING} to {_limit_for(need)[1]}"
    )


def _copy_in_the_notebook(need: int, limit: int) -> str:
    """Return the notebook's steps to the OME-Zarr copy; the box only when ``limit`` is too low."""
    box = f"{_set_the_box(need)}; " if need > limit else ""
    return (
        f"In the notebook: {box}tick Also save a copy as OME-Zarr on the first screen, then "
        "click Write the OME-Zarr copy under Axes."
    )


def conversion_need(root: Path, mappings: Mapping[str, AxisMapping], images: Iterable[str]) -> int:
    """Return the bytes a conversion of ``images`` needs, as it plans them (from the headers)."""
    return _need(root, mappings, images, measure=False)


def _need(
    root: Path,
    mappings: Mapping[str, AxisMapping],
    images: Iterable[str],
    **how: Unpack[LayoutOptions],
) -> int:
    """Return the most bytes the smallest part of a plane of ``images`` needs."""
    return max(  # a limit of 1 byte: the smallest part that can be read is what counts
        plane_layout(root / rel, mappings[rel], memory_limit=1, **how).min_memory_estimate
        for rel in images
    )


def notebook_advice(need: int, limit: int, chunked: bool) -> str:
    """Return what to do in the notebook about images over its memory limit.

    Parameters
    ----------
    need
        The bytes the conversion needs (:func:`conversion_need`), or the run when ``chunked``.
    limit
        The notebook's memory limit now, in bytes.
    chunked
        True when some of them are OME-Zarr already, which a conversion copies as they are:
        only a higher limit, or an export with smaller chunks, then helps.
    """
    short = _too_little_memory(need)
    if chunked:
        return f"{short}In the notebook: {_set_the_box(need)}. {SMALLER_CHUNKS}"
    return f"{short}{_copy_in_the_notebook(need, limit)} {READ_IN_PIECES}"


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
        f"{format_bytes(need)} needed. Close other programs, do "
        f"this on a computer with at least {-(-need // 2**30)} GiB free, or export the images "
        "again as tiled TIFF files. "
    )


def with_advice(
    issues: Sequence[ValidationIssue],
    root: Path,
    mappings: Mapping[str, AxisMapping],
    command: ConvertCommand | None,
    memory_limit: int,
    **run: Unpack[LayoutOptions],
) -> list[ValidationIssue]:
    """Return ``issues`` with what to do about the errors :data:`ADVISED`.

    Parameters
    ----------
    issues
        What :func:`.planes.check_planes` found.
    root, mappings, memory_limit
        As given to it.
    command
        The conversion to advise, or None inside a conversion: only the limit is then named.
    run
        The run's ``bin_count`` and ``histogram_settings``, as given to it.
    """
    images = {rel for issue in issues if issue.code in ADVISED for rel in issue.paths}
    if not images:
        return list(issues)
    reading = conversion_need(root, mappings, images)
    if command is None:
        action = _higher_limit(reading, OTHER_TIFF)
    elif any(is_zarr_store(root / rel) for rel in images):
        action = _higher_limit(_need(root, mappings, images, **run), SMALLER_CHUNKS)
    else:
        whole = _need(root, mappings, images, **run)
        codec = any(issue.code == CODEC for issue in issues)
        but = ", but later programs do not read this compression" if codec else ""
        action = (
            f"{_convert_once(command, reading, memory_limit)}\nrun --memory-limit "
            f"{_limit_for(whole)[0]} also reads the images as they are{but}."
        )
    return [replace(i, action=action) if i.code in ADVISED else i for i in issues]


def _higher_limit(need: int, otherwise: str) -> str:
    """Return the limit to give, where converting is no way out."""
    limit, box = _limit_for(need)
    return (
        f"{_too_little_memory(need)}Give a higher limit: --memory-limit {limit} (in the "
        f"notebook: {MEMORY_SETTING} set to {box}). {otherwise}"
    )


def _convert_once(command: ConvertCommand, reading: int, memory_limit: int) -> str:
    """Return the conversion to run once: the command, and the notebook's steps."""
    return (
        f"{_too_little_memory(reading)}Convert the images once to OME-Zarr, then run on the "
        f"copies with the commands it prints:\n    {command.text(reading)}\n"
        f"{_copy_in_the_notebook(reading, memory_limit)}\n{READ_IN_PIECES}"
    )


__all__ = [
    "ADVISED",
    "ConvertCommand",
    "MEMORY_SETTING",
    "conversion_need",
    "notebook_advice",
    "with_advice",
]
