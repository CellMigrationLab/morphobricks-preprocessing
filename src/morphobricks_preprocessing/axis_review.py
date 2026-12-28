"""Check a confirmed axis mapping and resolve it for every file (contract §2).

:func:`review_axes` applies the experiment mapping to each image, checks the mapping's rules
(:func:`check_mapping`) and runs the axis check (:mod:`.axis_check`). Moved from ``axes.py``
(PP-4).
"""

from __future__ import annotations

from collections.abc import Iterable, Mapping
from dataclasses import dataclass, field

from .axes import (
    CONTRADICTED,
    ROLES,
    AxisMapping,
    AxisReview,
    _axis_label,
    _embeddings,
    _sizes,
    file_axis_lengths,
    ome_zarr_mapping,
)
from .axis_check import (
    POSITION_AXES,
    ConfirmedAxes,
    check_header_axes,
    confirmation_of,
)
from .mask_names import MASKS_OUTSIDE
from .metadata import (
    MetadataReport,
    TiffMetadata,
    header_depth_slices,
)
from .size_checks import (
    CONVERT_KEEPS_ORDER,
    channel_count_issues,
    role_plane_counts,
    z_stack_issues,
)
from .validation import ValidationIssue, error, plural


def _one_dimensional(mapping: AxisMapping, paths: list[str]) -> ValidationIssue:
    """Refuse a one-dimensional array: it has no X and Y axes to split into planes (#158)."""
    return error(
        "missing_xy_axis",
        f"The image is a one-dimensional array ({mapping.describe()}): it has no "
        "X (width) and Y (height) axes, so it cannot be split into planes.",
        paths,
        "This brick reads images of at least two dimensions. If the data are an "
        "image, export it again with its width and height as two axes; a "
        "one-dimensional signal is not an image and is out of scope.",
    )


def _missing_xy(mapping: AxisMapping, paths: list[str]) -> list[ValidationIssue]:
    """Return the ``missing_xy_axis`` error when X or Y has no axis (plan question 44, #158)."""
    missing = [role for role in ("X", "Y") if role not in mapping.roles]
    if not missing:
        return []
    if mapping.ndim == 1:
        return [_one_dimensional(mapping, paths)]
    return [
        error(
            "missing_xy_axis",
            f"The axis mapping has no {' or '.join(missing)} axis. Every image needs "
            "exactly one X (width) and one Y (height) axis to be split into planes.",
            paths,
            f"Assign the {' and '.join(missing)} role to the image's width and height axes.",
        )
    ]


def check_mapping(
    mapping: AxisMapping, files: Iterable[TiffMetadata] = ()
) -> list[ValidationIssue]:
    """Check a mapping against the axis rules of ``docs/advanced/contract.md`` §2.

    Parameters
    ----------
    mapping
        The experiment mapping.
    files
        Headers of the files it applies to. A dimension counts as length 1 only
        if it is length 1 in every one of these files that has it; with no files,
        every dimension is assumed to be longer than 1.

    Returns
    -------
    list of ValidationIssue
        Errors: X or Y missing (``missing_xy_axis``), a role on more than one
        dimension (``duplicate_axis_role``), a position-like axis with a role or
        with more than one plane (``unsupported_axis``), and a dimension longer
        than 1 without a role (``unassigned_axis``).
    """
    files = [f for f in files if f.readable]
    paths = [f.relative_path for f in files]
    lengths = _dimension_lengths(mapping, files)
    issues: list[ValidationIssue] = []

    issues += _missing_xy(mapping, paths)

    duplicates = sorted(
        {r for r in mapping.roles if r is not None and mapping.roles.count(r) > 1},
        key=ROLES.index,
    )
    if duplicates:
        issues.append(
            error(
                "duplicate_axis_role",
                f"More than one axis has the role {', '.join(duplicates)}. Each role can "
                f"be given to one axis only ({mapping.describe()}).",
                paths,
                "Give each of these roles to a single axis.",
            )
        )

    positions = [i for i, axis in enumerate(mapping.axes) if axis in POSITION_AXES]
    several = [i for i in positions if lengths[i] > 1]
    if several:
        names = ", ".join(_axis_label(mapping.axes[i]) for i in several)
        issues.append(
            error(
                "unsupported_axis",
                f"The images have a position axis ({names}): they hold images of several "
                "positions or tiles. Images with several positions are not supported yet.",
                _paths_with_long(files, mapping, several),
                "Export each position as a separate image file, then run the check again.",
            )
        )
    with_role = [i for i in positions if i not in several and mapping.roles[i] is not None]
    if with_role:
        names = ", ".join(_axis_label(mapping.axes[i]) for i in with_role)
        issues.append(
            error(
                "unsupported_axis",
                f"The position axis {names} cannot be used as Z, C or T: it identifies "
                "where an image was taken, not a dimension of the image.",
                paths,
                "Remove the role from this axis in the axis review.",
            )
        )

    unassigned = [
        i
        for i, role in enumerate(mapping.roles)
        if role is None and lengths[i] > 1 and mapping.axes[i] not in POSITION_AXES
    ]
    if unassigned:
        names = ", ".join(_axis_label(mapping.axes[i]) for i in unassigned)
        issues.append(
            error(
                "unassigned_axis",
                f"No role is chosen for the axis {names}, which has more than one plane. "
                "The images cannot be split into planes until every such axis is Z "
                "(depth), C (channel) or T (time).",
                _paths_with_long(files, mapping, unassigned),
                "Choose Z, C or T for this axis in the axis review.",
            )
        )
    return issues


def review_axes(
    files: MetadataReport | Iterable[TiffMetadata],
    mapping: AxisMapping | ConfirmedAxes,
    *,
    missing_as_singleton: bool = False,
    keep_z_stacks: bool = False,
) -> AxisReview:
    """Check a confirmed experiment mapping and resolve it for every file.

    Parameters
    ----------
    files
        The metadata report or the file headers.
    mapping
        The mapping the user confirmed, defined on the experiment's full
        arrangement of axes (see :func:`reference_axes`). A plain mapping is a
        confirmation for every file given; a :class:`.axis_check.ConfirmedAxes`
        covers only the files it names, and a plain stack outside them is the
        error ``plain_stack_not_confirmed`` (design v0.4 §3, audit 2 B-1).
    missing_as_singleton
        The user confirmed that files lacking some of the mapping's dimensions
        simply have one plane along them (for example one channel). Without this
        confirmation such files are an error.
    keep_z_stacks
        The user chose to keep the 3-D stacks (Spec ADR 0010 VZ32), or no choice is needed
        yet (a description): Z-stacks are then no error.

    Returns
    -------
    AxisReview
        Per-file mappings for the files that fit and the issues found: those
        from :func:`check_mapping`, files that lack dimensions without
        confirmation (``missing_axes``) or in an ambiguous way
        (``ambiguous_missing_axes``), files the mapping does not fit
        (``inconsistent_mapping``), OME-Zarr images whose declared axes do not fit
        the experiment's roles or that the confirmed roles contradict, whatever
        their arrangement (``ome_zarr_axes_mismatch``, issue #72), files with
        different numbers of channels
        along the C axis (``different_channel_counts``; 1 without one), images with more
        than one depth slice (``z_stacks_not_chosen``, without ``keep_z_stacks``), and the
        axis check of every TIFF against its header (:func:`header_axis_issue`),
        each naming its files with their header axes and confirmed roles: the
        errors ``axes_yx_swapped`` and ``axes_contradict_header`` (with the likely
        cause; such an image is never read transposed or under a contradicted
        declaration) and the warning ``axes_not_named`` (a plain stack, read with
        the confirmed roles; :attr:`AxisReview.axes_from` records it).
    """
    mapping, confirmed = confirmation_of(mapping)
    if isinstance(files, MetadataReport):
        files = files.files
    readable = [f for f in files if f.readable]
    found = _resolve_files(readable, mapping, missing_as_singleton)
    file_mappings, unconfirmed, misfits = found.mappings, found.unconfirmed, found.misfits
    ambiguous = found.ambiguous

    # OME-Zarr images in any arrangement are measured by role (file_axis_lengths, #452).
    issues = check_mapping(mapping, [f for f in readable if f.relative_path not in misfits])
    if unconfirmed:
        issues.append(
            error(
                "missing_axes",
                f"{plural(len(unconfirmed), 'image')} lack some of the dimensions of the "
                f"axis mapping ({mapping.axes}). They can be read as having one plane along "
                "each missing dimension, but only once this is confirmed.",
                unconfirmed,
                "If the missing dimensions simply have one plane in these files (for "
                "example a single channel), confirm this in the axis review (on the command "
                "line: --missing-as-singleton). Otherwise export the images again with the "
                "same dimensions." + MASKS_OUTSIDE,
            )
        )
    if ambiguous:
        issues.append(
            error(
                "ambiguous_missing_axes",
                f"{plural(len(ambiguous), 'image')} lack some of the dimensions of the "
                f"axis mapping ({mapping.axes}), and it is not clear which ones are "
                "missing.",
                ambiguous,
                "Export the images again with the same dimensions as the others, or "
                "process them as a separate experiment.",
            )
        )
    issues.extend(_ome_zarr_issues(found.zarr_misfits, found.contradicted, mapping))
    if misfits:
        issues.append(
            error(
                "inconsistent_mapping",
                f"The axis mapping ({mapping.axes}) does not fit "
                f"{plural(len(misfits), 'image')}: their dimensions are arranged "
                "differently.",
                misfits,
                CONVERT_KEEPS_ORDER,
            )
        )
    issues.extend(_count_issues(readable, file_mappings, keep_z_stacks))
    # Each file's confirmed roles against the axes its own header names. Files the mapping
    # does not fit already have their error; OME-Zarr images take their roles from their
    # metadata, checked against the confirmed roles above (ome_zarr_mapping, issue #72).
    checked = [
        (f, file_mappings.get(f.relative_path) or mapping.for_axes(f.axes))
        for f in readable
        if f.relative_path in file_mappings or f.relative_path in unconfirmed
    ]
    axis_issues, axes_from = check_header_axes(
        [(f, m) for f, m in checked if m is not None], file_mappings, confirmed
    )
    return AxisReview(mapping, file_mappings, (*issues, *axis_issues), axes_from)


def lacking_axes(files: Iterable[TiffMetadata], mapping: AxisMapping) -> dict[str, str]:
    """Return each image that needs the missing-axes confirmation, with the roles it lacks.

    The images :func:`review_axes` refuses as ``missing_axes`` without the confirmation, by the
    same resolution (#516): a TIFF lacking some of the mapping's dimensions, also when the
    dimensions it lacks have no role (then its roles are ``""``), and an OME-Zarr image lacking
    some of the roles. The value is the roles read as length 1 once confirmed.
    """
    mapping, _ = confirmation_of(mapping)
    readable = [f for f in files if f.readable]
    unconfirmed = set(_resolve_files(readable, mapping, False).unconfirmed)
    out = {}
    for f in readable:
        if f.relative_path in unconfirmed:
            resolved = (
                ome_zarr_mapping(f, mapping)[0] if f.is_ome_zarr else mapping.for_axes(f.axes)
            )
            roles = resolved.singleton_roles if resolved is not None else ()
            out[f.relative_path] = "".join(roles)
    return out


@dataclass
class _Resolved:
    """Each readable file's mapping, or why it has none (:func:`_resolve_files`)."""

    mappings: dict[str, AxisMapping] = field(default_factory=dict)
    unconfirmed: list[str] = field(default_factory=list)
    ambiguous: list[str] = field(default_factory=list)
    misfits: list[str] = field(default_factory=list)
    zarr_misfits: list[str] = field(default_factory=list)
    contradicted: list[TiffMetadata] = field(default_factory=list)


def _resolve_files(
    readable: list[TiffMetadata], mapping: AxisMapping, missing_as_singleton: bool
) -> _Resolved:
    """Resolve the experiment mapping for each file, sorting out those it does not fit.

    Every OME-Zarr image is matched by the roles its metadata declares
    (:func:`.axes.ome_zarr_mapping`), also with the mapping's arrangement (issue #72).
    """
    found = _Resolved()
    for f in readable:
        path = f.relative_path
        if f.is_ome_zarr:
            resolved, problem = ome_zarr_mapping(f, mapping)
            if problem == CONTRADICTED:
                found.contradicted.append(f)
            elif resolved is None:
                found.zarr_misfits.append(path)
            elif problem == "missing" and not missing_as_singleton:
                found.unconfirmed.append(path)
            else:
                found.mappings[path] = resolved
            continue
        if f.axes == mapping.axes:
            found.mappings[path] = mapping
            continue
        resolved = mapping.for_axes(f.axes)
        if resolved is None:
            several = len(_embeddings(f.axes, mapping.axes)) > 1
            (found.ambiguous if several else found.misfits).append(path)
        elif not missing_as_singleton:
            found.unconfirmed.append(path)
        else:
            found.mappings[path] = resolved
    return found


def _ome_zarr_issues(
    misfits: list[str], contradicted: list[TiffMetadata], mapping: AxisMapping
) -> list[ValidationIssue]:
    """Return the ``ome_zarr_axes_mismatch`` error naming the OME-Zarr images that do not fit.

    ``misfits`` have an axis the experiment has no role for, or no X or Y; ``contradicted``
    have the mapping's arrangement, but a confirmed role gives an axis another role than its
    OME-NGFF metadata declares (issue #72), each named with its declared axes and roles.
    """
    if not misfits and not contradicted:
        return []
    parts = []
    if misfits:
        parts.append(
            "they have an axis with several planes that the experiment has no role for, or "
            "no X or Y axis"
        )
    if contradicted:
        details = "; ".join(
            f"declared {f.axes}, confirmed {mapping.roles_string}: {f.relative_path}"
            for f in sorted(contradicted, key=lambda f: f.relative_path)
        )
        parts.append(
            "the confirmed roles give an axis another role than their OME-NGFF metadata "
            f"declares ({details}), and they are not read under a contradicted declaration"
        )
    paths = sorted([*misfits, *(f.relative_path for f in contradicted)])
    return [
        error(
            "ome_zarr_axes_mismatch",
            f"The axes declared in {plural(len(paths), 'OME-Zarr image')} do not match the "
            f"axis roles of the experiment ({mapping.describe()}): {'; '.join(parts)}.",
            paths,
            "Check the axis roles in the axis review: an OME-Zarr image's roles are those "
            "its OME-NGFF metadata declares (time, channel, and the space axes z, y, x). Or "
            "process these images as a separate experiment.",
        )
    ]


def _count_issues(
    readable: list[TiffMetadata], file_mappings: dict[str, AxisMapping], keep_z_stacks: bool
) -> list[ValidationIssue]:
    """Report different channel counts and, unless kept, Z-stacks under each file's confirmed roles.

    An image is a Z-stack when its confirmed Z role has more than one slice (a plain stack
    confirmed ``ZYX`` too; owner decision of 5 November 2026); a file the mapping does not
    fit is measured by the Z its header names. An ImageJ time-lapse whose header names Z
    and whose roles are confirmed ``T`` is the axis error ``axes_contradict_header``, never
    read, whose fix (named-axis copies, ``convert``) this error would otherwise block.
    """
    known = depth_slices(readable, file_mappings)
    slices = {
        f.relative_path: known.get(f.relative_path) or header_depth_slices(f) for f in readable
    }
    channels = {
        f.relative_path: channel_count(f, file_mappings[f.relative_path])
        for f in readable
        if f.relative_path in known
    }
    return [*channel_count_issues(channels), *([] if keep_z_stacks else z_stack_issues(slices))]


def depth_slices(
    files: Iterable[TiffMetadata], file_mappings: Mapping[str, AxisMapping]
) -> dict[str, int]:
    """Return the depth slices of each image under its own mapping (1 without a Z axis).

    ``file_mappings`` is :attr:`AxisReview.file_mappings`: an image that leaves out a length-1
    axis (``ZYX`` beside ``ZCYX``) counts its own Z (issue #436). An image the roles do not fit
    has no mapping and is not in the result; the axis check names it.
    """
    return {
        f.relative_path: role_plane_counts(f.shape, mapping.roles)["Z"]
        for f in files
        if (mapping := file_mappings.get(f.relative_path)) is not None
    }


def channel_count(f: TiffMetadata, mapping: AxisMapping) -> int:
    """Return the number of channels of ``f`` under its own mapping; 1 without a C axis.

    ``mapping`` is the file's own mapping (:attr:`AxisReview.file_mappings`).
    """
    c = mapping.index_of("C")
    return 1 if c is None else f.shape[c]


def _dimension_lengths(mapping: AxisMapping, files: list[TiffMetadata]) -> list[int]:
    """Largest length of each mapping dimension across the files.

    Each file is measured by :func:`_file_lengths` (an OME-Zarr image by role, #452).
    Only when no file is given is every dimension taken as longer than 1 (2).
    """
    if not files:
        return [2] * mapping.ndim
    lengths = [1] * mapping.ndim
    for f in files:
        for dim, n in _file_lengths(f, mapping).items():
            lengths[dim] = max(lengths[dim], n)
    return lengths


def _file_lengths(f: TiffMetadata, mapping: AxisMapping) -> dict[int, int]:
    """Length of each mapping dimension in ``f`` for the length checks of :func:`check_mapping`.

    By role when the file fits (:func:`.axes.file_axis_lengths`, #452); an OME-Zarr image
    that does not fit, or that the roles contradict, by its axis letters as before, so an
    unassigned axis with several planes is still ``unassigned_axis`` (review of #452).
    """
    return file_axis_lengths(f, mapping) or _sizes(f, mapping) or {}


def _paths_with_long(files: list[TiffMetadata], mapping: AxisMapping, dims: list[int]) -> list[str]:
    """Paths of the files in which any of ``dims`` is longer than 1."""
    paths = []
    for f in files:
        sizes = _file_lengths(f, mapping)
        if any(sizes.get(d, 1) > 1 for d in dims):
            paths.append(f.relative_path)
    return paths
