"""A small described preprocessing run for the other bricks' tests (Stage 2 design, PR 1).

:func:`make_described_run` writes the experiment folder a published experiment description
(``morphobricks.toml``, experiment-v1) declares: one folder per condition, repeat and
technical repeat, ``image_count`` tiny images per member (its total, spread over its
technical repeats; each image has as many channels as the unit declares, or is RGB colour
for an ``rgb`` unit), and, when asked, one mask per image for each declared mask (or only for
the images ``mask_images`` names). It publishes the description beside the output, runs
preprocessing on it and, unless told not to, runs the mask step, so a brick's tests read their
inputs through :class:`.run_inputs.RunInputs` exactly as a user's described run gives them.

:func:`.testing.make_clean_run` calls it for ``make_clean_run(description=...)``, and
:func:`publish_and_run` for its own tree.
"""

from __future__ import annotations

import os
from collections.abc import Iterable, Iterator
from dataclasses import dataclass
from pathlib import Path

import numpy as np
import tifffile

from .axes import AxisMapping, prefill_mapping
from .description import Description, Unit, description_from_bytes
from .description_write import canonical_bytes
from .image_type import RGB
from .run import RunResult, run_experiment
from .run.mask_step import describe_masks, prepare_mask_step


@dataclass(frozen=True)
class CleanRun:
    """A clean run made by :func:`.testing.make_clean_run` or :func:`make_described_run`.

    Attributes
    ----------
    experiment
        The experiment folder.
    output
        The run's output folder.
    masks
        The masks folder, or None.
    result
        What :func:`.run.run_experiment` returned.
    description
        The run's published experiment description.
    """

    experiment: Path
    output: Path
    masks: Path | None
    result: RunResult
    description: Description


PUBLISHED_NAME = "morphobricks.toml"
"""The published description's file name in the output folder."""
IMAGE_SIZE = 8
"""The side of every image and mask, in pixels."""


def description_of(description: Description | bytes | str) -> tuple[Description, bytes]:
    """Return the description and the exact bytes to publish.

    Bytes and text are published as given (the run records their SHA-256); a
    :class:`.description.Description` is written canonically.

    Raises
    ------
    morphobricks_preprocessing.description.DescriptionError
        If bytes or text are not a valid description.
    """
    if isinstance(description, Description):
        return description, canonical_bytes(description)
    data = description.encode("utf-8") if isinstance(description, str) else bytes(description)
    return description_from_bytes(data), data


def unit_folder(description: Description, repeat_id: str, condition_id: str, unit: Unit) -> Path:
    """Return the unit's folder relative to the experiment root (no level for ``single``)."""
    member = description.repeats[repeat_id].members[condition_id]
    parts = [description.conditions[condition_id].source_folder, member.source_repeat]
    if unit.source_folder != "single":
        parts.append(unit.source_folder)
    return Path(*parts)


def _units(description: Description) -> Iterator[tuple[Path, Unit, int]]:
    """Yield ``(folder, unit, image count)`` of every declared unit.

    A member's ``image_count`` is its total over its technical repeats, so it is spread
    over them as evenly as possible: every unit gets ``image_count // n`` images and the
    first ``image_count % n`` units, by sorted unit ID, one more. Every member is checked
    before the first unit is yielded, so a refused description writes nothing.

    Raises
    ------
    ValueError
        If a member has no technical repeat, or fewer images than technical repeats (a unit
        would be empty; a negative count included).
    """
    members = [
        (repeat_id, condition_id, member)
        for repeat_id, repeat in description.repeats.items()
        for condition_id, member in repeat.members.items()
    ]
    for repeat_id, condition_id, member in members:
        units = len(member.technical_repeats)
        if units == 0 or member.image_count < units:
            raise ValueError(
                f"member {condition_id!r} of repeat {repeat_id!r} has image_count "
                f"{member.image_count} for {units} technical repeats; it needs at least one "
                "technical repeat, and every technical repeat at least one image"
            )
    for repeat_id, condition_id, member in members:
        unit_ids = sorted(member.technical_repeats)
        base, extra = divmod(member.image_count, len(unit_ids))
        for position, unit_id in enumerate(unit_ids):
            unit = member.technical_repeats[unit_id]
            folder = unit_folder(description, repeat_id, condition_id, unit)
            yield folder, unit, base + (1 if position < extra else 0)


def _mapping(description: Description) -> AxisMapping:
    """Return the axes of the images this description's units are written as."""
    kinds = {unit.image_type == RGB for _, unit, _ in _units(description)}
    if len(kinds) != 1:
        raise ValueError("a run cannot mix rgb and fluorescence units")
    return prefill_mapping("YXS" if kinds == {True} else "CYX")


def _write_image(path: Path, unit: Unit, seed: int) -> None:
    """Write a tiny image of the unit's channels (RGB colour for an ``rgb`` unit).

    A unit with ``rgb_header_override = true`` gets the scanner layout the override is for:
    three interleaved samples under the photometric interpretation ``minisblack`` (RH1).
    """
    path.parent.mkdir(parents=True, exist_ok=True)
    rng = np.random.default_rng(seed)
    if unit.image_type == RGB:
        pixels = rng.integers(0, 200, (IMAGE_SIZE, IMAGE_SIZE, 3), dtype=np.uint8)
        colour = "minisblack" if unit.rgb_header_override else "rgb"
        tifffile.imwrite(
            path, pixels, photometric=colour, planarconfig="contig", metadata={"axes": "YXS"}
        )
        return
    pixels = rng.integers(0, 200, (len(unit.channels), IMAGE_SIZE, IMAGE_SIZE), dtype=np.uint8)
    tifffile.imwrite(path, pixels, photometric="minisblack", metadata={"axes": "CYX"})


def _write_mask(path: Path, representation: str) -> None:
    """Write a described tree's mask; tests of other bricks replace this one, by this name."""
    write_mask(path, representation, (IMAGE_SIZE, IMAGE_SIZE), 2, np.uint8)


def write_mask(
    path: Path, representation: str, yx: tuple[int, ...], side: int, dtype: type
) -> None:
    """Write a 2-D mask of ``yx`` pixels for its declared representation, near the corners.

    ``instances``: two labelled squares of ``side`` pixels; ``parent_labels``: two groups
    (values 1 and 2) of two separate squares each; ``binary``: one region of 1.
    """
    labels = np.zeros(yx, dtype)
    first, last = slice(1, 1 + side), slice(-1 - side, -1)
    labels[first, first] = 1
    if representation == "instances":
        labels[last, last] = 2
    elif representation == "parent_labels":
        labels[first, last] = 1
        labels[last, last] = 2
        labels[last, first] = 2
    path.parent.mkdir(parents=True, exist_ok=True)
    tifffile.imwrite(path, labels, photometric="minisblack", metadata={"axes": "YX"})


def described_images(description: Description) -> tuple[str, ...]:
    """Return the relative path of every image the description's tree holds, sorted.

    These are the images :func:`make_described_run` writes (``img0.tif``, ``img1.tif``, ...
    in each unit's folder), so a test can name the subset ``mask_images`` gives masks to
    before anything is written.

    Raises
    ------
    ValueError
        For a member with no technical repeat or fewer images than technical repeats.
    """
    return tuple(
        sorted(
            _image_name(folder, index)
            for folder, _, count in _units(description)
            for index in range(count)
        )
    )


def _image_name(folder: Path, index: int) -> str:
    """Return the relative path of a unit folder's ``index``-th image."""
    return (folder / f"img{index}.tif").as_posix()


def _masked_images(
    description: Description, mask_ids: tuple[str, ...], mask_images: Iterable[str] | None
) -> frozenset[str]:
    """Return the images that get masks, refusing an undeclared ID or an unknown image.

    Raises
    ------
    ValueError
        If a mask ID is not declared, ``mask_images`` is given without masks or as one text,
        names no image, or names an image the tree does not hold.
    """
    unknown = [m for m in mask_ids if m not in description.masks]
    if unknown:
        raise ValueError(
            f"mask IDs {unknown} are not declared by the description "
            f"(declared: {sorted(description.masks)})"
        )
    every = described_images(description)
    if mask_images is None:
        return frozenset(every) if mask_ids else frozenset()
    if isinstance(mask_images, str) or not mask_ids:
        raise ValueError(
            "mask_images names the images (a collection of relative paths) that get the masks "
            "of mask_ids; it needs at least one mask ID"
        )
    chosen = frozenset(mask_images)
    if not chosen:
        raise ValueError(
            "mask_images names no image: a declared mask with files for none of them is the "
            "run without masks (leave masks and mask_images out)"
        )
    outside = sorted(chosen - set(every))
    if outside:
        raise ValueError(
            f"mask_images {outside} are not images of the described tree "
            "(testing_described.described_images gives them)"
        )
    return chosen


def write_described_tree(
    root: Path,
    masks_root: Path | None,
    description: Description,
    mask_ids: tuple[str, ...] = (),
    mask_images: Iterable[str] | None = None,
) -> list[str]:
    """Write the images (and the masks of ``mask_ids``) of a description; return image paths.

    Each mask ID gets one file per image of ``mask_images`` (relative paths, as
    :func:`described_images` gives them), or per image when it is None. Everything is checked
    before the first file is written.

    Raises
    ------
    ValueError
        If a mask ID is not declared by the description, masks are asked without a folder, or
        ``mask_images`` is not a subset of the tree's images (:func:`_masked_images`).
    """
    masked = _masked_images(description, mask_ids, mask_images)
    if mask_ids and masks_root is None:
        raise ValueError("masks are asked without a masks folder")
    if mask_ids:
        masks_root.mkdir(parents=True, exist_ok=True)
    found: list[str] = []
    for folder, unit, count in _units(description):
        for index in range(count):
            rel = _image_name(folder, index)
            _write_image(root / rel, unit, seed=len(found) + 1)
            for mask_id in mask_ids if rel in masked else ():
                mask = description.masks[mask_id]
                _write_mask(masks_root / mask.source_type / rel, mask.representation)
            found.append(rel)
    return sorted(found)


def make_described_run(
    folder: str | os.PathLike,
    description: Description | bytes | str,
    *,
    masks: tuple[str, ...] = (),
    mask_images: Iterable[str] | None = None,
    mask_step: bool = True,
) -> CleanRun:
    """Write the experiment a description declares, publish it and run preprocessing.

    The folder holds ``experiment`` (the images), ``masks`` (when asked), and ``output``
    (the run, with the published ``morphobricks.toml`` as given).

    Parameters
    ----------
    folder
        An empty folder.
    description
        The description: its bytes or text (published unchanged) or a ``Description``.
    masks
        IDs of the description's masks to write, one file per image and ID (instances: two
        labelled squares; parent_labels: two groups of two separate squares; binary: one
        region of 1s). None by default.
    mask_images
        The images that get the masks, as relative paths (:func:`described_images`), for a
        run whose masks cover a declared subset (experiment-v1 §4.5: progressive
        segmentation, Spec ``v09``); None (the default) writes them for every image. Only the
        images named get masks: nothing is chosen at random. At least one image: a mask on
        none of them is the run without ``masks``.
    mask_step
        Run the mask step (:func:`.run.mask_step.describe_masks`) after the run, so the masks
        are ``checked``; False leaves them ``not yet checked``. Ignored without ``masks``.

    Returns
    -------
    CleanRun
        Where everything is, and the run's result.

    Raises
    ------
    ValueError
        For an unknown mask ID, ``mask_images`` naming an image the tree does not hold (or
        given without ``masks``), a description that mixes rgb and fluorescence units, or a
        member with no technical repeat or whose ``image_count`` is below its number of
        technical repeats (nothing is written then).
    RuntimeError
        If the run or the mask step does not write its outputs (its issues are in the message).
    """
    root = Path(folder)
    parsed, data = description_of(description)
    masks_root = root / "masks" if masks else None
    mapping = _mapping(parsed)  # refuses mixed rgb and fluorescence before anything is written
    write_described_tree(root / "experiment", masks_root, parsed, tuple(masks), mask_images)
    return publish_and_run(root, root / "experiment", masks_root, mapping, data, mask_step)


def publish_and_run(
    root: Path,
    experiment: Path,
    masks_root: Path | None,
    mapping: AxisMapping,
    description: Description | bytes,
    mask_step: bool = True,
) -> CleanRun:
    """Publish the description in ``root/output``, run preprocessing, then the mask step.

    Parameters
    ----------
    root
        The folder holding the experiment; the output is ``root/output``.
    experiment, masks_root
        The experiment and masks folders (None: no masks).
    mapping
        The axis roles the run is given.
    description
        The description, or the exact bytes to publish.
    mask_step
        Run the mask step when there are masks, so they are ``checked``.

    Raises
    ------
    RuntimeError
        If the run or the mask step does not write its outputs (its issues are in the message).
    """
    parsed, data = description_of(description)
    output = root / "output"
    output.mkdir(parents=True, exist_ok=True)
    (output / PUBLISHED_NAME).write_bytes(data)
    result = run_experiment(experiment, mapping, output_folder=output, masks_folder=masks_root)
    if not result.written:
        raise RuntimeError(
            "The described run was not written: " + "; ".join(map(str, result.issues))
        )
    if masks_root is not None and mask_step:
        prepared = prepare_mask_step(None, output)
        if not prepared.ready:
            problems = [*prepared.issues, *([prepared.refusal] if prepared.refusal else [])]
            raise RuntimeError("The mask step failed: " + "; ".join(map(str, problems)))
        step = describe_masks(prepared)
        if step.issues:
            raise RuntimeError("The mask step failed: " + "; ".join(map(str, step.issues)))
    return CleanRun(experiment, output, masks_root, result, parsed)
