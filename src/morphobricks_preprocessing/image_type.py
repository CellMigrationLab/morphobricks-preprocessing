"""The image type: fluorescence or RGB (``docs/advanced/contract.md`` §13, follow-up P4).

Later bricks normalize the two types differently (normalization contract §5):
``fluorescence`` images channel by channel, ``rgb`` images with StarDist's
percentile method over the red, green and blue channels together. The type is
the user's choice. This module suggests it from the image headers (normalization
plan N34): ``rgb`` when every image is stored as RGB colour (TIFF photometric
RGB, three samples per pixel) and the confirmed axis roles make those samples the
channel axis, ``fluorescence`` otherwise. RGB needs exactly three channels of an
integer pixel type; the rule is the normalization brick's
:func:`~morphobricks_normalization.rgb.check_rgb`.

A described run (every run since v0.5.1) also passes the published description's answer:
when every acquisition is declared ``rgb``, ``rgb`` is suggested from it (when RGB is
possible), because a format that states no colour interpretation (an OME-Zarr image, also one
written by ``convert --store ome-zarr`` from RGB TIFFs: OME-NGFF 0.4 has no field for it) or a
TIFF whose header does not say colour under the RGB header override cannot suggest it.

The histograms are the same for both types, so the type changes no row of
``plane_histograms.parquet``; it is recorded in the run manifest (contract §9).
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING

from morphobricks_normalization.rgb import check_rgb

from .axes import AxisReview
from .axis_review import channel_count
from .metadata import MetadataReport
from .validation import ValidationIssue, error

if TYPE_CHECKING:
    from .description import Description

FLUORESCENCE = "fluorescence"
RGB = "rgb"
IMAGE_TYPES = (FLUORESCENCE, RGB)


@dataclass(frozen=True)
class ImageTypeReview:
    """What the headers and the confirmed axis roles say about the image type.

    Attributes
    ----------
    suggested
        ``"rgb"`` or ``"fluorescence"``, for the user to confirm.
    reason
        Why it is suggested, in plain language.
    channels_from_rgb_samples
        True when every analysed image is stored as RGB colour and the C role is
        on its samples axis ``S``.
    channel_count
        The number of channels of every analysed image; None when they differ or
        no image fits the axis roles.
    rgb_problem
        Why the type ``rgb`` cannot be chosen, in plain language; None when it can.
    """

    suggested: str
    reason: str
    channels_from_rgb_samples: bool = False
    channel_count: int | None = None
    rgb_problem: str | None = None

    @property
    def rgb_allowed(self) -> bool:
        """True if the images can be of type ``rgb``."""
        return self.rgb_problem is None


def check_image_type(image_type: str) -> str:
    """Return ``image_type`` if it is ``"fluorescence"`` or ``"rgb"``.

    Raises
    ------
    ValueError
        For any other value.
    """
    if image_type not in IMAGE_TYPES:
        raise ValueError(
            f"Image type {image_type!r} does not exist. Choose 'fluorescence' or 'rgb'."
        )
    return image_type


def declared_image_type(description: Description | None) -> str | None:
    """Return ``"rgb"`` when every acquisition of the description is declared ``rgb``.

    None without a description, without an acquisition, or when any acquisition is an
    ordinary channel image: only the user's own declaration of every unit is taken.
    """
    if description is None:
        return None
    types = {
        unit.image_type
        for repeat in description.repeats.values()
        for member in repeat.members.values()
        for unit in member.technical_repeats.values()
    }
    return RGB if types == {RGB} else None


def described_image_type(description: Description | None) -> str | None:
    """Return the run's image type the description declares: one type for every unit, or None.

    ``"rgb"`` or ``"fluorescence"`` when every acquisition is declared the same kind; None
    without a description or when the kinds differ. The notebook's described run and
    :func:`.dataset_run.preprocess_dataset` take it as the user's answer (never the headers').
    """
    if description is None:
        return None
    kinds = {
        unit.image_type == RGB
        for repeat in description.repeats.values()
        for member in repeat.members.values()
        for unit in member.technical_repeats.values()
    }
    return None if len(kinds) != 1 else (RGB if kinds.pop() else FLUORESCENCE)


GIVEN_TYPE, DESCRIBED_TYPE, RECORDED_TYPE = "given", "described", "recorded"
"""Where the run's image type comes from (:func:`run_image_type`)."""


def run_image_type(
    given: str | None, description: Description | None, recorded: str | None
) -> tuple[str | None, str | None]:
    """Return the image type a run uses and where it comes from; the one rule of every interface.

    Given, else the one type the published description declares for every acquisition
    (:func:`described_image_type`, the user's declaration), else the earlier run's. The type the
    headers suggest (:func:`review_image_type`) is never applied: ``(None, None)`` when none of
    the three says it (the description declares several types and no run recorded one).
    Owner decision of 5 December 2026: the command line, the notebook and Python share this.
    """
    if given:
        return given, GIVEN_TYPE
    described = described_image_type(description)
    if described is not None:
        return described, DESCRIBED_TYPE
    return (recorded, RECORDED_TYPE) if recorded else (None, None)


def review_image_type(
    metadata: MetadataReport, review: AxisReview, *, declared: str | None = None
) -> ImageTypeReview:
    """Suggest the image type and say whether RGB is possible, from the headers alone.

    Parameters
    ----------
    metadata
        The image headers.
    review
        The confirmed axis roles, resolved for every image.
    declared
        ``"rgb"`` when the published description declares every acquisition ``rgb``
        (:func:`declared_image_type`), else None.

    Returns
    -------
    ImageTypeReview
        ``rgb`` is suggested only when the images are RGB colour on the channel
        axis, or the description declares them ``rgb``, and they can be of type ``rgb``.
    """
    headers = {f.relative_path: f for f in metadata.files}
    files = [(headers[rel], mapping) for rel, mapping in sorted(review.file_mappings.items())]
    from_samples = bool(files) and all(
        f.rgb_samples and mapping.roles[mapping.axes.index("S")] == "C" for f, mapping in files
    )
    counts = {channel_count(f, mapping) for f, mapping in files}
    count = counts.pop() if len(counts) == 1 else None
    problem = _rgb_problem(count, {f.dtype for f, _ in files})
    if from_samples and problem is None:
        return ImageTypeReview(
            RGB,
            "the images are stored as RGB colour (three colour samples per pixel), and these "
            "samples are their channels",
            True,
            count,
        )
    if declared == RGB and problem is None:
        return ImageTypeReview(
            RGB,
            "the published description declares every acquisition rgb (colour), and the "
            "images have three channels of a whole-number type (not every header says "
            "colour; an OME-Zarr image states no colour interpretation)",
            from_samples,
            count,
        )
    if from_samples:
        reason = "the images are stored as RGB colour, but cannot be of type RGB"
    elif any(f.rgb_samples for f, _ in files):
        reason = "not every image is stored as RGB colour on its channel axis"
    else:
        reason = "the images are not stored as RGB colour"
    return ImageTypeReview(FLUORESCENCE, reason, from_samples, count, problem)


def image_type_issues(image_type: str | None, review: ImageTypeReview) -> list[ValidationIssue]:
    """Return the error ``rgb_not_possible`` when ``rgb`` was chosen for images that cannot be.

    Images with different numbers of channels are reported by the axis review
    (``different_channel_counts``), so they give no issue here.
    """
    if image_type != RGB or review.rgb_allowed or review.channel_count is None:
        return []
    return [
        error(
            "rgb_not_possible",
            review.rgb_problem,
            action="Choose the image type fluorescence, or check the axis roles: the RGB "
            "samples axis must have the role C (channel).",
        )
    ]


def _rgb_problem(count: int | None, dtypes: set) -> str | None:
    if count is None or None in dtypes:
        return "The images do not have one number of channels and one pixel type."
    try:
        check_rgb(count, dtypes)
    except ValueError:
        names = " and ".join(sorted(dtype.name for dtype in dtypes))
        return (
            "RGB images need exactly three colour channels of a whole-number pixel type "
            f"(for example 8- or 16-bit), but these images have {count} "
            f"{'channel' if count == 1 else 'channels'} of type {names}."
        )
    return None


def type_words(kind: str | None) -> str:
    """Return an answered image type in words; an unknown one as written, never an error."""
    known = {"channels": "separate channels", "rgb": "colour (RGB)", None: "not answered"}
    return known.get(kind, str(kind))
