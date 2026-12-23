"""The run-level scaling fit of a preprocessing run (Spec ADR 0012 FP2).

One fit for every brick: MorphoFeature's (``histogram_fit.py``, ``scaling.py``) and CellPatcher's
(``fit_settings``, ``group_parameters``) copies are replaced by :func:`fit_scaling` in their own
pull requests, and MorphoEmbed run alone calls it (FP6). normalization stays a pure library: it
does the arithmetic and nothing else, ``scope_groups`` to group the planes and ``fit`` per group
(ADR 0012 modelling choice 2), exactly CellPatcher's route. Nothing here computes a value.

The inputs are a validated run (``RunInputs.open``) and normalization's ``NormalizationSettings``
(scope ``biological_repeat``, ``fov`` or ``plane``; ``patch`` is computed by the caller from its
own pixels, never fitted here):

- ``source="plane_histograms"`` (the default): the run's histogram table as ``RunInputs`` read it
  (its SHA-256 checked when the run was opened). Each image the fit uses is fingerprinted again,
  and hashed when the run verified content, unless the caller has just opened the run and says so
  (``check_content=False``; only when opening it hashed them, ``content_verified``). Each
  plane must have exactly one row and a histogram of every fitted channel, at the C index the run
  records for that channel (``FIT_HISTOGRAM_MISSING``); every histogram used must have the binning
  the image route computes, normalization's default bin count for the pixel type and, unless
  exact, the min-to-max range (``FIT_HISTOGRAM_BINNING``), checked when it is used, never when the
  table is opened.
- ``source="images"``: each plane read once through ``RunInputs.read_plane`` and histogrammed with
  normalization's ``compute_plane_histogram``, as the run did (ADR 0012 answer 2).

The ``biological_repeat`` scope pools the run's repeat groups (:meth:`RunInputs.repeat_groups`,
FP1); ``fov`` pools every plane of one image; ``plane`` is one plane. The planes are grouped
before anything is read, so only the planes of the groups asked for are read (#615). A group with
no finite pixel or no spread for the method is ``FIT_GROUP_UNDEFINED``. A channel that some images
lack is refused, unless the settings say ``partial_channels="planes_with_channel"``: each channel
is then fitted from the planes that have it, and a group with no such plane has no entry for it.
Both routes give the same bits (``tests/test_scaling_fit.py`` against MorphoFeature ``863f62e``'s
values, ADR 0012 T2 and T3).
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field
from types import MappingProxyType

import numpy as np

from .fit_errors import (
    fit_group_undefined,
    fit_histogram_binning,
    fit_histogram_missing,
    fit_repeat_name_ambiguous,
)
from .run_inputs_groups import RepeatGroups

SOURCES = ("plane_histograms", "images")
"""Where :func:`fit_scaling` reads each plane's histogram from."""
FITTED_SCOPES = ("biological_repeat", "fov", "plane")
"""The normalization scopes a run-level fit computes (``patch`` is the caller's)."""
WITH_CHANNEL = "planes_with_channel"
"""normalization's ``partial_channels`` that fits a channel from the planes that have it."""
FIT_NAME = "repeat_scaling"
"""The fit's name in a record (MorphoFeature's record key ``fit``, unchanged)."""

FovKey = tuple[str, str, str, str]


@dataclass(frozen=True)
class GroupFit:
    """One group's fit: normalization's parameters, and what was pooled.

    Attributes
    ----------
    parameters
        normalization's ``Parameters`` (channels by canonical ID).
    n_fovs
        The distinct images (FOVs) of the group.
    n_planes
        The planes pooled (more than ``n_fovs`` for time points or Z planes).
    members
        The FOV keys of the group, sorted.
    channel_counts
        With partial channels, the FOVs and planes that have each fitted channel; else empty
        (every one has them all).
    plane_ids
        The planes pooled, in the run's order.
    """

    parameters: object
    n_fovs: int
    n_planes: int
    members: tuple[FovKey, ...]
    channel_counts: Mapping[str, tuple[int, int]] = field(default_factory=dict)
    plane_ids: tuple[str, ...] = ()


@dataclass(frozen=True)
class ScalingFit:
    """A run-level scaling fit (:func:`fit_scaling`), frozen.

    Attributes
    ----------
    settings
        normalization's ``NormalizationSettings``.
    channels
        The fitted channel IDs, in the order asked.
    source
        One of :data:`SOURCES`.
    fovs
        The FOV keys fitted, in the run's order.
    groups
        normalization's ``group_name`` -> :class:`GroupFit`, sorted.
    repeat_groups
        The run's repeat groups (``biological_repeat`` scope), else None.
    plane_histograms
        The table read (``source="plane_histograms"``): ``path`` (the run folder), ``file``,
        ``content_sha256`` (its identity, ADR 0008 PQ6), ``file_sha256`` and ``schema_version``;
        None for the images.
    issues
        normalization's warnings about the groups (``repeat_missing_conditions``), passed on;
        those of one group's fit are its ``parameters.issues``.
    asked
        The names of the groups asked for; None when every group was.
    """

    settings: object
    channels: tuple[str, ...]
    source: str
    fovs: tuple[FovKey, ...]
    groups: Mapping[str, GroupFit]
    repeat_groups: RepeatGroups | None = None
    plane_histograms: Mapping[str, str] | None = None
    issues: tuple = field(default=(), compare=False)
    asked: tuple[str, ...] | None = None

    def __post_init__(self) -> None:
        object.__setattr__(self, "groups", MappingProxyType(dict(sorted(self.groups.items()))))

    def record(self) -> dict[str, object]:
        """Return the fit's record, with MorphoFeature's record keys.

        ``fit``, ``settings`` (normalization's settings, ``to_settings()["common"]``),
        ``inputs`` (the channels), ``n_fovs``, ``n_planes``, ``histogram_source``,
        ``plane_histograms`` (table route), ``repeat_groups`` (``biological_repeat`` scope) and,
        when only some groups were asked for, their names in ``groups``.
        """
        found: dict[str, object] = {
            "fit": FIT_NAME,
            "settings": dict(self.settings.to_settings()["common"]),
            "inputs": list(self.channels),
            "n_fovs": len(set(self.fovs)),
            "n_planes": sum(group.n_planes for group in self.groups.values()),
            "histogram_source": self.source,
        }
        if self.plane_histograms is not None:
            found["plane_histograms"] = dict(self.plane_histograms)
        if self.repeat_groups is not None:
            found["repeat_groups"] = self.repeat_groups.record()
        if self.asked is not None:
            found["groups"] = list(self.asked)
        return found

    def _entry(self, group: GroupFit, channel: str, clip: Sequence[float] | None) -> dict:
        """Return one channel's plain-data scaling (the ``scaling`` parameter providers read)."""
        index = group.parameters.channels.index(channel)
        entry = {
            "method": group.parameters.method,
            "offset": group.parameters.offset[index],
            "scale": group.parameters.scale[index],
            "clip": None if clip is None else [float(c) for c in clip],
        }
        n_fovs, n_planes = group.channel_counts.get(channel, (group.n_fovs, group.n_planes))
        if self.settings.scope == "biological_repeat":
            entry["n_fovs"] = n_fovs
        entry["n_planes"] = n_planes
        return entry

    def _entries(self, group: GroupFit, clip: Sequence[float] | None) -> dict[str, dict]:
        """Return the scaling of each channel fitted that the group has."""
        has = group.parameters.channels
        return {c: self._entry(group, c, clip) for c in self.channels if c in has}

    def by_repeat_name(self, clip: Sequence[float] | None) -> dict[str, dict[str, dict]]:
        """Return the scaling per biological-repeat folder name and channel (``biological_repeat``).

        Every repeat folder of a group gets its group's fit; ``clip`` is the request's, applied
        by the provider after the scaling (normalization never clips).

        Raises
        ------
        FitError
            ``FIT_REPEAT_NAME_AMBIGUOUS`` when two repeat folders of one name are in different
            groups (a provider looks the scaling up by repeat folder name).
        ValueError
            For a fit at another scope.
        """
        if self.settings.scope != "biological_repeat":
            raise ValueError("by_repeat_name is the scaling of a biological_repeat fit")
        label_of = {key: label for label, g in self.groups.items() for key in g.members}
        named: dict[str, str] = {}
        for key in self.fovs:  # the run's order, as the planes were fitted before
            first = named.setdefault(key[1], label_of[key])
            if first != label_of[key]:
                raise fit_repeat_name_ambiguous(key[1], [first, label_of[key]])
        return {
            name: self._entries(self.groups[label], clip) for name, label in sorted(named.items())
        }

    def by_fov(self, clip: Sequence[float] | None) -> dict[str, object]:
        """Return the scaling per FOV (``condition/repeat/technical/position``) and channel.

        Raises
        ------
        ValueError
            For a fit at another scope than ``fov``.
        """
        if self.settings.scope != "fov":
            raise ValueError("by_fov is the scaling of a fov fit")
        found: dict[str, object] = {}
        for group in self.groups.values():
            condition, repeat, technical, position = group.members[0]
            node = found.setdefault(condition, {}).setdefault(repeat, {})
            node.setdefault(technical, {})[position] = self._entries(group, clip)
        return found

    def by_plane(self, clip: Sequence[float] | None) -> dict[str, dict[str, dict]]:
        """Return the scaling per ``plane_id`` (``path::z=..,t=..``) and channel (``plane``).

        Raises
        ------
        ValueError
            For a fit at another scope than ``plane``.
        """
        if self.settings.scope != "plane":
            raise ValueError("by_plane is the scaling of a plane fit")
        return {group.plane_ids[0]: self._entries(group, clip) for group in self.groups.values()}


def _selected(inputs: object, fovs: Sequence[FovKey] | None) -> list:
    """Return the run's ``Fov`` of each key asked (all when None), in the run's order."""
    run = list(inputs.fovs())
    if fovs is None:
        return run
    wanted = [tuple(key) for key in fovs]
    known = {fov.key for fov in run}
    unknown = [key for key in wanted if key not in known]
    if unknown:
        raise ValueError(f"{'/'.join(unknown[0])} is not a FOV of this run")
    if not wanted or len(set(wanted)) != len(wanted):
        raise ValueError("the FOVs to fit are empty or name a FOV twice")
    chosen = set(wanted)
    return [fov for fov in run if fov.key in chosen]


@dataclass(frozen=True)
class _Plane:
    """One plane to pool: its FOV, coordinates and the fitted channels it has."""

    fov: object
    plane_id: str
    channels: tuple[str, ...]


def _planes(fovs: list, channels: Sequence[str], partial: bool) -> list[_Plane]:
    """Return the planes of ``fovs`` that are pooled, in the run's order.

    Every plane, each with every channel; with ``partial`` those of the images that have at least
    one of the channels, each with the ones its image has (never a filled-in histogram).

    Raises
    ------
    ValueError
        With ``partial``, for a channel that no image fitted has.
    """
    has = {fov: tuple(c for c in channels if not partial or c in fov.channel_ids) for fov in fovs}
    absent = [c for c in channels if not any(c in found for found in has.values())]
    if absent:
        raise ValueError(f"no image to fit has the channel {', '.join(absent)}")
    return [_Plane(fov, plane, has[fov]) for fov in fovs if has[fov] for plane in fov.plane_ids]


def _grouped(
    planes: list[_Plane], settings: object, groups: RepeatGroups | None, asked: Sequence[str] | None
) -> tuple[dict[str, list[_Plane]], tuple]:
    """Return the planes of each group by its name, and normalization's warnings.

    Grouped by normalization's ``scope_groups`` before any histogram is read: from records that
    hold the planes' labels and one empty pixel, which nothing is fitted from. The warnings are
    those of every group, whichever are asked.
    """
    from morphobricks_normalization import compute_plane_histogram, scope_groups
    from morphobricks_normalization.scopes import group_name

    blank = compute_plane_histogram(np.zeros((1, 1), dtype=np.uint8))
    by_id = {plane.plane_id: plane for plane in planes}
    labels = [_record(plane, (blank,), ("label",)) for plane in planes]
    found, issues = scope_groups(labels, settings, None if groups is None else dict(groups.groups))
    named = {group_name(key): [by_id[r.plane_id] for r in rows] for key, rows in found.items()}
    if asked is None:
        return named, tuple(issues)
    if unknown := [name for name in asked if name not in named]:
        raise ValueError(f"{unknown[0]!r} is not a group of this fit: {', '.join(named)}")
    if not asked or len(set(asked)) != len(asked):
        raise ValueError("the groups to fit are empty or name a group twice")
    return {name: named[name] for name in named if name in set(asked)}, tuple(issues)


def _record(plane: _Plane, histograms: tuple, channels: tuple[str, ...]) -> object:
    """Return normalization's record of a plane with the histograms of ``channels``."""
    from morphobricks_normalization.records import PlaneRecord

    path, z, t = _plane_key(plane.fov, plane.plane_id)
    condition, repeat, technical, position = plane.fov.key
    labels = (path, condition, repeat, technical)
    return PlaneRecord(*labels, histograms, z, t, position_id=position, channels=channels)


def _table_records(inputs: object, planes: list[_Plane], check_content: bool) -> dict[str, object]:
    """Return the table row of each plane, its image checked unchanged and the row checked."""
    from .source_content import content_changed

    fovs = list(dict.fromkeys(plane.fov for plane in planes))
    entries = [inputs._checked(fov.relative_path) for fov in fovs]  # fingerprints again
    trusted = inputs.content_verified and not check_content
    if inputs.manifest.settings.verify_content and not trusted:
        changed = content_changed(entries, inputs.experiment_root, None)
        if changed:
            from .run_folder_errors import run_folder_stale

            raise run_folder_stale(sorted(changed), "content", at_read=True)
    rows: dict[tuple[str, int, int], list] = {}
    for record in inputs.histograms(fovs):
        rows.setdefault((record.source_relative_path, record.z, record.t), []).append(record)
    exact_needed = inputs.manifest.settings.histogram.histogram_range != "minmax"
    found = {}
    for plane in planes:
        records = rows.get(_plane_key(plane.fov, plane.plane_id), [])
        if len(records) != 1:
            raise fit_histogram_missing(plane.plane_id, f"{len(records)} rows in the table, not 1")
        _check_row(plane, records[0], exact_needed)
        found[plane.plane_id] = records[0]
    return found


def _check_row(plane: _Plane, record: object, exact_needed: bool) -> None:
    """Refuse a table row without a fitted channel's histogram, or with another binning."""
    from morphobricks_normalization import default_bin_count

    for channel in plane.channels:
        where = f"{plane.plane_id} ({channel})"
        if channel not in record.channels:
            raise fit_histogram_missing(where, "no histogram of this channel")
        if record.channels.index(channel) != plane.fov.channel_ids.index(channel):
            raise fit_histogram_missing(where, "the table's channel order is not the run's")
        histogram = record.channel_histogram(channel)
        default = default_bin_count(histogram.dtype)
        if histogram.bin_count != default:
            problem = f"{histogram.bin_count} bins, not the default {default}"
            raise fit_histogram_binning(where, f"{problem} for {histogram.dtype}")
        if exact_needed and not histogram.is_exact:
            raise fit_histogram_binning(where, "binned over the robust range, not min-max")


def _plane_key(fov: object, plane_id: str) -> tuple[str, int, int]:
    """Return ``(image, z, t)`` of one of a FOV's ``plane_id`` (``path::z=..,t=..``)."""
    coordinates = dict(part.split("=") for part in plane_id.rsplit("::", 1)[1].split(","))
    return fov.relative_path, int(coordinates["z"]), int(coordinates["t"])


def _image_records(inputs: object, planes: list[_Plane]) -> dict[str, object]:
    """Return a record of each plane, its histograms computed from the image (``read_plane``)."""
    from morphobricks_normalization import compute_plane_histogram

    found = {}
    for plane in planes:
        indices = [plane.fov.channel_ids.index(channel) for channel in plane.channels]
        _, z, t = _plane_key(plane.fov, plane.plane_id)
        pixels = inputs.read_plane(plane.fov, z, t)
        histograms = tuple(compute_plane_histogram(pixels[index]) for index in indices)
        found[plane.plane_id] = _record(plane, histograms, plane.channels)
    return found


def _fit_group(
    name: str,
    planes: list[_Plane],
    records: Mapping[str, object],
    settings: object,
    channels: tuple,
) -> GroupFit:
    """Fit one group from its planes' records, each fitted channel some plane of it has."""
    from morphobricks_normalization import fit
    from morphobricks_normalization.fitting import ChannelScopeIncompleteError
    from morphobricks_normalization.pooling import NoValidPixelsError

    here = tuple(c for c in channels if any(c in plane.channels for plane in planes))
    members = [records[plane.plane_id] for plane in planes]
    try:
        parameters = fit(members, settings, group=name, channels=here)
    except ChannelScopeIncompleteError:
        raise  # normalization's A_SCOPE_INCOMPLETE, passed on as is
    except (NoValidPixelsError, ValueError) as error:  # no finite pixel, no spread
        raise fit_group_undefined(name, str(error)) from error
    keys = tuple(sorted({plane.fov.key for plane in planes}))
    counts = {}
    if settings.partial_channels == WITH_CHANNEL:
        having = {c: [p.fov.key for p in planes if c in p.channels] for c in here}
        counts = {c: (len(set(fovs)), len(fovs)) for c, fovs in having.items()}
    ids = tuple(plane.plane_id for plane in planes)
    return GroupFit(parameters, len(keys), len(planes), keys, counts, ids)


def fit_scaling(
    inputs: object,
    settings: object,
    channels: Sequence[str],
    *,
    fovs: Sequence[FovKey] | None = None,
    source: str = "plane_histograms",
    groups: Sequence[str] | None = None,
    check_content: bool = True,
) -> ScalingFit:
    """Fit the scaling of the groups of a run's FOVs, with normalization's ``fit``.

    Parameters
    ----------
    inputs
        A validated run, opened by ``RunInputs.open``.
    settings
        normalization's ``NormalizationSettings``, scope ``biological_repeat``, ``fov`` or
        ``plane``. Its ``partial_channels`` says what a channel only some images have means:
        ``"refuse"`` (default) or ``"planes_with_channel"``.
    channels
        The canonical channel IDs to fit (each in every FOV fitted, unless partial).
    fovs
        The FOV keys to fit (the request's resolved FOV scope); None: every FOV of the run.
    source
        ``"plane_histograms"`` (the run's table) or ``"images"`` (each plane read again).
    groups
        Fit and read only the groups of these names; None: every group. A group is named by its
        repeat group, its image's relative path (``fov``) or its ``plane_id``, with ``::t=<t>``
        for a fit per time point. The planes that make a group are not changed by this.
    check_content
        With the run's table: hash each image fitted again when the run verified content, so one
        changed since the run was opened, with its size and time kept, is refused. False only
        when the run was opened just before; it has no effect when opening did not hash them.

    Returns
    -------
    ScalingFit
        Each group's parameters and the record.

    Raises
    ------
    FitError
        ``missing_repeat_group``, ``repeat_group_conflict``, ``FIT_HISTOGRAM_BINNING``,
        ``FIT_HISTOGRAM_MISSING`` or ``FIT_GROUP_UNDEFINED`` (:mod:`.fit_errors`).
    ChannelScopeIncompleteError
        normalization's ``A_SCOPE_INCOMPLETE``, passed on.
    RunFolderError
        ``RUN_FOLDER_STALE`` for an image changed since the run.
    ValueError
        For another scope or source, no channel, a FOV key the run does not have, or a group
        that the fit does not have.
    """
    if settings.scope not in FITTED_SCOPES:
        raise ValueError(f"scope {settings.scope!r} is not fitted on a run: {FITTED_SCOPES}")
    if source not in SOURCES:
        raise ValueError(f"source {source!r} is not one of {SOURCES}")
    channels = tuple(channels)
    if not channels or len(set(channels)) != len(channels):
        raise ValueError("give the channel IDs to fit, each once")
    chosen = _selected(inputs, fovs)
    # Before any row or pixel is read: a volume is never normalized (Spec ADR 0010 VC6).
    inputs.require_plane_statistics(chosen)
    planes = _planes(chosen, channels, settings.partial_channels == WITH_CHANNEL)
    repeats = None
    if settings.scope == "biological_repeat":
        repeats = inputs.repeat_groups()
        used = list(dict.fromkeys(plane.fov for plane in planes))
        repeats.require([fov.key[:2] for fov in used], [fov.relative_path for fov in used])
    asked = None if groups is None else tuple(groups)
    pooled, issues = _grouped(planes, settings, repeats, asked)
    wanted = {plane.plane_id for members in pooled.values() for plane in members}
    planes = [plane for plane in planes if plane.plane_id in wanted]
    if source == "plane_histograms":
        records = _table_records(inputs, planes, check_content)
    else:
        records = _image_records(inputs, planes)
    fitted = {
        name: _fit_group(name, members, records, settings, channels)
        for name, members in pooled.items()
    }
    table = None
    if source == "plane_histograms":
        from morphobricks_normalization.table_format import OUTPUT_FILENAME

        table = {
            "path": str(inputs.output_folder),
            "file": OUTPUT_FILENAME,
            # Identity, as provenance (Spec ADR 0008 PQ6), and the file's bytes (integrity).
            "content_sha256": inputs.manifest.histogram_table_content_sha256,
            "file_sha256": inputs.manifest.histogram_table_sha256,
            "schema_version": inputs.manifest.schema_version,
        }
    return ScalingFit(
        settings=settings,
        channels=channels,
        source=source,
        fovs=tuple(dict.fromkeys(plane.fov.key for plane in planes)),
        groups=fitted,
        repeat_groups=repeats,
        plane_histograms=table,
        issues=issues,
        asked=asked,
    )
