"""The explicit mask conversion helpers of ``RunInputs`` (Spec ADR 0005 BM12).

A user converts a mask on purpose, as a recorded step that writes **new** mask files and never
changes the source:

- :meth:`ConversionInputs.binary_to_instances` writes one ``int32`` instance mask: each plane of
  a ``binary`` mask labelled by :func:`.masks.binary.label_binary` (8-connected, 1 to n), equal to
  ``RunInputs.read_objects`` on that plane. Its output is declared ``instances``.
- :meth:`ConversionInputs.classes_to_binary` writes one ``uint8`` binary mask per class value
  present in a class label image (a 2-D plane declared ``parent_labels`` or ``instances``), in
  ascending class order, named ``<output_prefix>_class<value>``: 1 where the image holds the
  class, 0 elsewhere. Class 0 is the background and gives no output. Each output is declared
  ``binary``.

Both take a typed context, not paths: the opened run, the position and the source's mask ID,
so the run's recorded representation, mask-step status and fingerprint decide what may be read.
Before any pixel is read they refuse an undeclared mask ID, a label image inside an OME-Zarr, a
representation the helper does not convert, and a source file the mask step has not checked or
that changed since (``A_MASK_UNCHECKED``, the resolver's refusal for that file). Nothing is cast,
thresholded, squeezed or selected. An output goes to ``<output mask ID>/<the image's folders>/
<the image's position ID>.tif`` in the run's masks folder (the type-folder layout mask discovery
pairs with that image), whatever the source's layout. An output mask ID that is declared, a mask
type of that name holding files this conversion did not write, and an existing output file are
refused, never overwritten, unless it is the same conversion already published (its lineage line
names the same source in every key, the same output, operation and helper version, and the file
still has its digest): the call is then a no-op. Each output is published with its line of
``mask_lineage.jsonl`` (:mod:`.mask_lineage`). The user then declares each output in the
description, runs preprocessing and the mask step again, and reads it like any mask.
"""

from __future__ import annotations

import json
import logging
from collections.abc import Callable, Iterable, Mapping
from contextlib import ExitStack
from dataclasses import dataclass
from functools import partial
from pathlib import Path
from typing import TYPE_CHECKING

import numpy as np

from .discovery import discover_experiment
from .fingerprint import Fingerprint, current_fingerprint
from .image_names import position_id
from .mask_binding import MaskChangedError
from .mask_conversion_ids import (
    BINARY_TO_INSTANCES,
    CLASSES_TO_BINARY,
    _check_case_collision,
    _check_output_id,
    _check_representation,
    class_mask,
)
from .mask_lineage import (
    LINE_KEYS,
    LineageLine,
    content_sha256,
    file_record,
    publish_output,
    published_lines,
    read_written,
    roll_back_pending,
    without_line,
)
from .mask_representation import CHECKED, file_status, predates_value_rule, read_checked
from .masks import FOLDER, MaskFile
from .masks.binary import CONNECTIVITY, label_binary
from .masks.labels import LARGEST_LABEL
from .masks.read import read_mask_planes
from .masks.whole import limit_beside, refuse_conversion_over
from .run_inputs_error import MaskUncheckedError
from .run_inputs_request import unchecked_refusal
from .segmentation_record import WRITE_LOCK_FILENAME, hold_lock
from .unrecorded import listed_masks

if TYPE_CHECKING:
    from .manifest import RunManifest
    from .run_inputs import Fov

NO_CLASS_PRESENT = "no class present"
"""The note of a ``classes_to_binary`` result whose image holds no class (all zero)."""
_HELPER = "morphobricks_preprocessing.RunInputs."
logger = logging.getLogger(__name__)


@dataclass(frozen=True)
class ConvertedMask:
    """One output of a conversion helper.

    Attributes
    ----------
    mask_id
        The output mask ID (declare it with the representation the helper names).
    path
        The output file, relative to the masks folder, with ``/``.
    class_value
        The class of a ``classes_to_binary`` output; None for ``binary_to_instances``.
    line
        Its line of ``mask_lineage.jsonl``, as stored (with the newline).
    published
        True when this call wrote it; False when the same conversion was already published
        (an idempotent retry).
    """

    mask_id: str
    path: str
    class_value: int | None
    line: str
    published: bool

    @property
    def record(self) -> dict:
        """The lineage line as a new dict (its keys in the stored order)."""
        return json.loads(self.line)


@dataclass(frozen=True)
class MaskConversionResult:
    """What one call of a conversion helper wrote or found already written.

    Attributes
    ----------
    operation
        ``"binary_to_instances"``, ``"classes_to_binary"`` or ``"tissue_to_cores"``.
    image
        The position's image, relative to the experiment folder.
    mask_id, source_path
        The source mask ID and its file, relative to the masks folder.
    representation
        The representation to declare each output with: ``instances`` or ``binary``.
    outputs
        The outputs, in ascending class order for ``classes_to_binary``.
    note
        ``"no class present"`` for a class image holding only 0 (no output); how many cores
        ``tissue_to_cores`` numbered; else empty.
    """

    operation: str
    image: str
    mask_id: str
    source_path: str
    representation: str
    outputs: tuple[ConvertedMask, ...]
    note: str = ""


def check_class_image(pixels: np.ndarray, *, mask_id: str, path: str) -> None:
    """Refuse pixels that are not one 2-D plane of class values from 0 to the int32 limit.

    The pixel validation of :meth:`ConversionInputs.classes_to_binary`, with no run status: it
    takes the raw plane (never through ``check_labels``), so its messages are these.

    Parameters
    ----------
    pixels
        The class image as stored.
    mask_id, path
        The mask ID and the file, as the messages name them.

    Raises
    ------
    ValueError
        ``{mask_id!r} ({path}) has {ndim} dimensions ...`` for anything not 2-D (a Z, T or C
        stack and a one-hot image included), ``... has pixel type {dtype} ...`` for a dtype that
        is not a signed or unsigned integer (bool included), ``... holds negative values ...``
        and ``... holds class values above 2147483647 ...``.
    """
    if type(pixels) is not np.ndarray:
        raise ValueError(
            f"{mask_id!r} ({path}) is a {type(pixels).__name__}; a class image is a NumPy array"
        )
    _check_class_shape(pixels.shape, mask_id=mask_id, path=path)
    _check_class_dtype(pixels.dtype, mask_id=mask_id, path=path)
    if not pixels.size:
        return
    smallest, largest = int(pixels.min()), int(pixels.max())
    if smallest < 0:
        raise ValueError(
            f"{mask_id!r} ({path}) holds negative values (smallest {smallest}); class 0 is the "
            "background and classes are positive"
        )
    if largest > LARGEST_LABEL:
        raise ValueError(
            f"{mask_id!r} ({path}) holds class values above {LARGEST_LABEL} (largest {largest}); "
            "a class value must fit an int32 label"
        )


def images_with_mask(run: ConversionInputs, mask_id: str) -> tuple[str, ...]:
    """Return the images the run recorded a file of a declared mask for, sorted.

    The positions the command line and the notebook convert one by one; empty for a mask ID the
    description does not declare (the helpers refuse it, naming the declared IDs).
    """
    declared = run.description().masks.get(mask_id)
    if declared is None:
        return ()
    recorded = (run.manifest.masks or {}).get("files", ())
    return tuple(sorted({m["image"] for m in recorded if m["type"] == declared.source_type}))


def conversion_next_steps(results: Iterable[MaskConversionResult], masks_root: object) -> str:
    """Return what to do with the outputs: declare them, then run and check them again."""
    declared: dict[str, str] = {}
    for result in results:
        for output in result.outputs:
            declared.setdefault(output.mask_id, result.representation)
    if not declared:
        return "No mask was written."
    lines = [f"Written to the masks folder {masks_root}. Next:"]
    lines += [
        f"- declare the mask {mask_id} (source type {mask_id}) as {representation}"
        for mask_id, representation in sorted(declared.items())
    ]
    lines.append("- then run preprocessing and the masks step again to check them.")
    return "\n".join(lines)


def _check_class_shape(shape: tuple[int, ...], *, mask_id: str, path: str) -> None:
    if len(shape) != 2:
        raise ValueError(
            f"{mask_id!r} ({path}) has {len(shape)} dimensions (shape {tuple(shape)}); a class "
            "image is one 2-D plane of class values; a one-hot or multi-channel stack is not "
            "converted"
        )


def _check_class_dtype(dtype: object, *, mask_id: str, path: str) -> None:
    if np.dtype(dtype).kind not in "iu":
        raise ValueError(
            f"{mask_id!r} ({path}) has pixel type {np.dtype(dtype)}; a class image holds "
            "non-negative integer class values"
        )


@dataclass(frozen=True)
class _Source:
    """A source mask file checked for conversion: its record, header and fingerprint."""

    mask_id: str
    image: str
    mask: MaskFile
    folder: Path
    fingerprint: Fingerprint


def output_target(
    run: object, image: str, output_id: str, operation: str, writer: str, type_files: object = None
) -> str:
    """Return a new mask's path after refusing an invalid or colliding output mask ID.

    The one rule of every helper that writes a mask into the masks folder (the conversions and
    the H&E tissue mask): the ID is valid, not declared, not a case variant of a declared one,
    and its type folder holds only files ``writer`` wrote with ``operation``. ``type_files``
    lists that folder for a batch of images (None: the run lists it now).
    """
    _check_output_id(output_id, "output mask ID")
    declared = run.description().masks
    if output_id in declared:
        raise ValueError(
            f"The output mask ID {output_id!r} is declared in the description already; "
            "choose another ID: an output never replaces a declared mask"
        )
    _check_case_collision(output_id, declared)
    listed = (type_files or run._type_files)(output_id)
    foreign = without_line(run.masks_root, run.masks_root / output_id, listed, operation)
    if foreign:
        raise ValueError(
            f"The masks folder holds masks of the type {output_id!r} that {writer} did not "
            f"write ({', '.join(foreign)}); choose another output mask ID: nothing is overwritten"
        )
    parent, _, name = image.rpartition("/")
    return "/".join(part for part in (output_id, parent, position_id(name) + ".tif") if part)


class ConversionInputs:
    """The conversion helpers of ``RunInputs`` (mixed into it).

    They use ``RunInputs``'s ``output_folder``, ``experiment_root``, ``masks_root``,
    ``manifest``, ``description``, ``_checked``, ``_mask_entry`` and ``_recorded_mask``.
    """

    output_folder: Path
    experiment_root: Path
    masks_root: Path | None
    manifest: RunManifest

    def binary_to_instances(
        self,
        fov: Fov | str,
        mask_id: str,
        *,
        output_mask_id: str,
        memory_limit: int | None = None,
    ) -> MaskConversionResult:
        """Write the 8-connected objects of a ``binary`` mask as a new ``instances`` mask.

        Parameters
        ----------
        fov
            The position, as a :class:`.run_inputs.Fov` or its image path.
        mask_id
            The source mask ID, declared ``binary``; its file has one Z plane and any number of
            time points, each labelled on its own.
        output_mask_id
            The new mask ID (experiment-v1 section 3.2), and its mask-type folder.
        memory_limit
            The most memory the conversion may hold, in bytes, counted from the header. Without
            one (None) no mask is refused for its size.

        Returns
        -------
        MaskConversionResult
            One ``int32`` output (``published`` False on an idempotent retry).

        Raises
        ------
        ValueError
            An undeclared mask ID, an OME-Zarr label image, a mask declared ``instances`` or
            ``parent_labels``, a file with several Z planes, an invalid or colliding output
            mask ID or file (nothing is written).
        MaskUncheckedError
            ``A_MASK_UNCHECKED``: the file is not checked, or changed since its check.
        MaskContradictsRepresentationError
            ``R_MASK_CONTRADICTS_REPRESENTATION`` from ``label_binary``.
        MaskChangedError
            The source changed while it was read.
        """
        source = self._conversion_source(fov, mask_id, BINARY_TO_INSTANCES)
        z_planes = source.mask.planes["Z"]
        if z_planes > 1:
            raise ValueError(
                f"{mask_id!r} ({source.mask.path}) has {z_planes} Z planes; binary_to_instances "
                "labels 2-D planes only, and a Z-stack is not converted"
            )
        relative = self._output_target(source, output_mask_id, BINARY_TO_INSTANCES)
        pixels = self._read_source(source, memory_limit, objects=True)
        label = partial(label_binary, name=source.mask.path)
        labels = _per_plane(pixels, source.mask.axes, label)
        record = self._record(source, pixels, output_mask_id, relative, labels, None)
        outputs = self._publish(BINARY_TO_INSTANCES, [(relative, lambda: labels, record)])
        return MaskConversionResult(
            BINARY_TO_INSTANCES, source.image, mask_id, source.mask.path, "instances", outputs
        )

    def classes_to_binary(
        self,
        fov: Fov | str,
        mask_id: str,
        *,
        output_prefix: str,
        memory_limit: int | None = None,
    ) -> MaskConversionResult:
        """Write one ``uint8`` binary mask per class value of a 2-D class label image.

        Parameters
        ----------
        fov
            The position, as a :class:`.run_inputs.Fov` or its image path.
        mask_id
            The source mask ID, declared ``parent_labels`` or ``instances``; its file is one 2-D
            plane of signed or unsigned integers from 0 to 2,147,483,647.
        output_prefix
            The outputs are ``<output_prefix>_class<value>``, one per class present.
        memory_limit
            As :meth:`binary_to_instances`.

        Returns
        -------
        MaskConversionResult
            The outputs in ascending class order; none, with the note ``"no class present"``,
            for an all-zero image. A retry after a failure skips the classes already published.

        Raises
        ------
        ValueError
            As :meth:`binary_to_instances`, with a mask declared ``binary`` refused and the
            pixel messages of :func:`check_class_image`.
        MaskUncheckedError, MaskChangedError
            As :meth:`binary_to_instances`.
        """
        source = self._conversion_source(fov, mask_id, CLASSES_TO_BINARY)
        _check_class_shape(source.mask.shape, mask_id=mask_id, path=source.mask.path)
        if source.mask.dtype is not None:
            _check_class_dtype(source.mask.dtype, mask_id=mask_id, path=source.mask.path)
        _check_output_id(output_prefix, "output prefix")
        pixels = self._read_source(source, memory_limit, objects=False)
        check_class_image(pixels, mask_id=mask_id, path=source.mask.path)
        planned = []
        for value in (int(v) for v in np.unique(pixels) if v != 0):
            output_id = f"{output_prefix}_class{value}"
            relative = self._output_target(source, output_id, CLASSES_TO_BINARY)
            make = partial(class_mask, pixels, value)  # made again to write it (#385)
            record = self._record(source, pixels, output_id, relative, make(), value)
            planned.append((relative, make, record))
        outputs = self._publish(CLASSES_TO_BINARY, planned)
        return MaskConversionResult(
            CLASSES_TO_BINARY,
            source.image,
            mask_id,
            source.mask.path,
            "binary",
            outputs,
            "" if planned else NO_CLASS_PRESENT,
        )

    # The checks before any read ------------------------------------------------------------

    def _conversion_source(self, fov: Fov | str, mask_id: str, operation: str) -> _Source:
        """Return the checked source file of a mask for one position; nothing is read."""
        description = self.description()
        declared = description.masks.get(mask_id)
        if declared is None:
            ids = ", ".join(repr(key) for key in sorted(description.masks)) or "none"
            raise ValueError(
                f"{mask_id!r} is not a mask of this run's description; it declares {ids}"
            )
        image = self._checked(fov).relative_path
        recorded = self._mask_entry(image, declared.source_type)
        if recorded["source"] != FOLDER:
            raise ValueError(
                f"{mask_id!r} for {image} is a label image inside an OME-Zarr; the conversion "
                "helpers convert masks in the masks folder only"
            )
        if self.masks_root is None:  # a recorded masks-folder file always has one
            raise ValueError(f"{mask_id!r} for {image}: the run has no masks folder")
        _check_representation(operation, mask_id, recorded["path"], declared)
        table = read_checked(self.output_folder)
        key = (table, mask_id, declared.source_type, declared.representation)
        status = file_status(*key, recorded, self._trusted_folder())
        try:
            now = Fingerprint.of(self.masks_root / recorded["path"])
        except FileNotFoundError:
            now = None
        if status != CHECKED or now != Fingerprint.recorded(recorded):
            stale = predates_value_rule(*key)
            refusal = unchecked_refusal(mask_id, [recorded["path"]], 1, stale=stale)
            raise MaskUncheckedError(refusal.message)
        mask, folder = self._recorded_mask(image, declared.source_type, None, None)
        return _Source(mask_id, image, mask, folder, now)

    def _output_target(self, source: _Source, output_id: str, operation: str) -> str:
        """Return an output's path after refusing an invalid or colliding output mask ID."""
        return output_target(self, source.image, output_id, operation, "this conversion")

    def _type_files(self, mask_type: str) -> list[str]:
        """Return the masks-folder files discovery pairs under a mask type (any case)."""
        images = {entry.relative_path for entry in self.manifest.files}
        discovery = discover_experiment(self.experiment_root, self.output_folder)
        found = listed_masks(self.masks_root, discovery, images)  # a folder unlisted: refused
        kind, masks = mask_type.casefold(), (self.manifest.masks or {}).get("files", ())
        recorded = [m for m in masks if m["source"] == FOLDER and m["type"].casefold() == kind]
        paths = {m.path for m in found if m.mask_type.casefold() == kind}
        return sorted(paths.union(m["path"] for m in recorded))

    # Reading, records and publication ------------------------------------------------------

    def _read_source(self, source: _Source, limit: int | None, *, objects: bool) -> np.ndarray:
        """Read every plane of the source; refuse one over a given limit or changed."""
        mask, folder, root = source.mask, source.folder, self.experiment_root
        refuse_conversion_over(limit, mask, folder, root, objects=objects)
        pixels = read_mask_planes(mask, folder, root, limit_beside(limit))
        if current_fingerprint(self.masks_root / mask.path) != source.fingerprint:
            raise MaskChangedError([mask.path])
        return pixels

    def _record(
        self,
        source: _Source,
        pixels: np.ndarray,
        output_id: str,
        relative: str,
        output: np.ndarray,
        class_value: int | None,
    ) -> dict:
        """Return the lineage record of one output, its keys in the schema's order."""
        from . import __version__

        operation = BINARY_TO_INSTANCES if class_value is None else CLASSES_TO_BINARY
        values = (
            file_record(source.mask_id, source.mask.path, source.mask.axes, pixels),
            file_record(output_id, relative, source.mask.axes, output),
            operation,
            CONNECTIVITY if class_value is None else None,
            class_value,
            _HELPER + operation,
            __version__,
        )
        return dict(zip(LINE_KEYS, values, strict=True))

    def _publish(self, operation: str, planned: list, *how: Callable) -> tuple[ConvertedMask, ...]:
        """Publish each planned output in order, reusing the ones already published.

        Every collision is refused before the first output is written, and each output's pixels
        are made when it is written. The whole publication holds the write lock of each output
        mask type (the Cellpose writer's, #382): another writer holding one is refused at once,
        naming it, so two writers never read and rewrite one lineage file together. A type
        folder made for its lock is removed again when nothing was published in it. ``how`` writes
        an output and tells whether an earlier one is unchanged (none given: as whole arrays).
        """
        folders = [
            self.masks_root / output_id
            for output_id in sorted({record["output"]["mask_id"] for _, _, record in planned})
        ]
        made = [folder for folder in folders if not folder.exists()]
        try:
            with ExitStack() as locks:
                for folder in folders:
                    what = f"The {folder.name} masks in {self.masks_root}"
                    locks.enter_context(hold_lock(folder / WRITE_LOCK_FILENAME, what))
                return self._publish_locked(planned, *(how or (publish_output, _digest_of)))
        finally:
            for folder in made:
                if folder.is_dir() and not any(folder.iterdir()):  # nothing published in it
                    _remove_empty(folder)

    def _publish_locked(self, planned: list, *how: Callable) -> tuple[ConvertedMask, ...]:
        """Publish the planned outputs, the type locks held (:meth:`_publish`)."""
        write, same = how
        reused = [self._published(relative, record, same) for relative, _, record in planned]
        outputs = []
        for (relative, make, record), line in zip(planned, reused, strict=True):
            output_id = record["output"]["mask_id"]
            if line is None:
                roll_back_pending(self.masks_root, relative)
                write(self.masks_root, relative, make(), record)
                text = published_lines(self.masks_root, self.masks_root / output_id)[-1].text
            else:
                text = line.text
            outputs.append(
                ConvertedMask(output_id, relative, record["class_value"], text, line is None)
            )
        return tuple(outputs)

    def _published(self, relative: str, record: Mapping, same: Callable) -> LineageLine | None:
        """Return the line of the same conversion already published, None for a new output.

        Raises
        ------
        ValueError
            When the output file exists and is not that conversion's (another source, even
            with identical pixels, another helper version, or pixels changed since).
        """
        target = self.masks_root / relative
        if not target.exists():
            return None
        folder = self.masks_root / record["output"]["mask_id"]
        for line in published_lines(self.masks_root, folder):
            if _same_conversion(line.record, record) and same(target, line.record):
                return line
        raise ValueError(
            f"{relative} exists in the masks folder and is not this conversion's output (no "
            "lineage line names this source, output and helper with the file as it is); choose "
            "another output mask ID: nothing is overwritten"
        )


def _remove_empty(folder: Path) -> None:
    """Remove an empty folder made for a lock; one that cannot be removed is logged, kept."""
    try:
        folder.rmdir()
    except OSError as exc:  # another writer made something in it meanwhile: it is theirs
        logger.info("The empty folder %s was kept: %s", folder, exc)


def _per_plane(
    pixels: np.ndarray, axes: str, label: Callable[[np.ndarray], np.ndarray]
) -> np.ndarray:
    """Apply ``label`` to every Y-X plane of an array stored in ``axes`` order; same order out.

    The planes are the Y and X axes wherever ``axes`` puts them (``YTX`` too), never simply the
    last two axes (#384).
    """
    if pixels.ndim == 2:
        return label(pixels)
    planes = np.moveaxis(pixels, (axes.index("Y"), axes.index("X")), (-2, -1))
    found = np.empty(planes.shape, dtype=np.int32)
    for index in np.ndindex(*planes.shape[:-2]):
        found[index] = label(planes[index])
    return np.ascontiguousarray(np.moveaxis(found, (-2, -1), (axes.index("Y"), axes.index("X"))))


def _same_conversion(existing: Mapping, wanted: Mapping) -> bool:
    """Return True when a lineage line records this very conversion (output digest aside)."""
    return (
        existing["source"] == wanted["source"]
        and all(existing["output"][k] == wanted["output"][k] for k in ("root", "mask_id", "path"))
        and all(existing.get(k) == wanted[k] for k in wanted if k not in ("source", "output"))
    )


def _digest_of(path: Path, record: Mapping) -> bool:
    """Return True when an existing output still has its lineage line's digest."""
    axes = str(record["output"]["axes"])
    try:
        pixels = read_written(path, axes)
    except (OSError, ValueError):
        return False
    return content_sha256(pixels, axes=axes) == record["output"]["content_sha256"]
