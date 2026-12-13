"""The baseline image of an Aperio SVS slide (issue #294; contract §2 "Series").

An Aperio SVS file is a TIFF holding several images: the full-resolution baseline with its
reduced resolution levels, then associated images (a thumbnail, the slide label and a macro
photograph of the slide). ``tifffile`` identifies the format itself (``TiffFile.is_svs``: a tiled
first page whose description begins ``Aperio``) and names the images ``Baseline``,
``Thumbnail``, ``Label`` and ``Macro``; the reduced levels are levels of the baseline series.

A file is read as one image, its baseline at level 0 as for any pyramidal image, only when all
of these hold (:func:`associated_images`); nothing is guessed:

- its name ends in ``.svs`` (any case) and ``tifffile`` identifies it as Aperio SVS;
- its first series is the baseline and every other series is one of the named associated images,
  each at most once;
- every page of the file belongs to the baseline (a level of it) or to one associated image, so
  no image is left out unseen (``tifffile`` itself drops pages it cannot place).

Any other ``.svs`` file with several series keeps the error ``multiple_series``, as does every
other multi-series TIFF (an Aperio file named ``.tif`` included); a ``.svs`` file that
``tifffile`` does not identify as Aperio SVS cannot be opened (``unreadable_tiff``). The
associated images are named in :attr:`.metadata.TiffMetadata.ignored_series` and stated by the
warning ``svs_baseline_only``; they are never decoded (only their headers are parsed), and the
readers open ``series[0]`` only.

The pixel size of X and Y is the Aperio ``MPP`` (micrometres per pixel) of the baseline's
description when it is given (:func:`aperio_mpp`); it is never inferred from the magnification
(``AppMag``). Without it the slide is uncalibrated; an ``MPP`` that is not a positive finite
number, or that is given twice with different values, gives no size and is named by
``invalid_physical_calibration``.
"""

from __future__ import annotations

from collections.abc import Iterable
from typing import TYPE_CHECKING

import tifffile

from .tiff_size_values import _header_size
from .validation import ValidationIssue, error, plural, warning

if TYPE_CHECKING:
    from .metadata import TiffMetadata

SVS_SUFFIX = ".svs"
BASELINE = "Baseline"
ASSOCIATED_IMAGES = ("Thumbnail", "Label", "Macro")
"""The series ``tifffile`` names besides the baseline of an Aperio SVS file."""


def is_svs_name(name: str) -> bool:
    """Return True if ``name`` has the Aperio SVS extension (``.svs``, any case)."""
    return name.lower().endswith(SVS_SUFFIX)


def associated_images(tif: tifffile.TiffFile, name: str) -> tuple[str, ...]:
    """Return the associated images a recognised SVS slide is read without; () for other files.

    Parameters
    ----------
    tif
        The open file.
    name
        Its file name, whose extension says whether it is meant as an SVS slide.

    Returns
    -------
    tuple of str
        The names of the series besides the baseline (``"Thumbnail"``, ``"Label"``,
        ``"Macro"``), in file order, for a ``.svs`` file whose layout is recognised (see the
        module); () for any other file, so its series count is checked as before.

    Raises
    ------
    ValueError
        For a file named ``.svs`` that ``tifffile`` does not identify as Aperio SVS.
    """
    if not is_svs_name(name):
        return ()
    if not tif.is_svs:
        raise ValueError("the file is named .svs but tifffile does not identify it as Aperio SVS")
    series = tif.series
    baseline, others = series[0], tuple(str(s.name) for s in series[1:])
    known = (
        baseline.name == BASELINE
        and getattr(baseline, "kind", "svs") == "svs"
        and all(other in ASSOCIATED_IMAGES for other in others)
        and len(set(others)) == len(others)
    )
    placed = sum(len(level.pages) for level in baseline.levels)
    placed += sum(len(s.pages) for s in series[1:])
    return others if known and placed == len(tif.pages) else ()


def aperio_mpp(tif: tifffile.TiffFile) -> tuple[float | None, str | None]:
    """Return the Aperio ``MPP`` of the baseline (micrometres) and what is wrong with it.

    Returns
    -------
    tuple
        ``(size, None)`` for an ``MPP`` that is a positive finite number, ``(None, None)``
        when the description gives none, and ``(None, problem)`` when it cannot be used.
    """
    items = (item.partition("=") for item in tif.pages.first.description.split("|")[1:])
    values = [value.strip() for key, sep, value in items if sep and key.strip() == "MPP"]
    if not values:
        return None, None
    if len(set(values)) > 1:
        return None, f"X, Y: the Aperio MPP is given with different values ({', '.join(values)})"
    return _header_size("X, Y (Aperio MPP)", values[0])


def series_issues(files: Iterable[TiffMetadata]) -> list[ValidationIssue]:
    """Return ``multiple_series`` and ``svs_baseline_only`` for the readable images' headers."""
    files = list(files)
    multi = [f.relative_path for f in files if f.series_count > 1 + len(f.ignored_series)]
    slides = [f for f in files if f.ignored_series]
    issues = []
    if multi:
        issues.append(
            error(
                "multiple_series",
                f"{plural(len(multi), 'image')} contain more than one image, for "
                "example several positions or scenes in one TIFF file, or several series, "
                "wells or fields in one OME-Zarr folder. Such images are not supported "
                "yet. (Resolution levels of a pyramidal image are not separate images; "
                "only the full-resolution level is read.)",
                multi,
                "Export each position, scene or field as a separate image, or exclude these "
                "images.",
            )
        )
    if slides:
        names = sorted({n for f in slides for n in f.ignored_series}, key=ASSOCIATED_IMAGES.index)
        issues.append(
            warning(
                "svs_baseline_only",
                "Only the full-resolution baseline image of "
                f"{plural(len(slides), 'Aperio SVS slide')} is analysed: the reduced resolution "
                f"levels and the associated images ({', '.join(names).lower()}) are not read.",
                [f.relative_path for f in slides],
                "No action needed if the baseline is the image to analyse.",
            )
        )
    return issues
