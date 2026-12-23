"""The Z step of Z-stacks, reported and compared: the Z counterpart of the frame intervals (#750).

The Z step is the one an image is recorded with (:mod:`.calibration`): its header's (OME
``PhysicalSizeZ``, ImageJ ``spacing``, the OME-Zarr scale of the z axis) or the one stated in
``calibration.csv``; never guessed. An OME-TIFF's ``Plane`` ``PositionZ`` (the height each plane
was taken at) tells whether the planes are evenly spaced. It never gives the Z step: the report
says when the two differ.

For every image read with more than one plane along Z, the report says the step, where it is
from and whether the planes are evenly spaced, or that no step is recorded (``z_steps`` in
``discovery_report.json``, lines of ``discovery_report.txt`` and a table of *The data* in
``report.html``). Images of one condition whose steps differ, and conditions whose steps differ
from each other, are the warning ``different_z_steps`` (:mod:`.step_groups`); the run goes on.
Where only some images have a step, ``missing_pixel_size`` says so (:mod:`.pixel_size_checks`).

Two tolerances, those of the time between frames, both recorded in the report: steps are compared
within 1 % (owner decision, 23 December 2026), and planes are evenly spaced when every distance is
within 5 % of the mean.
"""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass
from typing import TYPE_CHECKING

from .axes import AxisMapping, file_axis_lengths
from .frame_intervals import FIELD as FRAME_FIELD
from .frame_intervals import interval_data
from .length_units import to_micrometers
from .recorded_sizes import STATED
from .step_groups import (
    ImageStep,
    StepWords,
    even_steps,
    range_text,
    same_step,
    step_warnings,
)
from .validation import ValidationIssue, plural

if TYPE_CHECKING:
    from .run.preflight import Preflight

CODE = "different_z_steps"
FIELD = "z_steps"
"""The key of the report's data; left out when no image has more than one plane along Z."""
Z_STEP_TOLERANCE = 0.01
"""Two Z steps within this relative difference of the larger are the same."""
EVEN_TOLERANCE = 0.05
"""Planes are evenly spaced when every distance is within this of the mean distance."""


def step_text(micrometers: float) -> str:
    """Return a Z step in micrometres, to four significant figures."""
    return f"{micrometers:.4g} micrometres"


WORDS = StepWords(
    code=CODE,
    name="Z step (the distance between planes)",
    tolerance=Z_STEP_TOLERANCE,
    text=step_text,
    ending=(
        f" (steps within {Z_STEP_TOLERANCE:.0%} of each other count as the same). Anything "
        "counted in planes, such as a depth or a volume, then means something different in these "
        "images."
    ),
    action=(
        "No action needed if the images were acquired with different Z steps on purpose: compare "
        "depths and volumes in micrometres, not in planes. Otherwise check the acquisition "
        "settings, the metadata of these images or the Z steps stated in calibration.csv."
    ),
)


@dataclass(frozen=True)
class ImageZStep:
    """The Z step of one image with more than one plane along Z.

    ``micrometers`` is None when no usable step is recorded; ``source`` is ``header`` or
    ``stated``. ``spacing`` is the shortest, mean and longest distance between planes from OME
    ``PositionZ``, in micrometres when ``measured`` is True, else in a unit the file does not
    define (they can then only be compared with each other).
    """

    path: str
    labels: tuple[str, str, str]
    planes: int
    micrometers: float | None = None
    source: str | None = None
    spacing: tuple[float, float, float] | None = None
    measured: bool = False

    @property
    def even(self) -> bool | None:
        """Whether the planes are evenly spaced; None without their positions."""
        return None if self.spacing is None else even_steps(self.spacing, EVEN_TOLERANCE)

    @property
    def step_agrees(self) -> bool | None:
        """Whether the step and the mean distance of the positions agree within 1 %, if known."""
        if self.micrometers is None or self.spacing is None or not self.measured:
            return None
        return same_step(self.micrometers, self.spacing[1], Z_STEP_TOLERANCE)

    def to_data(self) -> dict:
        """Return the image's entry of the report's data."""
        names = ("shortest", "mean", "longest")
        return {
            "planes": self.planes,
            "micrometers": self.micrometers,
            "source": self.source,
            "positions": None
            if self.spacing is None
            else {**dict(zip(names, self.spacing, strict=True)), "in_micrometers": self.measured},
            "evenly_spaced": self.even,
            "step_agrees": self.step_agrees,
        }


def image_z_steps(pre: Preflight, mappings: Mapping[str, AxisMapping]) -> tuple[ImageZStep, ...]:
    """Return the Z step of every readable image read with more than one plane along Z, sorted."""
    labels = {image: leaf.labels for leaf in pre.discovery.leaves for image in leaf.images}
    found = []
    for meta in pre.metadata.files:
        path, mapping = meta.relative_path, mappings.get(meta.relative_path)
        if not meta.readable or mapping is None or "Z" not in mapping.roles:
            continue
        planes = (file_axis_lengths(meta, mapping) or {}).get(mapping.roles.index("Z"), 1)
        if planes < 2:
            continue
        size = next((s for s in pre.calibration.sizes.get(path, ()) if s.role == "Z"), None)
        step = None if size is None else size.micrometers()
        # The positions are those of the header's Z axis: not of another axis read as Z.
        given = meta.physical_sizes.plane_spacing if meta.length("Z") == planes else None
        spacing, measured = _in_micrometers(given)
        found.append(
            ImageZStep(
                path,
                labels.get(path, ("", "", "")),
                planes,
                step,
                None if step is None else size.source,
                spacing,
                measured,
            )
        )
    return tuple(sorted(found, key=lambda i: i.path))


def _in_micrometers(
    given: tuple[float, float, float, str | None] | None,
) -> tuple[tuple[float, float, float] | None, bool]:
    """Return the distances in micrometres and True, or as written and False without a unit."""
    if given is None:
        return None, False
    *steps, unit = given
    if unit is None:
        return tuple(steps), False
    try:
        return tuple(to_micrometers(step, unit) for step in steps), True
    except ValueError:  # too large or too small a length to be one
        return None, False


def z_step_warnings(pre: Preflight, mappings: Mapping[str, AxisMapping]) -> list[ValidationIssue]:
    """Return the ``different_z_steps`` warnings: within, then between, conditions."""
    images = image_z_steps(pre, mappings)
    known = [i for i in images if i.micrometers is not None]
    return step_warnings([ImageStep(i.path, i.labels, i.micrometers) for i in known], WORDS)


def z_step_data(pre: Preflight, mappings: Mapping[str, AxisMapping]) -> dict | None:
    """Return the report's ``z_steps``: the tolerances and each image; None for none."""
    images = image_z_steps(pre, mappings)
    if not images:
        return None
    return {
        "tolerance": Z_STEP_TOLERANCE,
        "even_tolerance": EVEN_TOLERANCE,
        "images": {image.path: image.to_data() for image in images},
    }


def step_fields(pre: Preflight, mappings: Mapping[str, AxisMapping]) -> dict:
    """Return the report's ``frame_intervals`` and ``z_steps``, each only when it has an image."""
    found = {FRAME_FIELD: interval_data(pre, mappings), FIELD: z_step_data(pre, mappings)}
    return {name: value for name, value in found.items() if value is not None}


def z_step_rows(data: Mapping) -> list[tuple[str, str, str, str, str]]:
    """Return one row per image of the report's data: image, planes, step, source, spacing."""
    rows = []
    for path, entry in sorted((data.get(FIELD) or {}).get("images", {}).items()):
        step, source = "not recorded", ""
        if entry["micrometers"] is not None:
            step = step_text(entry["micrometers"])
            source = "stated in calibration.csv" if entry["source"] == STATED else "image metadata"
        rows.append((path, str(entry["planes"]), step, source, _spacing_text(entry)))
    return rows


def _spacing_text(entry: Mapping) -> str:
    """Say whether an image's planes are evenly spaced, with the distances."""
    given = entry["positions"]
    if given is None:
        return "plane positions not recorded"
    text = "evenly spaced" if entry["evenly_spaced"] else "not evenly spaced"
    if not given["in_micrometers"]:
        ratios = [given[name] / given["mean"] for name in ("shortest", "longest")]
        return f"{text}, {ratios[0]:.3g} to {ratios[1]:.3g} times the mean distance"
    text += f", {range_text([given['shortest'], given['longest']], step_text)} apart"
    if entry["step_agrees"] is False:
        text += f"; the Z step differs from the mean distance, {step_text(given['mean'])}"
    return text


def z_step_lines(data: Mapping) -> list[str]:
    """Return the report's text lines: how many images have a step, and those to look at."""
    images = (data.get(FIELD) or {}).get("images", {})
    if not images:
        return []
    known = [e["micrometers"] for e in images.values() if e["micrometers"] is not None]
    line = f"Z step: {len(known)} of {plural(len(images), 'Z-stack')} recorded"
    line += f" ({range_text(known, step_text)})" if known else ""
    lines = [
        f"{line}. Images and conditions are compared within {Z_STEP_TOLERANCE:.0%}; planes are "
        f"evenly spaced when every distance is within {EVEN_TOLERANCE:.0%} of the mean"
    ]
    for path, _, _, _, spacing in z_step_rows(data):
        if images[path]["evenly_spaced"] is False or images[path]["step_agrees"] is False:
            lines.append(f"  {path}: planes {spacing}")
        if images[path]["micrometers"] is None:
            lines.append(f"  {path}: no Z step recorded")
    return lines


__all__ = [
    "CODE",
    "EVEN_TOLERANCE",
    "FIELD",
    "Z_STEP_TOLERANCE",
    "ImageZStep",
    "image_z_steps",
    "step_fields",
    "step_text",
    "z_step_data",
    "z_step_lines",
    "z_step_rows",
    "z_step_warnings",
]
