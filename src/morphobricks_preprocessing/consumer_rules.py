"""The ``[dimensions]`` rules of a consumer manifest, applied to the included images.

Spec ADR 0009, *The file* (the rule table) and *Where the check sits in the flow*. Every rule is
decided from the **confirmed** axis roles, the **confirmed** image type and the recorded
calibration of each included image, never from pixels and never from header letters alone:

- phase 1 (the axis roles confirmed): ``time``, ``volume``, ``calibration`` and the run-level
  ``mixed_volumes``;
- phase 2 (the image type confirmed): ``rgb``, ``multichannel`` and ``channel_count``. An RGB
  image is governed by ``rgb_support`` alone: its three samples are not counted as channels.

A size-1 ``T`` or ``Z`` is no time-lapse and no volume; a channel image without a ``C`` role has
one channel. ``calibration`` (``requires_calibration``, in phase 1) reads the recorded ``reason``
of each listed axis (Spec ADR 0010 VC4, ADR 0009 prerequisite P-3): an ``x`` or ``y`` of any
image, or the ``z`` of a volume, that has no step in a length unit. Nothing is dropped, sliced,
projected or converted: one refusal, ``R_CONSUMER_DIMENSIONS_NOT_ALLOWED``, lists every offending
image with every kind found, then both groups of a mixed run in full.
"""

from __future__ import annotations

from collections.abc import Iterable, Mapping, Sequence
from dataclasses import dataclass, field
from types import MappingProxyType

from .manifest_volume import AXIS_UNCALIBRATED, UNKNOWN
from .validation import ValidationIssue, error

DIMENSIONS_NOT_ALLOWED = "R_CONSUMER_DIMENSIONS_NOT_ALLOWED"
RGB, CHANNEL = "rgb", "channel"
"""An image's confirmed image type, as the candidate-state fingerprint writes it."""


@dataclass(frozen=True)
class ImageFacts:
    """What the check knows about one included image (no pixel is read).

    Attributes
    ----------
    fov
        The image's FOV key, ``condition/biological_repeat/technical_repeat/position_id``.
    path
        The image's path relative to the experiment root.
    roles
        Every confirmed role of the image with its size (``{"T": 40, "C": 2, ...}``).
    image_type
        ``"rgb"`` or ``"channel"``: its unit's confirmed type; None while phase 2 is pending
        (the type is not established, and the phase-2 rules are not computed for it).
    header
        The fingerprint the scan bound: ``{"size", "mtime_ns", "inventory"}``.
    pixel_sizes
        The spatial calibration the run would record for it, ``X``, ``Y`` then ``Z`` when it
        has that role: ``{"role", "source", "value", "unit", "reason"}`` each.
    """

    fov: str
    path: str
    roles: Mapping[str, int]
    image_type: str | None
    header: Mapping[str, object] = field(default_factory=dict)
    pixel_sizes: tuple[Mapping[str, object], ...] = ()

    def __post_init__(self) -> None:
        object.__setattr__(self, "roles", MappingProxyType(dict(self.roles)))

    def size(self, role: str) -> int:
        """Return the size of one role; 1 for a role the image does not have."""
        return int(self.roles.get(role, 1))


@dataclass(frozen=True)
class Offence:
    """One kind an included image breaks: the kind, what the consumer allows and what was found."""

    kind: str
    text: str


def offences(
    dimensions: Mapping[str, object], images: Sequence[ImageFacts]
) -> tuple[dict[tuple[str, str], list[Offence]], tuple[list[ImageFacts], list[ImageFacts]] | None]:
    """Return every image's offences, and the two groups of a refused mixed run (or None).

    Parameters
    ----------
    dimensions
        The chosen consumer's ``[dimensions]``, as validated.
    images
        The included images, each with its confirmed roles and type.

    Returns
    -------
    tuple
        ``{(fov, path): [Offence, ...]}`` for the images that break a rule, and, for the
        run-level kind ``mixed_volumes``, ``(volumes, planes)``.
    """
    found: dict[tuple[str, str], list[Offence]] = {}
    for image in images:
        kinds = [*_phase_one(dimensions, image), *_phase_two(dimensions, image)]
        if kinds:
            found[(image.fov, image.path)] = kinds
    volumes = [image for image in images if image.size("Z") > 1]
    planes = [image for image in images if image.size("Z") == 1]
    mixed = (
        dimensions["volume_support"] in ("planes", "volumes")
        and dimensions["mixed_volume_support"] is False
        and volumes
        and planes
    )
    return found, (volumes, planes) if mixed else None


def _phase_one(dimensions: Mapping[str, object], image: ImageFacts) -> list[Offence]:
    """Return the image's phase 1 offences (the axis roles confirmed)."""
    out = []
    if dimensions["time_support"] is False and image.size("T") > 1:
        out.append(Offence("time", f"T = {image.size('T')}, consumer allows T = 1"))
    if dimensions["volume_support"] == "none" and image.size("Z") > 1:
        out.append(Offence("volume", f"Z = {image.size('Z')}, consumer allows Z = 1 (no volumes)"))
    return out + _calibration(dimensions["requires_calibration"], image)


def _calibration(required: Sequence[str], image: ImageFacts) -> list[Offence]:
    """Return a ``calibration`` offence per required axis without a step in a length unit.

    An axis with no record at all is as unknown as one recorded so: it is never passed over.
    """
    sizes = {size["role"].lower(): size for size in image.pixel_sizes}
    lacking = {"reason": AXIS_UNCALIBRATED, "source": UNKNOWN}
    out = []
    for axis in sorted(required):
        size = sizes.get(axis, lacking)
        concerned = axis != "z" or image.size("Z") > 1
        if concerned and size["reason"] == AXIS_UNCALIBRATED:
            text = f"{axis} step {size['source']} ({AXIS_UNCALIBRATED}, axis {axis})"
            needs = ", ".join(sorted(required))
            out.append(Offence("calibration", f"{text}, consumer requires {needs}"))
    return out


def _phase_two(dimensions: Mapping[str, object], image: ImageFacts) -> list[Offence]:
    """Return the image's ``rgb``, ``multichannel`` and ``channel_count`` offences."""
    if image.image_type is None:
        return []  # the type is not established: neither a pass nor a refusal
    if image.image_type == RGB:
        if dimensions["rgb_support"] is False:
            return [Offence("rgb", "an RGB image, consumer takes no RGB images")]
        return []
    channels = image.size("C")
    out = []
    if dimensions["multichannel_support"] is False and channels > 1:
        out.append(Offence("multichannel", f"C = {channels}, consumer allows one channel"))
    low, high = dimensions.get("min_channels"), dimensions.get("max_channels")
    if (low is not None and channels < low) or (high is not None and channels > high):
        allowed = f"{low or 1} to {high}" if high is not None else f"at least {low}"
        out.append(Offence("channel_count", f"C = {channels}, consumer allows {allowed}"))
    return out


FIXES = {
    "every": (
        "Exclude the offending images (--exclude PATH, or exclude=...), then check again; the "
        "remaining images are checked by every rule again. Or choose another consumer, or no "
        "consumer check (--no-consumer)."
    ),
    "volume": (
        "Or project the stacks (a recorded projection copy: the notebook's projection card, or "
        "convert with a projection); projection resolves only the volume kinds."
    ),
    "calibration": "Or state the step in calibration.csv (the Axes step's calibration card).",
    "none": (
        "Preprocessing has no time-point selection, channel subset copy or RGB-to-grey "
        "conversion: for time, channel and RGB kinds there is no other fix."
    ),
}
"""The fixes preprocessing has (ADR 0009 CM3), never a tool that does not exist."""


def dimensions_issue(
    consumer: tuple[str, str],
    manifest_sha256: str,
    found: Mapping[tuple[str, str], list[Offence]],
    mixed: tuple[list[ImageFacts], list[ImageFacts]] | None,
) -> ValidationIssue | None:
    """Return the one ``R_CONSUMER_DIMENSIONS_NOT_ALLOWED`` refusal, or None when nothing offends.

    Parameters
    ----------
    consumer
        The consumer's ``(ID, display_name)``.
    manifest_sha256
        The SHA-256 of the manifest bytes checked.
    found, mixed
        :func:`offences`' result.
    """
    if not found and mixed is None:
        return None
    kinds = {item.kind for items in found.values() for item in items}
    if mixed is not None:
        kinds.add("mixed_volumes")
    message = (
        f"These images break the rules of the consumer {consumer[1]} ({consumer[0]}, manifest "
        f"SHA-256 {manifest_sha256}); nothing was dropped, sliced, projected or converted: "
        + " | ".join(offence_lines(found, mixed))
    )
    return error(DIMENSIONS_NOT_ALLOWED, message, _paths(found, mixed), _fixes(kinds))


def offence_lines(
    found: Mapping[tuple[str, str], list[Offence]],
    mixed: tuple[list[ImageFacts], list[ImageFacts]] | None,
) -> list[str]:
    """Return one line per offending image with every kind, then the run-level ``mixed_volumes``."""
    lines = [
        f"{fov} ({path}): " + "; ".join(item.text for item in kinds)
        for (fov, path), kinds in sorted(found.items())
    ]
    return lines if mixed is None else lines + _mixed_lines(*mixed)


def _mixed_lines(volumes: list[ImageFacts], planes: list[ImageFacts]) -> list[str]:
    """Return the run-level ``mixed_volumes`` kind: both groups in full, then the counts."""
    ordered = sorted(volumes, key=lambda i: (i.fov, i.path))
    flat = sorted(planes, key=lambda i: (i.fov, i.path))
    return [
        "mixed_volumes: the consumer takes no run mixing volumes and planes",
        "volumes: " + ", ".join(f"{i.fov} ({i.path}, Z = {i.size('Z')})" for i in ordered),
        "planes: " + ", ".join(f"{i.fov} ({i.path})" for i in flat),
        f"{len(ordered)} volumes, {len(flat)} planes",
    ]


def _paths(
    found: Mapping[tuple[str, str], list[Offence]],
    mixed: tuple[list[ImageFacts], list[ImageFacts]] | None,
) -> Iterable[str]:
    """Return every path the refusal names."""
    paths = {path for _, path in found}
    if mixed is not None:
        paths.update(image.path for group in mixed for image in group)
    return paths


def _fixes(kinds: set[str]) -> str:
    """Return the fixes offered for the kinds found."""
    said = [FIXES["every"]]
    if kinds & {"volume", "mixed_volumes"}:
        said.append(FIXES["volume"])
    if "calibration" in kinds:
        said.append(FIXES["calibration"])
    if kinds & {"time", "rgb", "multichannel", "channel_count"}:
        said.append(FIXES["none"])
    return " ".join(said)


__all__ = [
    "CHANNEL",
    "DIMENSIONS_NOT_ALLOWED",
    "RGB",
    "ImageFacts",
    "Offence",
    "dimensions_issue",
    "offence_lines",
    "offences",
]
