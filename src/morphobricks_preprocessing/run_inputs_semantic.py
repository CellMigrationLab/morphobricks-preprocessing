"""The description's meaning for :class:`.run_inputs.RunInputs` (Stage 1 design section 3).

Every run has a published description and records its SHA-256 in the manifest
(``experiment_description``, :mod:`.description_record`). :class:`SemanticInputs` is mixed into
``RunInputs`` and gives the consumer the canonical identities and semantics, read from the
published file after checking it is the file the run read:

- canonical channel IDs per position and ``channel_index(fov, id)``: by ID, never by C index
  alone, and an absent channel is an error, never a default;
- ``repeat_group``, ``condition_id`` and ``technical_repeat_id`` beside the unchanged FOV key
  and the unit's declared ``image_type`` (:mod:`.fov_identity`), the condition reference
  graph and the masks' semantics;
- refusals: ``A_DRAFT_REFUSED`` for a draft or an unconfirmed file, ``A_MASK_UNCHECKED`` for a
  mask file whose representation the mask step has not checked.

There is no run without a description (Spec ADR 0002 AR10): :class:`.run_inputs.RunInputs`
refuses an output folder without one (``A_DESCRIPTION_REQUIRED``).
"""

from __future__ import annotations

import json
from collections.abc import Iterable, Mapping
from dataclasses import dataclass, replace
from pathlib import Path
from typing import TYPE_CHECKING

from .channel_plan import channel_coverage
from .description import Description
from .description_consume import read_published_description
from .description_file import DESCRIPTION_FILENAME
from .description_record import KEY as DESCRIPTION_KEY
from .description_record import UnitRecordMismatch, check_declared_overrides
from .description_unnamed import FIELD as UNNAMED_FIELD
from .description_write import SECTIONS
from .description_write import section_digests as published_digests
from .fov_identity import FovIdentity, checked_images, fov_identity
from .manifest import FileEntry, ManifestFormatError, RunManifest, file_sha256
from .manifest_checks import compute_checks
from .mask_representation import (
    CHECKED,
    file_status,
    predates_value_rule,
    read_checked,
    trusted_folder,
)
from .mask_rules import stale_check_message
from .run_folder_errors import run_folder_stale
from .run_inputs_error import (
    ChannelCoverageMismatchError,
    ChannelNotFoundError,
    DescriptionRequiredError,
    DraftRefusedError,
    MaskUncheckedError,
    RunInputsError,
    SectionDigestMismatchError,
    UnitRecordMismatchError,
)

if TYPE_CHECKING:
    from .run_inputs import Fov


@dataclass(frozen=True)
class MaskSemantics:
    """What the user confirmed about a declared mask (experiment-v1 section 4.5)."""

    source_type: str
    representation: str
    source_channels: tuple[str, ...] | None = None


def check_description(output: Path, manifest: RunManifest, *, at_read: bool = False) -> Description:
    """Return the published description a run recorded, checked against its SHA-256.

    ``at_read`` is True when the description is read again after ``RunInputs.open`` returned: a
    stale file then gets the read-time ending (:func:`.run_folder_errors.run_folder_stale`).

    Raises
    ------
    DescriptionRequiredError
        ``A_DESCRIPTION_REQUIRED``: the manifest records no description.
    DraftRefusedError
        ``A_DRAFT_REFUSED``: the published file holds an unconfirmed repeat.
    UnitRecordMismatchError
        ``manifest_unit_record_mismatch``: a unit record is not the published file's unit.
    RunInputsError
        When the file is gone, not valid, or not the file the run read (changed since).
    """
    recorded = manifest.experiment_description
    if recorded is None:
        raise DescriptionRequiredError(
            "The run records no experiment description (A_DESCRIPTION_REQUIRED). Describe the "
            "experiment and run preprocessing again."
        )
    path = output / DESCRIPTION_FILENAME
    # A file changed or gone since the run is RUN_FOLDER_STALE (Spec ADR 0007); a draft is still
    # A_DRAFT_REFUSED, the more specific refusal, as before.
    if not path.is_file():
        raise run_folder_stale([DESCRIPTION_FILENAME], "fingerprint", at_read=at_read)
    try:
        description, sha256 = read_published_description(path)
    except DraftRefusedError:
        raise
    except RunInputsError as error:  # not valid, or unreadable: stale when it changed
        if file_sha256(path) != recorded["sha256"]:
            raise run_folder_stale([DESCRIPTION_FILENAME], "content", at_read=at_read) from error
        raise
    if sha256 != recorded["sha256"]:
        raise run_folder_stale([DESCRIPTION_FILENAME], "content", at_read=at_read)
    try:
        check_declared_overrides(recorded, description)
    except UnitRecordMismatch as error:
        raise UnitRecordMismatchError(
            f"The run manifest contradicts its experiment description: {error}. Run "
            "preprocessing again."
        ) from error
    return description


def check_section_digests(manifest: RunManifest, description: Description) -> None:
    """Refuse recorded section digests that are not the published description's (#490).

    ``description`` is the one :func:`check_description` returned (its SHA-256 checked). The
    manifest's digests are what ``section_digests()`` gives a brick for its cache keys and what
    ``resolve_request()`` records as provenance, so each must equal the digest of that section
    of the published file. The recorded value is never replaced by the recomputed one.

    Raises
    ------
    SectionDigestMismatchError
        ``manifest_section_digest_mismatch``, naming every section that differs.
    """
    recorded = manifest.experiment_description["section_digests"]
    expected = published_digests(description)
    differ = [name for name in SECTIONS if recorded[name] != expected[name]]
    if differ:
        fields = ", ".join(f"{DESCRIPTION_KEY}.section_digests.{name}" for name in differ)
        raise SectionDigestMismatchError(
            f"{SectionDigestMismatchError.code}: the run manifest records {fields} other than "
            f"the digest of that section of {DESCRIPTION_FILENAME}, the description the run "
            "read (the manifest was changed since the run). Run preprocessing again."
        )


def check_channel_coverage(manifest: RunManifest, description: Description) -> None:
    """Refuse a recorded ``channel_coverage`` that is not the published description's (#490).

    ``description`` is the one :func:`check_description` returned (its SHA-256 checked). The
    coverage the run wrote is :func:`.channel_plan.channel_coverage` of that description, so the
    manifest must record exactly it: every biological repeat, every declared channel, each with
    its status, counts and lacking units. Nothing is filled in or repaired.

    Raises
    ------
    ChannelCoverageMismatchError
        ``manifest_channel_coverage_mismatch``, naming each biological repeat that differs
        (missing, extra or with another entry).
    """
    recorded = manifest.experiment_description["channel_coverage"]
    expected = channel_coverage(description)
    differ = sorted(
        (
            str(key)
            for key in set(recorded) | set(expected)
            if recorded.get(key) != expected.get(key)
        ),
    )
    if differ:
        where = f"{DESCRIPTION_KEY}.channel_coverage"
        shown = ", ".join(f"{where}.{key}" for key in differ[:5])
        more = f" and {len(differ) - 5} more" if len(differ) > 5 else ""
        raise ChannelCoverageMismatchError(
            f"{ChannelCoverageMismatchError.code}: the run manifest records {shown}{more} other "
            f"than the channel coverage of {DESCRIPTION_FILENAME}, the description the run read "
            "(the manifest was changed since the run). Run preprocessing again."
        )


def check_recorded_checks(manifest: RunManifest, description: Description) -> None:
    """Refuse recorded ``checks`` that are not the ones the entries give (Spec ADR 0010 VC5).

    A version 7 manifest records the warnings derived from its image entries and the published
    description; any difference is refused before anything is served, never repaired. An older
    manifest has none.

    Raises
    ------
    ManifestFormatError
        For any difference, as VC3's other rules.
    RunInputsError
        When an image's folders name no unit of the description.
    """
    if manifest.checks is None:
        return
    try:
        expected = compute_checks(checked_images(description, manifest.files))
    except LookupError as exc:
        raise _no_unit(exc) from exc
    if _json_text(manifest.checks) != _json_text(expected):
        raise ManifestFormatError(
            "The run manifest's checks are not the ones its images give "
            "(W_AXIS_UNCALIBRATED, W_MIXED_PLANES_AND_VOLUMES): the manifest was changed since "
            "the run. Run preprocessing again."
        )


def _json_text(checks: Iterable[dict]) -> str:
    """Return ``checks`` as JSON: ``true``, ``1`` and ``1.0`` are equal in Python, not here."""
    return json.dumps(list(checks), sort_keys=True)


def with_identity(fov: Fov, entry: FileEntry, description: Description) -> Fov:
    """Return the :class:`.run_inputs.Fov` with its canonical identity added.

    Raises
    ------
    RunInputsError
        When the entry's folders name no unit of the description, the unit declares another
        number of channels than the image has, or other channel IDs than the run recorded.
    """
    identity = _identity(entry.labels, description)
    if len(identity.channel_ids) != fov.c_count:
        raise RunInputsError(
            f"{entry.relative_path} has {fov.c_count} channels but its unit declares "
            f"{len(identity.channel_ids)} ({', '.join(identity.channel_ids)}). "
            "Run preprocessing again."
        )
    if entry.channel_ids and tuple(entry.channel_ids) != identity.channel_ids:
        raise RunInputsError(
            f"{entry.relative_path} was measured with the channels "
            f"{', '.join(entry.channel_ids)}, but its unit now declares "
            f"{', '.join(identity.channel_ids)}. Run preprocessing again."
        )
    return replace(
        fov,
        repeat_group=identity.repeat_group,
        condition_id=identity.condition_id,
        technical_repeat_id=identity.technical_repeat_id,
        channel_ids=identity.channel_ids,
        image_type=identity.image_type,
    )


def _identity(labels: tuple[str, str, str], description: Description) -> FovIdentity:
    """Return a position's canonical identity, refusing labels the description lacks."""
    try:
        return fov_identity(description, labels)
    except LookupError as exc:
        raise _no_unit(exc) from exc


def _no_unit(exc: LookupError) -> RunInputsError:
    """Return the refusal of image folders that name no single unit of the description."""
    return RunInputsError(
        f"The run's image folders do not match its description: {exc}. Run preprocessing again."
    )


class SemanticInputs:
    """Methods of ``RunInputs`` that need the published description."""

    output_folder: Path
    manifest: RunManifest
    masks_root: Path | None
    experiment_root: Path

    def description(self) -> Description:
        """Return the published description the run read.

        The file is read again and must still be the one the run recorded; only the
        published ``morphobricks.toml`` is ever read, never a draft.

        Raises
        ------
        DraftRefusedError
            ``A_DRAFT_REFUSED``: the published file now holds an unconfirmed repeat.
        RunInputsError
            When the file is gone, invalid, or changed since the run.
        """
        return check_description(self.output_folder, self.manifest, at_read=True)

    def section_digests(self) -> dict[str, str]:
        """Return the description's section digests as the run's manifest recorded them.

        The SHA-256 (hex) of the ``conditions``, ``channels``, ``repeats`` and ``masks``
        sections (:func:`.description_write.section_digests`), so a brick can key a cache or a
        memo on the section it depends on. Read from the manifest only: the published file is
        not read again (``description()`` does that).

        Returns
        -------
        dict[str, str]
            A new dict.
        """
        return dict(self.manifest.experiment_description["section_digests"])

    def images_without_header_channel_names(self) -> dict[str, tuple[int, ...]]:
        """Return the images the run passed without header channel names, as it recorded them.

        Each image's relative path maps to its zero-based C positions whose header gives no
        name (all of them when the header names none). Empty when every header names all its
        channels. Read from the manifest only.
        """
        recorded = self.manifest.experiment_description
        return {
            item["image"]: tuple(item["channel_positions"])
            for unit in recorded["units"]
            for item in unit.get(UNNAMED_FIELD, ())
        }

    def channel_index(self, fov: object, channel_id: str) -> int:
        """Return the C index of a canonical channel in one position's image.

        Parameters
        ----------
        fov
            A :class:`.run_inputs.Fov` or the image's relative path.
        channel_id
            The canonical channel ID.

        Raises
        ------
        ChannelNotFoundError
            ``A_SCOPE_INCOMPLETE``: the image does not have that channel (nothing is
            defaulted); the message names the image.
        RunInputsError
            When the image is not one of the run's, or a :class:`.run_inputs.Fov` gives other
            channel IDs than this run's for its image (a FOV of another run, #394).
        """
        ids = self._channel_ids(fov)  # always this run's, never the FOV's own (#394)
        given = getattr(fov, "channel_ids", None)
        if given is not None and tuple(given) != ids:
            raise RunInputsError(
                f"The FOV {getattr(fov, 'relative_path', fov)} gives the channels "
                f"{', '.join(given)}, but this run's image has {', '.join(ids)}: it is a FOV of "
                "another run (or was changed). Take the FOV from this run's fovs()."
            )
        if channel_id not in ids:
            raise ChannelNotFoundError(
                f"The channel {channel_id!r} is not in the image "
                f"{getattr(fov, 'relative_path', fov)}; its channels are {', '.join(ids)} "
                "(A_SCOPE_INCOMPLETE)."
            )
        return ids.index(channel_id)

    def _channel_ids(self, fov: object) -> tuple[str, ...]:
        description = self.description()
        relative = getattr(fov, "relative_path", fov)
        entry = self.manifest.file(str(relative))
        if entry is None:
            raise RunInputsError(f"{relative} is not an image of this run.")
        return _identity(entry.labels, description).channel_ids

    def references(self) -> dict[str, str | None]:
        """Return the condition reference graph: condition ID to the ID it references.

        The value is None for a condition that references none.
        """
        description = self.description()
        return {key: value.reference for key, value in sorted(description.conditions.items())}

    def mask_semantics(self) -> dict[str, MaskSemantics]:
        """Return the declared masks by ID with their source type, representation and channels."""
        description = self.description()
        return {
            key: MaskSemantics(m.source_type, m.representation, m.source_channels)
            for key, m in sorted(description.masks.items())
        }

    def mask_check_status(self, mask_id: str, fov: object) -> str:
        """Return ``checked`` or ``not yet checked`` for one mask of one image.

        It is ``checked`` only when the mask step recorded this file with the fingerprint the
        run recorded, for the representation and source type the description declares now.

        Raises
        ------
        RunInputsError
            For an undeclared mask ID, or an image with no recorded file of that mask.
        """
        mask = self.description().masks.get(mask_id)
        if mask is None:
            raise RunInputsError(f"{mask_id!r} is not a mask of this run's description.")
        relative = str(getattr(fov, "relative_path", fov))
        recorded = self._mask_entry(relative, mask.source_type)
        table = read_checked(self.output_folder)
        folder = self._trusted_folder()
        return file_status(table, mask_id, mask.source_type, mask.representation, recorded, folder)

    def _trusted_folder(self) -> str | None:
        """Return the masks folder a recorded check stands for (:func:`.trusted_folder`)."""
        return trusted_folder(self.manifest, self.masks_root, self.experiment_root)

    def _mask_entry(self, image: str, mask_type: str) -> Mapping:
        """Return the recorded mask of an image and type."""
        for recorded in (self.manifest.masks or {}).get("files", ()):
            if recorded["image"] == image and recorded["type"] == mask_type:
                return recorded
        raise RunInputsError(f"The run recorded no {mask_type} mask for {image}.")

    def require_checked(self, recorded: Mapping, mask_type: str) -> None:
        """Refuse a mask file the mask step has not checked (``A_MASK_UNCHECKED``).

        Only a mask type the description declares is refused. A ``binary`` mask whose check
        predates the value rule BM11 is refused with the message that says so.
        """
        description = self.description()
        table = read_checked(self.output_folder)
        for mask_id, mask in description.masks.items():
            if mask.source_type != mask_type:
                continue
            folder = self._trusted_folder()
            state = file_status(table, mask_id, mask_type, mask.representation, recorded, folder)
            if state != CHECKED and predates_value_rule(
                table, mask_id, mask_type, mask.representation
            ):
                raise MaskUncheckedError(stale_check_message(mask_id, f"({recorded['path']})"))
            if state != CHECKED:
                raise MaskUncheckedError(
                    f"The mask {mask_id!r} ({recorded['path']}) is not yet checked against "
                    f"its declared representation ({mask.representation}). Run the masks "
                    "step on this output folder first (A_MASK_UNCHECKED)."
                )
