"""The run-level scaling fit of a preprocessing run (Spec ADR 0012 FP2).

One fit for every brick: MorphoFeature's (``histogram_fit.py``, ``scaling.py``) and CellPatcher's
(``fit_settings``, ``group_parameters``) copies are replaced by :func:`fit_scaling` in their own
pull requests, and MorphoEmbed run alone calls it (FP6). normalization stays a pure library: it
does the arithmetic and nothing else, ``scope_groups`` to group the planes and ``fit`` per group
(ADR 0012 modelling choice 2), exactly CellPatcher's route. Nothing here computes a value.

The inputs are a validated run (``RunInputs.open``) and normalization's ``NormalizationSettings``
(scope ``biological_repeat`` or ``fov``; ``plane`` and ``patch`` are computed by the caller from
its own pixels, never fitted here):

- ``source="plane_histograms"`` (the default): the run's histogram table as ``RunInputs`` read it
  (its SHA-256 checked when the run was opened). Each image the fit uses is fingerprinted again,
  and hashed once when the run verified content; each plane must have exactly one row and a
  histogram of every fitted channel, at the C index the run records for that channel
  (``FIT_HISTOGRAM_MISSING``); every histogram used must have the binning the image route
  computes, normalization's default bin count for the pixel type and, unless exact, the
  min-to-max range (``FIT_HISTOGRAM_BINNING``), checked when it is used, never when the table is
  opened.
- ``source="images"``: each plane read once through ``RunInputs.read_plane`` and histogrammed with
  normalization's ``compute_plane_histogram``, as the run did (ADR 0012 answer 2).

The ``biological_repeat`` scope pools the run's repeat groups (:meth:`RunInputs.repeat_groups`,
FP1); ``fov`` pools every plane of one image. A group with no finite pixel or no spread for the
method is ``FIT_GROUP_UNDEFINED``; a channel only some planes of a group have is normalization's
``A_SCOPE_INCOMPLETE``, passed on as is. Both routes give the same bits (``tests/
test_scaling_fit.py`` against MorphoFeature ``863f62e``'s values, ADR 0012 T2 and T3).
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field
from types import MappingProxyType

from .fit_errors import (
    fit_group_undefined,
    fit_histogram_binning,
    fit_histogram_missing,
    fit_repeat_name_ambiguous,
)
from .run_inputs_groups import RepeatGroups

SOURCES = ("plane_histograms", "images")
"""Where :func:`fit_scaling` reads each plane's histogram from."""
FITTED_SCOPES = ("biological_repeat", "fov")
"""The normalization scopes a run-level fit computes (``plane`` and ``patch`` are the caller's)."""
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
    """

    parameters: object
    n_fovs: int
    n_planes: int
    members: tuple[FovKey, ...]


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
        normalization's warnings (``repeat_missing_conditions``, ...), passed on, never dropped.
    """

    settings: object
    channels: tuple[str, ...]
    source: str
    fovs: tuple[FovKey, ...]
    groups: Mapping[str, GroupFit]
    repeat_groups: RepeatGroups | None = None
    plane_histograms: Mapping[str, str] | None = None
    issues: tuple = field(default=(), compare=False)

    def __post_init__(self) -> None:
        object.__setattr__(self, "groups", MappingProxyType(dict(sorted(self.groups.items()))))

    def record(self) -> dict[str, object]:
        """Return the fit's record, with MorphoFeature's record keys.

        ``fit``, ``settings`` (normalization's settings, ``to_settings()["common"]``),
        ``inputs`` (the channels), ``n_fovs``, ``n_planes``, ``histogram_source``,
        ``plane_histograms`` (table route), ``repeat_groups`` (``biological_repeat`` scope).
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
        if self.settings.scope == "biological_repeat":
            entry["n_fovs"] = group.n_fovs
        entry["n_planes"] = group.n_planes
        return entry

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
            name: {c: self._entry(self.groups[label], c, clip) for c in self.channels}
            for name, label in sorted(named.items())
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
            node.setdefault(technical, {})[position] = {
                c: self._entry(group, c, clip) for c in self.channels
            }
        return found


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


def _table_records(inputs: object, fovs: list, channels: Sequence[str]) -> list:
    """Return the table rows of ``fovs``, each image checked unchanged and each row checked."""
    from morphobricks_normalization import default_bin_count

    from .source_content import content_changed

    entries = [inputs._checked(fov.relative_path) for fov in fovs]  # fingerprints again
    if inputs.manifest.settings.verify_content:
        changed = content_changed(entries, inputs.experiment_root, None)
        if changed:
            from .run_folder_errors import run_folder_stale

            raise run_folder_stale(sorted(changed), "content", at_read=True)
    rows: dict[tuple[str, int, int], list] = {}
    for record in inputs.histograms(fovs):
        rows.setdefault((record.source_relative_path, record.z, record.t), []).append(record)
    exact_needed = inputs.manifest.settings.histogram.histogram_range != "minmax"
    found = []
    for fov in fovs:
        for plane in fov.plane_ids:
            records = [r for r in rows.get(_plane_key(fov, plane), [])]
            if len(records) != 1:
                raise fit_histogram_missing(plane, f"{len(records)} rows in the table, not 1")
            record = records[0]
            for channel in channels:
                where = f"{plane} ({channel})"
                if channel not in record.channels:
                    raise fit_histogram_missing(where, "no histogram of this channel")
                if record.channels.index(channel) != fov.channel_ids.index(channel):
                    raise fit_histogram_missing(where, "the table's channel order is not the run's")
                histogram = record.channel_histogram(channel)
                default = default_bin_count(histogram.dtype)
                if histogram.bin_count != default:
                    problem = f"{histogram.bin_count} bins, not the default {default}"
                    raise fit_histogram_binning(where, f"{problem} for {histogram.dtype}")
                if exact_needed and not histogram.is_exact:
                    raise fit_histogram_binning(where, "binned over the robust range, not min-max")
            found.append(record)
    return found


def _plane_key(fov: object, plane_id: str) -> tuple[str, int, int]:
    """Return ``(image, z, t)`` of one of a FOV's ``plane_id`` (``path::z=..,t=..``)."""
    coordinates = dict(part.split("=") for part in plane_id.rsplit("::", 1)[1].split(","))
    return fov.relative_path, int(coordinates["z"]), int(coordinates["t"])


def _image_records(inputs: object, fovs: list, channels: Sequence[str]) -> list:
    """Return one record per plane, its histograms computed from the image (``read_plane``)."""
    from morphobricks_normalization import compute_plane_histogram
    from morphobricks_normalization.records import PlaneRecord

    found = []
    for fov in fovs:
        indices = [fov.channel_ids.index(channel) for channel in channels]
        for plane in fov.plane_ids:
            _, z, t = _plane_key(fov, plane)
            pixels = inputs.read_plane(fov, z, t)
            histograms = tuple(compute_plane_histogram(pixels[index]) for index in indices)
            found.append(
                PlaneRecord(
                    fov.relative_path,
                    fov.key[0],
                    fov.key[1],
                    fov.key[2],
                    histograms,
                    z,
                    t,
                    position_id=fov.key[3],
                    channels=tuple(channels),
                )
            )
    return found


def fit_scaling(
    inputs: object,
    settings: object,
    channels: Sequence[str],
    *,
    fovs: Sequence[FovKey] | None = None,
    source: str = "plane_histograms",
) -> ScalingFit:
    """Fit the scaling of every group of a run's FOVs, with normalization's ``fit``.

    Parameters
    ----------
    inputs
        A validated run, opened by ``RunInputs.open``.
    settings
        normalization's ``NormalizationSettings``, scope ``biological_repeat`` or ``fov``.
    channels
        The canonical channel IDs to fit (each in every FOV fitted).
    fovs
        The FOV keys to fit (the request's resolved FOV scope); None: every FOV of the run.
    source
        ``"plane_histograms"`` (the run's table) or ``"images"`` (each plane read again).

    Returns
    -------
    ScalingFit
        Every group's parameters and the record.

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
        For another scope or source, no channel, or a FOV key the run does not have.
    """
    from morphobricks_normalization import fit, scope_groups
    from morphobricks_normalization.fitting import ChannelScopeIncompleteError
    from morphobricks_normalization.pooling import NoValidPixelsError
    from morphobricks_normalization.scopes import group_name

    if settings.scope not in FITTED_SCOPES:
        raise ValueError(f"scope {settings.scope!r} is not fitted on a run: {FITTED_SCOPES}")
    if source not in SOURCES:
        raise ValueError(f"source {source!r} is not one of {SOURCES}")
    channels = tuple(channels)
    if not channels or len(set(channels)) != len(channels):
        raise ValueError("give the channel IDs to fit, each once")
    chosen = _selected(inputs, fovs)
    # Before any row is read or pixel histogrammed: a volume is never normalized (ADR 0010 VC6).
    inputs.require_plane_statistics(chosen)
    reader = _table_records if source == "plane_histograms" else _image_records
    records = reader(inputs, chosen, channels)
    groups = None
    if settings.scope == "biological_repeat":
        groups = inputs.repeat_groups()
        groups.require([fov.key[:2] for fov in chosen], [fov.relative_path for fov in chosen])
    pooled, issues = scope_groups(
        records, settings, None if groups is None else dict(groups.groups)
    )
    keys = {fov.relative_path: fov.key for fov in chosen}
    fitted = {}
    for key, members in pooled.items():
        name = group_name(key)
        try:
            parameters = fit(members, settings, group=name, channels=channels)
        except ChannelScopeIncompleteError:
            raise  # normalization's A_SCOPE_INCOMPLETE, passed on as is
        except (NoValidPixelsError, ValueError) as error:  # no finite pixel, no spread
            raise fit_group_undefined(name, str(error)) from error
        member_keys = tuple(sorted({keys[r.source_relative_path] for r in members}))
        fitted[name] = GroupFit(parameters, len(member_keys), len(members), member_keys)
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
        fovs=tuple(fov.key for fov in chosen),
        groups=fitted,
        repeat_groups=groups,
        plane_histograms=table,
        issues=tuple(issues),
    )
