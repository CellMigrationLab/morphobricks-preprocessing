"""``RunInputs.resolve_request``: the one experiment interpreter for analysis runs.

:class:`ResolvingInputs` is mixed into :class:`.run_inputs.RunInputs`. From a published
description and the run's manifest it classifies what a :class:`.run_inputs_request.Request`
asks for and gives back an immutable :class:`.run_inputs_request.ResolvedRequest`:

- the images the request covers: every image of the run, or those its ``fov_subset`` names (Spec
  ADR 0002 AR12). Everything below is about them only. A key the run does not have is
  ``A_FOV_NOT_IN_RUN``, then the only refusal;
- every requested channel resolved to its C index **per image** (by canonical ID, never by a
  shared index), refused as ``A_SCOPE_INCOMPLETE`` when any image lacks it (k of n, k may be 0);
- every requested mask by its declared ID, refused as ``A_SCOPE_INCOMPLETE`` when some images
  have no file of it and ``A_MASK_UNCHECKED`` when the mask step has not read every file (once
  per mask ID, whatever its number of entries and roles), and per ``(mask_id, role)`` as
  ``A_MASK_NOT_INSTANCES`` for a non-instances mask used as objects without the recorded
  ``binary_mask_policy`` and for a ``parent_labels`` mask used as objects, always
  (experiment-v1 sections 4.5a, 4.5b, 4.5c, 8); a ``parent_labels`` region for a consumer
  without ``parent_labels_support`` is selected with ``conversion = "parent_labels_as_area"``;
  one selection per ``(mask_id, role)``, entries of one use collapsed (contract version 3);
- ``rgb`` units refused as ``A_RGB_NOT_SUPPORTED`` unless the consumer declares ``rgb_support``
  (section 4.4b), a Z-volume refused as ``A_VOLUME_NOT_SUPPORTED`` unless it declares
  ``volume_support``; with the same code, always, a Z-stack for a ``plane`` request that names
  no ``z_indices`` (Spec ADR 0010) and a ``binary_mask_policy`` on a Z-stack (Spec ADR 0005 BM5);
  and a Z plane an image does not have as ``A_Z_INDEX_NOT_IN_IMAGE``;
- the coverage of every biological repeat (``repeat_group``) per channel and mask: full,
  partial or unavailable, reported whether or not the request is refused;
- the provenance: the resolver contract version, the description's SHA-256 and section
  digests as the manifest recorded them, the request itself (its device included), the
  conversion records (``mask_conversions``, one per converted mask ID) and the images and Z
  planes covered (``fov_scope``).

It reads only the manifest, the published description (checked against the run's SHA-256) and
the mask step's status file: no pixel, no brick, no CellPatcher module. Every run is described:
a run without a published description is refused before a ``RunInputs`` exists
(``RunInputs.open``, ``A_DESCRIPTION_REQUIRED``), so there is no undescribed path here.
"""

from __future__ import annotations

from collections.abc import Mapping
from pathlib import Path
from typing import TYPE_CHECKING

from .description import Description
from .manifest import RunManifest
from .mask_representation import CHECKED, file_status, read_checked
from .run_inputs_request import (
    RESOLVER_VERSION,
    RGB,
    FovSelection,
    MaskConversion,
    MaskRequest,
    MaskSelection,
    Provenance,
    Refusal,
    RepeatCoverage,
    Request,
    ResolvedRequest,
    check_request,
    conversion_record,
    coverage,
    mask_conversion,
    mask_ids,
    mask_representation_refusal,
    mask_uses,
    plane_selections,
    rgb_refusal,
    scope_refusal,
    subset_refusal,
    unchecked_refusal,
    volume_refusals,
    z_index_refusals,
)
from .run_inputs_scope import FovScope, fov_scope

if TYPE_CHECKING:
    from .run_inputs import Fov


class ResolvingInputs:
    """The ``resolve_request`` method of ``RunInputs`` (resolver contract version 5)."""

    output_folder: Path
    manifest: RunManifest
    masks_root: Path | None

    def _trusted_folder(self) -> str | None:  # pragma: no cover - SemanticInputs provides it
        """Return the masks folder a recorded check stands for (``SemanticInputs``)."""
        raise NotImplementedError

    def description(self) -> Description:  # pragma: no cover - SemanticInputs provides it
        """Return the published description (``SemanticInputs``)."""
        raise NotImplementedError

    def fovs(self) -> tuple[Fov, ...]:  # pragma: no cover - RunInputs provides it
        """Return every position (``RunInputs``)."""
        raise NotImplementedError

    def resolve_request(self, request: Request) -> ResolvedRequest:
        """Resolve an analysis request against this described run.

        Parameters
        ----------
        request
            The channels, masks, planes, capabilities and device of the analysis.

        Returns
        -------
        ResolvedRequest
            One selection per image covered when nothing refuses; else the refusals and no
            selection. The coverage per repeat and the provenance are given either way.

        Raises
        ------
        RunInputsError
            When the published description is gone or changed since the run
            (:meth:`.run_inputs_semantic.SemanticInputs.description`).
        ValueError
            For a malformed request (:func:`.run_inputs_request.check_request`).
        """
        description = self.description()
        check_request(request, {k: m.representation for k, m in description.masks.items()})
        every, asked_for = self.fovs(), request.fov_subset
        unknown = set(asked_for or ()) - {fov.key for fov in every}
        if refusal := subset_refusal(unknown, len(every)):  # the only refusal: AR12
            return ResolvedRequest((), (refusal,), (), self._provenance(request, (), None))
        scope = fov_scope(((f.key, f.repeat_group) for f in every), asked_for, request.z_indices)
        chosen = set(scope.fovs)
        fovs = tuple(fov for fov in every if fov.key in chosen)
        refusals, covered = self._classify(request, description, fovs)
        if refusals:
            return ResolvedRequest((), refusals, covered, self._provenance(request, (), scope))
        masks = self._mask_selections(mask_uses(request.masks), description, request)
        return ResolvedRequest(
            self._selections(request, masks, fovs),
            (),
            covered,
            self._provenance(request, _records(masks), scope),
        )

    def _classify(
        self, request: Request, description: Description, fovs: tuple[Fov, ...]
    ) -> tuple[tuple[Refusal, ...], tuple[RepeatCoverage, ...]]:
        """Return every refusal of a request over the images it covers, and their coverage."""
        repeats = _repeats(fovs)
        subset = request.fov_subset is not None
        refusals: list[Refusal] = []
        covered: list[RepeatCoverage] = []
        for channel_id in request.channel_ids:
            present = [f.relative_path for f in fovs if channel_id in f.channel_ids]
            missing = [f.relative_path for f in fovs if channel_id not in f.channel_ids]
            has = [name for f in fovs for name in f.channel_ids or ()]
            lacking = scope_refusal(
                channel_id, "channel", missing, len(fovs), subset=subset, has=has
            )
            refusals.extend(_some(lacking))
            covered.extend(coverage(channel_id, repeats, present))
        masks_table = read_checked(self.output_folder) if request.masks else None
        uses = mask_uses(request.masks)
        for mask_id in mask_ids(request.masks):  # once per mask ID: the files are the same
            found, more = self._mask(mask_id, description, fovs, masks_table, subset=subset)
            refusals.extend(found)
            covered.extend(more)
            declared = description.masks.get(mask_id)
            for use in (u for u in uses if u.mask_id == mask_id and declared is not None):
                refusals.extend(_some(mask_representation_refusal(use, declared.representation)))
        # A mask-only request names no channel: never refused for RGB (§8 A_RGB_NOT_SUPPORTED).
        asked = set(request.channel_ids)
        rgb = [f.relative_path for f in fovs if f.image_type == RGB and asked & set(f.channel_ids)]
        refusals.extend(_some(rgb_refusal(request.capabilities, rgb)))
        z_counts = {f.relative_path: f.z_count for f in fovs}
        refusals.extend(volume_refusals(request, z_counts))
        refusals.extend(z_index_refusals(request.z_indices, z_counts))
        return tuple(refusals), tuple(covered)

    def _mask(
        self,
        mask_id: str,
        description: Description,
        fovs: tuple[Fov, ...],
        table: object,
        *,
        subset: bool,
    ) -> tuple[list[Refusal], tuple[RepeatCoverage, ...]]:
        """Classify one requested mask ID: presence per image and check status."""
        declared, repeats = description.masks.get(mask_id), _repeats(fovs)
        if declared is None:
            missing = [f.relative_path for f in fovs]
            has = self._masks_of(description, missing)
            refusal = scope_refusal(mask_id, "mask", missing, len(fovs), subset=subset, has=has)
            return _some(refusal), coverage(mask_id, repeats, ())
        recorded = _mask_entries(self.manifest, declared.source_type)
        present = [f.relative_path for f in fovs if f.relative_path in recorded]
        missing = [f.relative_path for f in fovs if f.relative_path not in recorded]
        has = self._masks_of(description, missing)
        refusals = _some(scope_refusal(mask_id, "mask", missing, len(fovs), subset=subset, has=has))
        unchecked = [
            recorded[path]["path"]
            for path in present
            if file_status(
                table,
                mask_id,
                declared.source_type,
                declared.representation,
                recorded[path],
                self._trusted_folder(),
            )
            != CHECKED
        ]
        refusals.extend(_some(unchecked_refusal(mask_id, unchecked, len(present))))
        return refusals, coverage(mask_id, repeats, present)

    def _masks_of(self, description: Description, images: list[str]) -> list[str]:
        """Return the mask IDs that at least one of ``images`` has in the run's record."""
        return [
            mask_id
            for mask_id, mask in sorted(description.masks.items())
            if not _mask_entries(self.manifest, mask.source_type).keys().isdisjoint(images)
        ]

    @staticmethod
    def _mask_selections(
        uses: tuple[MaskRequest, ...], description: Description, request: Request
    ) -> tuple[MaskSelection, ...]:
        """Return one selection per ``(mask_id, role)``, in the order of its first entry."""
        return tuple(
            MaskSelection(
                m.mask_id,
                description.masks[m.mask_id].source_type,
                description.masks[m.mask_id].representation,
                m.role,
                CHECKED,
                mask_conversion(
                    m, description.masks[m.mask_id].representation, request.capabilities
                ),
            )
            for m in uses
        )

    @staticmethod
    def _selections(
        request: Request,
        masks: tuple[MaskSelection, ...],
        fovs: tuple[Fov, ...],
    ) -> tuple[FovSelection, ...]:
        """Build one selection per position; nothing here can refuse any more."""
        return tuple(
            FovSelection(
                key=fov.key,
                relative_path=fov.relative_path,
                repeat_group=fov.repeat_group,
                condition_id=fov.condition_id,
                technical_repeat_id=fov.technical_repeat_id,
                image_type=fov.image_type,
                channel_ids=request.channel_ids,
                channel_indices=tuple(fov.channel_ids.index(c) for c in request.channel_ids),
                masks=masks,
                planes=plane_selections(
                    fov.t_count, fov.z_count, request.planes, request.z_indices
                ),
            )
            for fov in fovs
        )

    def _provenance(
        self, request: Request, conversions: tuple[MaskConversion, ...], scope: FovScope | None
    ) -> Provenance:
        """Return the provenance from the manifest's description record (always present)."""
        recorded = self.manifest.experiment_description
        digests = tuple(sorted(recorded["section_digests"].items()))
        return Provenance(
            RESOLVER_VERSION, recorded["sha256"], digests, request, conversions, scope
        )


def _records(masks: tuple[MaskSelection, ...]) -> tuple[MaskConversion, ...]:
    """Return one conversion record per mask ID whose selection has a conversion, in order.

    A mask ID has at most one: only its ``objects`` use carries ``connected_components``, only a
    ``parent_labels`` region ``parent_labels_as_area``, and a ``parent_labels`` mask is never
    objects (Spec ADR 0005, "The conversion record").
    """
    found: dict[str, MaskConversion] = {}
    for mask in masks:
        if mask.conversion is not None:
            found.setdefault(mask.mask_id, conversion_record(mask.mask_id, mask.conversion))
    return tuple(found.values())


def _some(refusal: Refusal | None) -> list[Refusal]:
    """Return a one-item list for a refusal, an empty one for None."""
    return [] if refusal is None else [refusal]


def _repeats(fovs: tuple[Fov, ...]) -> dict[str, tuple[str, ...]]:
    """Return the images of every biological repeat (``repeat_group``), sorted."""
    groups: dict[str, list[str]] = {}
    for fov in fovs:
        groups.setdefault(fov.repeat_group, []).append(fov.relative_path)
    return {group: tuple(sorted(paths)) for group, paths in groups.items()}


def _mask_entries(manifest: RunManifest, source_type: str) -> dict[str, Mapping]:
    """Return the recorded mask entries of one source type, by image path."""
    files = (manifest.masks or {}).get("files", ())
    return {entry["image"]: entry for entry in files if entry["type"] == source_type}
