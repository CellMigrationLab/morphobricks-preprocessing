"""The pixel-size checks of the dataset consistency (contract §11, decision D-a).

Pixel sizes that differ between the images (``different_pixel_sizes``), pixel sizes and z-steps
that are known for only some of them (``missing_pixel_size``) or given in a length unit that is not
converted (``unsupported_pixel_size_unit``, decision D-a2), or come from a calibration the
metadata give but that cannot be used (``invalid_physical_calibration``, issue #94), and
images the bricks measuring lengths will refuse: a pixel size known along only one of X and
Y (``partial_pixel_size``) or pixels that are not square (``non_square_pixels``, audit m5; sizes
square by :func:`.pixel_shapes.square_pixels`, decision D4, only get the note
``near_square_pixels``). The
checks run on the sizes an image is recorded with: its header's, or those stated in
``calibration.csv`` (design v0.4 §3, :mod:`.calibration`), so they check the resolved values.
Moved from :mod:`.metadata` (PP-8).
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from typing import TYPE_CHECKING

from ._report_text import texts
from .physical_sizes import PIXEL_SIZE_TOLERANCE, _same_length, pixel_size_groups
from .pixel_shapes import square_pixels
from .recorded_sizes import HEADER, PIXELS, RecordedSize, header_sizes
from .validation import ValidationIssue, plural, told

say = texts("warnings")

if TYPE_CHECKING:
    from .metadata import TiffMetadata

PIXEL_SIZE_CODES = (
    "different_pixel_sizes",
    "missing_pixel_size",
    "unsupported_pixel_size_unit",
    "invalid_physical_calibration",
    "partial_pixel_size",
    "non_square_pixels",
    "near_square_pixels",
)
"""The codes of these checks; :func:`.run.preflight.preflight` gives them on resolved sizes."""


@dataclass(frozen=True)
class _Axis:
    """One compared size: its name in messages, the images it applies to and their roles."""

    name: str
    members: tuple[str, ...]
    roles: tuple[str, ...]


def pixel_size_issues(
    files: Sequence[TiffMetadata],
    sizes: Mapping[str, Sequence[RecordedSize]] | None = None,
) -> list[ValidationIssue]:
    """Check the images' pixel sizes against each other (contract §11).

    Parameters
    ----------
    files
        The readable images' headers.
    sizes
        Each image's recorded sizes by relative path (:mod:`.calibration`); by default its
        header's (:func:`.recorded_sizes.header_sizes`).

    Returns
    -------
    list of ValidationIssue
        Warnings only: ``different_pixel_sizes``, ``missing_pixel_size``,
        ``unsupported_pixel_size_unit``, ``invalid_physical_calibration``,
        ``partial_pixel_size`` and ``non_square_pixels``.
    """
    if sizes is None:
        sizes = {f.relative_path: header_sizes(f.physical_sizes) for f in files}
    by_role = {f.relative_path: {size.role: size for size in sizes[f.relative_path]} for f in files}
    # The z-step only matters for images with more than one depth slice. Whether the steps differ
    # is told by condition once the axes are known (different_z_steps, :mod:`.z_steps`, #750).
    axes = (
        _Axis("pixel size (x by y)", tuple(f.relative_path for f in files), ("X", "Y")),
        _Axis("z-step", tuple(f.relative_path for f in files if f.length("Z") > 1), ("Z",)),
    )
    return [
        *_different_issue(axes[:1], by_role),
        *_missing_issue(axes, by_role),
        *_unit_issue(files, by_role),
        *_invalid_issue(files, by_role),
        *_shape_issues(files, by_role),
    ]


def _lost_roles(f: TiffMetadata) -> tuple[str, ...]:
    """Return the roles whose size an image's malformed calibration leaves unknown.

    X and Y, and Z and T with more than one plane, that the header gives no size for; X and
    Y when the problem concerns none of them (it is still named unless they are stated).
    """
    roles = ("X", "Y", *(role for role in ("Z", "T") if f.length(role) > 1))
    lost = tuple(role for role in roles if not f.physical_sizes.known(role))
    return lost or ("X", "Y")


def _invalid_issue(
    files: Sequence[TiffMetadata], by_role: Mapping[str, Mapping[str, RecordedSize]]
) -> list[ValidationIssue]:
    """Warn about calibrations the metadata give but that cannot be used (issues #93, #94).

    Such an image is uncalibrated on the axes concerned (never a substituted value); without
    this warning it would look merely uncalibrated. Every image is named with what is wrong,
    unless each axis the malformed calibration leaves without a size (:func:`_lost_roles`) is
    stated in ``calibration.csv``. A time step cannot be stated there, so an image with
    several time points whose time step is lost is always named.
    """
    found = {}
    for f in files:
        if not f.physical_sizes.invalid:
            continue
        recorded = by_role[f.relative_path]
        if any(
            role not in recorded or recorded[role].source in (None, HEADER)
            for role in _lost_roles(f)
        ):
            found[f.relative_path] = f.physical_sizes.invalid
    if not found:
        return []
    details = "; ".join(f"{path}: {problem}" for path, problem in found.items())
    return [told("invalid_physical_calibration", list(found), n=len(found), details=details)]


def _shape_issues(
    files: Sequence[TiffMetadata], by_role: Mapping[str, Mapping[str, RecordedSize]]
) -> list[ValidationIssue]:
    """Warn about images whose X and Y sizes the bricks measuring lengths will refuse (m5).

    Calibration decisions 1 and 8 (2 November 2026): a pixel size known in micrometres along
    only one of X and Y (the other unknown or stated as ``pixels``) is partial; the API
    itself stays exact, but the Y and X sizes are square when ``|x - y| <= 1e-3 * max(x, y)``
    (:func:`.pixel_shapes.square_pixels`, owner decisions D4 and B2: the larger, never the
    mean; the bricks keep both exact sizes and never use their mean), so those get a plain
    note (``near_square_pixels``; the issue model has no lower severity, so it is a warning
    that asks for no action), not the refusal text.
    """
    partial, non_square, near_square = {}, {}, {}
    for f in files:
        x, y = (by_role[f.relative_path].get(role) for role in ("X", "Y"))
        x, y = (None if size is None else size.micrometers() for size in (x, y))
        if (x is None) != (y is None):
            partial[f.relative_path] = f"X {_shown(x)}, Y {_shown(y)}"
        elif x is not None and x != y:
            detail = f"X {x!r}, Y {y!r} micrometres"
            near = square_pixels(x, y)
            (near_square if near else non_square)[f.relative_path] = detail
    found = {
        "partial_pixel_size": partial,
        "non_square_pixels": non_square,
        "near_square_pixels": near_square,
    }
    return [
        told(code, list(images), n=len(images), listed=_listed(images))
        for code, images in found.items()
        if images
    ]


def _shown(micrometers: float | None) -> str:
    """Return a size in micrometres for a message, or ``"unknown"``."""
    return "unknown" if micrometers is None else f"{micrometers!r} micrometres"


def _listed(details: Mapping[str, str]) -> str:
    """Return ``"a.tif: X ..., Y ...; b.tif: ..."`` for a warning's images."""
    return "; ".join(f"{path}: {detail}" for path, detail in details.items())


def _micrometers(
    sizes: Mapping[str, RecordedSize], roles: tuple[str, ...]
) -> tuple[float, ...] | None:
    """Return the sizes along ``roles`` in micrometres; None when any is unknown."""
    values = [sizes[role].micrometers() if role in sizes else None for role in roles]
    if any(value is None for value in values):
        return None
    return tuple(values)


def _different_issue(
    axes: Sequence[_Axis], by_role: Mapping[str, Mapping[str, RecordedSize]]
) -> list[ValidationIssue]:
    """Warn when pixel sizes differ, by the shared rule of decision D-a.

    Sizes differ when, on some axis, the smallest and the largest are not the same size
    (:func:`.physical_sizes.same_pixel_size`): exactly when some two images differ. The
    images are grouped by :func:`.physical_sizes.pixel_size_groups`; those outside the
    largest group are listed. When every image is linked to the others by a chain of
    near-equal sizes, the sizes drift and no image stands out, so none is listed.
    """
    descriptions: list[str] = []
    differing: list[str] = []
    drift = False
    for axis in axes:
        known = {path: _micrometers(by_role[path], axis.roles) for path in axis.members}
        known = {path: size for path, size in known.items() if size is not None}
        found = _differences(axis.name, known, axis.roles)
        if found is not None:
            descriptions.append(found[0])
            differing.extend(found[1])
            drift = drift or not found[1]
    if not descriptions:
        return []
    stated = any(
        size.source != HEADER and size.value is not None
        for sizes in by_role.values()
        for size in sizes.values()
    )
    return [
        told(
            "different_pixel_sizes",
            sorted(set(differing)),
            where=say("sizes_from")[stated],
            described="; ".join(descriptions),
            tolerance=PIXEL_SIZE_TOLERANCE,
            drift=say("sizes_drift") if drift else "",
            stated=say("sizes_check")[stated],
        )
    ]


def _differences(
    name: str, known: Mapping[str, tuple[float, ...]], roles: tuple[str, ...]
) -> tuple[str, list[str]] | None:
    """Describe how one size differs: the text and the images outside the largest group.

    None when every size is the same; no image when the sizes only drift.
    """
    if not known:
        return None
    extremes = [(min(axis), max(axis)) for axis in zip(*known.values(), strict=True)]
    if all(_same_length(low, high) for low, high in extremes):
        return None
    groups = pixel_size_groups(known, roles=roles)
    if len(groups) == 1:
        text = (
            f"{name}: from {_format_range([low for low, _ in extremes])} to "
            f"{_format_range([high for _, high in extremes])} micrometres, changing by small "
            "steps from image to image"
        )
        return text, []
    summary = ", ".join(
        f"{_format_group([known[path] for path in group])} ({plural(len(group), 'image')})"
        for group in groups
    )
    return f"{name}: {summary}", [path for group in groups[1:] for path in group]


def _missing_issue(
    axes: Sequence[_Axis], by_role: Mapping[str, Mapping[str, RecordedSize]]
) -> list[ValidationIssue]:
    """Warn when a size is known for some images and not for others.

    An image stated as measured in pixels counts as not known (it is deliberately
    uncalibrated); the message says how many there are, so the source is named.
    """
    missing: dict[str, list[str]] = {}
    for axis in axes:
        sizes = {path: _micrometers(by_role[path], axis.roles) for path in axis.members}
        unknown = [path for path, size in sizes.items() if size is None]
        if unknown and len(unknown) < len(sizes):
            missing[axis.name] = unknown
    if not missing:
        return []
    paths = sorted({path for found in missing.values() for path in found})
    in_pixels = [path for path in paths if any(s.source == PIXELS for s in by_role[path].values())]
    return [
        told(
            "missing_pixel_size",
            paths,
            names=" and the ".join(missing),
            n=len(missing),
            pixels=say("sizes_in_pixels", n=len(in_pixels)) if in_pixels else "",
        )
    ]


def _unit_issue(
    files: Sequence[TiffMetadata], by_role: Mapping[str, Mapping[str, RecordedSize]]
) -> list[ValidationIssue]:
    """Warn about header sizes in a length unit that is not converted (D-a2), or in none.

    A size without a unit (an OME-Zarr scale) is never taken as micrometres (audit I3).

    Such a size is never converted, so the axis is uncalibrated; without this warning
    nothing would say which unit caused it. Every image is named with its axes and unit.
    An axis whose size is stated in ``calibration.csv`` does not use the header's.
    """
    found = {}
    for f in files:
        units = tuple(
            (axis, unit)
            for axis, unit in f.physical_sizes.unsupported_units
            if axis not in by_role[f.relative_path]
            or by_role[f.relative_path][axis].source in (None, HEADER)
        )
        if units:
            found[f.relative_path] = units
    if not found:
        return []
    details = "; ".join(f"{path} ({_describe_units(units)})" for path, units in found.items())
    axes = {axis for units in found.values() for axis, _ in units}
    return [
        told(
            "unsupported_pixel_size_unit",
            list(found),
            n=len(found),
            details=details,
            supported=(say("unit_xyz") if axes & set("XYZ") else "")
            + (say("unit_t") if "T" in axes else ""),
            other=say("unit_time") if "T" in axes else say("unit_state"),
        )
    ]


def _describe_units(units: Sequence[tuple[str, str]]) -> str:
    """Return e.g. ``"X and Y in 'inch'"`` for an image's unsupported units (``""``: none)."""
    by_unit: dict[str, list[str]] = {}
    for axis, unit in units:
        by_unit.setdefault(unit, []).append(axis)
    return ", ".join(
        f"{' and '.join(axes)} {f'in {unit!r}' if unit else 'without a unit'}"
        for unit, axes in by_unit.items()
    )


def _format_range(values: list[float]) -> str:
    """Return sizes per axis as ``"0.5 x 0.5"``."""
    return " x ".join(f"{v:.5g}" for v in values)


def _format_group(sizes: list[tuple[float, ...]]) -> str:
    """Describe a group's sizes per axis: one value, or the range when they differ."""
    parts = []
    for axis in zip(*sizes, strict=True):
        low, high = f"{min(axis):.5g}", f"{max(axis):.5g}"
        parts.append(low if low == high else f"{low} to {high}")
    return " x ".join(parts) + " micrometres"
