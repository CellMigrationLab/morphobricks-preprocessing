"""A position's canonical identity from the description (experiment-v1 section 3.4).

The FOV key keeps the source folder labels. The canonical IDs are added beside it, each a
function of the key: the repeat ID (``repeat_group``) of the member folder, the condition ID of
the condition folder, the technical repeat ID of the unit folder, and the unit's channel IDs
by C index. Nothing is looked up by the label alone: a label that names no declared member, or
two, is refused. The unit's declared image type rides along (``image_type``: ``rgb``, or
``channels`` for a unit that declares none, experiment-v1 section 4.4b): the one source of
``Fov.image_type`` and of the request resolver's ``FovSelection.image_type``
(:mod:`.run_inputs_resolve`). It is never read from a header.

:data:`CANONICAL_ID_COLUMNS` are the names every brick writes these IDs under, right after
``position_id`` in each of its FOV-level and object-level tables (owner decision 114 of 9 December
2026; the names of experiment-v1 section 3.4 and Spec ADR 0001 SQ8, which MorphoCoverage pairs and
names conditions by). :func:`canonical_ids` gives them for one position, from a ``Fov`` or a
``FovSelection``, as the reader gave them: nothing is taken from a folder label.
"""

from __future__ import annotations

from collections.abc import Iterable
from dataclasses import dataclass

from .description import Description, Unit
from .manifest_checks import CheckedImage
from .manifest_files import FileEntry
from .run_inputs_error import RunInputsError
from .run_inputs_request import CHANNELS, RGB

CANONICAL_ID_COLUMNS = ("repeat_group", "condition_id", "technical_repeat_id")
"""The canonical IDs a brick writes after the FOV key's ``position_id``, in this order."""


@dataclass(frozen=True)
class FovIdentity:
    """The canonical identity of one position."""

    repeat_group: str
    condition_id: str
    technical_repeat_id: str
    channel_ids: tuple[str, ...]
    image_type: str
    """The unit's declared image type: ``rgb``, or ``channels`` for an ordinary channel image."""


def declared_image_type(unit: Unit) -> str:
    """Return a unit's declared image type: ``rgb``, or ``channels`` when it declares none.

    The description's only value is ``rgb``; an absent ``image_type`` is an ordinary channel
    image (experiment-v1 section 4.4b). Nothing is inferred from the images.
    """
    return RGB if unit.image_type == RGB else CHANNELS


def fov_identity(description: Description, labels: tuple[str, str, str]) -> FovIdentity:
    """Return the identity of the position whose source folder labels are ``labels``.

    Parameters
    ----------
    description
        The published description.
    labels
        ``(condition folder, biological repeat folder, technical repeat folder)``.

    Raises
    ------
    LookupError
        When the labels name no declared unit, or more than one.
    """
    condition, repeat, technical = labels
    found = [
        FovIdentity(repeat_id, condition_id, unit_id, unit.channels, declared_image_type(unit))
        for repeat_id, entry in description.repeats.items()
        for condition_id, member in entry.members.items()
        if description.conditions[condition_id].source_folder == condition
        and member.source_repeat == repeat
        for unit_id, unit in member.technical_repeats.items()
        if unit.source_folder == technical
    ]
    if len(found) != 1:
        raise LookupError(
            f"the folders {condition!r} / {repeat!r} / {technical!r} name "
            f"{len(found)} units of the description, not one"
        )
    return found[0]


def checked_images(
    description: Description, entries: Iterable[FileEntry]
) -> tuple[CheckedImage, ...]:
    """Return what the run's ``checks`` are computed from, per included image (ADR 0010 VC5).

    Each image's FOV key (its source labels and position ID) and the canonical IDs of its
    imaging unit, from the published description.

    Raises
    ------
    LookupError
        When an entry's folders name no unit of the description, or more than one.
    """
    found: list[CheckedImage] = []
    units: dict[tuple[str, str, str], tuple[str, str, str]] = {}  # one lookup per folder
    for entry in entries:
        unit = units.get(entry.labels)
        if unit is None:
            identity = fov_identity(description, entry.labels)
            unit = (identity.condition_id, identity.repeat_group, identity.technical_repeat_id)
            units[entry.labels] = unit
        key = (*entry.labels, entry.position_id)
        found.append(CheckedImage(key, entry.relative_path, entry.z_count, entry.pixel_sizes, unit))
    return tuple(found)


def canonical_ids(fov: object) -> dict[str, str]:
    """Return a position's canonical IDs by :data:`CANONICAL_ID_COLUMNS` name, in that order.

    Parameters
    ----------
    fov
        A :class:`.run_inputs.Fov` (from ``RunInputs.fovs()``) or a
        :class:`.run_inputs_request.FovSelection` (from ``RunInputs.resolve_request``).

    Raises
    ------
    RunInputsError
        When one of them is missing or empty, as in a ``Fov`` built by hand: it names the image.
        Nothing is filled from the folder labels of the key.
    """
    values = {name: getattr(fov, name, None) for name in CANONICAL_ID_COLUMNS}
    missing = [name for name, value in values.items() if not isinstance(value, str) or not value]
    if missing:
        where = getattr(fov, "relative_path", None) or "/".join(map(str, getattr(fov, "key", ())))
        raise RunInputsError(
            f"{where or 'This position'} has no {', '.join(missing)}: the canonical IDs come "
            "from the run's published description (RunInputs.fovs() or resolve_request), never "
            "from a folder label. Open the run with RunInputs.open."
        )
    return values
